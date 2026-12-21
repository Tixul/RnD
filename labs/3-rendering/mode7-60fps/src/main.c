/* MODE7_FLUIDE - R&D 20/12/2026. From MODE7_LOD: the floor is drawn STRAIGHT into the back tile set
 * in character RAM (two sets of 160 tiles, A = 352..511, B = 192..351); the VBlank only rewrites
 * the 160 map entries (flip), no 2560-byte copy any more. m7.asm is generated (tools/gen_m7.py):
 * rows unrolled, word stores, 3 levels of detail (8x2 / 4x2 / 2x2). Fog DMA + Z80 music as before.
 * The camera moves along the path by the number of FRAMES elapsed (same speed at any rate).
 * Modes, 8 s each (A: next mode):
 *   0 FIGE         no new image (reference of free CPU)
 *   1 PLEIN        as fast as possible, all rows 2x2         (JL 0,  JL2 0)
 *   2 LOD16        as fast as possible, 16 far rows 4x2      (JL 16, JL2 0)
 *   3 LOD20+4      as fast as possible, 20 far rows 4x2 of which the 4 farthest 8x2
 *   4 LOD24+8      as fast as possible                       (JL 24, JL2 8)
 * A new image starts right after a flip: the rate is 60, 30 or 20 images/s, never in between.
 * cost_l[mode] = lines (of 199 per frame) from the start of an image to its end, last image. */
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
#define RAM_M7 0x5000UL
#define SET_A 352
#define SET_B 192
#define SET_ADDR(s) ((s) ? 0xA000UL + SET_B * 16 : 0xA000UL + SET_A * 16)
#define MAP_WORDS 244                                  /* map rows 11..18, cols 0..19 (+ the gaps) */
#define FEED_MAX 10                                   /* smoothed: 64 at once cost a 46-line VBlank */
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
volatile u16 spins, spins_acc, spins_last, free_m[5], images, images_s, m7_size;
volatile u16 need, busy, n, lastf, shown_a, shown_u, shown_v, shown_l, shown_l2, shown_count, front;
volatile u16 ready, made_a, made_u, made_v, made_l, made_l2, cost_l[5], cost_max[5], ips_m[5];
static const u8 JL0[NMODES] = {16, 0, 16, 20, 24};
static const u8 JL20[NMODES] = {0, 0, 0, 4, 8};
volatile u8 JL[NMODES], JL2[NMODES];   /* in RAM: the bench may sweep them */
volatile u16 isr_l, isr_max, miss[5], miss_why[8];
volatile u8 wr;
u16 mapimg[2][MAP_WORDS];

static void __interrupt vblank(void);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void feed(u16 max);

static void draw(u16 k, u16 set, u16 jl, u16 jl2)
{
    R16(0x601C) = jl; R16(0x601E) = jl2;
    R32(0x6018) = TEX4_ADDR;
    R16(0x6000) = PATH_U[k]; R16(0x6002) = PATH_V[k];
    R32(0x6004) = SET_ADDR(set);
    R32(0x6008) = TEX_ADDR;
    R32(0x600C) = ROWS_ADDR + ((u32)PATH_A[k] << 8);     /* no u32 multiply (C9H_mullu) */
    R16(0x6010) = 0; R16(0x6016) = 32;
    ((void (*)(void))RAM_M7)();
}

static void flip(u16 set)                              /* show tile set 'set': 244 map words */
{
    R32(0x6020) = set ? (u32)mapimg[1] : (u32)mapimg[0]; R32(0x6024) = 0x9000UL + 11 * 64; R16(0x6028) = MAP_WORDS;
    vcopy();
}

