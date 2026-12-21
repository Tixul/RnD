/* CREPUSCULE - shmup horizontal NGPC. Une sorciere sur son balai traverse un coucher de
 * soleil sur la mer : vagues de chauves-souris, puis la citrouille geante.
 * MELANGE de deux labos :
 *  - palette-bands-scrolling (suite de palette-bands, idee de Thor ? HiColor ?) : le decor 256x152 = toute
 *    la carte du plan 2, qui defile et boucle seul ; une interruption toutes les 8 lignes (Timer1
 *    compte les coincidences du Timer0, qui compte la broche HBlank ; TREG1 = 8) recopie les 8
 *    palettes de la bande SUIVANTE (bands.asm du labo, ldirw depuis la RAM) ; la couleur de fond de
 *    chaque bande est versee ligne par ligne par le micro-DMA canal 0 ;
 *  - bullet-plane : les tirs ennemis sont des tuiles pre-decalees ecrites dans la carte du PLAN 1
 *    (noyaux assembleur du labo copies en RAM 0x5800..0x5FFF : k_frame deplace et pose les tirs,
 *    k_merge fusionne deux tirs d'une meme case, k_upload envoie tout pendant la VBlank). La
 *    collision avec la sorciere se lit AU PIXEL dans cette carte : aucune boucle sur les tirs.
 * Les sprites (sorciere, chauves-souris, citrouille, etoiles, explosions) ont des palettes FIXES : les
 * interruptions de bande ne touchent que les palettes du plan 2. Musique sur le Z80 (..\son.inc).
 * RAM fixe : 0x5600..0x573F OAM fantome (gfx.asm) ; 0x5800..0x5FFF noyaux ; 0x6000..0x6028
 * bands.asm ; 0x6100..0x65FF palettes des 20 bandes (la 20e est factice). */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef void (*Kernel)(void);
#include "assets.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SHOAM 0x5600
#define SHPAL 0x5700
#define PAL_RAM 0x6100UL

extern void bg_arm(void);
extern void bg_stop(void);
extern void band_isr(void);
extern void oam_flush(void);
extern void pal0_copy(void);
extern void k_merge(void), k_frame(void), k_upload(void);
extern const u8 __far k_merge_end[], k_frame_end[], k_upload_end[];

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20
#define K_OPT 0x40

#define NSHOT 6
#define NBAT 5
#define NEXP 3
#define NWAVE 14
#define BOSS_T0 4560          /* arrivee du boss : 76 s */
#define BOSS_HP 160
#define BCAP 44               /* tirs a l'ecran au plus : budget mesure (bandes 22 % + noyau ~1,8 ligne/tir) */
#define PRIO 0x1000           /* sprites ENTRE les plans : les tirs du plan 1 passent devant (labo) */

enum { ST_TITLE, ST_PLAY, ST_DEAD, ST_OVER, ST_WIN };

/* --- lus par les noyaux en RAM (kernels.asm) --- */
u16 cellmap[32 * 19];
u16 patterns[MAX_COMPOSITES * 8];
u16 bul[NB * 4];                    /* x[NB] y[NB] vx[NB] vy[NB] en 8.8 ; octet haut de y = 0 : libre */
u16 lut[256];
u16 frag[ATLAS_COUNT * 5];
u16 free_list[NB];
u32 freep;
u16 comp_count, alive, drops, loopn;
u8 paused;

volatile u16 frame, ready;
u16 lag, worst, lastl, late, kernel_errors;
u16 state, st_t, keys, prev, press, t;
u16 scroll, score, lives, inv, shot_wait, free_n, alive_est;
s16 px, py;                          /* sorciere : coin haut-gauche 32x24 */
s16 sx[NSHOT], sy[NSHOT];
u16 son_[NSHOT];
s16 bx[NBAT], by[NBAT], by0[NBAT];
u16 bon[NBAT], bhp[NBAT], bkind[NBAT], bfire[NBAT], bt[NBAT], bflash[NBAT];
s16 ex[NEXP], ey[NEXP];
u16 et[NEXP];
u16 wave, wave_left, wave_wait, wave_y, wave_kind, wave_fire;
u16 boss_on, boss_hp, boss_t, boss_flash, boss_dead;
s16 boss_x, boss_y;
u16 angle, ring, fan_step;
u16 nspr, glow;
u16 kills, hits, bullets_peak, comp_peak;       /* compteurs pour les bancs */
u16 cheat;                                       /* banc : invincible */
u16 hiscore;
u16 ln_a, ln_b, ln_c, ln_d;                      /* banc : lignes apres envoi / jeu / noyau / dessin */

