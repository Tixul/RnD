/* FONDU_TEMPOREL - R&D 20/12/2026. Calibration ROM for the TIME axis: does the NGPC Color
 * screen blend two frames shown in turn, and from which colour gap does it flicker?
 * Three test screens, 5 s each, in a loop (A: next, B: text on/off):
 *   AMPLITUDE  squares alternating between two colours every frame, gaps 1, 2, 4, 8 steps,
 *              grey / red / blue rows; the two static colours framed left and right;
 *   DEGRADE    grey ramp, 16 static levels (top) against 31 levels (bottom, every second
 *              level = two neighbours shown in turn);
 *   PLANS      SCR1 and SCR2 of different colours, the front plane swapped (0x8030 bit 7):
 *              top half every frame, bottom half line by line in opposition (micro-DMA ch0
 *              on HBlank, 152-byte table per frame, prio.asm).
 * Every frame the VBlank flips the phase and rewrites the palettes of that phase.
 * The text is in sprites (both planes are used). Fixed RAM: 0x6000..0x6011 (prio.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 300
#define CELLS (19 * 20)

extern void prio_arm(void);
extern void prio_stop(void);
extern u16 prio_left(void);

volatile u16 frame, t, mode, want_mode, loaded, next_req, text_on, phase, left_max;

static void __interrupt vblank(void);
static void load_mode(u16 m);
static void show_text(void);
static void text(u16 cell, const char __far *s);

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* no sound in this experiment */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;   /* tile 0 stays blank */
    for (i = 0; i < NTILES * 8; ++i) R16(0xA010 + i * 2) = TILES[i];
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8202) = 0xFFF; R16(0x8204) = 0x000;          /* sprite palette 0: the text */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0;                                   /* backdrop black */
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0; text_on = 1;
    load_mode(0);
    /* Timer0: HBlank pin (T0CLK 00), TREG0 = 1 -> INTT0 every line, taken by the DMA only. */
    R8(0x24) = (u8)(R8(0x24) & 0xFC); R8(0x22) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    R8(0x20) = 0x81;                                   /* Timer0 runs */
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
            mode = want_mode;
            load_mode(mode);
        }
    }
}

static void load_mode(u16 m)
{
    u16 i, r, c;
    loaded = 0;
    for (r = 0; r < 19; ++r)
        for (c = 0; c < 20; ++c) {
            i = (u16)(m * CELLS + r * 20 + c);
            R16(0x9000 + (r * 32 + c) * 2) = MAP1[i];
            R16(0x9800 + (r * 32 + c) * 2) = MAP2[i];
        }
    show_text();
    loaded = 1;
}

static void __interrupt vblank(void)
{
    u16 i, base;
    R8(0x6F) = 0x4E;
    ++frame;
    if (prio_left() > left_max) left_max = prio_left();
    if (frame == 4) left_max = 0;
    phase ^= 1;
    if (loaded) {
        base = (u16)((mode * 2 + phase) * 64);
        for (i = 0; i < 64; ++i) {
            R16(0x8280 + i * 2) = PAL1[base + i];
            R16(0x8300 + i * 2) = PAL2[base + i];
        }
    }
    if (loaded && mode == 2) {
        R32(0x6000) = (u32)(PRIO + phase * 152);
        prio_arm();
    } else {
        prio_stop();
        R8(0x8030) = 0;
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
    if (mode == 0) { text(17 * 32, "  1    2    4    8"); text(18 * 32, "ECARTS GRIS/R/B"); }
    else if (mode == 1) { text(17 * 32, "HAUT 16 FIXES"); text(18 * 32, "BAS 31 ALTERNES"); }
    else { text(17 * 32, "HAUT  IMAGE/IMAGE"); text(18 * 32, "BAS   LIGNE/LIGNE"); }
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; put(cell, c == ' ' ? 0 : (u16)(c + FONT_BASE - 32)); ++cell; }
}
