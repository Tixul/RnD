/* CARREFOUR - petit jeu NGPC : faire traverser 4 voies au champi.
 * Technique : sprite-layer-shift (labs/) : le micro-DMA (canal 0, HBlank) reecrit a
 * chaque ligne le decalage des sprites (0x8020 PO.H, 0x8021 PO.V). Les 5 voitures (60 entrees
 * OAM) sont garees HORS ecran (rangees 160 et 192 de l'espace sprite) et l'OAM ne bouge JAMAIS
 * (sauf les tuiles des pneus) : chaque voie de 24 lignes va chercher une rangee avec son propre
 * decalage horizontal. 4 voies, 10 voitures visibles, chacune a sa vitesse, 0 ecriture d'OAM.
 * Le champi du joueur vit sur le PLAN 1 (4 cases), place par le defilement du plan 1.
 * RAM fixe : 0x6000..0x6013 copper.asm ; tables 0x6100 et 0x6400 (152 mots, double tampon). */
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
#define TAB_A 0x6100
#define TAB_B 0x6400

extern void copper_arm(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20

enum { ST_TITLE, ST_PLAY, ST_HIT, ST_GOAL, ST_OVER };
#define HOP 8                       /* images d'un saut d'une rangee */
#define TEMPS 25                    /* secondes pour traverser */

/* voies, de haut en bas : 0 et 2 vers la gauche (rangee ROW_L, 3 voitures), 1 et 3 vers la
 * droite (rangee ROW_R, 2 voitures) ; vitesse de base en 1/256 px par image */
static const s16 __far LSPD[4] = { -150, 200, -260, 130 };
static const u8 __far ROWY[6] = { 132, 108, 84, 60, 36, 12 };   /* y du champi par rangee */

volatile u16 frame, tab_ready;
u16 state, st_t, keys, prev, press, seed, lag, worst;
u16 lpos[4];
s16 lspd[4];
u8 lh[4];                           /* decalage H de chaque voie (= lpos >> 8) */
u16 sprint_k, sprint_t;
s16 px;
u16 py, prow, hop_t, hop_y0, dir, anim, hold;
u16 lives, score, level, best, tim, crossings, hits;
u16 tab_cur;                        /* table que la DMA lit en ce moment */
u16 tab_next;                       /* table prete pour l'image suivante */
u16 p_e0, p_e1, p_e2, p_e3;         /* cases du champi pour la VBlank */
u8 p_sx, p_sy;
u16 oam_fr;

static void __interrupt vblank(void);
static void hud(void);
static void text(u16 row, u16 c0, const char __far *s);
static void num(u16 row, u16 c0, u16 v, u16 digits);
static void restore_row(u16 r);
static void game(void);
static void build_table(void);
static void place_champi(void);
static void new_level(void);

static u16 rnd(void)
{
    seed = (u16)(seed * 25173U + 13849U);
    return seed;
}

void main(void)
{
    u16 i, f0;
    for (i = 0x4000; i < 0x6600; i += 2) R16(i) = 0;    /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = MAP2[i]; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < NTILES * 8; ++i) R16(0xA010 + i * 2) = TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = PAL2[i];
    for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = i < NPAL1 * 4 ? PAL1[i] : 0;
    for (i = 0; i < 64; ++i) R16(0x8200 + i * 2) = i < 24 ? SPAL[i] : 0;
    for (i = 0; i < 256; ++i) R8(0x8800 + i) = OAM0[i];
    for (i = 0; i < 64; ++i) R8(0x8C00 + i) = OAMP[i];
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = BG_COL;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x3C5A;
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    level = 0; new_level();
    state = ST_TITLE;
    best = 0;
    tab_cur = TAB_A; tab_next = TAB_A;
    build_table(); tab_next = TAB_B; build_table();
    place_champi();
    hud();
    /* Timer0 : broche HBlank, INTT0 a chaque ligne (DMA seule, niveau 0) ; reglage des labos */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;          /* interruptions au DEBUT d'une VBlank */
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
        /* la table de l'image suivante, dans le tampon que la DMA ne lit pas */
        tab_ready = 0;
        tab_next = tab_cur == TAB_A ? TAB_B : TAB_A;
        build_table();
        place_champi();
        tab_ready = 1;
        if ((u16)(frame - f0) > 1) ++lag;
        if (frame == (u16)(f0 + 1)) {
            u16 l;
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            if (l > worst) worst = l;
        }
    }
}

static void __interrupt vblank(void)
{
    u16 i;
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    if (tab_ready) {
        tab_cur = tab_next; tab_ready = 0;
        R16(0x9000) = p_e0; R16(0x9002) = p_e1; R16(0x9040) = p_e2; R16(0x9042) = p_e3;
        R8(0x8032) = p_sx; R8(0x8033) = p_sy;
    }
    if ((frame & 3) == 0) {                             /* pneus : 2 images, seules les tuiles changent */
        const u8 __far *o;
        oam_fr ^= 1;
        o = oam_fr ? OAM1 : OAM0;
        for (i = 0; i < NCARSPR * 4; i += 4) { R8(0x8800 + i) = o[i]; R8(0x8801 + i) = o[i + 1]; }
    }
    R32(0x6000) = (u32)tab_cur;
    copper_arm();
}

