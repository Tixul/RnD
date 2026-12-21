/* LES 5 ERREURS - petit jeu NGPC. En haut l'ORIGINAL, en bas la COPIE : trouvez les
 * 5 differences de chacun des 6 tableaux avant la fin du temps.
 * Technique : palette-bands (labo labs/2-colours/palette-bands, idee de Thor ? HiColor ?) :
 *  - une interruption toutes les 8 lignes (Timer1 compte les coincidences du Timer0, qui compte la
 *    broche HBlank ; TREG1 = 8) recopie les 8 palettes de la bande SUIVANTE (bands.asm du labo,
 *    ldirw depuis la RAM) : chaque rangee de tuiles a ses 8 palettes -> ~3 fois plus de couleurs ;
 *  - la couleur de fond de chaque bande est versee ligne par ligne par le micro-DMA canal 0 ;
 *  - les bandes 10..18 (la copie) reprennent les palettes des bandes 0..8 (l'original) : hors
 *    des erreurs, les deux moities sont identiques au pixel (convert.py).
 * Le plan 1 (bandeau, textes) et les sprites (viseur, anneaux) ont des palettes FIXES : les
 * interruptions ne touchent que les palettes du plan 2. Musique sur le Z80 (..\son.inc).
 * RAM fixe : 0x5600..0x573F OAM fantome (gfx.asm) ; 0x6000..0x6028 bands.asm ; 0x6100..0x65FF
 * palettes des 20 bandes (la 20e est factice). */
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
#define SHOAM 0x5600
#define SHPAL 0x5700
#define PAL_RAM 0x6100UL

extern void bg_arm(void);
extern void bg_stop(void);
extern void band_isr(void);
extern void oam_flush(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20
#define K_OPT 0x40
#define TEMPS (90 * 60)

enum { ST_TITLE, ST_INTRO, ST_PLAY, ST_BRAVO, ST_TIMEOUT, ST_WIN };

volatile u16 frame, ready, loaded, blank_done;
u16 lag, worst, lastl;
u16 state, st_t, tab, found, nfound, keys, prev, press;
s16 cx, cy;
u16 timer, hints, hint_k, hint_t, score, miss_t, last_sec;
u16 nspr;
const u16 __far *bgtab;
u16 nhit, nmiss;                         /* compteurs pour les bancs */

static void __interrupt vblank(void);
static void game(void);
static void draw(void);
static void hud(void);

static const u16 __far *tab_tiles(u16 t)
{
    return t == 0 ? T0_TILES : t == 1 ? T1_TILES : t == 2 ? T2_TILES : t == 3 ? T3_TILES : t == 4 ? T4_TILES : T5_TILES;
}
static const u16 __far *tab_map(u16 t)
{
    return t == 0 ? T0_MAP : t == 1 ? T1_MAP : t == 2 ? T2_MAP : t == 3 ? T3_MAP : t == 4 ? T4_MAP : T5_MAP;
}
static const u16 __far *tab_pal(u16 t)
{
    return t == 0 ? T0_PAL : t == 1 ? T1_PAL : t == 2 ? T2_PAL : t == 3 ? T3_PAL : t == 4 ? T4_PAL : T5_PAL;
}
static const u16 __far *tab_bg(u16 t)
{
    return t == 0 ? T0_BG : t == 1 ? T1_BG : t == 2 ? T2_BG : t == 3 ? T3_BG : t == 4 ? T4_BG : T5_BG;
}

/* ------------------------------------------------------------------ texte (plan 1, palette fixe) */
static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9000 + (row * 32 + c0) * 2) = ch == ' ' && row != 9 ? 0 : (u16)(FONT_BASE + ch - 32);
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

static void clear_row(u16 row)
{
    u16 c;
    for (c = 0; c < 20; ++c) putc_(row, c, ' ');
}

static void num(u16 row, u16 c0, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        putc_(row, (u16)(c0 + digits), (u16)('0' + v % 10));
        v = (u16)(v / 10);
    }
}

