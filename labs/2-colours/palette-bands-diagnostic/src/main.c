/* BANDES_LIGNE - R&D 21/12/2026. DIAGNOSTIC of a console-only defect: in ../../2-colours/palette-bands-scrolling
 * On the console a line is visible between the bands (BANDES, DUO), none without bands (2PLANS), and nothing
 * wrong in ../../2-colours/palette-bands-vertical. Main difference: one backdrop per band poured by micro-DMA there,
 * a single backdrop here. Same stage, four modes, 8 s each, A = next:
 *   A FIXE     bands on SCR2 + SCR1 over it, ONE backdrop, no DMA          (mode 1)
 *   B LABO 08  the DUO of bandes_defilement: backdrop per line by DMA      (mode 2)
 *   C FIXE+3   = A but the palettes are copied 3 lines later               (mode 0)
 *   D TEMOIN   two planes, no band                                         (mode 3)
 * Line in B only: the backdrop DMA. Line in A too, moving 3 lines down in C: the writes into
 * the palettes during the display. Palette bands: idea credited to Thor (CREDITS.md). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 480
#define TEXT_FRAMES 150
#define BANDS 19
#define PAL_RAM 0x6100UL                 /* 20 x 32 words = 0x6100..0x65FF (20th = dummy) */

extern void bg_arm(void);
extern void bg_stop(void);
extern u16 bg_left(void);

volatile u16 frame, t, mode, want_mode, loaded, next_req, text_on, text_left, spins, spins_acc, spins_last;
volatile u16 isr_frame, left_max, free_std, free_bnd, free_duo, free_p2, scroll, scroll_dir;
#define BANDED(m) ((m) != 3)

static void __interrupt vblank(void);
extern void band_isr(void);                            /* bands.asm, ldirw */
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
    mode = 1; want_mode = 1;
    load_mode(1);
    text_on = 1; text_left = TEXT_FRAMES;
    /* Timer0: HBlank pin (T0CLK 00), TREG0 = 1 -> INTT0 every line, taken by the DMA only.
     * Timer1: Timer0's matches (T1CLK 00 = TO0TRG), TREG1 = 8 -> INTT1 every 8 lines, level 5. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 8;
    R8(0x73) = 0x50;                                   /* INTT1 level 5, INTT0 level 0 */
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FD8 = (u32)band_isr;           /* TI1_INT (SDK ngpc.h) */
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    R8(0x20) = 0x81;                                   /* Timer0 runs */
    /* Timer1 starts DURING LINE 1 (after its pulse): it then counts the pulses of lines
     * 2..9 and interrupts at the pulse of line 9, 17, ... 145, then 1 of the next frame.
     * Pulse 8k+1, not 8k: the write into the half of band k-1 must come AFTER its last
     * line 8k-1 is drawn. At pulse 8k the emulator has not drawn line 8k-1 yet (a fast
     * copy broke every line 8k-1); one line later is safe whatever the model, and the
     * copy still has 7 lines before band k+1 is needed (line 8k+8). */
    while (R8(0x8009) != 150) R8(0x6F) = 0x4E;
    while (R8(0x8009) != 1) R8(0x6F) = 0x4E;
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R32(0x6020) = PAL_RAM + 64; R32(0x6024) = 0x8340;  /* never a wild copy before VBlank */
    R8(0x73) = 0x50;                                   /* drop the requests of the set-up */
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

/* Tiles, maps and first palettes of a mode. Bands: band 0 -> palettes 0-7 (also rewritten
 * every VBlank, from the RAM copy), band 1 -> palettes 8-15; the interrupts take it from
 * there. SCR1 is empty except in DUO. */