/* ------------------------------------------------------------------ table raster */
static void build_table(void)
{
    u16 k, l, a, w, y;
    for (k = 0; k < 4; ++k) {
        y = LANE_Y[k];
        /* ligne L montre la rangee (L - PO.V) de l'espace sprite, decalee de PO.H */
        w = (u16)(((u16)((y + 4 - ((k & 1) ? ROW_R : ROW_L)) & 255) << 8) | lh[k]);
        a = (u16)(tab_next + y * 2);
        for (l = 0; l < 24; ++l) { R16(a) = w; a += 2; }
    }
}

/* ------------------------------------------------------------------ champi (plan 1) */
static void place_champi(void)
{
    u16 b, f;
    s16 x;
    if (state == ST_HIT) f = (u16)(12 + (st_t < 8 ? 0 : st_t < 16 ? 1 : 2));
    else if (dir == 1) f = (u16)(4 + ((anim >> 2) & 3));
    else if (dir == 0) f = (u16)((anim >> 2) & 3);
    else f = (u16)(8 + ((anim >> 2) & 3));
    b = (u16)(f * 4);
    if (state == ST_OVER || (state == ST_HIT && st_t > 40 && (st_t & 4))) {
        p_e0 = p_e1 = p_e2 = p_e3 = 0;
    } else if (dir == 3) {                              /* gauche = droite en miroir */
        p_e0 = (u16)(CHMAP[b + 1] ^ 0x8000); p_e1 = (u16)(CHMAP[b] ^ 0x8000);
        p_e2 = (u16)(CHMAP[b + 3] ^ 0x8000); p_e3 = (u16)(CHMAP[b + 2] ^ 0x8000);
    } else {
        p_e0 = CHMAP[b]; p_e1 = CHMAP[b + 1]; p_e2 = CHMAP[b + 2]; p_e3 = CHMAP[b + 3];
    }
    x = px;
    p_sx = (u8)(256 - x);
    p_sy = (u8)(256 - py);
}

/* ------------------------------------------------------------------ jeu */
static void new_level(void)
{
    u16 k;
    s16 v;
    for (k = 0; k < 4; ++k) {
        v = LSPD[k];
        v = (s16)(v + v * (s16)level / 4);
        if (v > 900) v = 900;
        if (v < -900) v = -900;
        lspd[k] = v;
        lpos[k] = (u16)(rnd());
    }
    sprint_t = 0; sprint_k = 0;
    px = 72; py = ROWY[0]; prow = 0; hop_t = 0; dir = 1; anim = 0;
    tim = TEMPS * 60;
}

static void lanes(void)
{
    u16 k;
    s16 v;
    for (k = 0; k < 4; ++k) {
        v = lspd[k];
        if (sprint_t && k == sprint_k) v = (s16)(v * 2);
        lpos[k] += (u16)v;
        lh[k] = (u8)(lpos[k] >> 8);
    }
    /* a partir du niveau 3 : une voie accelere de temps en temps (klaxon) */
    if (sprint_t) --sprint_t;
    else if (level >= 2 && (rnd() & 255) == 7 && state == ST_PLAY) {
        sprint_k = (u16)(rnd() & 3); sprint_t = 50; son_sfx(SFX_KLAXON, 1);
    }
}

static u16 touche(void)
{
    u16 k, j, y;
    u8 cx, a;
    for (k = 0; k < 4; ++k) {
        y = LANE_Y[k];
        if (py + 13 < y + 5 || py + 3 > y + 18) continue;
        if (k & 1) {
            for (j = 0; j < 2; ++j) {
                cx = (u8)(CAR_RX[j] + lh[k]);
                a = (u8)(px + 3 - cx - 2);
                if (a < 20 || a >= 247) return 1;
            }
        } else {
            for (j = 0; j < 3; ++j) {
                cx = (u8)(CAR_LX[j] + lh[k]);
                a = (u8)(px + 3 - cx - 2);
                if (a < 20 || a >= 247) return 1;
            }
        }
    }
    return 0;
}