/* ------------------------------------------------------------------ tableau */
static void load_tab(u16 t)
{
    u16 i, n;
    const u16 __far *s;
    loaded = 0; blank_done = 0;
    while (!blank_done) R8(0x6F) = 0x4E;               /* la VBlank a eteint les bandes et le plan 2 */
    tab = t;
    s = tab_tiles(t); n = (u16)(NT[t] * 8);
    for (i = 0; i < n; ++i) { R16(0xA000 + TILE_BASE * 16 + i * 2) = s[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
    s = tab_map(t);
    for (i = 0; i < 19 * 20; ++i) R16(0x9800 + ((i / 20) * 32 + i % 20) * 2) = s[i];
    s = tab_pal(t);
    for (i = 0; i < 640; ++i) R16(PAL_RAM + i * 2) = s[i];   /* RAM : pas d'attente cartouche */
    bgtab = tab_bg(t);
    found = 0; nfound = 0; hint_t = 0;
    loaded = 1;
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
    for (i = 0; i < 16; ++i) R16(0xA000 + SPR_BASE * 16 + i * 2) = SPR_TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8202) = 0xFFF; R16(0x8204) = 0x000;          /* sprites 0 : viseur blanc, contour noir */
    R16(0x820A) = 0x00F; R16(0x820C) = 0xFFF;          /* sprites 1 : anneau rouge (erreur trouvee) */
    R16(0x8212) = 0x0FF; R16(0x8214) = 0x000;          /* sprites 2 : anneau jaune (indice / manquee) */
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x000; R16(0x8286) = 0x0CF;   /* plan 1 : texte */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 64; ++i) R16(SHOAM + i * 4) = 0;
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
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (prouve console) */
    R8(0x20) = 0x81;                                   /* Timer0 */
    /* Timer1 demarre PENDANT LA LIGNE 1 (labo) : interruptions aux lignes 1, 9, ..., 145. */
    while (R8(0x8009) != 150) R8(0x6F) = 0x4E;
    while (R8(0x8009) != 1) R8(0x6F) = 0x4E;
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R32(0x6020) = PAL_RAM + 64; R32(0x6024) = 0x8340;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    load_tab(0);
    state = ST_TITLE; st_t = 0;
    hud();
    cx = 80; cy = 116;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        f0 = frame;
        while (frame == f0) ;
        keys = R8(0x6F82);
        press = (u16)(keys & ~prev);
        prev = keys;
        game();
        if (!ready) { draw(); ready = 1; }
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

/* ------------------------------------------------------------------ VBlank */
static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    son_vblank();                                      /* horloge du Z80 en premier */
    R32(0x6020) = PAL_RAM + 64;                        /* bande 1 d'abord (interruption de la ligne 1) */
    R32(0x6024) = 0x8340;                              /* ... dans les palettes 8-15 */
    if (loaded) {
        for (i = 0; i < 32; ++i) R16(0x8300 + i * 2) = R16(PAL_RAM + i * 2);   /* bande 0 : palettes 0-7 */
        R32(0x6000) = (u32)bgtab;
        bg_arm();                                      /* INTT1 niveau 5, demandes perimees effacees */
    } else {
        bg_stop();
        R8(0x73) = 0;                                  /* pas de bandes pendant le chargement */
        for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = 0;
        R16(0x83E0) = 0;
        blank_done = 1;
    }
    if (ready) { oam_flush(); ready = 0; }
    ++frame;
}