static void __interrupt vblank(void);
static void game(void);
static void draw(void);
static void hud(void);
static void to_title(void);
static void fx(void);
static void sprites_init(void);
static void hud_score(void);
static void hud_bar(void);

/* vagues : instant (images), nombre, hauteur, trajectoire (0 sinus, 1 plongee, 2 zigzag), tir */
static const u16 __far W_T[NWAVE] = { 120, 420, 720, 1020, 1320, 1620, 1920, 2220, 2520, 2820, 3120, 3420, 3720, 4020 };
static const u8 __far W_N[NWAVE] = { 3, 3, 4, 3, 4, 4, 5, 4, 5, 5, 5, 5, 5, 5 };
static const u8 __far W_Y[NWAVE] = { 40, 100, 70, 30, 110, 60, 50, 90, 40, 100, 70, 30, 110, 70 };
static const u8 __far W_K[NWAVE] = { 0, 0, 1, 2, 0, 1, 2, 0, 1, 2, 1, 0, 2, 1 };
static const u8 __far W_F[NWAVE] = { 0, 0, 0, 1, 0, 1, 2, 1, 2, 3, 2, 3, 2, 3 };

/* ------------------------------------------------------------------ texte (plan 1, palette 1) */
static void putc_(u16 row, u16 c0, u16 ch)
{
    u16 v;
    v = (u16)(FONT_BASE + FONTMAP[(ch - 32) & 63] + 0x200);
    R16(0x9000 + (row * 32 + c0) * 2) = v;
}

static void text(u16 row, u16 c0, const char __far *s)
{
    u16 c;
    while (*s) { c = (u16)(u8)*s++; putc_(row, c0, c); ++c0; }
}

static void clear_row(u16 row)
{
    u16 c;
    for (c = 0; c < 20; ++c) R16(0x9000 + (row * 32 + c) * 2) = 0;
}

static void num(u16 row, u16 c0, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        putc_(row, (u16)(c0 + digits), (u16)('0' + v % 10));
        v = (u16)(v / 10);
    }
}

/* ------------------------------------------------------------------ tirs (labo bullet-plane) */
static void bullets_clear(void)
{
    u16 i;
    for (i = 0; i < NB; ++i) bul[NB + i] = 0;
}

/* dir 0..63 (0 = droite, 16 = bas), vitesse 0..2 (1,25 / 0,875 / 0,6 pixel par image) */
static void spawn(s16 x, s16 y, u16 dir, u16 speed)
{
    u16 i;
    const u16 __far *d;
    if (alive_est >= BCAP || free_n == 0) return;
    if (x < 0 || x > (s16)XMAX || y < (s16)YMIN || y > (s16)YMAX) return;
    --free_n;
    i = (u16)((free_list[free_n] - (u16)(u32)bul) >> 1);
    d = DIRS + (((speed << 6) + (dir & 63)) << 1);
    bul[i] = (u16)((u16)x << 8); bul[NB + i] = (u16)((u16)y << 8);
    bul[2 * NB + i] = d[0]; bul[3 * NB + i] = d[1];
    ++alive_est;
}

/* angle de (dx, dy) en 64e de tour, sans division 32 bits */
static u16 aim(s16 dx, s16 dy)
{
    u16 ax, ay, a;
    ax = (u16)(dx < 0 ? -dx : dx); ay = (u16)(dy < 0 ? -dy : dy);
    if (ax == 0 && ay == 0) return 0;
    if (ax >= ay) a = ATAN_T[(u16)(ay * 32) / ax];
    else a = (u16)(16 - ATAN_T[(u16)(ax * 32) / ay]);
    if (dx >= 0 && dy >= 0) return a;
    if (dx < 0 && dy >= 0) return (u16)(32 - a);
    if (dx < 0) return (u16)(32 + a);
    return (u16)((64 - a) & 63);
}

/* collision au pixel lue dans la carte des tirs (labo) */
static u16 pixel_at(u16 x, u16 y)
{
    u16 c, w;
    if (x >= 160 || y >= 152) return 0;
    c = cellmap[((y >> 3) << 5) + (x >> 3)];
    if (c == 0 || c >= FONT_BASE) return 0;
    if (c < COMP_BASE) w = ATLAS[((c - 1) << 3) + (y & 7)];
    else w = patterns[((c - COMP_BASE) << 3) + (y & 7)];
    return (u16)((w >> ((7 - (x & 7)) << 1)) & 3);
}

