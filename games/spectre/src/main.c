/* SPECTRE - petit jeu NGPC. Une bibliotheque hantee : ramassez les feux follets de
 * chaque salle pendant qu'un fantome geant vous traque. MELANGE de deux labos :
 *  - temporal-blend : le fantome est dans le PLAN 1 (48x48, bouge par defilement), la salle dans
 *    le plan 2. En echangeant a chaque image quel plan est devant (0x8030 bit 7), chaque pixel du
 *    fantome vaut la MOYENNE fantome / decor : une vraie TRANSPARENCE, sans calcul. Deux facons
 *    (OPTION) : IMAGE (tout l'ecran echange a chaque image) ou LIGNE (une ligne sur deux en
 *    opposition, table versee dans 0x8030 par le micro-DMA canal 0, prio.asm du labo).
 *    Cache = plan 2 devant ; fige par la lanterne = plan 1 devant (plein).
 *    + PALETTES ALTERNEES (? FRC ?) : fondus au noir et eclairs en 31 niveaux (demi-crans) au
 *    lieu de 16, par deux jeux de palettes montres en alternance (table PALT, convert.py).
 *  - dac-stream : gemissement, rire et carillon ECHANTILLONNES (8 kHz, stereo) joues par le
 *    micro-DMA canal 1 sur Timer2 vers le DAC, zero instruction par echantillon ; le gemissement
 *    vient de la GAUCHE ou de la DROITE selon la place du fantome (3 versions en ROM).
 *  - musique sur le Z80 (lecteur ultraleger, ..\son.inc).
 * RAM fixe : 0x5600..0x573F OAM fantome ; 0x6000..0x6011 prio.asm ; 0x6020..0x6031 dac1.asm ;
 * 0x6040 source des palettes (gfx.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef signed char s8;
#include "assets.h"
#include "pcm.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SHOAM 0x5600
#define SHPAL 0x5700

extern void prio_arm(void);
extern void prio_stop(void);
extern void dac_arm(void);
extern void dac_stop(void);
extern u16 dac_left(void);
extern void oam_flush(void);
extern void pal_copy(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20
#define K_OPT 0x40

enum { ST_TITLE, ST_FADEIN, ST_PLAY, ST_CLEAR, ST_DEAD, ST_WIN };
enum { G_HUNT, G_HIDE, G_STUN, G_GONE };
enum { V_HIDDEN, V_TRANS, V_SOLID };
#define MAXW 4                      /* feux follets visibles a la fois */
#define CHARGE_MAX 360

volatile u16 frame, phase, ready;
u16 vmode, veil, dark, white, gfr, gfr_shown, lag, worst, lastl, opt_t;
u16 state, st_t, level, room, lives, banis, keys, prev, press, seed;
s16 hx, hy;
u16 hdir, hanim, hmove, hinv, charge, got, total;
s16 gx, gy, gvx, gvy, gtx, gty;          /* fantome : centre en 1/16 de pixel, vitesse, cible */
u16 gstate, gt, gmax, storm_t, storm_k;
u16 nspr;
s16 wx[MAXW], wy[MAXW];
u8 walive[MAXW];
u16 nw, spawned;
u16 hud_dirty;
u16 nwail, nhit, nstun, nbanni;          /* compteurs pour les bancs */

static void __interrupt vblank(void);
static void game(void);
static void draw(void);
static void hud(void);
static void text(u16 row, u16 c0, const char __far *s);
static void load_room(u16 r);

static u16 rnd(void)
{
    seed = (u16)(seed * 25173U + 13849U);
    return seed;
}

static s16 iabs(s16 v) { return v < 0 ? (s16)-v : v; }

