/* ROTATION_SPRITE - R&D 20/12/2026. A 32x32 sprite (16 hardware sprites, tiles 1..16) rotated
 * and zoomed in real time by the TLCS-900 (rz.asm, inverse mapping, copied to RAM 0x5800).
 * The main loop draws the next image into a RAM buffer (double buffer); the VBlank copies the
 * finished one into character RAM (256 bytes, ldirw). Two modes, 5 s each (A: next mode):
 *   0 FIXE      the image is not redrawn (reference of free CPU);
 *   1 ROTATION  a new image every frame (2 turns and 3 zooms per 256 images).
 * Text on plane 1. Fixed RAM: 0x6000..0x6029 (rz.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 300
#define NMODES 2
#define RAM_RZ 0x5800UL

extern void rz_draw(void);
extern void rz_end(void);
extern void vcopy(void);

volatile u16 frame, t, mode, want_mode, next_req;
volatile u16 spins, spins_acc, spins_last, free_fixe, free_rot;
volatile u16 need, ready, front, busy, draws, shown_f, made_f[2], late, rz_size;
u8 rb0[256], rb1[256];
#define RB(b) ((b) ? rb1 : rb0)

static void __interrupt vblank(void);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);

static void draw(u16 f, u8 *dst)
{
    const u16 __far *p;
    p = PARAMS + (f & (NF - 1)) * 6;
    R16(0x6000) = p[0]; R16(0x6002) = p[1]; R16(0x6004) = p[2];
    R16(0x6006) = p[3]; R16(0x6008) = p[4]; R16(0x600A) = p[5];
    R32(0x600C) = (u32)dst;
    R32(0x6010) = TEX_ADDR;
    ((void (*)(void))RAM_RZ)();
}

void main(void)
{
    u16 i, f0, b;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* Z80 off (no music in this lab) */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8 * 17; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x000;                        /* plane 1 pal 1: text */
    R16(0x8202) = 0x4AF; R16(0x8204) = 0x0FF; R16(0x8206) = 0xFFF;   /* sprite pal 0 */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 16; ++i) {
        R16(0x8800 + i * 4) = (u16)((TILE_BASE + i) | (0x18 << 8));
        R16(0x8802 + i * 4) = (u16)((64 + (i & 3) * 8) | ((56 + (i >> 2) * 8) << 8));
    }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x310;
    {   /* hot RAM: rz.asm is position-independent */
        const u8 __far *src;
        src = (const u8 __far *)rz_draw;
        rz_size = (u16)((u32)rz_end - (u32)rz_draw);
        for (i = 0; i < rz_size; ++i) R8(RAM_RZ + i) = src[i];
    }
    draw(0, rb0);
    R32(0x6020) = (u32)rb0; R32(0x6024) = 0xA000UL + TILE_BASE * 16; R16(0x6028) = 128;
    vcopy();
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
        if (need) {                                    /* the next image into the back buffer */
            need = 0; busy = 1;
            b = (u16)(front ^ 1);
            ++draws;
            draw(draws, RB(b));
            made_f[b] = draws;
            ready = 1; busy = 0;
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
    if (ready) {
        front ^= 1; ready = 0;
        R32(0x6020) = (u32)RB(front); R32(0x6024) = 0xA000UL + TILE_BASE * 16; R16(0x6028) = 128;
        vcopy();
        shown_f = made_f[front];
    } else if (mode == 1 && t > 2) ++late;             /* the image was not finished in time */
    if (want_mode != mode) { mode = want_mode; show_text(); }
    if (mode == 1 && !busy) need = 1;
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) { if (mode == 0) free_fixe = spins_last; else free_rot = spins_last; }
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) { num(17 * 32 + 4, spins_last, 5); num(18 * 32 + 15, late, 5); }
}

static void show_text(void)
{
    text(1 * 32 + 1, mode == 0 ? "SPRITE FIXE      " : "ROTATION + ZOOM  ");
    text(17 * 32, "CPU");
    text(18 * 32, "IMAGES RATEES");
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
