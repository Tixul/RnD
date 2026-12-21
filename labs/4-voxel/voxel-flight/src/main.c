/* VOXEL_VOL - R&D 21/12/2026. Free flight over a voxel landscape (256 x 256 torus, heights + light).
 * 40 columns of 4 px, 96 lines, 32 samples per column up to 140 texels away (vox.asm, in RAM).
 * The hidden tile set (240 tiles, column-major) is drawn straight in character RAM; plane 1 holds
 * the two sets one above the other: the flip is ONE write (S1Y). Water = the transparent colour:
 * it shows the backdrop, rewritten every line by micro-DMA (sky gradient, then water gradient);
 * a second DMA channel changes the two land colours per line (distance haze).
 * Pad: left/right turn, up/down climb/dive, A faster, B slower. 5 s untouched: automatic pilot.
 * Fixed RAM: 0x4200..0x5A3F rows of thresholds, 0x5A80.. kernel, 0x6500..0x6511 its
 * parameters, 0x6540..0x6553 dma2.asm. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "data.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SET_TILE(s) ((s) ? 272 : 32)
#define SET_ADDR(s) ((s) ? 0xA000UL + 272 * 16 : 0xA000UL + 32 * 16)
#define AUTO_AFTER 300
#define CUT_AT 350                      /* lines per image (2 frames = 398) */
#define CUT2_AT 366
#define BACK_AT 306

extern void vox_draw(void);
extern void vox_end(void);
extern void vox_run(void);
extern void vox_cam(void);
extern void vox_seg(void);
extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, ready, front, last_flip, missed, images, images_s, left_max;
volatile u16 made_seg, shown_seg, far_cut;
volatile u16 made_u, made_v, made_a, made_h, shown_u, shown_v, shown_a, shown_h, shown_n;
volatile u16 cost, cost_max, cost_acc, cost_n, cost_avg, vox_size, idle, autop, ship_x, bank;
u16 cu, cv, ang, speed;                 /* position 8.8, heading 8.8, 1/256 texel per image */
s16 cam, turn;
u16 tick;
u16 ptop[2][40];                        /* row of the last top of each column, per tile set */
s16 cam_done;

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);

static u16 now_line(void)
{
    u16 f, l;
    do { f = frame; l = R8(0x8009); } while (l == 152 || l == 153 || f != frame);
    return (u16)(f * 199u + (l >= 152 ? l - 152 : l + 47));
}

static u16 ground(u16 u, u16 v)
{
    return ((const u8 __far *)HMAP)[(u32)(u16)((v & 0xFF00) | (u >> 8))];
}

static void fly(u8 keys)
{
    s16 want, s, c, g, k;
    u16 u, v;
    if (keys & 0x3F) idle = 0; else if (idle < AUTO_AFTER) idle += 2;
    autop = idle >= AUTO_AFTER;
    ++tick;
    s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255];
    if (autop) {
        want = (s16)(SIN[(tick >> 1) & 255] + SIN[(tick >> 2) & 255]) >> 2;     /* a wandering path */
        speed = 160;
    } else {
        want = (keys & 4) ? -200 : (keys & 8) ? 200 : 0;
        speed = (keys & 0x10) ? 320 : (keys & 0x20) ? 64 : 160;
    }
    if (turn < want) turn += 12; else if (turn > want) turn -= 12;
    if (turn < want + 12 && turn > want - 12) turn = want;
    ang = (u16)(ang + turn);
    cu = (u16)(cu + (u16)((s16)((s32)s * (s32)(s16)speed >> 8)));
    cv = (u16)(cv - (u16)((s16)((s32)c * (s32)(s16)speed >> 8)));
    /* never under the ground: the highest of 3 points ahead + a margin */
    g = 0; u = cu; v = cv;
    for (k = 0; k < 4; ++k) {
        u16 h;
        h = ground(u, v); if ((s16)h > g) g = (s16)h;
        u = (u16)(u + (u16)(s * 6)); v = (u16)(v - (u16)(c * 6));
    }
    g += 14;
    if (autop) { if (cam > g + 12) --cam; }
    else if (keys & 2) { if (cam > g) cam -= 2; }
    else if (keys & 1) { cam += 2; }
    if (cam < g) cam += (s16)(g - cam > 6 ? 3 : 1);
    if (cam > 149) cam = 149;
    if (cam < (s16)ground(cu, cv) + 4) cam = (s16)(ground(cu, cv) + 4);
    ship_x = (u16)(72 + (turn >> 5)); bank = turn > 70 ? 2 : turn < -70 ? 1 : 0;   /* the inner wing down */
}