/* ------------------------------------------------------------------ bandeau (rangee 9) */
static void hud(void)
{
    u16 k, s;
    clear_row(9);
    if (state == ST_TITLE) { text(9, 1, "ORIGINAL EN HAUT"); return; }
    if (state == ST_INTRO) {
        putc_(9, 0, 'T'); num(9, 1, (u16)(tab + 1), 1);
        textn(9, 3, TNOM + TNOM_ST[tab]);
        return;
    }
    putc_(9, 0, 'T'); num(9, 1, (u16)(tab + 1), 1);
    for (k = 0; k < NDIFF; ++k) putc_(9, (u16)(3 + k), (found >> k) & 1 ? '#' : '%');
    s = (u16)((timer + 59) / 60);
    num(9, 10, (u16)(s / 60), 1); putc_(9, 11, ':'); num(9, 12, (u16)(s % 60), 2);
    putc_(9, 16, '?'); num(9, 17, hints, 1);
}

/* ------------------------------------------------------------------ jeu */
static u16 hit(void)
{
    s16 iy, x0, y0, x1, y1;
    u16 k;
    const u8 __far *b;
    if (cy < 72) iy = cy;
    else if (cy >= 80) iy = (s16)(cy - 80);
    else return 0xFFFF;
    for (k = 0; k < NDIFF; ++k) {
        if ((found >> k) & 1) continue;
        b = BOX + (tab * NDIFF + k) * 4;
        /* (s16) AVANT la soustraction : cc900 calcule ? u8 - 3 ? sur 8 bits (0 - 3 = 253) */
        x0 = (s16)b[0]; x0 -= 3; y0 = (s16)b[1]; y0 -= 3; x1 = (s16)b[2]; x1 += 3; y1 = (s16)b[3]; y1 += 3;
        if (cx >= x0 && cx <= x1 && iy >= y0 && iy <= y1) return k;
    }
    return 0xFFFF;
}

static void start_tab(u16 t)
{
    load_tab(t);
    state = ST_INTRO; st_t = 0;
    timer = TEMPS; last_sec = 0xFFFF;
    hud();
}

static void play(void)
{
    u16 k, sp;
    sp = (keys & K_B) ? 1 : 2;
    if (keys & K_LEFT) cx = (s16)(cx - sp);
    if (keys & K_RIGHT) cx = (s16)(cx + sp);
    if (keys & K_UP) cy = (s16)(cy - sp);
    if (keys & K_DOWN) cy = (s16)(cy + sp);
    if (cx < 0) cx = 0;
    if (cx > 159) cx = 159;
    if (cy < 0) cy = 0;
    if (cy > 151) cy = 151;
    if (miss_t) --miss_t;
    if (hint_t) --hint_t;
    if (press & K_A) {
        k = hit();
        if (k != 0xFFFF) {
            found |= (u16)(1 << k); ++nfound; ++nhit;
            son_sfx(SFX_TROUVE, 2);
            if (hint_t && hint_k == k) hint_t = 0;
            hud();
        } else if (!miss_t) {
            ++nmiss; miss_t = 30;
            timer = timer > 300 ? (u16)(timer - 300) : 1;
            son_sfx(SFX_RATE, 1);
        }
    }
    if ((press & K_OPT) && hints && !hint_t) {
        for (k = 0; k < NDIFF; ++k) if (!((found >> k) & 1)) break;
        if (k < NDIFF) { --hints; hint_k = k; hint_t = 150; son_sfx(SFX_INDICE, 1); hud(); }
    }
    if (nfound >= NDIFF) {
        state = ST_BRAVO; st_t = 0;
        score = (u16)(score + timer / 60);
        son_musique(SONG_BRAVO, SONG_BRAVO_LEN, SONG_BRAVO_LOOP);
        text(9, 0, "  BRAVO !  +   S    ");
        num(9, 13, (u16)(timer / 60), 2);
        return;
    }
    if (timer) --timer;
    if (timer / 60 != last_sec) {
        last_sec = (u16)(timer / 60);
        hud();
        if (last_sec < 10 && timer) son_sfx(SFX_TIC, 0);
    }
    if (!timer) {
        state = ST_TIMEOUT; st_t = 0;
        son_musique(SONG_PERDU, SONG_PERDU_LEN, SONG_PERDU_LOOP);
        text(9, 0, "   TEMPS ECOULE !   ");
    }
}

