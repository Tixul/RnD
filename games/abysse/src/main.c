/* ABYSSE - petit jeu NGPC. Un sous-marin dans des ruines englouties, dans le noir.
 * Le Z80 fait TROIS choses a la fois (programme de z80_abysse.py) :
 *  - la MUSIQUE (lecteur ultraleger, anneau 0x7E00, son.inc) ;
 *  - le PHARE : a chaque image il remplit dans SA RAM la table de fenetre (152 x 4 octets) que
 *    le micro-DMA canal 0 verse ligne par ligne dans 0x8002..0x8005 (labo z80-light-mask) ;
 *    la forme = table (bord gauche, bord droit) par ligne : halo + cone, 4 directions, 2 longueurs ;
 *  - les CHEMINS : parcours en largeur depuis la case du sous-marin (labo z80-pathfinding) ; une
 *    baudroie au centre d'une case lit UN octet (sa direction).
 * Le TLCS-900 ne donne que 7 octets (position, forme) en VBlank et lit la direction des baudroies.
 * Une baudroie prise dans le faisceau (test = la table AFFICHEE elle-meme) se met en chasse.
 * Sprites et lumiere a la MEME image : l'OAM fantome passe par une zone d'attente (gfx.asm).
 * RAM fixe : 0x5600..0x573F OAM fantome, 0x5800..0x593F attente, 0x6000..0x6013 win.asm. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
#include "assets.h"
#include "son.h"
#include "z80img.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SHOAM 0x5600
#define SHPAL 0x5700
#define OUT_COL 0x300                                 /* hors lumiere : RGB 0x003, absent des palettes (banc) */

extern void win_arm(void);
extern void oam_flush(void);
extern void oam_stage(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20

enum { ST_TITLE, ST_OPEN, ST_PLAY, ST_EXIT, ST_DYING, ST_DEAD, ST_WIN };
#define MAXOBJ 8
#define MAXB 4
#define O_PERLE 0
#define O_PILE 1
#define O_COEUR 2
#define O_GEMME 3
#define O_COFFRE 4
#define O_BAUD 5
#define D_R 0
#define D_L 1
#define D_U 2
#define D_D 3

volatile u16 frame;
volatile u16 ready, win_front;
u8 lp[16];                                     /* 12 pour le Z80 + cy, dir, forme (banc) */
u16 nseg;
u8 lp_sent[4];                                  /* (cx, cy, dir, forme) remis au Z80 : lu par le banc */
u16 state, st_t, level, keys, prev, press, seed;
s16 hx, hy, vx, vy, fx16, fy16;
u16 face, beam, hinv, hull, pile, light_on, score, perles, nperles, exit_open, msg_t, flash, outside_col;
s16 ex, ey;
u16 nobj;
u8 ot[MAXOBJ], oalive[MAXOBJ];
s16 ox[MAXOBJ], oy[MAXOBJ];
u16 nb;
s16 bx[MAXB], by[MAXB];
u8 bdir[MAXB], bface[MAXB], banim[MAXB], bmode[MAXB];
u16 baggro[MAXB];
u16 lastl, nspr, lag, worst, drain_t, maps0, mapbase, nchase, nlit, med_f, iris;
static const u8 __far *col;
static const u16 __far *cur_map;
u16 map_todo;
u16 med_adr[8], nmed;

static void __interrupt vblank(void);
static void load_level(u16 n);
static void hud(void);
static void text(u16 row, u16 col0, const char __far *s);
static void clear_row(u16 row);
static void game(void);
static void draw(void);

static u16 rnd(void)
{
    seed = (u16)(seed * 25173U + 13849U);
    return seed;
}

void main(void)
{
    u16 i, f0;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;   /* tuile 0 vide */
    for (i = 0; i < NTILES * 8; ++i) R16(0xA010 + i * 2) = TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < 64; ++i) { R16(0x8280 + i * 2) = PAL1[i]; R16(0x8300 + i * 2) = PAL2[i]; R16(0x8200 + i * 2) = SPAL[i]; }
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 32 * 17; ++i) R16(0x9800 + i * 2) = FOND[i];   /* fond peint (rangees 17-18 vides) */
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 0; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = BG_COL;
    for (i = 0; i < 8; ++i) R16(0x83F0 + i * 2) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x1234;
    son_init(Z80_IMAGE, Z80_IMAGE_LEN);                /* charge le programme Z80 (efface sa RAM) */
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    state = ST_TITLE; st_t = 0;
    load_level(0);
    while (map_todo < 16) map_step();
    hud();
    R8(Z_LEFFECT) = 1;                                 /* le Z80 calcule le phare a chaque image */
    /* Timer0 : broche HBlank (T0CLK 00), TREG0 = 1 -> INTT0 a chaque ligne ; pris par la DMA seule. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (prouve console) */
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interruptions au DEBUT d'une VBlank */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        f0 = frame;
        while (frame == f0) ;
        keys = R8(0x6F82);
        press = (u16)(keys & ~prev);
        prev = keys;
        rnd();
        game();
        if (!ready) {
            draw();
            ready = 1;
        }
        if ((u16)(frame - f0) > 1) ++lag;              /* image ratee (banc) */
        if (frame == (u16)(f0 + 1)) {
            u16 l;
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            if (l > worst) worst = l;
            lastl = l;
        }
    }
}

