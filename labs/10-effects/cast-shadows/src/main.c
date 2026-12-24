/* cast-shadows. A torch whose light is stopped by the walls (generate.py has the design and
 * the exact model). Plane 2 = the dungeon; each cell's palette = its light level (16 palettes = 16 levels).
 * During the display (after the VBlank read OUT): OUT = BASE (braziers + fog of war), then ONE pass of the ray
 * tree (ombre.asm fov) writes the torch's light and marks the explored cells; in the VBlank: the 380 high bytes of the map (mapw) + the hero sprite. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define FONT_BASE 448
#define COMB 0x6100                                     /* PW x PH bytes, 0x6100..0x667D (stack: BIOS, 0x6C00 down) */
#define NCELL (MW * MH)

typedef void (*Kernel)(void);
extern void fov(void), fov_end(void), cpy(void), cpy_end(void), mapw(void), mapw_end(void);
#define FOV ((Kernel)0x5800)
#define CPY ((Kernel)0x5880)
#define MAPW ((Kernel)0x5900)

volatile u16 frame, ready, shown, computed, drops, cpu_free, cpu_min;
volatile u16 t_comp, t_comp_max, t_vbl, t_vbl_max;
u16 sx, sy, manual, mx, my;
u8 base[PW * PH], outb[PW * PH];                     /* one OUT: composed after the VBlank read it */
#define SCR (OFF * PW + OFF)                            /* first screen cell in the padded buffers */
static u16 lines(void) { return (u16)((R8(0x8009) + 47) % 199); }
static void __interrupt vblank(void);
static void snum(u16 slot, u16 x, u16 y, u16 v);

static void copy_kernel(u16 dst, Kernel a, Kernel b)
{
    u16 i, n = (u16)((u32)b - (u32)a);
    for (i = 0; i < n; ++i) R8(dst + i) = ((const u8 *)a)[i];
}

static u16 floor_at(u16 x, u16 y)                       /* the 8x8 hero at (x, y) touches no wall */
{
    u16 a = (u16)(x >> 3), b = (u16)((x + 7) >> 3), c = (u16)(y >> 3), d = (u16)((y + 7) >> 3);
    return (R8(COMB + (c + OFF) * PW + a + OFF) & R8(COMB + (c + OFF) * PW + b + OFF)
          & R8(COMB + (d + OFF) * PW + a + OFF) & R8(COMB + (d + OFF) * PW + b + OFF) & 1);
}

/* state k into OUT */
static void compose(u16 k)
{
    u16 x, y, lx, ly, f, var, b, p, v;
    p = (u16)(k % NPATH);
    if (manual) { x = mx; y = my; }
    else { x = PATHXY[p * 2]; y = PATHXY[p * 2 + 1]; if (p == 0) { R32(0x6018) = (u32)(STATICP + SCR); R32(0x601C) = (u32)(base + SCR); CPY(); } }   /* fog reset: screen rows only */
    f = FLICK[(k >> 2) & 31];
    lx = (u16)(x + 4); ly = (u16)(y + 4);
    var = (u16)(f * 64 + (ly & 7) * 8 + (lx & 7));
    b = (u16)(((ly >> 3) + OFF) * PW + (lx >> 3) + OFF);
    R32(0x6018) = (u32)(base + SCR); R32(0x601C) = (u32)(outb + SCR); CPY();
    R8(COMB + b) |= 2;                                  /* the torch's own cell: seen, lit */
    v = SHADE[var * NENT];
    if (!base[b]) base[b] = 1;
    outb[b] = (u8)(v > base[b] ? v : base[b]);
    R32(0x6000) = (u32)ENT;
    R32(0x6004) = (u32)(SHADE + var * NENT + 1);
    R32(0x6008) = (u32)(COMB + b);
    R32(0x600C) = (u32)(base + b);
    R32(0x6010) = (u32)(outb + b);
    R32(0x6014) = (u32)(ENT + (NENT - 1) * 3);
    FOV();
    sx = x; sy = y;
    computed = k;
}