static void copy_kernel(u16 dst, const u8 __far *src, u16 length, u16 room)
{
    u16 i;
    if (length > room) { ++kernel_errors; return; }
    for (i = 0; i < length; ++i) R8(dst + i) = src[i];
}

/* ------------------------------------------------------------------ partie */
static void explode(s16 x, s16 y)
{
    u16 k;
    for (k = 0; k < NEXP; ++k) if (!et[k]) { ex[k] = x; ey[k] = y; et[k] = 1; return; }
}

static void start_game(void)
{
    u16 k;
    score = 0; lives = 3; inv = 120; t = 0; wave = 0; wave_left = 0; boss_on = 0; boss_dead = 0;
    px = 12; py = 60;
    for (k = 0; k < NSHOT; ++k) son_[k] = 0;
    for (k = 0; k < NBAT; ++k) bon[k] = 0;
    for (k = 0; k < NEXP; ++k) et[k] = 0;
    bullets_clear();
    for (k = 1; k < 19; ++k) clear_row(k);
    state = ST_PLAY; st_t = 0;
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    hud();
}

static void hurt(void)
{
    u16 k;
    if (inv || cheat || state != ST_PLAY) return;
    ++hits;
    explode((s16)(px + 8), (s16)(py + 4));
    son_sfx(SFX_MORT, 4);
    bullets_clear();
    if (lives) --lives;
    hud();
    if (lives == 0) {
        for (k = 0; k < NSHOT; ++k) son_[k] = 0;
        state = ST_DEAD; st_t = 0;
        son_musique(SONG_PERDU, SONG_PERDU_LEN, SONG_PERDU_LOOP);
        return;
    }
    inv = 150;
}

static void bat_fire(u16 k)
{
    s16 x, y;
    u16 a;
    x = (s16)(bx[k] + 10); y = (s16)(by[k] + 6);
    a = aim((s16)(px + 20 - x), (s16)(py + 13 - y));
    switch (bfire[k]) {
    case 0: spawn(x, y, a, 2); break;
    case 1: spawn(x, y, a, 1); spawn(x, y, (u16)(a + 4), 1); spawn(x, y, (u16)(a - 4), 1); break;
    case 2: spawn(x, y, a, 0); spawn(x, y, a, 2); break;
    default: spawn(x, y, a, 0); spawn(x, y, (u16)(a + 3), 1); spawn(x, y, (u16)(a - 3), 1);
             spawn(x, y, (u16)(a + 6), 2); spawn(x, y, (u16)(a - 6), 2); break;
    }
}

static void waves(void)
{
    u16 k;
    if (wave < NWAVE && t == W_T[wave]) {
        wave_left = W_N[wave]; wave_wait = 0; wave_y = W_Y[wave]; wave_kind = W_K[wave]; wave_fire = W_F[wave];
        ++wave;
    }
    if (wave_left) {
        if (wave_wait) --wave_wait;
        else {
            for (k = 0; k < NBAT; ++k) if (!bon[k]) break;
            if (k < NBAT) {
                bon[k] = 1; bhp[k] = 3; bkind[k] = wave_kind; bfire[k] = wave_fire; bflash[k] = 0;
                bx[k] = 168; by0[k] = (s16)wave_y; by[k] = (s16)wave_y; bt[k] = (u16)(wave_left * 11);
                --wave_left; wave_wait = 26;
            }
        }
    }
    if (t == BOSS_T0) {
        for (k = 0; k < NBAT; ++k) if (bon[k]) { bon[k] = 0; explode(bx[k], by[k]); }
        boss_on = 1; boss_hp = BOSS_HP; boss_t = 0; boss_x = 170; boss_y = 60; boss_flash = 0;
        son_musique(SONG_BOSS, SONG_BOSS_LEN, SONG_BOSS_LOOP);
        hud();
    }
}

