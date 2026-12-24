/* true-transparency. True translucency to the pixel (generate.py has the design).
 * Plane 2 = the scrolling scenery. Plane 1 (in front) = under each shape, the scenery's own pixels with
 * a TINTED palette: inner cells reuse the scenery tile, edge cells get a composed tile (scenery rows AND
 * the coverage), written during the display into the pool NOT shown; the map goes in the VBlank. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FONT_BASE 448
#define MAXCELL 240


volatile u16 frame, shown, computed, drops, cpu_free, cpu_min, n_edges, max_edges;
volatile u8 ready;
volatile u16 t_comp, t_comp_max, t_vbl, t_vbl_max, t_in, t_commit, t_commit_max, t_in_max;
static u16 lines(void) { return (u16)((R8(0x8009) + 47) % 199); }
u16 sx_next, sx_shown;
u16 cells[2][MAXCELL], vals[2][MAXCELL];
u16 ncell[2];                                           /* list cur ^ 1 = shown, list cur = next */
u8 cur;

static void __interrupt vblank(void);
static void compose(u16 f);
extern void ovl(void);
extern void commit(void);
#define R32(a) (*(volatile u32 *)(a))
static void snum(u16 slot, u16 x, u16 y, u16 v);

void main(void)
{
    u16 i, spin;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R16(0xB8) = 0xAAAA;                                 /* no sound in this lab */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;    /* tile 0 = empty */
    for (i = 0; i < NBGTILE * 8; ++i) R16(0xA000 + 16 + i * 2) = BGTILES[i];
    for (i = 0; i < 64; ++i) R16(0xA000 + SPRITE_BASE * 16 + i * 2) = SPRTILES[i];
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 32 * 19; ++i) R16(0x9800 + i * 2) = BGMAP[i];
    for (i = 0; i < 16; ++i) R16(0x8300 + i * 2) = BGPAL[i];          /* plane 2 palettes 0..3 */
    for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = OVPAL[i];          /* plane 1: 4 tints x 4 */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R16(0x8202) = 0x0ADF; R16(0x8204) = 0x0611; R16(0x8206) = 0x022D;  /* sprite palette 0: skin, dark blue, red */
    R16(0x820A) = 0x0000;                                              /* sprite palette 1: black digits (readable on sky and clouds) */
    R16(0x83E0) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0;                                     /* plane 1 in FRONT of plane 2 */
    R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    cpu_min = 0xFFFF;
    compose(0);                                         /* frame 0 into pool 0, list B */
    ready = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        spin = 0;
        while (ready) { ++spin; R8(0x6F) = 0x4E; }      /* wait for the VBlank to take the frame */
        cpu_free = spin;
        if (computed > 4 && spin < cpu_min) cpu_min = spin;
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        { u16 t0 = lines(); compose((u16)(computed + 1)); t_comp = (u16)((lines() + 199 - t0) % 199); if (t_comp > t_comp_max) t_comp_max = t_comp; }
        ready = 1;
    }
}

/* the frame f: its scroll, its shapes -> list B (cells, values), edge tiles in pool f & 1.
 * The cells of a shape depend only on its phase ((x0 + sx) & 7, y0 & 7): generate.py lists them per phase,
 * full (the scenery tile with the tinted palette) or edge (8 rows of 2-bit coverage, PMASK). */
static void compose(u16 f)
{
    u16 s, k, n, i, x0, y0, base, slot;
    k = (u16)(f & (NF - 1));
    sx_next = (u16)(f & 255);
    slot = (u16)(POOL0 + (f & 1) * POOL_N);
    R16(0x600C) = slot;
    R32(0x601C) = (u32)(0xA000 + slot * 16);
    R32(0x6010) = (u32)BGMAP; R32(0x6014) = (u32)BGTILES - 16; R32(0x6018) = (u32)PMASK;
    R32(0x6024) = (u32)cells[cur]; R32(0x6028) = (u32)vals[cur];
    ncell[cur] = 0;
    for (s = 0; s < NSHAPE; ++s) {
        x0 = SX[s * NF + k]; y0 = SY[s * NF + k];
        base = (u16)(x0 + sx_next);
        i = (u16)(s * 64 + (base & 7) + ((y0 & 7) << 3));
        n = PCNT[i];
        if (!n) continue;
        R32(0x6000) = (u32)(PCELL + POFF[i] * 5);
        R16(0x6004) = n;
        R8(0x6006) = (u8)((base >> 3) & 31);
        R16(0x6008) = (u16)((y0 >> 3) * 32);
        R16(0x600A) = (u16)((u16)STINT[s] << 11);     /* (tint x 4) << 9 ; cc900: u8 x 4 << 9 stays a u8 (= 0) */
        ovl();
        ncell[cur] = (u16)(ncell[cur] + n);
    }
    n_edges = (u16)(R16(0x600C) - slot);
    if (n_edges > max_edges) max_edges = n_edges;
    computed = f;
}

static void __interrupt vblank(void)
{
    u16 i, x;
    R8(0x6F) = 0x4E;
    ++frame;
    if (!ready) { ++drops; return; }
    R32(0x6030) = (u32)cells[cur ^ 1]; R16(0x6034) = ncell[cur ^ 1];
    R32(0x6038) = (u32)cells[cur]; R32(0x603C) = (u32)vals[cur]; R16(0x6040) = ncell[cur];
    t_in = lines(); if (t_in > t_in_max && t_in < 100) t_in_max = t_in;
    commit();
    t_commit = lines(); if (t_commit > t_commit_max && t_commit < 100) t_commit_max = t_commit;
    cur ^= 1;
    sx_shown = sx_next;
    R8(0x8032) = (u8)sx_shown; R8(0x8034) = (u8)sx_shown;
    shown = computed;
    /* the walker above its shadow (OMBRE = shape 3), 2-frame walk */
    x = (u16)(SX[3 * NF + (shown & (NF - 1))] + 10);
    for (i = 0; i < 4; ++i) {
        R8(0x8800 + i * 4) = (u8)(SPRITE_BASE + ((shown >> 3) & 1) * 4 + i);
        R8(0x8801 + i * 4) = 0x18;                       /* priority: in front of both planes */
        R8(0x8802 + i * 4) = (u8)(x + (i & 1) * 8);
        R8(0x8803 + i * 4) = (u8)(128 + (i >> 1) * 8);
        R8(0x8C00 + i) = 0;
    }
    if ((frame & 7) == 0) snum(4, 120, 2, cpu_min);
    if ((frame & 7) == 4) snum(9, 120, 12, drops);
    ready = 0;
    t_vbl = lines(); if (t_vbl > t_vbl_max) t_vbl_max = t_vbl;
}

/* a 5-digit number in sprites (slots slot..slot + 4), palette 1: CPU left (top), frames dropped (below) */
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
