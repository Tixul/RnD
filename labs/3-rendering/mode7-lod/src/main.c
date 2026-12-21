/* MODE7_LOD - R&D 20/12/2026. MODE7_COURSE + a level of detail per floor row: the JL far rows
 * (in the fog) are drawn in 4x2 blocks by m7.asm (threshold 0x601C, LOD texture 0x6018).
 * Five modes, 8 s each (A: next mode), fog and music always on:
 *   0 FIGE       no new image (reference of free CPU)
 *   1 PLEIN 30   30 I/S, every row in 2x2 blocks (JL = 0, = MODE7_COURSE)
 *   2 LOD16 30   30 I/S, the 16 far rows in 4x2 blocks
 *   3 LOD24 30   30 I/S, the 24 far rows in 4x2 blocks
 *   4 LOD16 MAX  as fast as possible, JL = 16
 * Former header (MODE7_COURSE - R&D 20/12/2026). Three proven labs combined into a racing-game mock-up:
 *   floor   = ../../3-rendering/mode7-floor (m7.asm in RAM 0x5800, double buffer, 160 tiles copied in VBlank);
 *   depth   = ../../1-per-line/two-dma-colours (2 micro-DMA channels per line): channel 0 fades the floor colours
 *             1-2 into the fog with distance, channel 1 pours the BACKDROP (sky gradient above the
 *             horizon, fading light grass below; sky tiles are transparent);
 *   music   = ../../5-z80/z80-music-player on the Z80 (ring fed in VBlank).
 * A kart (4 sprites) on top. Four modes, 8 s each (A: next mode):
 *   0 FIGE        no new image (reference of free CPU), fog on;
 *   1 30 I/S      a new image every 2 frames, fog on;
 *   2 MAX         a new image as soon as a buffer is free, fog on;
 *   3 SANS BRUME  30 I/S with flat colour tables (same DMA work, to compare the look).
 * Fixed RAM: 0x6000..0x6029 (m7.asm), 0x6040..0x6053 (dma2.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 480
#define NMODES 5
#define RAM_M7 0x5800UL
#define FLOOR_VRAM (0xA000UL + FLOOR_BASE * 16)
#define FEED_MAX 64
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03

extern void m7_draw(void);
extern void m7_end(void);
extern void vcopy(void);
extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, t, mode, want_mode, next_req, pos, underruns, left_max;
volatile u16 spins, spins_acc, spins_last, free_m[5], images, images_s, late, m7_size;
volatile u16 need, busy, n, shown_a, shown_u, shown_v, shown_count, last_req;
volatile u16 ready[2], made_a[2], made_u[2], made_v[2], made_l[2], shown_l, wbuf, rbuf;
static const u8 JL[NMODES] = {16, 0, 16, 24, 16};
volatile u8 wr;
u8 fbuf0[NTILES * 16], fbuf1[NTILES * 16];
#define FBUF(b) ((b) ? fbuf1 : fbuf0)

static void __interrupt vblank(void);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void feed(u16 max);

static void draw(u16 k, u8 *dst, u16 jl)
{
    R16(0x601C) = (u16)(32 - jl);   /* not 0x6014: inside the long at 0x6012 */
    R32(0x6018) = TEX4_ADDR;
    R16(0x6000) = PATH_U[k]; R16(0x6002) = PATH_V[k];
    R32(0x6004) = (u32)dst;
    R32(0x6008) = TEX_ADDR;
    R32(0x600C) = ROWS_ADDR + ((u32)PATH_A[k] << 8);     /* no u32 multiply (C9H_mullu) */
    ((void (*)(void))RAM_M7)();
}