static void bats(void)
{
    u16 k, j;
    s16 cx, cy;
    for (k = 0; k < NBAT; ++k) {
        if (!bon[k]) continue;
        ++bt[k];
        if (bflash[k]) --bflash[k];
        if (bkind[k] == 0) {                                  /* sinus */
            --bx[k];
            by[k] = (s16)(by0[k] + (SIN64[(bt[k] >> 1) & 63] >> 2));
        } else if (bkind[k] == 1) {                           /* avance puis plonge vers la sorciere */
            bx[k] = (s16)(bx[k] - ((bt[k] & 1) ? 2 : 1));
            if (bx[k] < 120) { if (by[k] < py) ++by[k]; else if (by[k] > py) --by[k]; }
        } else {                                              /* zigzag */
            bx[k] = (s16)(bx[k] - (bt[k] & 1));
            by[k] = (s16)(by0[k] + ((bt[k] & 64) ? (s16)(bt[k] & 63) - 32 : 31 - (s16)(bt[k] & 63)));
        }
        if (by[k] < 10) by[k] = 10;
        if (by[k] > 134) by[k] = 134;
        if (bx[k] < -24) { bon[k] = 0; continue; }
        if (bx[k] < 150 && (bt[k] % 90) == 45) bat_fire(k);
        /* etoiles de la sorciere */
        for (j = 0; j < NSHOT; ++j) {
            if (!son_[j]) continue;
            if (sx[j] + 7 >= bx[k] + 2 && sx[j] <= bx[k] + 21 && sy[j] + 7 >= by[k] + 2 && sy[j] <= by[k] + 13) {
                son_[j] = 0;
                bflash[k] = 4;
                if (--bhp[k] == 0) {
                    bon[k] = 0; ++kills; score += 10;
                    explode((s16)(bx[k] + 4), by[k]);
                    son_sfx(SFX_EXPLO, 2);
                    hud_score();
                    if (bfire[k] >= 2) {                      /* les plus coriaces lachent un anneau */
                        cx = (s16)(bx[k] + 10); cy = (s16)(by[k] + 6);
                        for (j = 0; j < 8; ++j) spawn(cx, cy, (u16)(j * 8 + (t & 7)), 2);
                    }
                    break;
                }
                son_sfx(SFX_TOUCHE, 1);
            }
        }
        if (!bon[k]) continue;
        /* contact avec la sorciere */
        if (px + 26 >= bx[k] + 4 && px + 14 <= bx[k] + 20 && py + 18 >= by[k] + 3 && py + 8 <= by[k] + 13) hurt();
    }
}

static void boss(void)
{
    u16 k, a;
    s16 cx, cy;
    if (!boss_on) return;
    ++boss_t;
    if (boss_flash) --boss_flash;
    if (boss_dead) {
        if ((boss_t & 7) == 0) {
            explode((s16)(boss_x + (s16)((boss_t * 13) & 31)), (s16)(boss_y + (s16)((boss_t * 7) & 15)));
            son_sfx(SFX_EXPLO, 2);
        }
        if (boss_t >= 150) {
            boss_on = 0;
            state = ST_WIN; st_t = 0;
            score += (u16)(lives * 100);
            son_musique(SONG_FIN, SONG_FIN_LEN, SONG_FIN_LOOP);
            hud();
        }
        return;
    }
    if (boss_x > 104) --boss_x;
    else boss_y = (s16)(58 + (SIN64[(boss_t >> 2) & 63] >> 1) + (SIN64[(boss_t >> 1) & 63] >> 3));
    cx = (s16)(boss_x + 22); cy = (s16)(boss_y + 20);
    if (boss_x <= 110) {
        if (boss_hp > 160) {                                  /* spirale a deux bras (labo) */
            if ((boss_t & 3) == 0) { spawn(cx, cy, angle, 1); spawn(cx, cy, (u16)(angle + 32), 1); angle += 5; }
        } else if (boss_hp > 80) {                            /* anneaux de 16 + tir vise */
            if ((boss_t & 31) == 0) { for (k = 0; k < 16; ++k) spawn(cx, cy, (u16)(ring + k * 4), 2); ring += 2; }
            if ((boss_t & 31) == 16) { a = aim((s16)(px + 20 - cx), (s16)(py + 13 - cy)); spawn(cx, cy, a, 0); spawn(cx, cy, a, 1); }
        } else {                                              /* eventail qui balaie + spirale rapide */
            if ((boss_t % 10) == 0) {
                fan_step = (u16)((fan_step + 1) & 15);
                k = fan_step; if (k > 8) k = (u16)(16 - k);
                spawn(cx, cy, (u16)(24 + k), 1); spawn(cx, cy, (u16)(28 + k), 2); spawn(cx, cy, (u16)(32 + k), 1);
                spawn(cx, cy, (u16)(36 + k), 2); spawn(cx, cy, (u16)(40 + k), 1);
            }
            if ((boss_t & 7) == 4) { spawn(cx, cy, angle, 0); angle += 9; }
        }
    }
    for (k = 0; k < NSHOT; ++k) {
        if (!son_[k]) continue;
        if (sx[k] + 7 >= boss_x + 6 && sx[k] <= boss_x + 42 && sy[k] + 7 >= boss_y + 4 && sy[k] <= boss_y + 30) {
            son_[k] = 0; boss_flash = 3;
            if (boss_hp) --boss_hp;
            son_sfx(SFX_BOSS_TOUCHE, 1);
            if (boss_hp == 0) {
                boss_dead = 1; boss_t = 0; score += 500; ++kills;
                for (k = 0; k < NSHOT; ++k) son_[k] = 0;
                bullets_clear();
                son_stop();
                son_sfx(SFX_BOSS_MORT, 5);
                hud();
                return;
            }
            if ((boss_hp % 20) == 0) hud_bar();
        }
    }
    if (px + 26 >= boss_x + 8 && px + 14 <= boss_x + 40 && py + 18 >= boss_y + 6 && py + 8 <= boss_y + 30) hurt();
}

