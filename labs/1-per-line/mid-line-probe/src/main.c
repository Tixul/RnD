/* mid-line-probe. CONSOLE PROBE: when does the K2GE read its registers?
 * 5 bands of 24 lines (lines 24..143), each probes one register written in the MIDDLE of a line:
 *   1 FOND     backdrop colour 0x83E0 (planes transparent)      A dark blue, B yellow
 *   2 PALETTE  plane 2 palette 1 colour 1 (0x830A), solid tiles A red, B cyan
 *   3 DEFIL    plane 2 scroll X (0x8034), 4-pixel stripes       A 0, B 4 (stripes swap)
 *   4 PRIO     planes priority (0x8030), plane 1 green, 2 magenta A green front, B magenta
 *   5 FEN      window width (0x8004)                            A 160, B 80 (right half orange)
 * In each band the write of B moves along the line: line k of the band waits k x step loops
 * after the line change (0 .. 95 % of a line). K = loops in one line, measured at boot (code
 * copied to RAM: no cartridge wait states).
 * The emulator draws line by line (each line all A or all B); only the console can show a
 * diagonal. Hold A: measure K again. No music (cleanest timing). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FONT_BASE 448
#define NB 5
#define NLINES 22

extern void probe(void);
extern void calib(void);
extern void probe_end(void);
#define CODE_MAX 256
u8 pcode[CODE_MAX];                                   /* probe + calib copied to RAM: no cartridge wait */
#define PROBE() ((void (*)(void))pcode)()
#define CALIB() ((void (*)(void))(pcode + ((u32)calib - (u32)probe)))()

u16 bands[NB * 8];
volatile u16 cal_n;
volatile u8 cal_out;
volatile u16 frame, kloops, step;

static void __interrupt vblank(void);
static void text(u16 row, u16 col, const char *s);
static void measure_k(void);

void main(void)
{
    u16 i, j, w;
    u8 k, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* Z80 stopped, PSG silent */
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;               /* tile 0 empty */
    for (i = 0; i < 8; ++i) R16(0xA010 + i * 2) = 0x5555;          /* tile 1 solid colour 1 */
    for (i = 0; i < 8; ++i) R16(0xA020 + i * 2) = 0xAAFF;          /* tile 2: 4 px colour 2, 4 px colour 3 */
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    R8(0x6F) = 0x4E;
    for (j = 0; j < 20; ++j) {
        for (i = 6; i < 9; ++i) R16(0x9800 + (i * 32 + j) * 2) = 1 | (1 << 9);    /* 2 PALETTE */
        for (i = 9; i < 12; ++i) R16(0x9800 + (i * 32 + j) * 2) = 2 | (2 << 9);   /* 3 DEFIL */
        for (i = 12; i < 15; ++i) {                                                /* 4 PRIO */
            R16(0x9800 + (i * 32 + j) * 2) = 1 | (3 << 9);
            R16(0x9000 + (i * 32 + j) * 2) = 1 | (1 << 9);
        }
        for (i = 15; i < 18; ++i) R16(0x9800 + (i * 32 + j) * 2) = 2 | (2 << 9);  /* 5 FEN */
    }
    R16(0x8282) = 0xFFF;                               /* plane 1 pal 0: text */
    R16(0x828A) = 0x0F0;                               /* plane 1 pal 1: green */
    R16(0x830A) = 0x00F;                               /* plane 2 pal 1: red (band 2) */
    R16(0x8314) = 0x000; R16(0x8316) = 0xFFF;          /* plane 2 pal 2: stripes */
    R16(0x831A) = 0xF0F;                               /* plane 2 pal 3: magenta */
    R16(0x83E0) = 0x400;                               /* backdrop: dark blue */
    R16(0x83F0) = 0x08F;                               /* outside the window: orange */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    text(0, 0, "SONDE MI-LIGNE");
    text(1, 0, "1 FOND   2 PALETTE");
    text(2, 0, "3 DEFIL 4 PRIO 5 FEN");
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    w = (u16)(R8(0x8031) << 8);
    {
        static const u16 __far TAB[NB * 3] = {
            0x83E0, 0x0400, 0x00FF,
            0x830A, 0x000F, 0x0FF0,
            0x8034, 0x0000, 0x0004,
            0x8030, 0x0000, 0x0080,
            0x8004, 0x98A0, 0x9850 };
        for (i = 0; i < NB; ++i) {
            bands[i * 8 + 0] = TAB[i * 3];
            bands[i * 8 + 1] = TAB[i * 3 + 1] | (i == 3 ? w : 0);
            bands[i * 8 + 2] = TAB[i * 3 + 2] | (i == 3 ? w : 0);
            bands[i * 8 + 3] = 24 + i * 24;
            bands[i * 8 + 4] = NLINES;
        }
    }
    {
        const u8 __far *c;
        c = (const u8 __far *)probe;
        j = (u16)((u32)probe_end - (u32)probe);
        if (j > CODE_MAX) for (;;) ;
        for (i = 0; i < j; ++i) pcode[i] = c[i];
    }
    measure_k();
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        PROBE();                                       /* lines 23..143, then back here */
        k = R8(0x6F82);
        if ((k & 0x10) && !(previous & 0x10)) {
            __asm(" db 0x06, 0x07");                   /* di: measure without the VBlank */
            measure_k();
            __asm(" db 0x06, 0x00");
        }
        previous = k;
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
    }
}

/* K = smallest delay (loops) after which the line has changed: one line. 3 tries, smallest. */
static void measure_k(void)
{
    u16 n, t, best, i;
    char s[8];
    best = 0xFFFF;
    for (t = 0; t < 3; ++t) {
        for (n = 0; n < 2000; ++n) {
            R8(0x6F) = 0x4E;
            cal_n = n; CALIB();
            if (cal_out) break;
        }
        if (n < best) best = n;
    }
    kloops = best;
    step = (u16)(((best - 1) << 8) / (NLINES - 1));   /* 8.8: last line waits K - 1 loops */
    if (step == 0) step = 1;
    for (i = 0; i < NB; ++i) bands[i * 8 + 5] = step;
    s[0] = 'K'; s[1] = '=';
    s[2] = (char)('0' + best / 1000 % 10); s[3] = (char)('0' + best / 100 % 10);
    s[4] = (char)('0' + best / 10 % 10); s[5] = (char)('0' + best % 10); s[6] = 0;
    text(0, 14, s);
}

static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame;
}

static void text(u16 row, u16 col, const char *s)
{
    while (*s) {
        R16(0x9000 + (row * 32 + col) * 2) = (u16)(FONT_BASE - 32 + (u8)*s);
        ++s; ++col;
    }
}
