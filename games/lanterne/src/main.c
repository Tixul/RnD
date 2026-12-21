/* LANTERNE - petit jeu NGPC. Technique : window-mask (labs/) :
 * la fenetre du K2GE (0x8002..0x8005) reecrite a CHAQUE LIGNE par micro-DMA = un disque de
 * lumiere autour du heros, tout le reste noir (plans ET sprites coupes par le materiel).
 * Le rayon du disque = l'HUILE de la lanterne : elle baisse avec le temps, les champis et la
 * bave en volent, les fioles et les coffres en rendent. Trouver la cle puis l'escalier.
 * Transitions : le meme disque se referme / se rouvre sur le heros (iris gratuit).
 * Reprises du labo sans changement : win.asm (DMA canal 0), fill.asm (table du disque, copiee
 * en RAM 0x5800 au demarrage), reglages Timer0/Timer1/HI.E, ordre d'activation des
 * interruptions au debut d'une VBlank.
 * RAM fixe : 0x5600..0x573F OAM fantome (gfx.asm), 0x6000..0x6013 win.asm, 0x6020..0x6037 fill.asm. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
#include "assets.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define RAM_FILL 0x5800UL
#define SHOAM 0x5600
#define SHPAL 0x5700

extern void win_arm(void);
extern void win_stop(void);
extern void disc_fill(void);
extern void disc_fill_end(void);
extern void oam_flush(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20

enum { ST_TITLE, ST_OPEN, ST_PLAY, ST_EXIT, ST_DYING, ST_DEAD, ST_WIN };
#define MAXOBJ 10
#define O_FIOLE 0
#define O_CLE 1
#define O_CHAMPI 2
#define O_COFFRE 4

volatile u16 frame;
volatile u16 front, have_front, ready, ready_buf, oam_ready, outside_col;
u16 tab0[304], tab1[304];
#define TAB(b) ((b) ? tab1 : tab0)
u16 rng_lo[2], rng_hi[2];
u16 state, st_t, level, keys, prev, press, seed;
s16 hx, hy;
u16 hdir, hanim, hatk, hinv, hmove, huile, has_key, msg_t, rayon, cible, flick;
u16 nobj;
u8 ot[MAXOBJ], oalive[MAXOBJ], odir[MAXOBJ], oanim[MAXOBJ], odie[MAXOBJ];
s16 ox[MAXOBJ], oy[MAXOBJ];
u16 nspr, flash, drain_t, torch_f, lag, worst, meche;
static const u8 __far *col;
u16 coffre_cell[4], coffre_x[4], coffre_y[4], ncoffre, bave_adr[12], nbave;

static void __interrupt vblank(void);
static void clear_tables(void);
static void lantern(u16 cx, u16 cy, u16 r);
static void load_level(u16 n);
static void hud(void);
static void text(u16 row, u16 col0, const char __far *s);
static void textn(u16 row, u16 col0, const u8 __far *s);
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
    for (i = 0; i < 64; ++i) { R16(0x8280 + i * 2) = PAL1[i]; R16(0x8300 + i * 2) = PAL2[i]; }
    for (i = 0; i < 64; ++i) R16(0x8200 + i * 2) = i < NSPRPAL * 4 ? SPAL[i] : 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x000;
    for (i = 0; i < 8; ++i) R16(0x83F0 + i * 2) = 0;   /* hors fenetre : noir */
    {   /* code chaud en RAM (la cartouche est lente a lire) ; fill.asm est relogeable */
        const u8 __far *src;
        u16 n;
        src = (const u8 __far *)disc_fill;
        n = (u16)((u32)disc_fill_end - (u32)disc_fill);
        for (i = 0; i < n; ++i) R8(RAM_FILL + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x1234;
    clear_tables();
    state = ST_TITLE; st_t = 0;
    load_level(0);
    hud();
    /* Timer0 : broche HBlank (T0CLK 00), TREG0 = 1 -> INTT0 a chaque ligne ; Timer1 en cascade
     * (inutilise ici, reglage du labo garde tel quel). Pris par la DMA seule (niveau 0). */
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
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
        if ((u16)(frame - f0) > 1) ++lag;          /* image ratee (banc) */
        if (frame == (u16)(f0 + 1)) {               /* lignes ecoulees depuis la VBlank (sur 199) */
            u16 l;
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            if (l > worst) worst = l;
        }
    }
}

