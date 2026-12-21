/* Z80_BALLES - R&D 20/12/2026. The Z80 as a PHYSICS coprocessor: it moves
 * 63 bullets (spiral emitter, 2 per frame), tests them against the player and writes the sprite
 * table itself (OAM format) into its RAM; the TLCS-900 only copies 252 bytes into OAM in VBlank.
 * Music on the same Z80. Two modes, 10 s each, in a loop (A: next mode):
 *   0 PHYS Z80   the Z80 does the physics (double buffer 0x7600 / 0x7700);
 *   1 PHYS TLCS  the SAME physics in C on the TLCS-900 (main loop, double buffer in RAM).
 * Sprite 0 = player (Lissajous path), 1..63 = bullets. Text on plane 1, rows 17-18.
 * Fixed RAM: 0x6000 (oam.asm source pointer). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 600
#define NMODES 2
#define FEED_MAX 64
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_ENABLE 0x7F06
#define Z_PX 0x7F07
#define Z_PY 0x7F08
#define Z_READY 0x7F09
#define Z_HITS 0x7F0A
#define Z_LATE 0x7F0C
#define Z_STEPB 0x7F20

extern void oam_copy(void);

volatile u16 frame, t, mode, want_mode, next_req;
volatile u16 spins, spins_acc, spins_last, free_z80, free_tlcs, underruns, pos;
volatile u16 shown_step, hits_t, t_need, t_ready, t_front, t_busy, t_step, t_ang, t_stepb[2];
volatile u8 wr;
u16 sx[NB], sy[NB], svx[NB], svy[NB];
u8 tbuf0[NB * 4], tbuf1[NB * 4];

static void __interrupt vblank(void);
static void feed(u16 max);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);

#define TBUF(b) ((b) ? tbuf1 : tbuf0)

static void t_reset(void)
{
    u16 k;
    for (k = 0; k < NB; ++k) sy[k] = 0xFF00;
    t_ang = 0; t_step = 0;
}

/* The same step as the Z80 (and generate.step): move, kill outside, spawn 2, hit test. */
static void t_physics(u8 *o)
{
    u16 k, n, x, y, d;
    u8 pxv, pyv;
    pxv = R8(Z_PX); pyv = R8(Z_PY);
    for (k = 0; k < NB; ++k, o += 4) {
        if ((sy[k] >> 8) == 0xFF) { o[2] = 0; o[3] = 0xC0; continue; }
        x = (u16)(sx[k] + svx[k]); y = (u16)(sy[k] + svy[k]);
        if ((x >> 8) >= 160 || (y >> 8) >= 152) { sy[k] |= 0xFF00; o[2] = 0; o[3] = 0xC0; continue; }
        sx[k] = x; sy[k] = y;
        o[2] = (u8)(x >> 8); o[3] = (u8)(y >> 8);
        d = (u8)(x >> 8) >= pxv ? (u16)((u8)(x >> 8) - pxv) : (u16)(pxv - (u8)(x >> 8));
        if (d < 6) {
            d = (u8)(y >> 8) >= pyv ? (u16)((u8)(y >> 8) - pyv) : (u16)(pyv - (u8)(y >> 8));
            if (d < 6) ++hits_t;
        }
    }
    o -= NB * 4;
    n = 0;
    for (k = 0; k < NB && n < SPAWN; ++k) {
        if ((sy[k] >> 8) != 0xFF) continue;
        sx[k] = 80 << 8; sy[k] = 72 << 8; svx[k] = TABVX[t_ang]; svy[k] = TABVY[t_ang];
        t_ang = (u16)((t_ang + ANGSTEP) & 63);
        o[k * 4 + 2] = 80; o[k * 4 + 3] = 72;
        ++n;
    }
    ++t_step;
}

void main(void)
{
    u16 i, f0, b;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 16; ++i) R16(0xA000 + 16 + i * 2) = TILES[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x000;                        /* plane 1 pal 1: text */
    R16(0x8202) = 0xE8F; R16(0x8204) = 0xF4F; R16(0x8206) = 0xFFF;   /* sprite pal 0: bullet */
    R16(0x820A) = 0x0C0; R16(0x820C) = 0x6F6; R16(0x820E) = 0xFFF;   /* sprite pal 1: player */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    R8(0x8C00) = 1;
    R16(0x8800) = (u16)(T_PLAYER | (ATTR << 8));
    for (i = 0; i < NB * 4; i += 4) {                  /* TLCS buffers: same format as the Z80 */
        tbuf0[i] = T_BULLET; tbuf0[i + 1] = ATTR; tbuf0[i + 2] = 0; tbuf0[i + 3] = 0xC0;
        tbuf1[i] = T_BULLET; tbuf1[i + 1] = ATTR; tbuf1[i + 2] = 0; tbuf1[i + 3] = 0xC0;
    }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x200;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0;
    t_reset();
    R8(Z_PX) = PXT[0]; R8(Z_PY) = PYT[0];
    R8(Z_ENABLE) = 1;
    show_text();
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
        if (t_need) {                                  /* PHYS TLCS: one step into the back buffer */
            t_need = 0; t_busy = 1;
            b = (u16)(t_front ^ 1);
            t_physics(TBUF(b));
            t_stepb[b] = t_step;
            t_ready = 1; t_busy = 0;
            continue;
        }
        f0 = frame;
        while (frame == f0 && !t_need) ++spins;        /* free CPU, counted */
    }
}

static void __interrupt vblank(void)
{
    u16 b;
    R8(0x6F) = 0x4E;
    ++frame;
    if (mode == 0) {                                   /* the buffer the Z80 finished last frame */
        b = R8(Z_READY);
        R32(0x6000) = (u32)(0x7600 + b * 0x100);
        shown_step = (u16)((u16)R8(Z_STEPB + b * 2) | ((u16)R8(Z_STEPB + b * 2 + 1) << 8));   /* u16 BEFORE the shift: cc900 shifts bytes in 8 bits */
    } else {
        if (t_ready) { t_front ^= 1; t_ready = 0; }
        R32(0x6000) = (u32)TBUF(t_front);
        shown_step = t_stepb[t_front];
    }
    oam_copy();
    R16(0x8802) = (u16)((PXT[frame & 255] - 4) | ((PYT[frame & 255] - 4) << 8));
    R8(Z_PX) = PXT[frame & 255]; R8(Z_PY) = PYT[frame & 255];
    if (want_mode != mode) {
        mode = want_mode;
        R8(Z_ENABLE) = (u8)(mode == 0);
        if (mode == 1) { t_reset(); t_front = 0; t_ready = 0; t_stepb[0] = 0; t_stepb[1] = 0;
            for (b = 0; b < NB * 4; b += 4) { tbuf0[b + 2] = 0; tbuf0[b + 3] = 0xC0; } }
        show_text();
    }
    R8(Z_TICK) = (u8)frame;                            /* the Z80: music frame, next physics step */
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    if (mode == 1 && !t_busy) t_need = 1;
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) { if (mode == 0) free_z80 = spins_last; else free_tlcs = spins_last; }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) {
        num(17 * 32 + 17, mode == 0 ? R8(Z_HITS) : (u8)hits_t, 3);
        num(18 * 32 + 4, spins_last, 5);
    }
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

static void show_text(void)
{
    text(17 * 32, mode == 0 ? "PHYS Z80  TOUCHE" : "PHYS TLCS TOUCHE");
    text(18 * 32, "CPU       63 BALLES");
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
