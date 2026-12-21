/* MODE7_SOL - R&D 20/12/2026. A rotating perspective floor ("mode 7") drawn by the TLCS-900:
 * m7.asm (copied to RAM 0x5800) fills 160 tiles (2560 bytes, 2x2-pixel blocks) of plane 1 for
 * lines 88..151 into a RAM buffer; the VBlank copies it into character RAM (tiles 256..415).
 * The camera follows the centre line of the track (PATH_*, one step per image). Plane 2 = sky
 * and mountains, scrolled with the heading. Three modes, 8 s each (A: next mode):
 *   0 FIGE    no new image (reference of free CPU);
 *   1 30 I/S  a new image every 2 frames;
 *   2 MAX     a new image as soon as the previous one is shown.
 * Fixed RAM: 0x6000..0x6029 (m7.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 480
#define NMODES 3
#define RAM_M7 0x5800UL
#define FLOOR_VRAM (0xA000UL + FLOOR_BASE * 16)

extern void m7_draw(void);
extern void m7_end(void);
extern void vcopy(void);

volatile u16 frame, t, mode, want_mode, next_req;
volatile u16 spins, spins_acc, spins_last, free_m[3], images, images_s, late, m7_size;
volatile u16 need, busy, n, shown_a, shown_u, shown_v, shown_count, last_req;
volatile u16 ready[2], made_a[2], made_u[2], made_v[2], wbuf, rbuf;
u8 fbuf0[NTILES * 16], fbuf1[NTILES * 16];
#define FBUF(b) ((b) ? fbuf1 : fbuf0)

static void __interrupt vblank(void);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);

static void draw(u16 k, u8 *dst)
{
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
    R16(0xB8) = 0xAAAA;                                /* Z80 off (no music in this lab) */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 32; ++i) R16(0xA000 + 16 + i * 2) = SKY[i];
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
    for (c = 0; c < 32; ++c) {                         /* sky: plane 2, rows 0..10, 256 px wide */
        for (r = 0; r < 9; ++r) R16(0x9800 + (r * 32 + c) * 2) = 1;
        R16(0x9800 + (9 * 32 + c) * 2) = (u16)((c % 4) == 1 ? 2 : (c % 4) == 2 ? 3 : 1);
        R16(0x9800 + (10 * 32 + c) * 2) = 4;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = 0x163; R16(0x8284) = 0x777; R16(0x8286) = 0xFFF;   /* plane 1 pal 0: floor */
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x000;                        /* plane 1 pal 1: text */
    R16(0x8302) = 0xD94; R16(0x8304) = 0x845; R16(0x8306) = 0xCBB;   /* plane 2 pal 0: sky */
    R16(0x83E0) = 0x2A4;                                             /* backdrop = grass */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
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
    draw(0, fbuf0);
    R32(0x6020) = (u32)fbuf0; R32(0x6024) = FLOOR_VRAM; R16(0x6028) = NTILES * 8;
    vcopy();
    shown_a = PATH_A[0]; shown_u = PATH_U[0]; shown_v = PATH_V[0]; R8(0x8034) = (u8)shown_a;
    wbuf = 0; rbuf = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0;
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
        if (need) {                                    /* the next image (one step along the path) */
            u16 b;
            need = 0; busy = 1;
            b = wbuf;
            n = (u16)(n + 1 >= NPATH ? 0 : n + 1);
            draw(n, FBUF(b));
            made_a[b] = PATH_A[n]; made_u[b] = PATH_U[n]; made_v[b] = PATH_V[n];
            ready[b] = 1; wbuf = (u16)(b ^ 1); busy = 0;
            if (mode == 2 && !ready[wbuf]) need = 1;   /* MAX: chain at once if a buffer is free */
            continue;
        }
        f0 = frame;
        while (frame == f0 && !need) ++spins;          /* free CPU, counted */
    }
}

static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready[rbuf]) {                                 /* 2560 bytes into character RAM, in order */
        R32(0x6020) = (u32)FBUF(rbuf); R32(0x6024) = FLOOR_VRAM; R16(0x6028) = NTILES * 8;
        vcopy();
        shown_a = made_a[rbuf]; shown_u = made_u[rbuf]; shown_v = made_v[rbuf]; ++shown_count;
        R8(0x8034) = (u8)shown_a;                      /* the sky turns with the heading */
        ready[rbuf] = 0; rbuf ^= 1; ++images;
    } else if (mode == 1 && t > 8 && (u16)(frame - last_req) > 2) ++late;
    if (want_mode != mode) { mode = want_mode; show_text(); }
    if (!busy && !need && !ready[wbuf]) {              /* a free buffer: start the next image */
        if (mode == 2) need = 1;
        else if (mode == 1 && (u16)(frame - last_req) >= 2) { need = 1; last_req = frame; }
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) free_m[mode] = spins_last;
    }
    if (t == 60) images = 0;
    if (t == 420) images_s = images;                   /* images in 360 frames = 6 s */
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) { num(0 * 32 + 15, spins_last, 5); num(1 * 32 + 15, images_s / 6, 2); }
}

static void show_text(void)
{
    text(0 * 32, mode == 0 ? "FIGE      " : mode == 1 ? "30 I/S    " : "MAX       ");
    text(1 * 32, "MODE 7");
    text(0 * 32 + 11, "CPU");
    text(1 * 32 + 11, "I/S");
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