/* ------------------------------------------------------------------ lanterne */
static void clear_tables(void)
{
    u16 k;
    for (k = 0; k < 304; k += 2) { tab0[k] = 0; tab0[k + 1] = 0x9800; tab1[k] = 0; tab1[k + 1] = 0x9800; }
    rng_lo[0] = 1; rng_hi[0] = 0; rng_lo[1] = 1; rng_hi[1] = 0;
}

/* Remplit le tampon libre (parametres en RAM fixe, comme le labo). */
static void lantern(u16 cx, u16 cy, u16 r)
{
    u16 b;
    b = (u16)(have_front ? front ^ 1 : 0);
    if (r < 1) r = 1;
    if (r > RMAX) r = RMAX;
    R32(0x6020) = (u32)TAB(b);
    R8(0x6027) = 1;                                    /* bande du bas (HUD) ouverte */
    R8(0x6024) = (u8)cx; R8(0x6025) = (u8)cy; R8(0x6026) = (u8)r;
    R32(0x6028) = (u32)(HW + OFS[r]);
    R8(0x6034) = (u8)rng_lo[b]; R8(0x6035) = (u8)rng_hi[b];
    ((void (*)(void))RAM_FILL)();
    rng_lo[b] = R8(0x6034); rng_hi[b] = R8(0x6035);
    ready_buf = b;
}

static void __interrupt vblank(void)
{
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) {
        front = ready_buf; have_front = 1;
        oam_flush();
        ready = 0;
    }
    if (have_front) {
        R32(0x6000) = (u32)TAB(front);
        win_arm();
    }
    R16(0x83F0) = outside_col;
}

/* ------------------------------------------------------------------ niveau */
static void load_level(u16 n)
{
    const u16 __far *m1;
    const u16 __far *m2;
    const u8 __far *o;
    u16 i, t;
    switch (n) {
    case 0: m1 = LV0_M1; m2 = LV0_M2; break;
    case 1: m1 = LV1_M1; m2 = LV1_M2; break;
    case 2: m1 = LV2_M1; m2 = LV2_M2; break;
    case 3: m1 = LV3_M1; m2 = LV3_M2; break;
    default: m1 = LV4_M1; m2 = LV4_M2; break;
    }
    for (i = 0; i < 32 * 16; ++i) { R16(0x9000 + i * 2) = m1[i]; R16(0x9800 + i * 2) = m2[i]; }
    col = LV_COL + n * 80;
    o = LV_OBJ + LV_OBJ_ST[n];
    hx = o[0]; hy = o[1]; o += 2;
    nobj = 0; ncoffre = 0;
    while (*o != 255 && nobj < MAXOBJ) {
        t = o[0];
        if (t == O_COFFRE) {
            if (ncoffre < 4) {
                coffre_x[ncoffre] = o[1]; coffre_y[ncoffre] = o[2];
                coffre_cell[ncoffre++] = (u16)(((o[2] >> 4) * 10) + (o[1] >> 4));
            }
        } else {
            ot[nobj] = (u8)t; ox[nobj] = o[1]; oy[nobj] = o[2];
            oalive[nobj] = 1; odir[nobj] = (u8)(rnd() & 3); oanim[nobj] = 0; odie[nobj] = 0;
            ++nobj;
        }
        o += 3;
    }
    nbave = 0;
    for (i = 0; i < 80 && nbave < 12; ++i) {
        if (col[i] == 2) {
            u16 cy;
            cy = (u16)(i / 10);
            bave_adr[nbave++] = (u16)(0x9000 + ((cy * 2) * 32 + (i - cy * 10) * 2) * 2);
        }
    }
    hdir = 0; hanim = 0; hatk = 0; hinv = 0; has_key = 0; msg_t = 0;
    huile = LV_HUILE[n]; drain_t = 0;
}

static u16 cell_at(s16 x, s16 y)
{
    if (x < 0 || y < 0 || x >= 160 || y >= 128) return 1;
    return col[((u16)y >> 4) * 10 + ((u16)x >> 4)];
}

static u16 blocked(s16 x, s16 y)
{
    return cell_at(x - 5, y - 5) == 1 || cell_at(x + 4, y - 5) == 1 ||
           cell_at(x - 5, y) == 1 || cell_at(x + 4, y) == 1;
}

/* ------------------------------------------------------------------ HUD (plan 2, rangees 17-18) */
static void clear_row(u16 row)
{
    u16 c;
    for (c = 0; c < 20; ++c) { R16(0x9800 + (row * 32 + c) * 2) = 0; R16(0x9000 + (row * 32 + c) * 2) = 0; }
}