static void dac_play(const u16 __far *p, u16 n)
{
    R32(0x6020) = (u32)p;
    R16(0x6024) = n;
    dac_arm();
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
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 64; ++i) R16(SHOAM + i * 4) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    for (i = 0; i < 8; ++i) R16(0x83F0 + i * 2) = 0;
    R32(0x6040) = (u32)PALT + (u16)(30 * 2 * (PALW * 2));   /* noir */
    pal_copy();
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x5EC7;
    son_init(Z80_PROG, Z80_LEN);
    R16(0xA2) = 0x8080;                                /* DAC au milieu = silence */
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    gfr_shown = 0xFFFF;
    state = ST_TITLE; st_t = 0; dark = 30;
    load_room(0);
    hud();
    gx = 80 * 16; gy = 90 * 16; gstate = G_HUNT; gmax = 8;
    /* Timer0 : broche HBlank (T0CLK 00), TREG0 = 1 -> INTT0 a chaque ligne (prio.asm, canal 0).
     * Timer2 : phiT1 (48 kHz) / 6 = 8 kHz (dac1.asm, canal 1). INTT0 / INTT2 au niveau 0 :
     * seule la micro-DMA prend leurs demandes. */
    R8(0x24) = (u8)(R8(0x24) & 0xFC); R8(0x22) = 1;
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = PCM_TREG;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (prouve console) */
    R8(0x20) = 0x85;                                   /* prescaler + Timer0 + Timer2 */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interruptions au DEBUT d'une VBlank */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x73) = 0; R8(0x74) = 0;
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
        if (hud_dirty) { hud_dirty = 0; hud(); }
        if ((u16)(frame - f0) > 1) ++lag;              /* image ratee (banc) */
        if (frame == (u16)(f0 + 1)) {                   /* lignes ecoulees depuis la VBlank */
            u16 l;
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            lastl = l;
            if (l > worst) worst = l;
        }
    }
}

/* ------------------------------------------------------------------ VBlank */
static void __interrupt vblank(void)
{
    u16 i, idx;
    s16 cx, cy;
    R8(0x6F) = 0x4E;
    son_vblank();                                      /* horloge du Z80 en premier */
    phase ^= 1;
    /* priorite des plans : la transparence du fantome */
    if (veil == V_TRANS && vmode) {
        R32(0x6000) = (u32)(PRIO + phase * 152);
        prio_arm();
    } else {
        prio_stop();
        R8(0x8030) = (u8)(veil == V_SOLID ? 0 : veil == V_HIDDEN ? 0x80 : (phase ? 0x80 : 0));
    }
    /* position du fantome = defilement du plan 1 (il est a l'origine de la carte) */
    cx = (s16)((gx >> 4) + (s8)SINF[(frame >> 1) & 63] - 24);
    cy = (s16)((gy >> 4) + (s8)SINF[(frame + 16) & 63] - 24);
    R8(0x8032) = (u8)(-cx); R8(0x8033) = (u8)(-cy);
    /* palettes : fondu (noir ou blanc), niveau 0..30, phase paire / impaire */
    idx = white ? (u16)((NLEV + white) * 2 + phase) : (u16)(dark * 2 + phase);
    R32(0x6040) = (u32)PALT + (u16)(idx * (PALW * 2));
    pal_copy();
    if (gstate == G_STUN && !white && !dark) {
        R16(0x8282) = GHOST_STUN[0]; R16(0x8284) = GHOST_STUN[1]; R16(0x8286) = GHOST_STUN[2];
    }
    if (ready) { oam_flush(); ready = 0; }
    if (gfr != gfr_shown) {
        const u16 __far *m;
        gfr_shown = gfr;
        m = GHOST_MAP + gfr * 36;
        for (i = 0; i < 36; ++i) R16(0x9000 + ((i / 6) * 32 + i % 6) * 2) = m[i];
    }
    ++frame;
}

/* ------------------------------------------------------------------ salle, HUD */
static void load_room(u16 r)
{
    u16 x, y;
    const u16 __far *m;
    room = r;
    m = r == 0 ? ROOM0 : r == 1 ? ROOM1 : r == 2 ? ROOM2 : ROOM3;
    for (y = 1; y < 19; ++y)
        for (x = 0; x < 20; ++x) R16(0x9800 + (y * 32 + x) * 2) = m[y * 32 + x];
}

