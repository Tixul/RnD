/* FENETRE_LIGNE - R&D 20/12/2026. The K2GE WINDOW (0x8002..0x8005: origin + size, outside =
 * one colour, sprites included) rewritten EVERY LINE by micro-DMA: a free-form mask at zero
 * CPU during the display. The CPU only fills, once per frame, a 152-entry table (608 bytes,
 * double buffer, filled by fill.asm); the DMA does the rest (win.asm). Samurai Shodown! 2 does a one-line version
 * of this from its HBlank handler (blank line above its HUD): the window IS taken per line.
 * Scene: the arena in 2 PLANS (bandes_defilement). Modes 5 s each in a loop (A: next, B: text):
 *   0 SANS MASQUE  reference, window full screen, no DMA;
 *   1 LANTERNE     a lit disc (radius 34..38, flickering) wandering on a Lissajous path;
 *   2 BRUME        the same, larger, and the OUTSIDE colour changes every line too (second
 *                  DMA channel on 0x83F0: twilight gradient instead of black);
 *   3 IRIS         iris wipe: closed, opens, stays open, closes;
 *   4 VAGUE        left and right edges waving (two sine waves running).
 * IRIS and VAGUE are PRECOMPUTED (128 frames each, 0x240000, tools/bake.py): the DMA reads
 * the cartridge, the CPU only moves a pointer; their bottom band is always open (a HUD).
 * With the text on, lines 136..151 stay fully open (the sprites of the text are clipped by
 * the window like everything else). Fixed RAM: 0x6000..0x6013 (win.asm), 0x6020..0x6033 (fill.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 300

extern void win_arm(void);
extern void win_stop(void);
extern u16 win_left(void);
extern void fog_arm(void);
extern void fog_stop(void);
extern u16 fog_left(void);
extern void disc_fill(void);
extern void disc_fill_end(void);
#define RAM_FILL 0x5800UL      /* fill.asm copied here at boot (RAM kernels 5800..5FFF) */
volatile u16 fill_size;

volatile u16 frame, t, mode, want_mode, loaded, next_req, text_on;
volatile u16 front, have_front, ready, ready_buf, shown_f, shown_text, left_max, fog_left_max;
volatile u16 spins, spins_acc, spins_last, free_ref, free_lant, free_fog, free_iris, free_wave;
volatile u16 tab_f[2], tab_text[2], rng_lo[2], rng_hi[2], bake_i;
volatile u32 bake_ptr;
static u16 tab0[304], tab1[304]; /* per line: WBA.H | WBA.V << 8, then WSI.H | WSI.V << 8 */
#define TAB(b) ((b) ? tab1 : tab0)

static void __interrupt vblank(void);
static void compute(u16 m, u16 f, u16 *d, u16 b);
static void clear_tables(void);
static void load_mode(u16 m);
static void show_text(void);
static void text(u16 cell, const char __far *s);

void main(void)
{
    u16 i, f0, b;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* no sound in this experiment */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;   /* tile 0 stays blank */
    for (i = 0; i < P2_NT * 8; ++i) R16(0xA000 + TILE_BASE * 16 + i * 2) = P2_TILES[i];
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 19; ++i) {
        u16 c;
        for (c = 0; c < 20; ++c) {
            R16(0x9800 + (i * 32 + c) * 2) = P2_MAP[i * MAP_W + c];
            R16(0x9000 + (i * 32 + c) * 2) = P2_MAP1[i * MAP_W + c];
        }
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8300 + i * 2) = P2_PAL[i]; R16(0x8280 + i * 2) = P2_PAL1[i]; }
    R16(0x8202) = 0xFFF; R16(0x8204) = 0x000;          /* sprite palette 0: the text */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = P2_BG;
    for (i = 0; i < 8; ++i) R16(0x83F0 + i * 2) = 0;   /* out-of-window colours: black */
    {   /* hot RAM: the cartridge is slow to fetch code from (fill.asm is position-independent) */
        const u8 __far *src;
        src = (const u8 __far *)disc_fill;
        fill_size = (u16)((u32)disc_fill_end - (u32)disc_fill);
        for (i = 0; i < fill_size; ++i) R8(RAM_FILL + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0; text_on = 1;
    load_mode(0);
    /* Timer0: HBlank pin (T0CLK 00), TREG0 = 1 -> INTT0 every line. Timer1: Timer0's matches
     * (T1CLK 00), TREG1 = 1 -> INTT1 every line. Both taken by the DMA only (level 0). */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    R8(0x20) = 0x83;                                   /* Timer0 + Timer1 run */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        if ((keys & 0x20) && !(previous & 0x20)) { text_on ^= 1; show_text(); }
        previous = keys;
        if (want_mode != mode) {
            have_front = 0; ready = 0;
            mode = want_mode;
            clear_tables();
            bake_i = 0; bake_ptr = BAKE_ADDR + (mode == 4 ? (u32)BAKE_N * BAKE_BYTES : 0);
            load_mode(mode);
        }
        f0 = frame;
        while (frame == f0) ++spins;                  /* free CPU, counted */
        if ((mode == 1 || mode == 2) && !ready) {
            b = (u16)(have_front ? front ^ 1 : 0);
            compute(mode, frame, TAB(b), b);
            tab_f[b] = frame; tab_text[b] = text_on;
            ready_buf = b; ready = 1;
        }
    }
}