void main(void)
{
    u16 i, r, c;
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
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < 24; ++i) R16(0xA000 + 16 + i * 2) = SKY[i];             /* tiles 1..3 */
    for (i = 0; i < 32; ++i) R16(0xA000 + KART_BASE * 16 + i * 2) = KART[i];  /* tiles 8..11 */
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < MAP_WORDS; ++i) { mapimg[0][i] = 0; mapimg[1][i] = 0; }
    for (r = 0; r < 8; ++r)                            /* floor: plane 1, rows 11..18 */
        for (c = 0; c < 20; ++c) {
            mapimg[0][r * 32 + c] = (u16)(SET_A + r * 20 + c);
            mapimg[1][r * 32 + c] = (u16)(SET_B + r * 20 + c);
        }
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
    for (i = 0; i < NMODES; ++i) { JL[i] = JL0[i]; JL2[i] = JL20[i]; }
    n = 0;
    draw(0, 0, JL[0], JL2[0]);
    flip(0); front = 0;
    shown_a = PATH_A[0]; shown_u = PATH_U[0]; shown_v = PATH_V[0]; shown_l = JL[0]; shown_l2 = JL2[0];
    R8(0x8034) = (u8)shown_a;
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
        if (need) {                                    /* the next image, into the back set */
            u16 f0, l0, f1, l1, step, m, cost;
            need = 0; busy = 1; m = mode;
            f0 = frame; l0 = R8(0x8009); if (frame != f0) { f0 = frame; l0 = R8(0x8009); }
            step = (u16)(f0 - lastf); lastf = f0;
            if (step > 4) step = 4;
            n = (u16)(n + step); if (n >= NPATH) n = (u16)(n - NPATH);
            made_l = JL[m]; made_l2 = JL2[m];
            draw(n, (u16)(front ^ 1), made_l, made_l2);
            made_a = PATH_A[n]; made_u = PATH_U[n]; made_v = PATH_V[n];
            f1 = frame; l1 = R8(0x8009); if (frame != f1) { f1 = frame; l1 = R8(0x8009); }
            l0 = (u16)(l0 >= 152 ? l0 - 152 : l0 + 47);     /* lines since the VBlank start (frame++) */
            l1 = (u16)(l1 >= 152 ? l1 - 152 : l1 + 47);
            cost = (u16)((f1 - f0) * 199 + l1 - l0);
            cost_l[m] = cost; if (cost > cost_max[m] && t > 8) cost_max[m] = cost;
            ready = 1; busy = 0;
            continue;
        }
        {
            u16 f0;
            f0 = frame;
            while (frame == f0 && !need) ++spins;      /* free CPU, counted */
        }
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
    if (ready) {                                       /* flip: 244 map words, no tile copy */
        flip((u16)(front ^ 1)); front ^= 1;
        shown_a = made_a; shown_u = made_u; shown_v = made_v; shown_l = made_l; shown_l2 = made_l2; ++shown_count;
        R8(0x8034) = (u8)shown_a;                      /* the mountains turn with the heading */
        ready = 0; ++images;
    } else if (mode >= 2 && t > 8) { ++miss[mode]; ++miss_why[frame & 7]; }   /* no image ready: a repeated frame */
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    if (want_mode != mode) { mode = want_mode; show_text(); }
    if (mode != 0 && !busy && !need && !ready) need = 1;   /* back set free: next image now */
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) free_m[mode] = spins_last;
    }
    if (t % 60 == 0) { images_s = images; images = 0; if (t > 64) ips_m[mode] = images_s; }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) num(0 * 32 + 15, spins_last, 5);
    else if ((frame & 7) == 2) num(1 * 32 + 15, images_s, 2);
    else if ((frame & 7) == 4) num(1 * 32 + 6, cost_l[mode], 3);
    {   u16 l;
        l = R8(0x8009); l = (u16)(l >= 152 ? l - 152 : l + 47);
        isr_l = l; if (l > isr_max && t > 8) isr_max = l;
    }
}

static void show_text(void)
{
    text(0 * 32, mode == 0 ? "FIGE      " : mode == 1 ? "PLEIN     " : mode == 2 ? "LOD16     " :
                 mode == 3 ? "LOD20+4   " : "LOD24+8   ");
    text(1 * 32, "LIGNE ");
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