static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9800 + (row * 32 + c0) * 2) = (u16)((FONT_BASE + ch - 32) | (15 << 9));
}

static void text(u16 row, u16 c0, const char __far *s)
{
    u16 c;
    while (*s) { c = (u16)(u8)*s++; putc_(row, c0, c); ++c0; }
}

static void clear_row(u16 row)
{
    u16 c;
    for (c = 0; c < 20; ++c) putc_(row, c, ' ');
}

static void num(u16 row, u16 c0, u16 v)
{
    if (v >= 10) { putc_(row, c0, (u16)('0' + v / 10)); ++c0; }
    putc_(row, c0, (u16)('0' + v % 10));
}

static void hud(void)
{
    u16 i;
    clear_row(0);
    if (opt_t) {
        text(0, 1, vmode ? "VOILE : LIGNE" : "VOILE : IMAGE");
        return;
    }
    if (state == ST_TITLE) { text(0, 1, "BIBLIOTHEQUE HANTEE"); return; }
    putc_(0, 0, '*'); num(0, 1, lives);
    text(0, 3, "SALLE"); num(0, 9, (u16)(level + 1));
    num(0, 11, got); putc_(0, got >= 10 ? 13 : 12, '/'); num(0, got >= 10 ? 14 : 13, total);
    for (i = 0; i < 4; ++i) putc_(0, (u16)(16 + i), charge >= (u16)(90 * (i + 1)) ? '#' : '-');
}

static void restore_rows(u16 r0, u16 r1)
{
    u16 x, y;
    const u16 __far *m;
    m = room == 0 ? ROOM0 : room == 1 ? ROOM1 : room == 2 ? ROOM2 : ROOM3;
    for (y = r0; y <= r1; ++y)
        for (x = 0; x < 20; ++x) R16(0x9800 + (y * 32 + x) * 2) = m[y * 32 + x];
}

static void title_text(void)
{
    text(8, 4, "            ");
    text(9, 4, "  SPECTRE   ");
    text(10, 4, "            ");
    text(12, 3, "  A : ENTRER  ");
    text(14, 1, vmode ? " OPTION: LIGNE  " : " OPTION: IMAGE  ");
}

/* ------------------------------------------------------------------ niveau */
static u16 coll(s16 x, s16 y)
{
    if (x < 0 || y < 0 || x >= 160 || y >= 152) return 1;
    return COLL[room * 380 + (u16)(y >> 3) * 20 + (u16)(x >> 3)];
}

static u16 blocked(s16 x, s16 y)
{
    return (u16)(coll((s16)(x - 5), (s16)(y - 3)) | coll((s16)(x + 5), (s16)(y - 3)) |
                 coll((s16)(x - 5), y) | coll((s16)(x + 5), y));
}

/* un feu follet dans l'emplacement i : place libre (convert.py), loin du heros et des autres */
static void spawn(u16 i)
{
    u16 k, n, st, s, tries;
    st = SPOT_ST[room]; n = (u16)(SPOT_ST[room + 1] - st);
    for (tries = 0; tries < 10; ++tries) {
        s = SPOT[st + rnd() % n];
        wx[i] = (s16)((s & 255) * 8 + 4); wy[i] = (s16)((s >> 8) * 8 + 4);
        if (iabs((s16)(wx[i] - hx)) + iabs((s16)(wy[i] + 10 - hy)) < 48) continue;
        for (k = 0; k < nw; ++k)
            if (k != i && walive[k] && iabs((s16)(wx[k] - wx[i])) < 16 && iabs((s16)(wy[k] - wy[i])) < 16) break;
        if (k == nw) break;
    }
    walive[i] = 1;
}