/* ------------------------------------------------------------------ VBlank */
static void __interrupt vblank(void)
{
    /* le tampon a montrer est lu AVANT de donner l'image suivante au Z80 : une forme courte (phare
     * eteint) peut etre finie avant la fin de cette VBlank -> lumiere en avance d'une image. */
    win_front = R8(Z_LREADY);
    if (ready) {                                       /* parametres du phare AVANT l'horloge du Z80 */
        u16 k;
        for (k = 0; k < LP_N; ++k) R8(Z_LPAR + k) = lp[k];
        lp_sent[0] = lp[0]; lp_sent[1] = lp[12]; lp_sent[2] = lp[13]; lp_sent[3] = lp[14];
    }
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    oam_flush();                                       /* sprites de l'image dont la lumiere s'affiche */
    if (ready) {
        oam_stage();
        ready = 0;
    }
    R32(0x6000) = win_front ? Z_WIN1 : Z_WIN0;
    win_arm();
    R16(0x83F0) = outside_col;
}

/* forme du phare pour l'image en cours de dessin (copiee en VBlank) : le TLCS ne fait que
 * DECOUPER la forme en 1 ou 2 troncons de lignes (y0, nombre, adresse de table, sens) ; le Z80
 * fait tout le travail par ligne. Jumeau : z80_abysse.segments(). */
static void seg(s16 y0, s16 cnt, s16 idx, u16 bwd, u16 tab)
{
    s16 k;
    u16 t;
    u8 *q;
    if (y0 < 0) { k = (s16)-y0; y0 = 0; cnt = (s16)(cnt - k); idx = bwd ? (s16)(idx - k) : (s16)(idx + k); }
    if (y0 + cnt > HUD_LINE) cnt = (s16)(HUD_LINE - y0);
    if (cnt <= 0) return;
    t = (u16)(tab + idx * 2);
    q = lp + 2 + nseg * 5;
    q[0] = (u8)y0; q[1] = (u8)cnt; q[2] = (u8)t; q[3] = (u8)(t >> 8); q[4] = (u8)bwd;
    ++nseg;
}

static void light(s16 cx, s16 cy, u16 dir, u16 sh)
{
    s16 n, o;
    u16 tab;
    if (cx < 0) cx = 0;
    if (cx > 159) cx = 159;
    if (dir == D_L && (sh == SH_H0 || sh == SH_H1)) sh += 2;   /* tables miroir precalculees */
    nseg = 0;
    lp[12] = (u8)cy; lp[13] = (u8)dir; lp[14] = (u8)sh;
    if (cy < 200) {
        n = SH_N[sh]; o = SH_OFS[sh]; tab = SH_TAB[sh];
        if (!SH_V[sh]) {
            seg((s16)(cy - (n - 1)), (s16)(n - 1), (s16)(n - 1), 1, tab);
            seg(cy, n, 0, 0, tab);
        } else if (dir != D_D) {
            seg((s16)(cy - o), n, 0, 0, tab);
        } else {
            seg((s16)(cy - (n - 1 - o)), n, (s16)(n - 1), 1, tab);
        }
    }
    lp[0] = (u8)cx; lp[1] = (u8)nseg;
}