/* The view distance follows the load: 140 texels, 108, 76 or 56. far_cut = segments
 * dropped. Before a segment the kernel tests the byte b1..b3 minus (cam - 128): the highest summit,
 * or cam - 128 itself = 0 after the subtraction = 'nothing can show': the ray stops. */
static void adapt(void)
{
    static u16 before;
    u16 want, k, est;
    const u16 __far *p;
    u8 stop;
    est = cost > before ? (u16)(cost + cost - before) : cost;   /* a rising load keeps rising */
    before = cost;
    want = far_cut;
    if (est > CUT_AT) { if (want < 3) ++want; if (est > CUT2_AT && want < 3) ++want; }
    else if (est < BACK_AT) { if (want) --want; }
    far_cut = want; stop = (u8)(cam - 128);
    p = (const u16 __far *)vox_seg;
    for (k = 1; k < NSEG; ++k) R8(KER + p[k - 1]) = (u8)(k >= NSEG - want ? stop : SUMMIT);
}

static void draw(u16 set)
{
    if (cam != cam_done) {                             /* patch `sub b,cam - 128` in the 32 samples */
        const u16 __far *p; u8 v;
        p = (const u16 __far *)vox_cam; v = (u8)(cam - 128);
        while (*p) { R8(KER + *p) = v; ++p; }
        cam_done = cam;
    }
    R16(0x6500) = cu; R16(0x6502) = cv;
    R32(0x6504) = SET_ADDR(set);
    R32(0x6508) = PROJ + 96 + ((u32)(ang & 0xFF00));
    R16(0x650C) = set ? (u16)(u32)ptop[1] : (u16)(u32)ptop[0];
    ((void (*)(void))KER)();
}