static void start_level(u16 l)
{
    u16 i;
    level = l;
    load_room(LV_ROOM[l]);
    hx = 80; hy = 140; hdir = 1; hinv = 0;
    total = LV_FEUX[l]; got = 0; nw = total < MAXW ? total : MAXW;
    for (i = 0; i < MAXW; ++i) walive[i] = 0;
    for (i = 0; i < nw; ++i) spawn(i);
    spawned = nw;
    gmax = LV_GSPD[l];
    gx = (s16)((rnd() & 1 ? 32 : 128) * 16); gy = 70 * 16; gvx = 0; gvy = 0;
    gstate = G_HIDE; gt = 60; gtx = gx; gty = gy;
    charge = CHARGE_MAX; storm_t = (u16)(500 + (rnd() & 255)); storm_k = 0;
    hud();
}

/* ------------------------------------------------------------------ fantome */
static void wail(void)
{
    s16 cx;
    cx = (s16)(gx >> 4);
    ++nwail;
    if (cx < 54) dac_play(PCM_WAIL_L, PCM_WAIL_L_N);
    else if (cx > 106) dac_play(PCM_WAIL_R, PCM_WAIL_R_N);
    else dac_play(PCM_WAIL_C, PCM_WAIL_C_N);
}

static void hide_far(u16 t)
{
    gstate = G_HIDE; gt = t;
    gtx = (s16)((hx < 80 ? 128 + (rnd() & 15) : 32 - (rnd() & 15)) * 16);
    gty = (s16)((64 + (rnd() & 63)) * 16);
    son_sfx(SFX_VOILE, 1);
}

static void steer(s16 tx, s16 ty, s16 vmax)
{
    if (tx > gx + 32) { if (gvx < vmax) ++gvx; } else if (tx < gx - 32) { if (gvx > -vmax) --gvx; }
    else gvx = (s16)(gvx / 2);
    if (ty > gy + 32) { if (gvy < vmax) ++gvy; } else if (ty < gy - 32) { if (gvy > -vmax) --gvy; }
    else gvy = (s16)(gvy / 2);
    gx = (s16)(gx + gvx); gy = (s16)(gy + gvy);
    if (gx < 0) gx = 0;
    if (gx > 160 * 16) gx = 160 * 16;
    if (gy < 24 * 16) gy = 24 * 16;
    if (gy > 150 * 16) gy = 150 * 16;
}

static void ghost(void)
{
    s16 dx, dy;
    if (gt) --gt;
    switch (gstate) {
    case G_HUNT:
        steer((s16)(hx * 16), (s16)((hy - 12) * 16), (s16)gmax);
        if (!gt) hide_far((u16)(60 + (rnd() & 31)));
        break;
    case G_HIDE:
        steer(gtx, gty, 24);
        if (!gt) { gstate = G_HUNT; gt = (u16)(480 + (rnd() & 255)); wail(); }
        break;
    case G_STUN:
        gvx = 0; gvy = 0;
        if (!gt) hide_far(90);
        break;
    case G_GONE:
        steer(gtx, gty, 24);
        if (!gt && state == ST_PLAY) { gstate = G_HUNT; gt = 420; wail(); }
        break;
    }
    if ((frame & 7) == 0) gfr = (u16)((frame >> 3) % 4 == 3 ? 1 : (frame >> 3) % 4);
    if (state != ST_PLAY) return;
    dx = iabs((s16)(hx - (gx >> 4)));
    dy = iabs((s16)(hy - 12 - (gy >> 4)));
    if (gstate == G_HUNT && !hinv && dx < 13 && dy < 16) {
        ++nhit;
        dac_play(PCM_RIRE, PCM_RIRE_N);
        son_sfx(SFX_AIE, 3);
        hinv = 120;
        if (lives) --lives;
        hud_dirty = 1;
        if (!lives) { state = ST_DEAD; st_t = 0; son_musique(SONG_MORT, SONG_MORT_LEN, SONG_MORT_LOOP); }
        hide_far(150);
    } else if (gstate == G_STUN && dx < 16 && dy < 18) {
        ++nbanni; ++banis;
        dac_play(PCM_BANNI, PCM_BANNI_N);
        gstate = G_GONE; gt = 240;
        gtx = (s16)((hx < 80 ? 150 : 10) * 16); gty = 40 * 16;
    }
}