/* LANTERNE / BRUME: the window entries of frame f, written by fill.asm into table d (only
 * the lines that change; twin: convert.table, YADJ = -1: entry k lands on line k - 1).
 * Here only the parameters, in fixed RAM 0x6020..0x6035. b = which buffer (its range). */
static void compute(u16 m, u16 f, u16 *d, u16 b)
{
    u16 r;
    R32(0x6020) = (u32)d;
    R8(0x6027) = (u8)text_on;
    R8(0x6024) = PX[f & 255]; R8(0x6025) = PY[f & 255];
    r = (u16)(FLK[f & 255] + (m == 2 ? 10 : 0));
    R8(0x6026) = (u8)r;
    R32(0x6028) = (u32)(HW + OFS[r]);
    R8(0x6034) = (u8)rng_lo[b]; R8(0x6035) = (u8)rng_hi[b];
    ((void (*)(void))RAM_FILL)();
    rng_lo[b] = R8(0x6034); rng_hi[b] = R8(0x6035);
}

/* Both tables "closed" (WBA.H 0, WBA.V 0, WSI.H 0, WSI.V 152), no line opened yet. */
static void clear_tables(void)
{
    u16 k;
    for (k = 0; k < 304; k += 2) { tab0[k] = 0; tab0[k + 1] = 0x9800; tab1[k] = 0; tab1[k + 1] = 0x9800; }
    rng_lo[0] = 1; rng_hi[0] = 0; rng_lo[1] = 1; rng_hi[1] = 0;
}

static void load_mode(u16 m)
{
    loaded = 0;
    (void)m;
    show_text();
    loaded = 1;
}

static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame;
    if (frame > 4) {
        if (win_left() > left_max) left_max = win_left();
        if (fog_left() > fog_left_max) fog_left_max = fog_left();
    }
    if (ready) { front = ready_buf; have_front = 1; ready = 0; }
    if (loaded && mode >= 3) {                 /* IRIS / VAGUE: precomputed in ROM, 0 CPU */
        shown_f = bake_i; shown_text = 1;
        R32(0x6000) = bake_ptr;
        win_arm();
        bake_ptr += BAKE_BYTES;
        if (++bake_i == BAKE_N) { bake_i = 0; bake_ptr -= (u32)BAKE_N * BAKE_BYTES; }
    } else if (loaded && mode && have_front) {
        shown_f = tab_f[front]; shown_text = tab_text[front];
        R32(0x6000) = (u32)TAB(front);
        win_arm();
    } else {
        win_stop();
        R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    }
    if (loaded && mode == 2 && have_front) {
        R32(0x6004) = (u32)FOG;
        fog_arm();
    } else {
        fog_stop();
        R16(0x83F0) = 0;
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) {
            if (mode == 0) free_ref = spins_last;
            else if (mode == 1) free_lant = spins_last;
            else if (mode == 2) free_fog = spins_last;
            else if (mode == 3) free_iris = spins_last;
            else free_wave = spins_last;
        }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
}

/* The text lives in SPRITES 0..39 (rows 17-18, 20 columns). Sprite: byte 0 = tile low 8 bits,
 * byte 1 = PR.C 11 (in front, bits 4-3) + tile bit 8 (C.C, bit 0), then x, y; palette 0. */
static void put(u16 cell, u16 tile)
{
    u16 row, col, n;
    row = (u16)(cell >> 5); col = (u16)(cell & 31);
    n = (u16)((row - 17) * 20 + col);
    R16(0x8800 + n * 4) = tile ? (u16)((tile & 0xFF) | ((0x18 | ((tile >> 8) & 1)) << 8)) : 0;
    R16(0x8802 + n * 4) = (u16)((col * 8) | ((row * 8) << 8));
}

static void show_text(void)
{
    u16 c;
    for (c = 0; c < 20; ++c) { put(17 * 32 + c, 0); put(18 * 32 + c, 0); }
    if (!text_on) return;
    if (mode == 0) { text(17 * 32, "SANS MASQUE"); text(18 * 32, "REFERENCE"); }
    else if (mode == 1) { text(17 * 32, "LANTERNE"); text(18 * 32, "FENETRE PAR LIGNE"); }
    else if (mode == 2) { text(17 * 32, "LANTERNE + BRUME"); text(18 * 32, "FOND PAR LIGNE"); }
    else if (mode == 3) { text(17 * 32, "IRIS"); text(18 * 32, "OUVERTURE/FERMETURE"); }
    else { text(17 * 32, "VAGUE"); text(18 * 32, "BORDS ONDULES"); }
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; put(cell, c == ' ' ? 0 : (u16)(c + FONT_BASE - 32)); ++cell; }
}