/* le point (x, y) est-il dans la lumiere AFFICHEE ? (la table du Z80 elle-meme) */
static u16 lit(s16 x, s16 y)
{
    u16 a;
    u8 x0, w;
    if (y < 0 || y >= HUD_LINE || x < 0 || x >= 160) return 0;
    a = (u16)((win_front ? (u16)Z_WIN1 : (u16)Z_WIN0) + (u16)(y + 1) * 4);
    x0 = R8(a); w = R8(a + 2);
    return (u16)((u8)((u8)x - x0) < w);
}

/* ------------------------------------------------------------------ salle */
static void load_level(u16 n)
{
    const u16 __far *m1;
    const u8 __far *o;
    const u16 __far *md;
    u16 i, t;
    switch (n) {
    case 0: m1 = LV0_M1; break;
    case 1: m1 = LV1_M1; break;
    case 2: m1 = LV2_M1; break;
    case 3: m1 = LV3_M1; break;
    default: m1 = LV4_M1; break;
    }
    cur_map = m1; map_todo = 0;                       /* carte copiee 4 rangees par image (map_step) */
    R8(0x8034) = LV_FONDX[n];
    col = LV_COL + n * 80;
    o = LV_OBJ + LV_OBJ_ST[n];
    hx = o[0]; hy = o[1]; ex = o[2]; ey = o[3]; o += 4;
    fx16 = (s16)(hx << 4); fy16 = (s16)(hy << 4); vx = 0; vy = 0;
    nobj = 0; nb = 0; nperles = 0; perles = 0;
    while (*o != 255) {
        t = o[0];
        if (t == O_BAUD) {
            if (nb < MAXB) {
                bx[nb] = o[1]; by[nb] = o[2]; bdir[nb] = (u8)(rnd() & 3); bface[nb] = 1;
                banim[nb] = 0; bmode[nb] = 0; baggro[nb] = 0; ++nb;
            }
        } else if (nobj < MAXOBJ) {
            ot[nobj] = (u8)t; ox[nobj] = o[1]; oy[nobj] = o[2]; oalive[nobj] = 1;
            if (t == O_PERLE) ++nperles;
            ++nobj;
        }
        o += 3;
    }
    md = LV_MED + LV_MED_ST[n];
    nmed = 0;
    while (*md != 0xFFFF && nmed < 8) med_adr[nmed++] = (u16)(0x9000 + *md++ * 2);
    /* les murs de la salle dans la RAM du Z80 (12 x 10 avec la bordure) : il recalcule tout seul */
    {   /* deux boucles, sans division (120 divisions = une image ratee a chaque salle) */
        u16 x, y, a;
        const u8 __far *c;
        a = Z_WALLS;
        for (x = 0; x < MAPW; ++x) { R8(a + x) = 0x80; R8(a + 9 * MAPW + x) = 0x80; }
        c = col;
        for (y = 1; y < 9; ++y) {
            a += MAPW;
            R8(a) = 0x80; R8(a + MAPW - 1) = 0x80;
            for (x = 1; x < MAPW - 1; ++x) R8(a + x) = (u8)(*c++ == 1 ? 0x80 : 0);
        }
    }
    maps0 = R8(Z_MAPS);
    R8(Z_ENABLE) = 1;
    face = D_R; beam = D_R; hinv = 0; exit_open = 0; msg_t = 0; light_on = 1; drain_t = 0;
}

static u16 cell_at(s16 x, s16 y)
{
    if (x < 0 || y < 0 || x >= 160 || y >= 128) return 1;
    return col[((u16)y >> 4) * 10 + ((u16)x >> 4)];
}

/* boite du sous-marin : 14 x 10 autour du centre */
static u16 blocked(s16 x, s16 y)
{
    return cell_at((s16)(x - 7), (s16)(y - 5)) == 1 || cell_at((s16)(x + 6), (s16)(y - 5)) == 1 ||
           cell_at((s16)(x - 7), (s16)(y + 4)) == 1 || cell_at((s16)(x + 6), (s16)(y + 4)) == 1;
}

static u16 touches(s16 x, s16 y, u16 v)
{
    return cell_at((s16)(x - 6), (s16)(y - 4)) == v || cell_at((s16)(x + 5), (s16)(y - 4)) == v ||
           cell_at((s16)(x - 6), (s16)(y + 3)) == v || cell_at((s16)(x + 5), (s16)(y + 3)) == v;
}