/* ------------------------------------------------------------------ jeu */
static void play(void)
{
    s16 nx, ny;
    u16 i, moving;
    if (hinv) --hinv;
    moving = 0;
    nx = hx; ny = hy;
    if (keys & K_LEFT) { --nx; hdir = 3; moving = 1; }
    else if (keys & K_RIGHT) { ++nx; hdir = 2; moving = 1; }
    if (keys & K_UP) { --ny; if (!(keys & (K_LEFT | K_RIGHT))) hdir = 1; moving = 1; }
    else if (keys & K_DOWN) { ++ny; if (!(keys & (K_LEFT | K_RIGHT))) hdir = 0; moving = 1; }
    if (!blocked(nx, hy)) hx = nx;
    if (!blocked(hx, ny)) hy = ny;
    hmove = moving;
    ++hanim;
    /* lanterne */
    if (charge < CHARGE_MAX) { ++charge; if (charge % 90 == 0) hud_dirty = 1; }
    if (press & K_A) {
        if (charge >= CHARGE_MAX) {
            s16 dx, dy;
            charge = 0; hud_dirty = 1;
            white = 22; son_sfx(SFX_FLASH, 2);
            dx = iabs((s16)(hx - (gx >> 4))); dy = iabs((s16)(hy - 12 - (gy >> 4)));
            if ((gstate == G_HUNT || gstate == G_HIDE) && dx + dy < 72) { gstate = G_STUN; gt = 150; ++nstun; }
        } else son_sfx(SFX_VIDE, 0);
    }
    /* feux follets */
    for (i = 0; i < nw; ++i) {
        if (!walive[i]) continue;
        if (iabs((s16)(hx - wx[i])) < 9 && iabs((s16)(hy - 10 - wy[i])) < 13) {
            walive[i] = 0; ++got; hud_dirty = 1; son_sfx(SFX_FEU, 1);
            if (spawned < total) { spawn(i); ++spawned; }
        }
    }
    if (got >= total) {
        state = ST_CLEAR; st_t = 0; son_musique(SONG_SORTIE, SONG_SORTIE_LEN, SONG_SORTIE_LOOP);
        gstate = G_GONE; gt = 0xFFFF;
    }
    /* orage : eclair double, puis tonnerre ; l'eclair MONTRE le fantome, meme cache */
    if (storm_t) --storm_t;
    else {
        if (storm_k == 0) { white = 30; storm_k = 1; storm_t = 9; }
        else if (storm_k == 1) { white = 18; storm_k = 2; storm_t = 20; }
        else { son_sfx(SFX_TONNERRE, 2); storm_k = 0; storm_t = (u16)(700 + (rnd() & 511)); }
    }
}

