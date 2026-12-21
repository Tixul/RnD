/* BANDES_VERTICALES - R&D 20/12/2026. The palette bands of ../../2-colours/palette-bands (8 palettes per
 * row of tiles, double-buffered by row parity, an interrupt every 8 lines copies the next
 * row's palettes; idea credited to Thor, see CREDITS.md) on a picture that
 * scrolls VERTICALLY, pixel by pixel (160x256 = the whole map height, 0x8035 back and forth
 * over 0..104). A vertical scroll MOVES the tile rows on screen: with s = scroll, picture row
 * r0 = s >> 3 is at the top, cut by f = s & 7 lines, and row boundaries fall on lines 8k - f.
 * So the band interrupts must move with them. Every VBlank:
 *   - Timer1 is restarted with TREG1 = 11 - f (it counts the HBlank pulses 198, 0, 1, ...):
 *     first interrupt at the pulse of line 9 - f, one line after row r0 ended (same "+1"
 *     rule as bandes_palettes); the interrupt puts TREG1 back to 8 (bands.asm);
 *   - rows r0 and r0 + 1 are loaded into their halves (palettes 0-7 / 8-15 by parity),
 *     the interrupt source points at row r0 + 2, its destination at r0's half;
 *   - ONE backdrop colour for the picture: line 151 has no HBlank pulse, so a per-line
 *     backdrop (DMA, as in bandes_palettes) cannot follow a row that starts on line 151
 *     (s & 7 = 1). Price measured by the converter: 0.07 dB. DMA channel 0 stays FREE.
 * Two modes, 5 s each: STANDARD (16 palettes, same scroll, no interrupt) / BANDES.
 * A: other mode. B: text on/off (text in sprites). Fixed RAM: 0x6020..0x603B (bands.asm); 0x4C00..0x543F: the bands' palettes copied from the cartridge (33 rows). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 300
#define TEXT_FRAMES 150
#define PAL_RAM 0x4C00UL                 /* 33 rows x 32 words */
#define SCROLL_MAX 104                   /* 256 - 152 */

extern void band_isr(void);
extern void vb_rows(void);

volatile u16 frame, t, mode, want_mode, loaded, next_req, text_on, text_left, spins, spins_acc, spins_last;
volatile u16 armed, isr_frame, isr_min, isr_max, left_max, free_std, free_bnd, scroll, scroll_dir, shown_scroll;

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void load_mode(u16 m);
static void show_text(void);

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
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 1; want_mode = 1; isr_min = 99;
    load_mode(1);
    text_on = 1; text_left = TEXT_FRAMES;
    /* Timer0: HBlank pin (T0CLK 00), TREG0 = 1 -> INTT0 every line, taken by the DMA only.
     * Timer1: Timer0's matches (T1CLK 00), restarted every VBlank with its phase (vblank). */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 8;
    R8(0x73) = 0;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FD8 = (u32)band_isr;           /* TI1_INT (SDK ngpc.h) */
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    R8(0x20) = 0x81;                                   /* Timer0 runs; Timer1: VBlank */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R32(0x6020) = PAL_RAM + 128; R32(0x6024) = 0x8300; /* never a wild copy before VBlank */
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        if ((keys & 0x20) && !(previous & 0x20)) { text_on ^= 1; text_left = 0; show_text(); }
        previous = keys;
        if (want_mode != mode) {                       /* heavy load in the main loop */
            mode = want_mode;
            load_mode(mode);
            text_left = TEXT_FRAMES;
            show_text();
        }
        ++spins;
    }
}

/* Tiles, map (20 x 32: the whole map height) and palettes of a mode. */
static void load_mode(u16 m)
{
    u16 i, n;
    const u16 __far *tiles, *map;
    loaded = 0; armed = 0;
    R8(0x73) = 0;                                      /* band interrupt OFF before any write */
    if (m == 1) { tiles = BND_TILES; n = BND_NT; map = BND_MAP; }
    else        { tiles = STD_TILES; n = STD_NT; map = STD_MAP; }
    for (i = 0; i < n * 8; ++i) { R16(0xA000 + TILE_BASE * 16 + i * 2) = tiles[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
    for (i = 0; i < 32; ++i) {
        u16 c;
        for (c = 0; c < 20; ++c) R16(0x9800 + (i * 32 + c) * 2) = map[i * 20 + c];
    }
    if (m == 1) { for (i = 0; i < 33 * 32; ++i) R16(PAL_RAM + i * 2) = BND_PAL[i];   /* RAM: no cartridge wait */
                  R16(0x83E0) = BND_BG; }
    else { for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = STD_PAL[i]; R16(0x83E0) = STD_BG; }
    loaded = 1;
}

static void __interrupt vblank(void)
{
    u16 r0, f, s;
    u32 src;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(0x20) = 0x81;                                   /* Timer1 stopped (and cleared) */
    if (armed) {                                       /* the frame that just ended was armed */
        isr_frame = (u16)((R32(0x6020) - (PAL_RAM + (shown_scroll >> 3) * 64 + 128)) >> 6);
        if (isr_frame < isr_min) isr_min = isr_frame;
        if (isr_frame > isr_max) isr_max = isr_frame;
    }
    s = scroll; shown_scroll = s;
    R8(0x8035) = (u8)s;                                /* SCR2 vertical scroll, from the next line */
    if (scroll_dir) { if (--scroll == 0) scroll_dir = 0; }
    else            { if (++scroll >= SCROLL_MAX) scroll_dir = 1; }
    if (frame == 4) R8(0x6028) = 0;
    if (mode == 1 && loaded) {
        r0 = (u16)(s >> 3); f = (u16)(s & 7);
        src = PAL_RAM + r0 * 64;
        R32(0x6030) = src;
        R32(0x6034) = r0 & 1 ? 0x8340 : 0x8300;
        R32(0x6038) = r0 & 1 ? 0x8300 : 0x8340;
        vb_rows();                                     /* rows r0, r0 + 1 (ldirw) */
        R32(0x6020) = src + 128;                       /* row r0 + 2 ... */
        R32(0x6024) = r0 & 1 ? 0x8340 : 0x8300;        /* ... into row r0's half */
        R8(0x23) = (u8)(11 - f);                       /* first interrupt: pulse of line 9 - f */
        R8(0x6029) = (u8)((9 - f) & 7);                /* bench: line & 7 of the first interrupt */
        R8(0x73) = 0x50;                               /* INTT1 level 5, flags dropped (constant) */
        R8(0x20) = 0x83;                               /* Timer1 runs */
        armed = 1;
    } else {
        armed = 0;
        R8(0x73) = 0;                                  /* standard: NO interrupt at all (fair) */
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 60) { if (mode) free_bnd = spins_last; else free_std = spins_last; }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(1 - mode); }
    if (text_left && --text_left == 0) show_text();
    if (text_on && text_left && (frame & 7) == 0) num(17 * 32 + 14, spins_last, 5);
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
    if (!text_on || !text_left) return;
    text(17 * 32, mode ? "BANDES    CPU" : "STANDARD  CPU");
    text(18 * 32, mode ? "DEFILEMENT VERTICAL" : "16 PALETTES");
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