static void game(void)
{
    ++st_t;
    switch (state) {
    case ST_TITLE:
        if (st_t == 2) { text(3, 2, " LES 5 ERREURS  "); text(14, 4, " A : JOUER "); }
        if (st_t > 30 && (press & K_A)) {
            clear_row(3); clear_row(14);
            score = 0; hints = 3;
            son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
            start_tab(0);
        }
        break;
    case ST_INTRO:
        if (st_t > 100 || (st_t > 20 && (press & K_A))) { state = ST_PLAY; st_t = 0; hud(); }
        break;
    case ST_PLAY:
        play();
        break;
    case ST_BRAVO:
        if (st_t == 150) {
            if (tab + 1 >= NTAB) {
                state = ST_WIN; st_t = 0;
                son_musique(SONG_FIN, SONG_FIN_LEN, SONG_FIN_LOOP);
                text(3, 2, " TOUT EST TROUVE ");
                text(14, 3, " SCORE       ");
                num(14, 10, score, 3);
                clear_row(9);
                text(9, 3, "A : RECOMMENCER");
            } else {
                son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
                start_tab((u16)(tab + 1));
            }
        }
        break;
    case ST_TIMEOUT:
        if (st_t == 200) { clear_row(9); text(9, 2, "A : RECOMMENCER"); }
        if (st_t > 200 && (press & K_A)) {
            state = ST_TITLE; st_t = 0; load_tab(0); hud();
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
        break;
    case ST_WIN:
        if (st_t > 120 && (press & K_A)) {
            clear_row(3); clear_row(14);
            state = ST_TITLE; st_t = 0; load_tab(0); hud();
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
        break;
    }
}

/* ------------------------------------------------------------------ dessin (OAM fantome) */
static void spr(u16 tile, u16 flip, s16 x, s16 y, u16 pal)
{
    u16 a;
    if (nspr >= 64) return;
    a = (u16)(SHOAM + nspr * 4);
    R8(a) = (u8)tile; R8(a + 1) = (u8)(flip | 0x18 | ((tile >> 8) & 1));
    R8(a + 2) = (u8)x; R8(a + 3) = (u8)y;
    R8(SHPAL + nspr) = (u8)pal;
    ++nspr;
}

static void quad(u16 tile, s16 x, s16 y, u16 pal)      /* 16x16 : un quart + 3 miroirs */
{
    spr(tile, 0x00, x, y, pal);
    spr(tile, 0x80, (s16)(x + 8), y, pal);
    spr(tile, 0x40, x, (s16)(y + 8), pal);
    spr(tile, 0xC0, (s16)(x + 8), (s16)(y + 8), pal);
}

static void ring(u16 k, u16 pal)
{
    const u8 __far *b;
    s16 mx, my;
    b = BOX + (tab * NDIFF + k) * 4;
    mx = (s16)((b[0] + b[2]) / 2 - 8); my = (s16)((b[1] + b[3]) / 2 - 8);
    quad(SPR_BASE + 1, mx, my, pal);
    quad(SPR_BASE + 1, mx, (s16)(my + 80), pal);
}

static void draw(void)
{
    u16 i, k;
    s16 sx;
    nspr = 0;
    if (state == ST_PLAY || state == ST_INTRO) {
        sx = (s16)(cx - 8 + (miss_t ? ((miss_t & 2) ? 2 : -2) : 0));
        quad(SPR_BASE, sx, (s16)(cy - 8), 0);
    }
    if (state != ST_TITLE && state != ST_WIN) {
        for (k = 0; k < NDIFF; ++k) if ((found >> k) & 1) ring(k, 1);
        if (state == ST_PLAY && hint_t && (hint_t & 8)) ring(hint_k, 2);
        if (state == ST_TIMEOUT && (st_t & 16))
            for (k = 0; k < NDIFF; ++k) if (!((found >> k) & 1)) ring(k, 2);
    }
    for (i = nspr; i < 64; ++i) R16(SHOAM + i * 4) = 0;
}