static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9800 + (row * 32 + c0) * 2) = ch == ' ' ? 0 : (u16)((FONT_BASE + ch - 32) | (15 << 9));
}

static void text(u16 row, u16 c0, const char __far *s)
{
    u16 c;
    while (*s) { c = (u16)(u8)*s++; putc_(row, c0, c); ++c0; }
}

static void textn(u16 row, u16 c0, const u8 __far *s)
{
    while (*s) { putc_(row, c0, (u16)*s++); ++c0; }
}

static void hud(void)
{
    u16 i, n;
    clear_row(17); clear_row(18);
    if (state == ST_TITLE) {
        text(17, 6, "LANTERNE");
        if (st_t & 32) text(18, 4, "APPUIE SUR A");
        return;
    }
    if (state == ST_DEAD) {
        text(17, 3, "LA FLAMME MEURT");
        text(18, 3, "A : RECOMMENCER");
        return;
    }
    if (state == ST_WIN) {
        text(17, 2, "LUMIERE RETROUVEE!");
        text(18, 5, "A : TITRE");
        return;
    }
    text(17, 0, "HUILE");
    n = (u16)((huile + 31) >> 5);                     /* 0..8 blocs */
    for (i = 0; i < 8; ++i) putc_(17, (u16)(6 + i), i < n ? '#' : '.');
    if (has_key) text(17, 16, "CLE");
    if (msg_t) { text(18, 3, "IL FAUT LA CLE"); return; }
    putc_(18, 0, (u16)('1' + level));
    textn(18, 2, LV_NOM + LV_NOM_ST[level]);
}

/* ------------------------------------------------------------------ logique */
static void set_cell16(u16 cell, const u16 __far *ent)
{
    u16 cx, cy, a;
    cy = (u16)(cell / 10); cx = (u16)(cell - cy * 10);
    a = (u16)(0x9000 + ((cy * 2) * 32 + cx * 2) * 2);
    R16(a) = ent[0]; R16(a + 2) = ent[1]; R16(a + 64) = ent[2]; R16(a + 66) = ent[3];
}

static void animate_tiles(void)
{
    const u16 __far *t;
    const u16 __far *e;
    u16 a;
    if ((frame & 7) == 0) {
        torch_f = (u16)(torch_f == 2 ? 0 : torch_f + 1);
        t = LV_TORCH + LV_TORCH_ST[level];
        e = TORCH_FR + torch_f * 4;
        while (*t != 0xFFFF) {
            a = (u16)(0x9000 + *t * 2);
            R16(a) = e[0]; R16(a + 2) = e[1]; R16(a + 64) = e[2]; R16(a + 66) = e[3];
            ++t;
        }
    }
    if ((frame & 15) == 0) {
        u16 i;
        e = BAVE_FR + ((frame >> 4) & 1) * 4;
        for (i = 0; i < nbave; ++i) {
            a = bave_adr[i];
            R16(a) = e[0]; R16(a + 2) = e[1]; R16(a + 64) = e[2]; R16(a + 66) = e[3];
        }
    }
}

static s16 iabs(s16 v) { return v < 0 ? (s16)-v : v; }

static void hurt(u16 amount)
{
    huile = huile > amount ? (u16)(huile - amount) : 0;
    flash = 8;
    hud();
}

static void champis(void)
{
    u16 i, d;
    s16 dx, dy, nx, ny;
    for (i = 0; i < nobj; ++i) {
        if (!oalive[i] || ot[i] != O_CHAMPI) continue;
        if (odie[i]) { if (--odie[i] == 0) oalive[i] = 0; continue; }
        ++oanim[i];
        dx = (s16)(hx - ox[i]); dy = (s16)(hy - oy[i]);
        if ((frame & 63) == (i << 3)) {               /* nouvelle decision */
            if (!meche && iabs(dx) + iabs(dy) < 56) {
                if (iabs(dx) > iabs(dy)) odir[i] = (u8)(dx > 0 ? 2 : 3);
                else odir[i] = (u8)(dy > 0 ? 0 : 1);
            } else odir[i] = (u8)(rnd() & 3);
        }
        if (frame & 1) {
            nx = ox[i]; ny = oy[i];
            d = odir[i];
            if (d == 0) ++ny; else if (d == 1) --ny; else if (d == 2) ++nx; else --nx;
            if (blocked(nx, ny) || cell_at(nx, ny) == 3) odir[i] = (u8)(rnd() & 3);
            else { ox[i] = nx; oy[i] = ny; }
        }
        /* attaque du heros */
        if (hatk > 4 && hatk < 14) {
            s16 ax, ay;
            ax = hx; ay = (s16)(hy - 8);
            if (hdir == 0) ay += 14; else if (hdir == 1) ay -= 16; else if (hdir == 2) ax += 14; else ax -= 14;
            if (iabs((s16)(ox[i] - ax)) < 14 && iabs((s16)(oy[i] - 6 - ay)) < 14) { odie[i] = 18; son_sfx(SFX_POUF, 2); continue; }
        }
        if (!hinv && iabs(dx) < 11 && iabs(dy) < 9) {
            hurt(24);
            son_sfx(SFX_AIE, 3);
            hinv = 90;
            odir[i] = (u8)(odir[i] ^ 1);
            nx = (s16)(hx + (dx > 0 ? 8 : dx < 0 ? -8 : 0));
            ny = (s16)(hy + (dy > 0 ? 8 : dy < 0 ? -8 : 0));
            if (!blocked(nx, ny)) { hx = nx; hy = ny; }
        }
    }
}