static void witch(void)
{
    u16 k, sp;
    sp = (keys & K_B) ? 1 : 2;
    if ((keys & K_UP) && py > 8) py = (s16)(py - sp);
    if ((keys & K_DOWN) && py < 128) py = (s16)(py + sp);
    if ((keys & K_LEFT) && px > 0) px = (s16)(px - sp);
    if ((keys & K_RIGHT) && px < 128) px = (s16)(px + sp);
    if (shot_wait) --shot_wait;
    if ((keys & K_A) && !shot_wait) {
        for (k = 0; k < NSHOT; ++k) if (!son_[k]) break;
        if (k < NSHOT) {
            son_[k] = 1; sx[k] = (s16)(px + 26); sy[k] = (s16)(py + 12);
            shot_wait = 7;
            son_sfx(SFX_TIR, 0);
        }
    }
    for (k = 0; k < NSHOT; ++k) {
        if (!son_[k]) continue;
        sx[k] = (s16)(sx[k] + 4);
        if (sx[k] > 160) son_[k] = 0;
    }
    if (inv) --inv;
}

static void play(void)
{
    if (press & K_OPT) { paused ^= 1; hud(); }
    if (paused) return;
    ++t;
    waves();
    witch();
    bats();
    boss();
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
    for (i = 0; i < ATLAS_COUNT * 8; ++i) R16(0xA010 + i * 2) = ATLAS[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT) / 2; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < SPR_N * 8; ++i) R16(0xA000 + SPR_BASE * 16 + i * 2) = SPR_TILES[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < DECOR_NT * 8; ++i) { R16(0xA000 + DECOR_BASE * 16 + i * 2) = DECOR_TILES[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
    for (i = 0; i < 32 * 19; ++i) R16(0x9800 + i * 2) = DECOR_MAP[i];
    for (i = 0; i < 640; ++i) R16(PAL_RAM + i * 2) = DECOR_PAL[i];
    for (i = 0; i < 256; ++i) lut[i] = LUT_ROM[i];
    for (i = 0; i < 256; i += 4) if (lut[i + 1] || lut[i + 2] || lut[i + 3]) lut[i] |= 0x8000;
    for (i = 0; i < ATLAS_COUNT * 5; ++i) frag[i] = FRAG_ROM[i];
    freep = (u32)free_list;
    copy_kernel(K_MERGE, (const u8 __far *)k_merge, (u16)((u32)k_merge_end - (u32)k_merge), K_FRAME - K_MERGE);
    copy_kernel(K_FRAME, (const u8 __far *)k_frame, (u16)((u32)k_frame_end - (u32)k_frame), K_UPLOAD - K_FRAME);
    copy_kernel(K_UPLOAD, (const u8 __far *)k_upload, (u16)((u32)k_upload_end - (u32)k_upload), 0x100);
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 64; ++i) R16(0x8200 + i * 2) = SPR_PAL[i];
    /* plan 1 : palette 0 = tirs (contour sombre, coeur clair, chevauchement clair), 1 = texte */
    R16(0x8282) = 0x203; R16(0x8284) = 0xAFF; R16(0x8286) = 0xAFF;
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x301; R16(0x828E) = 0x0CF;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    sprites_init();
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    /* Timer0 : broche HBlank, TREG0 = 1 (INTT0 a chaque ligne, pris par la DMA seule) ;
     * Timer1 : compte les coincidences du Timer0, TREG1 = 8 -> INTT1 toutes les 8 lignes, niveau 5. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 8;
    R8(0x73) = 0;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FD8 = (u32)band_isr;           /* TI1_INT */
    R8(0x8000) = 0xC0;
    R8(0x20) = 0x81;
    /* Timer1 demarre PENDANT LA LIGNE 1 (labo) : interruptions aux lignes 1, 9, ..., 145. */
    while (R8(0x8009) != 150) R8(0x6F) = 0x4E;
    while (R8(0x8009) != 1) R8(0x6F) = 0x4E;
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R32(0x6020) = PAL_RAM + 64; R32(0x6024) = 0x8340;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    state = ST_TITLE; st_t = 0;
    px = 64; py = 64;
    hud();
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        f0 = frame;
        while (frame == f0) ;
        /* ---- debut de VBlank : la carte des tirs de l'image precedente part en RAM video ---- */
        if (state == ST_PLAY || state == ST_DEAD) {
            if (R8(0x8009) >= 152 && !kernel_errors) ((Kernel)K_UPLOAD)();
            else ++late;
        }
        ln_a = R8(0x8009);
        keys = R8(0x6F82);
        press = (u16)(keys & ~prev);
        prev = keys;
        game();
        ln_b = R8(0x8009);
        if (state == ST_PLAY || state == ST_DEAD) {
            if (!kernel_errors) ((Kernel)K_FRAME)();
            alive = (u16)(NB - ((freep - (u32)free_list) >> 1));
            free_n = (u16)((freep - (u32)free_list) >> 1);
            alive_est = alive;
            ln_c = R8(0x8009);
            if (alive > bullets_peak) bullets_peak = alive;
            if (comp_count > comp_peak) comp_peak = comp_count;
            if (state == ST_PLAY && !inv &&
                (pixel_at((u16)(px + 20), (u16)(py + 13)) || pixel_at((u16)(px + 21), (u16)(py + 13)) ||
                 pixel_at((u16)(px + 20), (u16)(py + 14)) || pixel_at((u16)(px + 21), (u16)(py + 14)))) hurt();
        }
        if (!ready) { draw(); ready = 1; }
        ln_d = R8(0x8009);
        if ((u16)(frame - f0) > 1) ++lag;
        if (frame == (u16)(f0 + 1)) {
            u16 l;
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            lastl = l;
            if (l > worst) worst = l;
        }
    }
}