void main(void)
{
    u16 i, r, c, t0, d;
    for (i = 0x4000; i < 0x6600; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* no sound in this experiment */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(GLYPH); ++i) R8(0xA000 + FONT_BASE * 16 + i) = GLYPH[i];
    for (i = 0; i < sizeof(SHIP); ++i) R8(0xA000 + SHIP_BASE * 16 + i) = SHIP[i];
    for (r = 0; r < 12; ++r)                           /* set 0 at rows 0..11, set 1 at 16..27 */
        for (c = 0; c < 20; ++c) {
            R16(0x9000 + (r * 32 + c) * 2) = (u16)(SET_TILE(0) + c * 12 + r);
            R16(0x9000 + ((r + 16) * 32 + c) * 2) = (u16)(SET_TILE(1) + c * 12 + r);
        }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8202) = 0x222; R16(0x8204) = 0x23E; R16(0x8206) = 0xFFF;   /* the plane */
    R16(0x8282) = TERDMA[0]; R16(0x8284) = TERDMA[1]; R16(0x8286) = CPAL3;
    R16(0x8302) = 0xFFF; R16(0x8304) = 0x311;                        /* plane 2: the panel */
    R16(0x83E0) = SKYDMA[0];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (r = 16; r < 19; ++r) for (c = 0; c < 20; ++c) R16(0x9800 + (r * 32 + c) * 2) = FONT_BASE;
    text(16 * 32 + 1, "ALT     CAP"); text(18 * 32 + 1, "   I/S  CPU    %");
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = (u8)(0 - 32); R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {
        const u8 __far *src;
        src = (const u8 __far *)vox_draw;
        vox_size = (u16)((u32)vox_end - (u32)vox_draw);
        for (i = 0; i < vox_size; ++i) R8(KER + i) = src[i];
        src = (const u8 __far *)ROWS_ROM;
        for (i = 0; i < (VIEW_H + 1) * 64; ++i) R8(ROWS + i) = src[i];
        for (i = 0; i <= VIEW_H; ++i)                  /* where each line's store is */
            R16(ROWS + i * 64 + ENT) = (u16)((u16)KER + (u16)((u32)vox_run - (u32)vox_draw) - i * 3);
        for (i = 0; i < 40; ++i) { ptop[0][i] = ROWS; ptop[1][i] = ROWS; }
        cam_done = -1;
    }
    cu = 40 << 8; cv = 60 << 8; ang = 0; cam = 100; idle = AUTO_AFTER; speed = 160;
    fly(0); draw(0);
    shown_u = cu; shown_v = cv; shown_a = ang; shown_h = (u16)cam;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    /* Timer0: HBlank pin, TREG0 = 1 ; Timer1: Timer0's matches, TREG1 = 1. Level 0: DMA only. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (ready) continue;
        t0 = now_line();
        fly(R8(0x6F82));
        adapt();
        draw((u16)(front ^ 1));
        made_u = cu; made_v = cv; made_a = ang; made_h = (u16)cam; made_seg = (u16)(NSEG - far_cut);
        d = (u16)(now_line() - t0);
        cost = d; if (d > cost_max) cost_max = d;
        cost_acc += d; ++cost_n;
        ready = 1;
    }
}

static void __interrupt vblank(void)
{
    u16 k, a;
    R8(0x6F) = 0x4E;
    ++frame;
    if (frame > 2) {
        k = dma2_left0(); if (k > left_max) left_max = k;
        k = dma2_left1(); if (k > left_max) left_max = k;
    }
    R32(0x6540) = (u32)TERDMA; R32(0x6544) = (u32)SKYDMA;
    dma2_arm();
    if ((u16)(frame - last_flip) >= 2) {               /* locked: one image every 2 frames */
        if (ready) {
            front ^= 1;
            R8(0x8033) = (u8)(front ? 96 : 0 - 32);    /* the flip: one byte */
            shown_u = made_u; shown_v = made_v; shown_a = made_a; shown_h = made_h; shown_seg = made_seg; ++shown_n;
            last_flip = frame; ready = 0; ++images;
            for (k = 0; k < 4; ++k) {
                a = (u16)(SHIP_BASE + k);
                if (bank) a = (u16)(SHIP_BASE + 4 + (bank == 2 ? (k ^ 1) : k));
                R16(0x8800 + k * 4) = (u16)(a | ((bank == 2 ? 0x9800u : 0x1800u)));
                R16(0x8802 + k * 4) = (u16)((ship_x + (k & 1) * 8) | ((92 + (k >> 1) * 8) << 8));
            }
        } else if (frame > 8) ++missed;
    }
    if (frame % 60 == 0) { images_s = images; images = 0; }
    k = (u16)(frame & 15);
    if (k == 0) num(16 * 32 + 5, shown_h, 3);
    else if (k == 2) num(16 * 32 + 13, (u16)(((shown_a >> 8) * 45u) >> 5), 3);
    else if (k == 4) num(18 * 32 + 1, images_s, 2);
    else if (k == 6 && cost_n >= 16) { cost_avg = (u16)(cost_acc / cost_n); cost_acc = 0; cost_n = 0; }
    else if (k == 8) num(18 * 32 + 13, (u16)((cost_avg * 50u + 99u) / 199u), 3);
    else if (k == 10) text(16 * 32 + 17, autop ? "AU" : "  ");
}

static void text(u16 cell, const char __far *s)
{
    while (*s) { R16(0x9800 + cell * 2) = (u16)(FONT_BASE + CIDX[(u16)(u8)*s++ - 32]); ++cell; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9800 + (--cell) * 2) = (u16)(FONT_BASE + 1 + v % 10); v /= 10; }
}