static void pickups(void)
{
    u16 i, c;
    for (i = 0; i < nobj; ++i) {
        if (!oalive[i] || ot[i] == O_CHAMPI) continue;
        if (iabs((s16)(ox[i] - hx)) < 11 && iabs((s16)(oy[i] - hy)) < 11) {
            oalive[i] = 0;
            if (ot[i] == O_FIOLE) { son_sfx(SFX_FIOLE, 4); huile += 96; if (huile > 255) huile = 255; flash = 0; outside_col = 0; }
            else { has_key = 1; son_sfx(SFX_CLE, 5); }
            hud();
        }
    }
    /* coffres : il suffit de s'y frotter */
    for (i = 0; i < ncoffre; ++i) {
        c = coffre_cell[i];
        if (c == 0xFFFF) continue;
        if (iabs((s16)(coffre_x[i] - hx)) < 16 && iabs((s16)(coffre_y[i] - hy)) < 14) {
            set_cell16(c, COFFRE_OUVERT);
            coffre_cell[i] = 0xFFFF;
            huile += 80; if (huile > 255) huile = 255;
            son_sfx(SFX_COFFRE, 4);
            hud();
        }
    }
}

static void play(void)
{
    s16 nx, ny;
    u16 moving, c;
    if (hinv) --hinv;
    if (hatk) --hatk;
    else if (press & K_A) { hatk = 18; son_sfx(SFX_COUP, 0); }
    moving = 0;
    if (!hatk) {
        nx = hx; ny = hy;
        if (keys & K_LEFT) { --nx; hdir = 3; moving = 1; }
        else if (keys & K_RIGHT) { ++nx; hdir = 2; moving = 1; }
        if (keys & K_UP) { --ny; if (!(keys & (K_LEFT | K_RIGHT))) hdir = 1; moving = 1; }
        else if (keys & K_DOWN) { ++ny; if (!(keys & (K_LEFT | K_RIGHT))) hdir = 0; moving = 1; }
        c = cell_at(hx, hy);
        if (c == 2 && (frame & 1)) { nx = hx; ny = hy; }   /* la bave colle */
        if (!blocked(nx, hy)) hx = nx;
        if (!blocked(hx, ny)) hy = ny;
    }
    hmove = moving;
    ++hanim;
    champis();
    pickups();
    c = cell_at(hx, (s16)(hy - 2));
    if (c == 2 && (frame & 3) == 0 && huile) { --huile; flash = 2; }
    meche = (u16)((keys & K_B) ? 1 : 0);          /* B : meche baissee */
    if (++drain_t >= (meche ? 45 : 20)) { drain_t = 0; if (huile) --huile; if ((huile & 31) == 0 || huile < 2) hud(); }
    if (msg_t) { if (--msg_t == 0) hud(); }
    if (c == 3) {
        if (has_key) { state = ST_EXIT; st_t = 0; son_musique(SONG_SORTIE, SONG_SORTIE_LEN, SONG_SORTIE_LOOP); }
        else if (!msg_t) { msg_t = 90; hud(); son_sfx(SFX_REFUS, 1); }
    }
    if (huile == 0) { state = ST_DYING; st_t = 0; son_musique(SONG_MORT, SONG_MORT_LEN, SONG_MORT_LOOP); }
    cible = meche ? 13 : (u16)(12 + huile / 6);
}