static void to_title(void)
{
    u16 k;
    for (k = 1; k < 19; ++k) clear_row(k);
    bullets_clear();
    for (k = 0; k < NBAT; ++k) bon[k] = 0;
    for (k = 0; k < NSHOT; ++k) son_[k] = 0;
    for (k = 0; k < NEXP; ++k) et[k] = 0;
    boss_on = 0; paused = 0;
    if (score > hiscore) hiscore = score;
    state = ST_TITLE; st_t = 0; px = 64;
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    hud();
}

static void fx(void)
{
    u16 k;
    for (k = 0; k < NEXP; ++k) if (et[k]) { if (++et[k] > 18) et[k] = 0; }
}

/* ------------------------------------------------------------------ bandeau (rangee 0 du plan 1) */
static void hud_score(void)
{
    num(0, 0, score, 4);
}

static void hud_bar(void)
{
    u16 k, n;
    n = (u16)((boss_hp + 19) / 20);
    for (k = 0; k < 8; ++k) putc_(0, (u16)(11 + k), k < n ? '#' : ' ');
}

static void hud(void)
{
    u16 k, n;
    for (k = 0; k < 20; ++k) putc_(0, k, ' ');
    if (state == ST_TITLE) {
        text(0, 1, "MEILLEUR"); num(0, 10, hiscore, 4); putc_(0, 14, '0');
        return;
    }
    num(0, 0, score, 4); putc_(0, 4, '0');
    putc_(0, 6, 'V'); num(0, 7, lives, 1);
    if (paused) { text(0, 10, "PAUSE"); return; }
    if (boss_on && !boss_dead) {
        n = (u16)((boss_hp + 19) / 20);
        for (k = 0; k < n; ++k) putc_(0, (u16)(11 + k), '#');
    }
}

/* ------------------------------------------------------------------ sprites -> OAM fantome
 * Emplacements FIXES et sprites CHAINES (bits H.ch / V.ch : X et Y du sprite suivant = decalage par
 * rapport au precedent) : un objet ne coute qu'UNE position par image ; tuiles et palettes ne sont
 * reecrites que lorsqu'elles changent (battement d'ailes, eclair de touche, lueur du boss).
 *   0 point de touche | 1..12 sorciere | 13..18 etoiles | 19..30 explosions | 31..60 chauves-souris
 *   (5 x 6) ou citrouille (24)                                                                    */
