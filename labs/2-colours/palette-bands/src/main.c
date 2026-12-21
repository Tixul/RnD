/* BANDES_PALETTES - R&D 19/12/2026. A picture with ~3x more colours, IN GAME.
 * Idea credited to Thor (HiColor, Bomberman NGPC): palettes renewed every band of 8 lines,
 * double-buffered by tile-row parity (see CREDITS.md). Our version:
 *   - an INTERRUPT every 8 lines (Timer1 counts Timer0's matches, Timer0 counts the HBlank
 *     pin, TREG1 = 8) rewrites the 8 palettes of the NEXT band: a few hundred cycles per band,
 *     the game keeps the rest of the CPU (Thor's routine owns the whole frame);
 *   - the backdrop colour of each band is poured per line by micro-DMA channel 0 (INTT0).
 * The 152 lines are 19 x 8 HBlank pulses: Timer1 is started ONCE, during line 1, and keeps
 * its phase forever (interrupts at the pulses of lines 1, 9, ..., 145).
 * Two modes, 5 s each, in a loop: STANDARD (16 palettes, whole screen) / BANDES.
 * A: other mode. B: hide / show the text. Fixed RAM: 0x6000..0x6011, 0x6020..0x6028
 * (bands.asm), 0x6100..0x65FF (palettes of the bands, copied from the cartridge). */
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
#define BANDS 19
#define PAL_RAM 0x6100UL                 /* 20 x 32 words = 0x6100..0x65FF (20th = dummy) */

extern void bg_arm(void);
extern void bg_stop(void);
extern u16 bg_left(void);

volatile u16 frame, t, mode, want_mode, loaded, next_req, text_on, text_left, spins, spins_acc, spins_last;
volatile u16 isr_frame, left_max, free_std, free_bnd;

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
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x000;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; }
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

/* Tiles, map and first palettes of a mode. Bands: band 0 -> palettes 0-7 (also rewritten
 * every VBlank), band 1 -> palettes 8-15; the interrupts take it from there. */
static void load_mode(u16 m)
{
    u16 i, n;
    const u16 __far *tiles;
    loaded = 0;
    R8(0x73) = 0;                                      /* band interrupt OFF before any write */
    if (m) { tiles = BND_TILES; n = BND_NT; } else { tiles = STD_TILES; n = STD_NT; }
    for (i = 0; i < n * 8; ++i) { R16(0xA000 + TILE_BASE * 16 + i * 2) = tiles[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
    for (i = 0; i < 19; ++i) {
        u16 c;
        for (c = 0; c < 20; ++c) R16(0x9800 + (i * 32 + c) * 2) = m ? BND_MAP[i * 20 + c] : STD_MAP[i * 20 + c];
    }
    if (m) { for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = BND_PAL[i];
             for (i = 0; i < 640; ++i) R16(PAL_RAM + i * 2) = i < 608 ? BND_PAL[i] : 0; }   /* RAM: no cartridge wait */
    else   { for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = STD_PAL[i]; R16(0x83E0) = STD_BG; }
    loaded = 1;
}

static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame;
    if (mode && bg_left() > left_max) left_max = bg_left();
    isr_frame = (u16)((R32(0x6020) - (PAL_RAM + 64)) >> 6);   /* bands copied last frame */
    R32(0x6020) = PAL_RAM + 64;                        /* band 1 first (line 1's interrupt) */
    R32(0x6024) = 0x8340;                              /* ... into palettes 8-15 */
    if (frame == 4) { R8(0x6028) = 0; left_max = 0; }
    if (mode && loaded) {
        for (i = 0; i < 32; ++i) R16(0x8300 + i * 2) = BND_PAL[i];   /* band 0, palettes 0-7 */
        R32(0x6000) = (u32)BND_BG_LINE;
        bg_arm();                                      /* INTT1 on (level 5), stale flags dropped */
    } else {
        bg_stop();
        R8(0x73) = 0;                                  /* standard: NO interrupt at all (fair) */
        R16(0x83E0) = STD_BG;
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 60) { if (mode) free_bnd = spins_last; else free_std = spins_last; }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)!mode; }
    if (text_left && --text_left == 0) show_text();
    if (text_on && text_left && (frame & 7) == 0) {
        num(17 * 32 + 14, spins_last, 5);
        num(18 * 32 + 17, isr_frame, 3);
    }
}

static void show_text(void)
{
    u16 c;
    for (c = 0; c < 20; ++c) { R16(0x9000 + (17 * 32 + c) * 2) = 0; R16(0x9000 + (18 * 32 + c) * 2) = 0; }
    if (!text_on || !text_left) return;
    text(17 * 32, mode ? "BANDES    CPU" : "STANDARD  CPU");
    text(18 * 32, mode ? "8PAL/8LIGNES  INT" : "16 PALETTES   INT");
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