static void game(void)
{
    ++st_t;
    if (flash) { --flash; outside_col = flash ? 0x003 : 0; } else outside_col = 0;
    switch (state) {
    case ST_TITLE:
        if ((st_t & 31) == 0) hud();
        rayon = 30;
        if (press & K_A) { level = 0; state = ST_OPEN; st_t = 0; rayon = 1; load_level(0); clear_tables(); hud(); }
        break;
    case ST_OPEN:
        animate_tiles();
        cible = (u16)(12 + huile / 6);
        if (rayon < cible) rayon += 1;
        else { state = ST_PLAY; st_t = 0; }
        break;
    case ST_PLAY:
        animate_tiles();
        play();
        if (rayon < cible) ++rayon; else if (rayon > cible) --rayon;
        break;
    case ST_EXIT:
        animate_tiles();
        if (rayon > 1) rayon -= (u16)(rayon > 3 ? 2 : 1);
        else if (st_t > 40) {
            if (level + 1 >= NLEVELS) { state = ST_WIN; st_t = 0; load_level(0); hx = 80; hy = 78; hud(); son_musique(SONG_SORTIE, SONG_SORTIE_LEN, SONG_SORTIE_LOOP); }
            else { ++level; load_level(level); state = ST_OPEN; st_t = 0; rayon = 1; hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        }
        break;
    case ST_DYING:
        animate_tiles();
        if ((st_t & 3) == 0 && rayon > 1) --rayon;
        if (rayon <= 1 && st_t > 60) { state = ST_DEAD; st_t = 0; hud(); }
        break;
    case ST_DEAD:
        if (press & K_A) { load_level(level); state = ST_OPEN; st_t = 0; rayon = 1; hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        break;
    case ST_WIN:
        if (rayon < RMAX) rayon += 2;
        animate_tiles();
        if (press & K_A) { state = ST_TITLE; st_t = 0; hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        break;
    }
}

/* ------------------------------------------------------------------ dessin (OAM fantome + table) */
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

static void draw_hero(void)
{
    u16 f, m;
    m = 0;
    if (hatk) {
        f = (u16)(hatk > 13 ? 0 : hatk > 9 ? 1 : 2);
        f += hdir == 0 ? 18 : hdir == 1 ? 21 : 24;
    } else if (hmove) {
        f = (u16)((hanim >> 3) & 3);
        f += hdir == 0 ? 6 : hdir == 1 ? 10 : 14;
    } else {
        f = (u16)((hanim >> 5) & 1);
        f += hdir == 0 ? 0 : hdir == 1 ? 2 : 4;
    }
    if (hdir == 3) m = 1;
    if (hinv && (hinv & 4)) return;
    spr_frame(HERO_D + HERO_ST[f] * 5, HERO_N[f], (s16)(hx - 12), (s16)(hy - 28), m, 16);
}

static void draw(void)
{
    u16 i, f;
    nspr = 0;
    if (state == ST_PLAY || state == ST_OPEN || state == ST_EXIT || state == ST_DYING) {
        draw_hero();
        for (i = 0; i < nobj; ++i) {
            if (!oalive[i]) continue;
            if (ot[i] == O_CHAMPI) {
                if (odie[i]) f = (u16)(12 + (18 - odie[i]) / 6);
                else f = (u16)(((oanim[i] >> 3) & 3) + (odir[i] == 0 ? 0 : odir[i] == 1 ? 4 : 8));
                spr_frame(CHMP_D + CHMP_ST[f] * 5, CHMP_N[f], (s16)(ox[i] - 8), (s16)(oy[i] - 14),
                          odir[i] == 3 && !odie[i], 8);
            } else {
                f = ot[i];
                spr_frame(OBJ_D + OBJ_ST[f] * 5, OBJ_N[f], (s16)(ox[i] - 8),
                          (s16)(oy[i] - 15 - ((frame >> 4) & 1)), 0, 8);
            }
        }
    }
    for (i = nspr; i < 64; ++i) { R16(SHOAM + i * 4) = 0; }
    /* la lumiere */
    if (state == ST_TITLE) {
        lantern(PX[(frame >> 1) & 255], PY[(frame >> 1) & 255], (u16)(30 + ((rnd() >> 8) & 1)));
    } else if (state == ST_DEAD) {
        lantern(hx, (u16)(hy - 10), 1);
    } else if (state == ST_WIN) {
        lantern(80, 64, rayon);
    } else {
        if ((frame & 3) == 0) flick = (u16)((rnd() >> 7) & 1);
        lantern(hx, (u16)(hy - 10), rayon + (state == ST_PLAY ? flick : 0));
    }
}