#define S_DOT 0
#define S_SORC 1
#define S_SHOT 13
#define S_EXP 19
#define S_BAT 31
#define HIDE_Y 160
#define CHAIN 0x0600

static void obj_tiles(u16 s, u16 tile0, u16 w, u16 h)
{
    u16 r, c, j;
    j = 0;
    for (r = 0; r < h; ++r) for (c = 0; c < w; ++c) {
        if (j == 0) R16(SHOAM + s * 4) = (u16)(PRIO | tile0);
        else {
            R16(SHOAM + (s + j) * 4) = (u16)(PRIO | CHAIN | (tile0 + j));
            R16(SHOAM + (s + j) * 4 + 2) = c ? 8 : (u16)((8 << 8) | (u8)(-(s16)((w - 1) * 8)));
        }
        ++j;
    }
}

static void obj_pal(u16 s, const u8 __far *pal, u16 n, u16 force)
{
    u16 j;
    for (j = 0; j < n; ++j) R8(SHPAL + s + j) = (u8)(force ? force : pal[j]);
}

/* tuiles seules (meme forme) : garde les bits de chainage deja poses */
static void obj_retile(u16 s, u16 tile0, u16 n)
{
    u16 j;
    R16(SHOAM + s * 4) = (u16)(PRIO | tile0);
    for (j = 1; j < n; ++j) R16(SHOAM + (s + j) * 4) = (u16)(PRIO | CHAIN | (tile0 + j));
}

static void pos(u16 s, s16 x, s16 y)
{
    R16(SHOAM + s * 4 + 2) = (u16)(((u16)(u8)y << 8) | (u8)x);
}

u16 bfr[NBAT], bfl[NBAT], efr[NEXP], bmode, boss_shown;

static void sprites_init(void)
{
    u16 k;
    for (k = 0; k < 64; ++k) { R16(SHOAM + k * 4) = 0; R16(SHOAM + k * 4 + 2) = (u16)(HIDE_Y << 8); R8(SHPAL + k) = 0; }
    R16(SHOAM + S_DOT * 4) = (u16)(PRIO | DOT_T); R8(SHPAL + S_DOT) = 10;
    obj_tiles(S_SORC, SORC_T, 4, 3); obj_pal(S_SORC, SORC_PAL, 12, 0);
    for (k = 0; k < NSHOT; ++k) { R16(SHOAM + (S_SHOT + k) * 4) = (u16)(PRIO | STAR_T); R8(SHPAL + S_SHOT + k) = 9; }
    for (k = 0; k < NEXP; ++k) { obj_tiles((u16)(S_EXP + k * 4), EXPL_T, 2, 2); obj_pal((u16)(S_EXP + k * 4), BAT_PAL, 4, 9); efr[k] = 0; }
    bmode = 9;                                        /* ni chauves-souris ni boss poses */
    for (k = 0; k < NBAT; ++k) { bfr[k] = 9; bfl[k] = 9; }
    /* cacher les TETES seulement : la position des autres = decalage de chainage (ne pas l'ecraser) */
    pos(S_SORC, 0, HIDE_Y);
    for (k = 0; k < NEXP; ++k) pos((u16)(S_EXP + k * 4), 0, HIDE_Y);
}