void main(void)
{
    u16 i, r, c, f0;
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
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 24; ++i) R16(0xA000 + 16 + i * 2) = SKY[i];             /* tiles 1..3 */
    for (i = 0; i < 32; ++i) R16(0xA000 + KART_BASE * 16 + i * 2) = KART[i];  /* tiles 8..11 */
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < NTILES * 8; ++i) R16(FLOOR_VRAM + i * 2) = 0;
    for (r = 0; r < 8; ++r)                            /* floor: plane 1, rows 11..18 */
        for (c = 0; c < 20; ++c) R16(0x9000 + ((11 + r) * 32 + c) * 2) = (u16)(FLOOR_BASE + r * 20 + c);
    for (c = 0; c < 32; ++c) {                         /* mountains: plane 2, rows 9..10 */
        R16(0x9800 + (9 * 32 + c) * 2) = (u16)((c % 4) == 1 ? 1 : (c % 4) == 2 ? 2 : 0);
        R16(0x9800 + (10 * 32 + c) * 2) = 3;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = FOG0[0]; R16(0x8284) = FOG0[1]; R16(0x8286) = 0xFFF;  /* plane 1 pal 0: floor */
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x000;                        /* plane 1 pal 1: text */
    R16(0x8304) = 0x845; R16(0x8306) = 0xCBB;                        /* plane 2 pal 0: mountains */
    R16(0x8202) = 0x22E; R16(0x8204) = 0x222; R16(0x8206) = 0x0EE;   /* sprite pal 0: kart */
    R16(0x83E0) = FOG1[0];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 4; ++i) {                          /* the kart: 16x16, bottom centre */
        R8(0x8800 + i * 4) = (u8)(KART_BASE + i);
        R8(0x8801 + i * 4) = 0x18;
        R8(0x8802 + i * 4) = (u8)(72 + (i & 1) * 8);
        R8(0x8803 + i * 4) = (u8)(124 + (i >> 1) * 8);
    }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {   /* hot RAM: m7.asm is position-independent */
        const u8 __far *src;
        src = (const u8 __far *)m7_draw;
        m7_size = (u16)((u32)m7_end - (u32)m7_draw);
        for (i = 0; i < m7_size; ++i) R8(RAM_M7 + i) = src[i];
    }
    n = 0;
    draw(0, fbuf0, JL[0]);
    shown_l = JL[0];
    R32(0x6020) = (u32)fbuf0; R32(0x6024) = FLOOR_VRAM; R16(0x6028) = NTILES * 8;
    vcopy();
    shown_a = PATH_A[0]; shown_u = PATH_U[0]; shown_v = PATH_V[0]; R8(0x8034) = (u8)shown_a;
    wbuf = 0; rbuf = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0;
    show_text();
    /* Timer0 counts the H-blank pin (T0CLK = 00); Timer1 counts Timer0's matches
     * (T1CLK = 00 = TO0TRG). TREG0 = TREG1 = 1: INTT0 and INTT1 on every line, level 0:
     * only the micro-DMA takes them. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        previous = keys;
        if (need) {                                    /* the next image (one step along the path) */
            u16 b;
            need = 0; busy = 1;
            b = wbuf;
            n = (u16)(n + 1 >= NPATH ? 0 : n + 1);
            made_l[b] = JL[mode];
            draw(n, FBUF(b), made_l[b]);
            made_a[b] = PATH_A[n]; made_u[b] = PATH_U[n]; made_v[b] = PATH_V[n];
            ready[b] = 1; wbuf = (u16)(b ^ 1); busy = 0;
            if (mode == 4 && !ready[wbuf]) need = 1;   /* MAX: chain at once if a buffer is free */
            continue;
        }
        f0 = frame;
        while (frame == f0 && !need) ++spins;          /* free CPU, counted */
    }
}

static void __interrupt vblank(void)
{
    u16 l0, l1;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                            /* the Z80's clock first */
    l0 = dma2_left0(); l1 = dma2_left1();
    if (frame > 2 && l0 > left_max) left_max = l0;
    if (frame > 2 && l1 > left_max) left_max = l1;
    R32(0x6040) = (u32)FOG0; R32(0x6044) = (u32)FOG1;
    dma2_arm();                                        /* before line 198: entry 0 lands there */
    if (ready[rbuf]) {                                 /* 2560 bytes into character RAM, in order */
        R32(0x6020) = (u32)FBUF(rbuf); R32(0x6024) = FLOOR_VRAM; R16(0x6028) = NTILES * 8;
        vcopy();
        shown_a = made_a[rbuf]; shown_u = made_u[rbuf]; shown_v = made_v[rbuf]; shown_l = made_l[rbuf]; ++shown_count;
        R8(0x8034) = (u8)shown_a;                      /* the mountains turn with the heading */
        ready[rbuf] = 0; rbuf ^= 1; ++images;
    } else if (mode >= 1 && mode <= 3 && t > 8 && (u16)(frame - last_req) > 2) ++late;
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    if (want_mode != mode) { mode = want_mode; show_text(); }
    if (!busy && !need && !ready[wbuf]) {              /* a free buffer: start the next image */
        if (mode == 4) need = 1;
        else if (mode != 0 && (u16)(frame - last_req) >= 2) { need = 1; last_req = frame; }
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) free_m[mode] = spins_last;
    }
    if (t % 60 == 0) { images_s = images; images = 0; }   /* images in the last second */
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) { num(0 * 32 + 15, spins_last, 5); num(1 * 32 + 15, images_s, 2); }
}

static void show_text(void)
{
    text(0 * 32, mode == 0 ? "FIGE      " : mode == 1 ? "PLEIN 30  " : mode == 2 ? "LOD16 30  " :
                 mode == 3 ? "LOD24 30  " : "LOD16 MAX ");
    text(1 * 32, "MODE 7 LOD");
    text(0 * 32 + 11, "CPU");
    text(1 * 32 + 11, "I/S");
}

static void feed(u16 max)
{
    u8 rd, room;
    u16 k;
    rd = R8(Z_RD);
    room = (u8)(rd - wr - 1);
    k = 0;
    while (room && k < max) {
        R8(Z_RING + wr) = SONG[pos];
        ++wr; --room; ++k;
        if (++pos >= SONG_LEN) pos = SONG_LOOP;
    }
    R8(Z_WR) = wr;
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) {
        c = (u16)(u8)*s++;
        R16(0x9000 + cell * 2) = (u16)((c == ' ' ? FONT_BASE : c + FONT_BASE - 32) | (1 << 9));
        ++cell;
    }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9000 + (--cell) * 2) = (u16)(('0' + v % 10 + FONT_BASE - 32) | (1 << 9)); v /= 10; }
}