static void play(void)
{
    u16 t;
    if (hop_t) {
        --hop_t;
        if (hop_t >= 2) {
            t = (u16)(HOP - (hop_t - 2));               /* 1..HOP */
            py = (u16)(hop_y0 + ((s16)(ROWY[prow] - hop_y0) * (s16)t) / HOP);
        } else py = ROWY[prow];
        ++anim;
    } else {
        if ((keys & K_UP) && prow < 5) {
            hop_y0 = py; ++prow; hop_t = HOP + 2; dir = 1; son_sfx(SFX_HOP, 0);
        } else if ((keys & K_DOWN) && prow > 0) {
            hop_y0 = py; --prow; hop_t = HOP + 2; dir = 0; son_sfx(SFX_HOP, 0);
        }
    }
    if (keys & K_LEFT) { if (px > 0) --px; if (!hop_t) { dir = 3; ++anim; } }
    if (keys & K_RIGHT) { if (px < 144) ++px; if (!hop_t) { dir = 2; ++anim; } }
    if ((keys & K_B) && (frame & 1)) {                  /* B : pas de course lateral */
        if ((keys & K_LEFT) && px > 0) --px;
        if ((keys & K_RIGHT) && px < 144) ++px;
    }
    if (touche()) {
        state = ST_HIT; st_t = 0; ++hits; son_sfx(SFX_CHOC, 3); hud();
        return;
    }
    if (tim) --tim;
    if ((tim % 60) == 59) hud();
    if (tim == 5 * 60 || tim == 3 * 60 || tim == 60) son_sfx(SFX_BIP, 1);
    if (!tim) { state = ST_HIT; st_t = 0; son_sfx(SFX_CHOC, 3); hud(); return; }
    if (prow == 5 && !hop_t) {
        score += (u16)(100 + level * 50 + tim / 60 * 10);
        ++crossings;
        state = ST_GOAL; st_t = 0; dir = 0;
        son_musique(SONG_FIN, SONG_FIN_LEN, SONG_FIN_LOOP); son_sfx(SFX_ARRIVEE, 4);
        hud();
    }
}

static void game(void)
{
    ++st_t;
    lanes();
    switch (state) {
    case ST_TITLE:
        if ((st_t & 31) == 0) hud();
        ++anim;
        if (press & K_A) {
            lives = 3; score = 0; level = 0; crossings = 0; hits = 0;
            new_level(); state = ST_PLAY; st_t = 0;
            restore_row(1); restore_row(2); restore_row(17);
            hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
        }
        break;
    case ST_PLAY:
        play();
        break;
    case ST_HIT:
        if (st_t >= 70) {
            if (--lives == 0) {
                state = ST_OVER; st_t = 0;
                if (score > best) best = score;
                son_musique(SONG_PERDU, SONG_PERDU_LEN, SONG_PERDU_LOOP);
            } else {
                state = ST_PLAY; st_t = 0;
                px = 72; py = ROWY[0]; prow = 0; hop_t = 0; dir = 1; tim = TEMPS * 60;
            }
            hud();
        }
        break;
    case ST_GOAL:
        ++anim;
        py = (u16)(ROWY[5] - ((st_t >> 2) & 1) * 2);
        if (st_t >= 100) {
            ++level; new_level(); state = ST_PLAY; st_t = 0;
            restore_row(17);
            son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
            hud();
        }
        break;
    case ST_OVER:
        if ((st_t & 31) == 0) hud();
        if (st_t > 90 && (press & K_A)) {
            state = ST_TITLE; st_t = 0; level = 0; new_level();
            restore_row(17);
            son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
            hud();
        }
        break;
    }
}

/* ------------------------------------------------------------------ HUD (plan 2, palette 15) */
static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9800 + (row * 32 + c0) * 2) = (u16)((FONT_BASE + ch - 32) | (15 << 9));
}

static void text(u16 row, u16 c0, const char __far *s)
{
    u16 c;
    while (*s) { c = (u16)(u8)*s++; putc_(row, c0, c); ++c0; }
}

static void num(u16 row, u16 c0, u16 v, u16 digits)
{
    u16 i;
    for (i = digits; i > 0; --i) {
        putc_(row, (u16)(c0 + i - 1), (u16)('0' + v % 10));
        v /= 10;
    }
}

static void restore_row(u16 r)
{
    u16 c;
    for (c = 0; c < 20; ++c) R16(0x9800 + (r * 32 + c) * 2) = MAP2[r * 32 + c];
}

static void hud(void)
{
    u16 c;
    for (c = 0; c < 20; ++c) putc_(0, c, ' ');
    if (state == ST_TITLE) {
        text(0, 2, "RECORD"); num(0, 9, best, 5);
        text(1, 5, " CARREFOUR ");
        text(2, 2, " CROIX : SAUTER ");
        if (st_t & 32) text(17, 3, " APPUIE SUR A "); else restore_row(17);
        return;
    }
    text(0, 0, "VIE"); num(0, 3, lives, 1);
    text(0, 5, "NIV"); num(0, 8, (u16)(level + 1), 2);
    text(0, 11, "T"); num(0, 12, (u16)((tim + 59) / 60), 2);
    num(0, 15, score, 5);
    if (state == ST_GOAL) text(17, 5, " TRAVERSE ! ");
    else if (state == ST_OVER) {
        text(17, 4, " PERDU ! ");
        if (st_t > 90) text(17, 2, " A : RECOMMENCER ");
    }
}