static void draw(void)
{
    u16 k, f, s, i;
    /* sorciere + point de touche */
    if ((state == ST_TITLE || state == ST_PLAY) && !(inv & 4)) pos(S_SORC, px, (s16)(py + ((st_t >> 3) & 1)));
    else pos(S_SORC, 0, HIDE_Y);
    if ((keys & K_B) && state == ST_PLAY) pos(S_DOT, (s16)(px + 17), (s16)(py + 10)); else pos(S_DOT, 0, HIDE_Y);
    for (k = 0; k < NSHOT; ++k) if (son_[k] && state == ST_PLAY) pos((u16)(S_SHOT + k), sx[k], sy[k]); else pos((u16)(S_SHOT + k), 0, HIDE_Y);
    for (k = 0; k < NEXP; ++k) {
        s = (u16)(S_EXP + k * 4);
        if (!et[k]) { pos(s, 0, HIDE_Y); continue; }
        f = (u16)((et[k] - 1) / 6);
        if (f != efr[k]) { efr[k] = f; obj_retile(s, (u16)(EXPL_T + f * 4), 4); }
        pos(s, ex[k], ey[k]);
    }
    /* zone 31..60 : chauves-souris OU citrouille */
    if (boss_on) {
        if (bmode != 1) {
            bmode = 1;
            obj_tiles(S_BAT, BOSS_T, 6, 4);
            for (k = S_BAT + 24; k < S_BAT + 30; ++k) { R16(SHOAM + k * 4) = 0; pos(k, 0, HIDE_Y); }
            boss_shown = 99;
        }
        i = (u16)(boss_flash ? 1 : ((boss_t & 32) ? 2 : 0));
        if (i != boss_shown) {
            boss_shown = i;
            for (k = 0; k < 24; ++k) {
                f = BOSS_PAL[k];
                if (i == 1) f = 11; else if (i == 2 && f == PAL_LUEUR_DE) f = 12;
                R8(SHPAL + S_BAT + k) = (u8)f;
            }
        }
        if (boss_dead && (boss_t & 2)) pos(S_BAT, 0, HIDE_Y); else pos(S_BAT, boss_x, boss_y);
    } else {
        if (bmode != 0) {
            bmode = 0;
            for (k = 0; k < NBAT; ++k) { obj_tiles((u16)(S_BAT + k * 6), BAT_T, 3, 2); bfr[k] = 0; bfl[k] = 9; }
        }
        for (k = 0; k < NBAT; ++k) {
            s = (u16)(S_BAT + k * 6);
            if (!bon[k]) { pos(s, 0, HIDE_Y); continue; }
            f = (u16)((bt[k] >> 3) & 1);
            if (f != bfr[k]) { bfr[k] = f; obj_retile(s, (u16)(BAT_T + f * 6), 6); bfl[k] = 9; }
            i = bflash[k] ? 1 : 0;
            if (i != bfl[k]) { bfl[k] = i; obj_pal(s, BAT_PAL + f * 6, 6, i ? 11 : 0); }
            pos(s, bx[k], by[k]);
        }
    }
}

/* ------------------------------------------------------------------ VBlank */
static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    son_vblank();                                      /* horloge du Z80 en premier */
    R32(0x6020) = PAL_RAM + 64;                        /* bande 1 d'abord (interruption de la ligne 1) */
    R32(0x6024) = 0x8340;                              /* ... dans les palettes 8-15 */
    pal0_copy();                                       /* bande 0 : palettes 0-7 (ldirw) */
    R32(0x6000) = (u32)DECOR_BG;
    bg_arm();                                          /* INTT1 niveau 5, demandes perimees effacees */
    R8(0x8034) = (u8)(scroll >> 1);                    /* le decor boucle seul sur 256 pixels */
    if (ready) { oam_flush(); ready = 0; }
    ++frame;
}

/* ------------------------------------------------------------------ etats */
static void game(void)
{
    u16 f0;
    ++st_t;
    switch (state) {
    case ST_TITLE:
        ++scroll;
        if (st_t == 2) {
            text(4, 4, " CREPUSCULE ");
            text(13, 3, " A : DECOLLER ");
            text(15, 5, " B : LENT ");
            text(16, 2, " OPTION : PAUSE ");
        }
        py = (s16)(64 + (SIN64[(st_t >> 1) & 63] >> 4));
        if (st_t > 30 && (press & K_A)) start_game();
        break;
    case ST_PLAY:
        if (!paused) ++scroll;
        play();
        break;
    case ST_DEAD:
        ++scroll;
        ++t;
        bats();
        if (st_t == 90) { for (f0 = 1; f0 < 19; ++f0) clear_row(f0); text(7, 3, " FIN DE PARTIE "); text(10, 4, " SCORE "); num(10, 11, score, 4); putc_(10, 15, '0'); }
        if (st_t >= 90) {                         /* k_frame ne tourne plus : le texte reste */
            state = ST_OVER;
        }
        break;
    case ST_OVER:
        ++scroll;
        if (st_t == 100) text(13, 3, " A : RECOMMENCER ");
        if (st_t > 100 && (press & K_A)) {
            to_title();
        }
        break;
    case ST_WIN:
        ++scroll;
        if (st_t == 2) {
            for (st_t = 1; st_t < 19; ++st_t) clear_row(st_t);
            st_t = 2;
            text(5, 4, " VICTOIRE ! ");
            text(8, 0, " LA NUIT EST A VOUS ");
            text(12, 4, " SCORE "); num(12, 11, score, 4); putc_(12, 15, '0');
        }
        if (st_t == 120) text(15, 3, " A : RECOMMENCER ");
        if (st_t > 120 && (press & K_A)) {
            to_title();
        }
        break;
    }
    if (state != ST_TITLE) fx();
}