/* ------------------------------------------------------------------ bandeau (plan 1, rangees 17-18) */
static void clear_row(u16 row)
{
    u16 c;
    for (c = 0; c < 20; ++c) R16(0x9000 + (row * 32 + c) * 2) = 0;
}

static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9000 + (row * 32 + c0) * 2) = ch == ' ' ? 0 : (u16)((FONT_BASE + ch - 32) | (15 << 9));
}

static void text(u16 row, u16 c0, const char __far *s)
{
    while (*s) { putc_(row, c0, (u16)(u8)*s++); ++c0; }
}

static void textn(u16 row, u16 c0, const u8 __far *s)
{
    while (*s) { putc_(row, c0, (u16)*s++); ++c0; }
}

static void num(u16 row, u16 c0, u16 v, u16 digits)
{
    c0 = (u16)(c0 + digits - 1);
    while (digits--) { putc_(row, c0, (u16)('0' + v % 10)); v /= 10; --c0; }
}

static void hud(void)
{
    u16 i, n;
    clear_row(17); clear_row(18);
    if (state == ST_TITLE) {
        text(17, 7, "ABYSSE");
        if (st_t & 32) text(18, 4, "APPUIE SUR A");
        return;
    }
    if (state == ST_DEAD) {
        text(17, 4, "COQUE BRISEE");
        text(18, 3, "A : RECOMMENCER");
        return;
    }
    if (state == ST_WIN) {
        text(17, 1, "TRESOR REMONTE!");
        num(17, 16, score, 4);
        text(18, 5, "A : TITRE");
        return;
    }
    text(17, 0, "PILE");
    n = (u16)((pile + 31) >> 5);
    for (i = 0; i < 8; ++i) putc_(17, (u16)(5 + i), i < n ? '#' : '.');
    if (!light_on) text(17, 14, "OFF");
    for (i = 0; i < 3; ++i) putc_(17, (u16)(17 + i), i < hull ? '<' : ' ');
    if (msg_t) {
        if (exit_open) text(18, 2, "SORTIE OUVERTE!");
        else text(18, 2, "IL MANQUE DES PERLES");
        return;
    }
    putc_(18, 0, (u16)('1' + level));
    textn(18, 2, LV_NOM + LV_NOM_ST[level]);
    putc_(18, 15, 'P');
    num(18, 16, perles, 1);
    putc_(18, 17, '/');
    num(18, 18, nperles, 1);
}

/* ------------------------------------------------------------------ logique */
static void animate_tiles(void)
{
    const u16 __far *e;
    u16 i, a;
    if ((frame & 15) == 0) {
        med_f ^= 1;
        e = MED_FR + med_f * 4;
        for (i = 0; i < nmed; ++i) {
            a = med_adr[i];
            R16(a) = e[0]; R16(a + 2) = e[1]; R16(a + 64) = e[2]; R16(a + 66) = e[3];
        }
        if (exit_open) {                               /* sortie : colonne de bulles qui vacille */
            a = (u16)(0x9000 + ((((u16)ey >> 4) * 2) * 32 + ((u16)ex >> 4) * 2) * 2);
            e = BULLES;
            if (med_f) { R16(a) = e[1] ^ 0x8000; R16(a + 2) = e[0] ^ 0x8000; R16(a + 64) = e[3] ^ 0x8000; R16(a + 66) = e[2] ^ 0x8000; }
            else { R16(a) = e[0]; R16(a + 2) = e[1]; R16(a + 64) = e[2]; R16(a + 66) = e[3]; }
        }
    }
}

static s16 iabs(s16 v) { return v < 0 ? (s16)-v : v; }

static void hurt(s16 fromx, s16 fromy)
{
    if (hinv) return;
    if (hull) --hull;
    hinv = 90; flash = 10;
    vx = (s16)(hx > fromx ? 24 : -24); vy = (s16)(hy > fromy ? 16 : -16);
    son_sfx(SFX_CHOC, 3);
    hud();
}

static u16 libre(u16 cx, u16 cy)
{
    if (cx >= 10 || cy >= 8) return 0;
    return col[cy * 10 + cx] != 1;
}