static void game(void)
{
    ++st_t;
    if (white) --white;
    if (opt_t) { if (--opt_t == 0) hud_dirty = 1; }
    if (press & K_OPT) {
        vmode ^= 1; opt_t = 90; hud_dirty = 1; son_sfx(SFX_VOILE, 1);
        if (state == ST_TITLE) title_text();
    }
    switch (state) {
    case ST_TITLE:
        if (dark && (st_t & 1)) --dark;
        if (st_t == 2) title_text();
        gtx = (s16)((80 + (s16)(s8)SINF[(st_t >> 2) & 63] * 18) * 16);
        gty = (s16)((96 + (s16)(s8)SINF[((st_t >> 3) + 16) & 63] * 10) * 16);
        steer(gtx, gty, 10);
        gstate = G_HUNT;
        if ((st_t & 7) == 0) gfr = (u16)((st_t >> 3) % 4 == 3 ? 1 : (st_t >> 3) % 4);
        if (st_t == 90) wail();
        if (st_t > 30 && (press & K_A)) {
            lives = 3; banis = 0;
            dark = 30; state = ST_FADEIN; st_t = 0;
            start_level(0);
            son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
        }
        break;
    case ST_FADEIN:
        if (dark && (st_t & 1)) --dark;
        if (!dark) { state = ST_PLAY; st_t = 0; }
        ghost();
        break;
    case ST_PLAY:
        play();
        ghost();
        break;
    case ST_CLEAR:
        ghost();
        if (st_t > 40 && (st_t & 1) && dark < 30) ++dark;
        if (dark >= 30 && st_t > 110) {
            if (level + 1 >= NNIV) {
                state = ST_WIN; st_t = 0;
                load_room(3); gstate = G_GONE; gt = 0xFFFF; nw = 0;
                text(7, 2, "                ");
                text(8, 2, " LA BIBLIOTHEQUE");
                text(9, 2, "  EST DELIVREE  ");
                text(10, 2, "                ");
                text(11, 2, "  BANNI    FOIS ");
                num(11, 10, banis);
                text(12, 2, "                ");
                text(13, 2, "                ");
                hud_dirty = 1;
                son_musique(SONG_VICTOIRE, SONG_VICTOIRE_LEN, SONG_VICTOIRE_LOOP);
            } else {
                state = ST_FADEIN; st_t = 0;
                start_level((u16)(level + 1));
                son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
            }
        }
        break;
    case ST_DEAD:
        ghost();
        if (st_t > 60 && (st_t & 3) == 0 && dark < 16) ++dark;
        if (st_t == 100) {
            text(8, 2, "                ");
            text(9, 2, " LE SPECTRE VOUS");
            text(10, 2, "       A EU     ");
            text(11, 2, "                ");
        }
        if (st_t > 160 && (press & K_A)) {
            state = ST_TITLE; st_t = 0; dark = 30; load_room(0); hud_dirty = 1;
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
        break;
    case ST_WIN:
        if (dark && (st_t & 1)) --dark;
        if (st_t > 150 && (press & K_A)) {
            state = ST_TITLE; st_t = 0; dark = 30; load_room(0); hud_dirty = 1;
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
        break;
    }
    /* ce que montre la priorite des plans */
    if (gstate == G_GONE) veil = V_HIDDEN;
    else if (gstate == G_STUN || (storm_k && white > 8 && state == ST_PLAY)) veil = V_SOLID;
    else if (gstate == G_HIDE) veil = V_HIDDEN;
    else veil = V_TRANS;
}

/* ------------------------------------------------------------------ dessin (OAM fantome) */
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
    u16 i, f, m, t, a;
    nspr = 0;
    if (state == ST_FADEIN || state == ST_PLAY || state == ST_CLEAR || state == ST_DEAD) {
        if (!(hinv & 4)) {
            m = 0;
            if (hmove) { f = (u16)((hanim >> 3) & 3); f += hdir == 0 ? 6 : hdir == 1 ? 10 : 14; }
            else { f = (u16)((hanim >> 5) & 1); f += hdir == 0 ? 0 : hdir == 1 ? 2 : 4; }
            if (hdir == 3) m = 1;
            spr_frame(HERO_D + HERO_ST[f] * 5, HERO_N[f], (s16)(hx - 12), (s16)(hy - 28), m, 16);
        }
        for (i = 0; i < nw; ++i) {
            if (!walive[i] || nspr >= 64) continue;
            t = ((frame >> 3) + i) & 1 ? WISP_T1 : WISP_T0;
            a = (u16)(SHOAM + nspr * 4);
            R8(a) = (u8)t; R8(a + 1) = (u8)(0x18 | ((t >> 8) & 1));
            R8(a + 2) = (u8)(wx[i] - 4); R8(a + 3) = (u8)(wy[i] - 4 - (((frame >> 4) + i) & 1));
            R8(SHPAL + nspr) = WISP_PAL;
            ++nspr;
        }
    }
    for (i = nspr; i < 64; ++i) R16(SHOAM + i * 4) = 0;
}