static const u16 __far *bg_line;
static void load_mode(u16 m)
{
    u16 i, n;
    const u16 __far *tiles, *map, *pal;
    loaded = 0;
    R8(0x73) = 0;                                      /* band interrupt OFF before any write */
    if (m == 3)      { tiles = P2_TILES; n = P2_NT; map = P2_MAP; pal = P2_PAL; }
    else if (m == 2) { tiles = DUO_TILES; n = DUO_NT; map = DUO_MAP; pal = DUO_PAL; bg_line = DUO_BG_LINE; }
    else             { tiles = BND_TILES; n = BND_NT; map = BND_MAP; pal = BND_PAL; }
    for (i = 0; i < n * 8; ++i) { R16(0xA000 + TILE_BASE * 16 + i * 2) = tiles[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
    for (i = 0; i < 19; ++i) {
        u16 c;
        for (c = 0; c < MAP_W; ++c) {
            R16(0x9800 + (i * 32 + c) * 2) = map[i * MAP_W + c];
            R16(0x9000 + (i * 32 + c) * 2) = m == 2 ? DUO_MAP1[i * MAP_W + c] : m == 3 ? P2_MAP1[i * MAP_W + c] : BND_MAP1[i * MAP_W + c];
        }
    }
    if (m == 2) { for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = DUO_PAL1[i]; }   /* SCR1, fixed */
    if (m == 3) { for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = P2_PAL1[i]; }
    if (m < 2)  { for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = BND_PAL1[i]; }
    if (BANDED(m)) { for (i = 0; i < 640; ++i) R16(PAL_RAM + i * 2) = i < 608 ? pal[i] : 0;   /* RAM: no cartridge wait */
             for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = pal[i]; }
    else   { for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = pal[i]; R16(0x83E0) = P2_BG; }
    if (R8(0x20) & 1) {                                /* phase of the copy: line 1, or line 4 in mode 0 */
        i = m == 0 ? 4 : 1;
        R8(0x20) = 0x81;                               /* Timer1 stopped and cleared */
        while (R8(0x8009) != 100) R8(0x6F) = 0x4E;
        while (R8(0x8009) != (u8)i) R8(0x6F) = 0x4E;
        R8(0x20) = 0x83;
    }
    loaded = 1;
}

static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(0x8034) = (u8)scroll;                           /* SCR2 horizontal scroll, ping-pong */
    R8(0x8032) = (u8)scroll;                           /* SCR1 follows (DUO: one picture) */
    if (scroll_dir) { if (--scroll == 0) scroll_dir = 0; }
    else            { if (++scroll >= 256 - 160) scroll_dir = 1; }
    if (mode == 2 && bg_left() > left_max) left_max = bg_left();
    isr_frame = (u16)((R32(0x6020) - (PAL_RAM + 64)) >> 6);   /* bands copied last frame */
    R32(0x6020) = PAL_RAM + 64;                        /* band 1 first (line 1's interrupt) */
    R32(0x6024) = 0x8340;                              /* ... into palettes 8-15 */
    if (frame == 4) { R8(0x6028) = 0; left_max = 0; }
    if (BANDED(mode) && loaded) {
        for (i = 0; i < 32; ++i) R16(0x8300 + i * 2) = R16(PAL_RAM + i * 2);   /* band 0 */
        if (mode == 2) { R32(0x6000) = (u32)bg_line; bg_arm(); }
        else { bg_stop(); R16(0x83E0) = FIX_BG; R8(0x73) = 0x50; }                                      /* INTT1 on (level 5), stale flags dropped */
    } else {
        bg_stop();
        R8(0x73) = 0;                                  /* standard: NO interrupt at all (fair) */
        R16(0x83E0) = P2_BG;
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 60) { if (mode == 3) free_p2 = spins_last; else if (mode == 2) free_duo = spins_last;
                      else if (mode) free_bnd = spins_last; else free_std = spins_last; }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == 1 ? 2 : mode == 2 ? 0 : mode == 0 ? 3 : 1); }
    if (text_left && --text_left == 0) show_text();
    if (text_on && text_left && (frame & 7) == 0) {
        num(17 * 32 + 14, spins_last, 5);
        num(18 * 32 + 17, isr_frame, 3);
    }
}

/* The text lives in SPRITES 0..39 (rows 17-18, 20 columns): SCR1 holds the picture in DUO.
 * A "cell" is still row * 32 + column. Sprite: byte 0 = tile low 8 bits, byte 1 = PR.C 11
 * (in front, bits 4-3) + tile bit 8 (C.C, bit 0), then x, y; sprite palette 0. */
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
    text(17 * 32, mode == 3 ? "D TEMOIN  CPU" : mode == 2 ? "B LABO 08 CPU" : mode ? "A FIXE    CPU" : "C FIXE+3  CPU");
    text(18 * 32, mode == 3 ? "SANS BANDES   INT" : mode == 2 ? "FOND PAR LIGNE INT" : mode ? "FOND UNIQUE   INT" : "COPIE +3 LIGN INT");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; put(cell, c == ' ' ? 0 : (u16)(c + FONT_BASE - 32)); ++cell; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        put(cell + digits, (u16)(FONT_BASE + 16 + v % 10));
        v = (u16)(v / 10);
    }
}