static const s16 __far DXD[4] = { 0, 0, 1, -1 };     /* bdir : 0 bas, 1 haut, 2 droite, 3 gauche */
static const s16 __far DYD[4] = { 1, -1, 0, 0 };
static const u8 __far Z2DIR[6] = { 255, 3, 2, 1, 0, 255 };   /* code du Z80 -> bdir */

static void decide(u16 i)
{
    u16 cx, cy, d, k, n;
    u8 opts[4];
    cx = (u16)((u16)bx[i] >> 4); cy = (u16)((u16)by[i] >> 4);
    d = 255;
    if (baggro[i] && state == ST_PLAY && (u8)(R8(Z_MAPS) - maps0) >= 2) {
        k = R8(mapbase + (cy + 1) * MAPW + cx + 1);
        if (k >= 1 && k <= 4) d = Z2DIR[k];
        else if (k == 5) d = (u8)(bdir[i] ^ 1);
        if (d != 255 && !libre((u16)(cx + DXD[d]), (u16)(cy + DYD[d]))) d = 255;
        if (d != 255) { ++nchase; bdir[i] = (u8)d; return; }
    }
    n = 0;
    for (k = 0; k < 4; ++k)
        if (k != (u16)(bdir[i] ^ 1) && libre((u16)(cx + DXD[k]), (u16)(cy + DYD[k]))) opts[n++] = (u8)k;
    if (n) bdir[i] = opts[rnd() % n];
    else if (libre((u16)(cx + DXD[bdir[i] ^ 1]), (u16)(cy + DYD[bdir[i] ^ 1]))) bdir[i] = (u8)(bdir[i] ^ 1);
}

static void baudroies(void)
{
    u16 i, b, step;
    s16 dx, dy;
    R8(Z_PX) = (u8)((u16)hx >> 4); R8(Z_PY) = (u8)((u16)hy >> 4);
    b = R8(Z_READY);
    R8(Z_ACK) = (u8)b;
    mapbase = (u16)(b == 0 ? Z_BUF0 : b == 1 ? Z_BUF1 : Z_BUF2);
    for (i = 0; i < nb; ++i) {
        ++banim[i];
        dx = (s16)(hx - bx[i]); dy = (s16)(hy - by[i]);
        /* dans le faisceau AFFICHE, ou trop pres : chasse */
        if (lit(bx[i], by[i])) {
            if (!baggro[i]) { son_sfx(SFX_ALERTE, 1); }
            baggro[i] = 240; ++nlit;
        } else if (iabs(dx) + iabs(dy) < 30) {
            if (baggro[i] < 90) baggro[i] = 90;
        } else if (baggro[i]) --baggro[i];
        step = baggro[i] ? (u16)((frame % 3) != 0) : (u16)(frame & 1);
        if (step) {
            if ((((u16)bx[i] - 8) & 15) == 0 && (((u16)by[i] - 8) & 15) == 0) decide(i);
            bx[i] = (s16)(bx[i] + DXD[bdir[i]]); by[i] = (s16)(by[i] + DYD[bdir[i]]);
            if (bdir[i] == 2) bface[i] = 0; else if (bdir[i] == 3) bface[i] = 1;
        }
        if (iabs(dx) < 15 && iabs(dy) < 10) hurt(bx[i], by[i]);
    }
}

static void pickups(void)
{
    u16 i;
    for (i = 0; i < nobj; ++i) {
        if (!oalive[i]) continue;
        if (iabs((s16)(ox[i] - hx)) < 13 && iabs((s16)(oy[i] - hy)) < 11) {
            switch (ot[i]) {
            case O_PERLE:
                oalive[i] = 0; ++perles; score += 100; son_sfx(SFX_PERLE, 4);
                if (perles == nperles) { exit_open = 1; msg_t = 120; son_sfx(SFX_OUVERT, 5); }
                break;
            case O_PILE:
                oalive[i] = 0; pile += 100; if (pile > 255) pile = 255; son_sfx(SFX_PILE, 4); break;
            case O_COEUR:
                oalive[i] = 0; if (hull < 3) ++hull; son_sfx(SFX_PILE, 4); break;
            case O_GEMME:
                oalive[i] = 0; score += 50; son_sfx(SFX_PERLE, 2); break;
            case O_COFFRE:
                ot[i] = O_COFFRE + 1; score += 150; pile += 80; if (pile > 255) pile = 255;
                son_sfx(SFX_COFFRE, 4); break;
            }
            hud();
        }
    }
}

