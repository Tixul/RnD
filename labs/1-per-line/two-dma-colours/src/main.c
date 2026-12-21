/* COULEURS_2DMA - R&D 19/12/2026. Four palette colours changed on EVERY line, zero CPU:
 * two micro-DMA channels, each 4 bytes per line (see generate.py / dma2.asm).
 * 3 modes of 4 s in a loop: fixed palettes / 1 channel (2 colours per line) / 2 channels
 * (4 colours per line). A: next mode. B: freeze the animation (photo).
 * The Z80 plays the ultralight music all along.
 * Fixed RAM: 0x6000..0x6013 (dma2.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODES 3
#define MODE_FRAMES 240
#define FEED_MAX 64
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03

extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, t, mode, paused, next_req, phase, left0, left1, left_max, underruns, pos;
volatile u8 wr;
static const char __far *const NAMES[MODES] = {
    "PALETTES FIXES      ",
    "1 DMA: 2 COUL/LIGNE ",
    "2 DMA: 4 COUL/LIGNE "};

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void feed(u16 max);

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: ultralight music player, ring prefilled. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_LEN; ++i) R8(0x7000 + i) = Z80_PROG[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video: checker on SCR2, text on SCR1 (opaque black background). */
    for (i = 0; i < 1024; ++i) R16(0x9000 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) {
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < BG_TILES * 8; ++i) R16(0xA000 + BG_BASE * 16 + i * 2) = BG_TILE_DATA[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = BG_MAP[i];
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0x8300 + i * 2) = FIXED_PAL[i];
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x000;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; }
    R16(0x83E0) = 0x000;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    text(18 * 32, "A:MODE  B:PAUSE");
    text(17 * 32 + 6, "DMA RESTE");
    /* Timer0 counts the H-blank pin (T0CLK = 00); Timer1 counts Timer0's matches
     * (T1CLK = 00 = TO0TRG). TREG0 = TREG1 = 1: INTT0 and INTT1 on every line.
     * Both stay at level 0: only the micro-DMA takes them. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
    mode = 2;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        if ((keys & 0x20) && !(previous & 0x20)) paused ^= 1;
        previous = keys;
    }
}

static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                        /* the Z80's clock first, then its data */
    feed(FEED_MAX);
    left0 = dma2_left0(); left1 = dma2_left1();
    if (mode >= 1 && left0 > left_max) left_max = left0;
    if (mode == 2 && left1 > left_max) left_max = left1;
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    if (next_req || ++t >= MODE_FRAMES) {
        next_req = 0; t = 0;
        if (++mode >= MODES) mode = 0;
        for (i = 0; i < 8; ++i) R16(0x8300 + i * 2) = FIXED_PAL[i];
    }
    if (!paused) ++phase;
    /* Pattern A walks down, pattern B walks up: each is only a source pointer. */
    R32(0x6000) = (u32)(PAT_A + ((phase & 255) << 1));
    R32(0x6004) = (u32)(PAT_B + (((0 - phase) & 255) << 1));
    R8(0x6008) = (u8)mode;
    dma2_arm();
    if ((frame & 7) == 0) {
        text(0, NAMES[mode]);
        text(17 * 32, paused ? "PAUSE" : "     ");
        num(17 * 32 + 15, left_max, 3);
    }
}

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

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; R16(0x9000 + cell * 2) = (u16)(c + FONT_BASE - 32); ++cell; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        R16(0x9000 + (cell + digits) * 2) = (u16)(FONT_BASE + 16 + v % 10);
        v = (u16)(v / 10);
    }
}
