/* LANTERNE_Z80 - R&D 20/12/2026. The lantern of ../../1-per-line/window-mask (the K2GE window rewritten
 * every line by micro-DMA) with its table computed by the Z80 (as in ../../5-z80/z80-scroll-tables), while the
 * same Z80 plays the music (ultralight baked PSG stream, fed through a ring).
 * Three modes, 5 s each, in a loop (A: next mode):
 *   0 SANS MASQUE   reference: window full screen, no DMA;
 *   1 LANTERNE TLCS the table built by the TLCS-900 (fill.asm, copied to RAM 0x5800);
 *   2 LANTERNE Z80  the table built by the Z80 in its RAM (0x7900 / 0x7B80), read by the DMA.
 * Same lantern path and radius in both (PX, PY, FLK of fenetre_ligne). Lines 136..150 stay
 * open (HUD band: the text sprites). Text: CPU left (TLCS) and Z80 left, every 8 frames.
 * Fixed RAM: 0x6000..0x6013 (win.asm), 0x6020..0x6037 (fill.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 300
#define NMODES 3
#define FEED_MAX 64
#define RAM_FILL 0x5800UL
/* Z80 shared variables, as the TLCS-900 sees them (Z80 address + 0x7000) */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_IDLE 0x7F04
#define Z_EFFECT 0x7F06
#define Z_CX 0x7F07
#define Z_CY 0x7F08
#define Z_R 0x7F09
#define Z_READY 0x7F0A
#define Z_DONE 0x7F0D
#define Z_LATE 0x7F0E

extern void win_arm(void);
extern void win_stop(void);
extern u16 win_left(void);
extern void disc_fill(void);
extern void disc_fill_end(void);

volatile u16 frame, t, mode, want_mode, next_req;
volatile u16 front, have_front, ready, ready_buf, shown_f, z_f, left_max;
volatile u16 spins, spins_acc, spins_last, free_ref, free_tlcs, free_z80, idle_last, idle_min;
volatile u16 underruns, fill_size, pos;
volatile u16 tab_f[2], rng_lo[2], rng_hi[2];
volatile u8 wr;
static u16 tab0[304], tab1[304];
#define TAB(b) ((b) ? tab1 : tab0)

static void __interrupt vblank(void);
static void compute(u16 f, u16 *d, u16 b);
static void clear_tables(void);
static void feed(u16 max);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);

void main(void)
{
    u16 i, f0, b;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + tables + preset buffers, prefill the ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(Z_EFFECT) = 0;
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video: the scene in 2 PLANS (bandes_defilement), static */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < P2_NT * 8; ++i) R16(0xA000 + TILE_BASE * 16 + i * 2) = P2_TILES[i];
    R8(0x6F) = 0x4E;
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
    mode = 0; want_mode = 0; idle_min = 0xFFFF;
    show_text();
    /* Timer0: HBlank pin (T0CLK 00), TREG0 = 1 -> INTT0 every line, taken by the DMA only. */
    R8(0x24) = (u8)(R8(0x24) & 0xFC); R8(0x22) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x20) = 0x81;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        previous = keys;
        if (want_mode != mode) {
            have_front = 0; ready = 0;
            mode = want_mode;
            clear_tables();
            show_text();
        }
        f0 = frame;
        while (frame == f0) ++spins;                  /* free CPU, counted */
        if (mode == 1 && !ready) {
            b = (u16)(have_front ? front ^ 1 : 0);
            compute(frame, TAB(b), b);
            tab_f[b] = frame;
            ready_buf = b; ready = 1;
        }
    }
}

/* LANTERNE TLCS: fill.asm (in RAM) writes the entries of frame f into table d (buffer b). */
static void compute(u16 f, u16 *d, u16 b)
{
    u16 r;
    R32(0x6020) = (u32)d;
    R8(0x6027) = 1;                                    /* bottom band open (HUD) */
    R8(0x6024) = PX[f & 255]; R8(0x6025) = PY[f & 255];
    r = FLK[f & 255];
    R8(0x6026) = (u8)r;
    R32(0x6028) = (u32)(HW + OFS[r]);
    R8(0x6034) = (u8)rng_lo[b]; R8(0x6035) = (u8)rng_hi[b];
    ((void (*)(void))RAM_FILL)();
    rng_lo[b] = R8(0x6034); rng_hi[b] = R8(0x6035);
}

static void clear_tables(void)
{
    u16 k;
    for (k = 0; k < 304; k += 2) { tab0[k] = 0; tab0[k + 1] = 0x9800; tab1[k] = 0; tab1[k + 1] = 0x9800; }
    rng_lo[0] = 1; rng_hi[0] = 0; rng_lo[1] = 1; rng_hi[1] = 0;
}

static void __interrupt vblank(void)
{
    u16 idle;
    R8(0x6F) = 0x4E;
    ++frame;
    if (frame > 4 && win_left() > left_max) left_max = win_left();
    if (mode == 2) {
        /* the table shown by THIS frame = the one the Z80 finished during the last frame */
        shown_f = z_f;                                 /* parameters given one VBlank ago */
        R32(0x6000) = R8(Z_READY) ? 0x7B80UL : 0x7900UL;
        win_arm();
        z_f = frame;
        R8(Z_CX) = PX[frame & 255]; R8(Z_CY) = PY[frame & 255]; R8(Z_R) = FLK[frame & 255];
        R8(Z_EFFECT) = 1;
    } else {
        R8(Z_EFFECT) = 0;
        if (ready) { front = ready_buf; have_front = 1; ready = 0; }
        if (mode == 1 && have_front) {
            shown_f = tab_f[front];
            R32(0x6000) = (u32)TAB(front);
            win_arm();
        } else {
            win_stop();
            R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
        }
    }
    R8(Z_TICK) = (u8)frame;                            /* the Z80 starts: music frame, next table */
    feed(FEED_MAX);
    idle = R16(Z_IDLE);
    idle_last = idle;
    if (t > 64 && idle < idle_min) idle_min = idle;
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) {
            if (mode == 0) free_ref = spins_last;
            else if (mode == 1) free_tlcs = spins_last;
            else free_z80 = spins_last;
        }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) { num(17 * 32 + 15, spins_last, 5); num(18 * 32 + 15, idle_last, 5); }
}

/* Copy up to max next bytes of the song into the music ring, never past RD - 1. */
static void feed(u16 max)
{
    u8 rd, room;
    u16 n;
    rd = R8(Z_RD);
    room = (u8)(rd - wr - 1);
    n = 0;
    while (room && n < max) {
        R8(Z_RING + wr) = SONG[pos];
        ++wr; --room; ++n;
        if (++pos >= SONG_LEN) pos = SONG_LOOP;
    }
    R8(Z_WR) = wr;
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
    text(17 * 32, mode == 0 ? "SANS MASQUE CPU" : mode == 1 ? "CALCUL TLCS CPU" : "CALCUL Z80  CPU");
    text(18 * 32, "MUSIQUE Z80 Z80");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; put(cell, c == ' ' ? 0 : (u16)(c + FONT_BASE - 32)); ++cell; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { put(--cell, (u16)('0' + v % 10 + FONT_BASE - 32)); v /= 10; }
}