static void play(void)
{
    s16 ax, ay, n;
    u16 c;
    if (hinv) --hinv;
    if (press & K_B) {
        if (pile) { light_on ^= 1; son_sfx(SFX_CLIC, 0); hud(); }
    }
    ax = 0; ay = 0;
    if (keys & K_LEFT) { ax = -3; if (!(keys & K_A)) { face = D_L; beam = D_L; } }
    else if (keys & K_RIGHT) { ax = 3; if (!(keys & K_A)) { face = D_R; beam = D_R; } }
    if (keys & K_UP) { ay = -3; if (!(keys & (K_A | K_LEFT | K_RIGHT))) beam = D_U; }
    else if (keys & K_DOWN) { ay = 3; if (!(keys & (K_A | K_LEFT | K_RIGHT))) beam = D_D; }
    vx = (s16)(vx + ax); vy = (s16)(vy + ay);
    if (!ax) vx = (s16)(vx > 1 ? vx - 2 : vx < -1 ? vx + 2 : 0);
    if (!ay) vy = (s16)(vy > 1 ? vy - 2 : vy < -1 ? vy + 2 : 0);
    if (vx > 20) vx = 20; if (vx < -20) vx = -20;
    if (vy > 16) vy = 16; if (vy < -16) vy = -16;
    n = (s16)((fx16 + vx) >> 4);
    if (!blocked(n, hy)) { fx16 = (s16)(fx16 + vx); hx = n; } else { vx = 0; fx16 = (s16)((hx << 4) + 8); }
    n = (s16)((fy16 + vy) >> 4);
    if (!blocked(hx, n)) { fy16 = (s16)(fy16 + vy); hy = n; } else { vy = 0; fy16 = (s16)((hy << 4) + 8); }
    baudroies();
    pickups();
    if (touches(hx, hy, 2)) hurt(hx, (s16)(hy - 8));        /* meduse */
    if (light_on && ++drain_t >= 18) {
        drain_t = 0;
        if (pile) --pile;
        if ((pile & 31) == 0) { if (!pile) light_on = 0; hud(); }
    }
    if (msg_t) { if (--msg_t == 0) hud(); }
    c = cell_at(hx, hy);
    if (c == 3) {
        if (exit_open) { state = ST_EXIT; st_t = 0; son_musique(SONG_SORTIE, SONG_SORTIE_LEN, SONG_SORTIE_LOOP); }
        else if (!msg_t) { msg_t = 90; hud(); son_sfx(SFX_REFUS, 1); }
    }
    if (hull == 0) { state = ST_DYING; st_t = 0; son_musique(SONG_MORT, SONG_MORT_LEN, SONG_MORT_LOOP); }
}

/* 4 rangees de tuiles (128 mots) par image : la copie entiere pendant l'affichage (ecritures en
 * RAM video etranglees) faisait rater une image a chaque salle. La lumiere est fermee pendant ce temps. */
static void map_step(void)
{
    u16 i, a;
    if (map_todo >= 16) return;
    a = (u16)(map_todo * 32);
    for (i = 0; i < 128; ++i) R16(0x9000 + (a + i) * 2) = cur_map[a + i];
    map_todo += 4;
}

static void start_level(u16 n)
{
    level = n;
    load_level(n);
    state = ST_OPEN; st_t = 0;
    hud();
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
}