void main(void)
{
    u16 i, spin, pad;
    for (i = 0x4000; i < 0x5800; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R16(0xB8) = 0xAAAA;                                 /* no sound in this lab */
    copy_kernel(0x5800, fov, fov_end); copy_kernel(0x5880, cpy, cpy_end);
    copy_kernel(0x5900, mapw, mapw_end);
    for (i = 0; i < PW * PH; ++i) { R8(COMB + i) = CLRMAP[i]; base[i] = STATICP[i]; }
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;    /* tile 0 = empty */
    for (i = 0; i < 32; ++i) R16(0xA000 + 16 + i * 2) = TILEW[i];
    for (i = 0; i < 8; ++i) R16(0xA000 + SPRITE_TILE * 16 + i * 2) = HEROW[i];
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < NCELL; ++i) R16(0x9800 + ((i / MW) * 32 + i % MW) * 2) = TMAP[i];
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = PALS[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R16(0x8202) = 0x03CF; R16(0x8204) = 0x0D73; R16(0x8206) = 0x0BDE;  /* sprite palette 0: torch, tunic, skin */
    R16(0x820A) = 0x0FFF;                                              /* sprite palette 1: white digits */
    R16(0x83E0) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0x80;                                  /* plane 2 in front (plane 1 is empty) */
    R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    cpu_min = 0xFFFF;
    compose(0); ready = 1;                              /* state 0: the first VBlank shows it */
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        spin = 0;
        while (ready) { ++spin; R8(0x6F) = 0x4E; }     /* wait for the VBlank to take the frame */
        cpu_free = spin;
        if (computed > 4 && spin < cpu_min) cpu_min = spin;
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        pad = R8(0x6F82);
        if (pad & 0x0F) {                               /* the cross: you walk (the demo stops) */
            u16 nx, ny;
            if (!manual) { manual = 1; mx = sx; my = sy; }
            nx = mx; ny = my;
            if (pad & 1) --ny;
            if (pad & 2) ++ny;
            if (pad & 4) --nx;
            if (pad & 8) ++nx;
            if (floor_at(nx, my)) mx = nx;
            if (floor_at(mx, ny)) my = ny;
        }
        { u16 t0 = lines(); compose((u16)(computed + 1)); t_comp = (u16)((lines() + 199 - t0) % 199); if (t_comp > t_comp_max) t_comp_max = t_comp; }
        ready = 1;
    }
}

static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame;
    if (!ready) { ++drops; return; }
    R32(0x6028) = (u32)(outb + SCR);
    MAPW();
    shown = computed;
    R8(0x8800) = SPRITE_TILE; R8(0x8801) = 0x18; R8(0x8802) = (u8)sx; R8(0x8803) = (u8)sy; R8(0x8C00) = 0;
    if ((frame & 7) == 0) snum(1, 112, 0, cpu_min);
    if ((frame & 7) == 4) snum(6, 112, 144, drops);
    ready = 0;
    t_vbl = lines(); if (t_vbl > t_vbl_max && t_vbl < 100) t_vbl_max = t_vbl;
}

/* a 5-digit number in sprites (slots slot..slot + 4), palette 1 */
static void snum(u16 slot, u16 x, u16 y, u16 v)
{
    u16 d;
    for (d = 5; d; --d) {
        u16 s = (u16)(slot + d - 1);
        R8(0x8800 + s * 4) = (u8)(FONT_BASE - 32 + '0' + v % 10);
        R8(0x8801 + s * 4) = (u8)(0x18 | ((FONT_BASE >> 8) & 1));
        R8(0x8802 + s * 4) = (u8)(x + (d - 1) * 8);
        R8(0x8803 + s * 4) = (u8)y;
        R8(0x8C00 + s) = 1;
        v = (u16)(v / 10);
    }
}