static void game(void)
{
    ++st_t;
    map_step();
    if (flash) { --flash; outside_col = flash ? 0x004 : OUT_COL; } else outside_col = OUT_COL;
    switch (state) {
    case ST_TITLE:
        if ((st_t & 31) == 0) hud();
        animate_tiles();
        if (press & K_A) { hull = 3; pile = 255; score = 0; start_level(0); }
        break;
    case ST_OPEN:
        animate_tiles();
        if (st_t > 24) { state = ST_PLAY; st_t = 0; }
        break;
    case ST_PLAY:
        animate_tiles();
        play();
        break;
    case ST_EXIT:
        animate_tiles();
        if (st_t > 50) {
            if (level + 1 >= NLEVELS) { state = ST_WIN; st_t = 0; load_level(0); hud(); }
            else { pile = pile + 60 > 255 ? 255 : pile + 60; start_level(level + 1); }
        }
        break;
    case ST_DYING:
        animate_tiles();
        if (st_t > 90) { state = ST_DEAD; st_t = 0; hud(); }
        break;
    case ST_DEAD:
        if (press & K_A) { hull = 3; pile = 200; start_level(level); }
        break;
    case ST_WIN:
        animate_tiles();
        if (press & K_A) { state = ST_TITLE; st_t = 0; hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        break;
    }
}

/* ------------------------------------------------------------------ dessin (OAM fantome + phare) */
static void spr_frame(const u8 __far *d, u16 n, s16 x, s16 y, u16 mirror, u16 w8)
{
    u16 a;
    u8 dx, attr;
    while (n--) {
        if (nspr >= 64) return;
        dx = d[0]; attr = d[2];
        if (mirror) { dx = (u8)(w8 - dx); attr ^= 0x80; }
        a = (u16)(SHOAM + nspr * 4);
        R8(a) = d[3]; R8(a + 1) = attr; R8(a + 2) = (u8)(x + dx); R8(a + 3) = (u8)(y + d[1]);
        R8(SHPAL + nspr) = d[4];
        ++nspr;
        d += 5;
    }
}

static void draw(void)
{
    u16 i, f, sh;
    nspr = 0;
    if (state == ST_PLAY || state == ST_OPEN || state == ST_EXIT || state == ST_DYING) {
        if (!(hinv & 4) && !(state == ST_DYING && (st_t & 2))) {
            f = (u16)((frame >> 2) & 1);
            if (!vx && !vy) f = (u16)((frame >> 4) & 1);
            spr_frame(SUB_D + SUB_ST[f] * 5, SUB_N[f], (s16)(hx - 12),
                      (s16)(hy - 8 + (state == ST_DYING ? (s16)(st_t >> 3) : 0)), face == D_L, 16);
        }
        for (i = 0; i < nb; ++i) {
            f = (u16)((banim[i] >> 4) & 1);
            spr_frame(BAUD_D + BAUD_ST[f] * 5, BAUD_N[f], (s16)(bx[i] - 12), (s16)(by[i] - 8), bface[i] == 0, 16);
        }
        for (i = 0; i < nobj; ++i) {
            if (!oalive[i]) continue;
            f = ot[i];
            if (f == O_GEMME && (frame & 16)) f = 6;
            spr_frame(OBJ_D + OBJ_ST[f] * 5, OBJ_N[f], (s16)(ox[i] - 8),
                      (s16)(oy[i] - 8 - (f != O_COFFRE && f != O_COFFRE + 1 ? ((frame >> 4) & 1) : 0)), 0, 8);
        }
    }
    if (state == ST_TITLE || state == ST_WIN) {        /* le sous-marin qui eclaire la scene */
        u16 d;
        d = (u16)((st_t >> 6) & 3);
        f = (u16)((frame >> 3) & 1);
        spr_frame(SUB_D + SUB_ST[f] * 5, SUB_N[f], 80 - 12, 60 - 8, d == 2, 16);
    }
    for (i = nspr; i < 64; ++i) { R16(SHOAM + i * 4) = 0; R16(SHOAM + i * 4 + 2) = 0; }
    /* le phare */
    if (state == ST_TITLE || state == ST_WIN) {
        u16 d;
        d = (u16)((st_t >> 6) & 3);
        light(80, 60, d == 0 ? D_R : d == 1 ? D_D : d == 2 ? D_L : D_U, d & 1 ? SH_V0 : SH_H0);
    } else if (state == ST_DEAD) {
        light(hx, 250, D_R, SH_OFF);                   /* tout noir */
    } else if (state == ST_OPEN) {
        light(hx, st_t < 8 ? 250 : hy, beam, st_t < 16 ? SH_OFF : SH_H1);
    } else if (state == ST_EXIT) {
        light(hx, st_t > 30 ? 250 : hy, beam, SH_OFF);
    } else if (state == ST_DYING) {
        light(hx, st_t > 60 ? 250 : hy, beam, SH_OFF);
    } else {
        sh = !light_on ? SH_OFF : (beam >= D_U ? (pile >= 64 ? SH_V0 : SH_V1) : (pile >= 64 ? SH_H0 : SH_H1));
        light(hx, hy, beam, sh);
    }
}
