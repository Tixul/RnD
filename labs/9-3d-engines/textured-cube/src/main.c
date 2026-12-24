/* CUBE_TEXTURE - R&D 24/12/2026: a cube with TEXTURED faces (a die) turning on 3 axes, drawn by the TLCS-900 (cube.asm).
 * 80 columns of 2 px x 96 lines; each face is cut into vertical spans (affine texture along the span, 2 divisions
 * per column), the texel's nibble ORed into the cleared tile. Double buffer on the two planes (as RAYONS): each plane
 * owns 20 x 12 tiles; the hidden one is drawn, the VBlank swaps the scrolls. Background: one colour per line (DMA).
 * Pad: turn the die (demonstration off); A / B: nearer / farther. 6 s untouched: the demonstration. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "gen.h"
#include "font.h"
#include "son.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#pragma section code f_ramc
#include "son.inc"
#pragma section code f_code
#define TEXR 0x5900                 /* the 12 textures in RAM (cube.asm) */
#define RECT 0x54F0                 /* the rectangle of tiles each plane used (4 bytes per plane) */
#define T_DIG 481
#define YV 228                      /* the scroll of the visible plane (map row 0 at screen line 28) */
#define YH 100                      /* the scroll of the hidden plane (map rows 16..27: empty) */

volatile u16 tj, frame, ready, late, t_loop, shown, sh_ax, sh_ay, sh_az, sh_d, nimg, per;
u16 ax, ay, az, dd, rax, ray, raz, rdd, idle, demo, last, dt, fps, tz;
u16 oam[16]; u16 on;

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];

extern void render_asm(void);
extern void dma1_arm(void);
static void __interrupt vblank(void);
static void render(void);
static void jeu(void);

static u16 ligne(void) { u16 i, f; do { f = frame; i = R8(0x8009); } while (f != frame); return f * 199 + (i >= 152 ? i - 152 : i + 47); }

void main(void)
{
    u16 i, j;
    for (i = 0x4000; i < 0x6500; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x4400 + i) = RamcRom[i];   /* hot code: RAM is ~1.7 x faster */
    for (i = 0; i < 12 * 256; ++i) R8(TEXR + i) = TEX[i];
    for (i = 0; i < 2; ++i) { R8(RECT + i * 4) = 1; R8(RECT + i * 4 + 1) = 0; R8(RECT + i * 4 + 2) = 1; R8(RECT + i * 4 + 3) = 0; }
    R8(0x6F) = 0x4E; R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x8118) = 0x80; R8(0x8012) = 0; R16(0x83F0) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152; R8(0x8030) = 0x80;   /* full window: WBA.V + WSI.V sets the VBlank line */
    R8(0x8032) = 0; R8(0x8033) = YV; R8(0x8034) = 0; R8(0x8035) = YH; R8(0x8020) = 0; R8(0x8021) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    for (i = 0; i < 128; ++i) R16(0x8800 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;                                  /* tile 0: empty */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 64; ++i) { R16(0x8280 + i * 2) = PALS[i]; R16(0x8300 + i * 2) = PALS[i]; }
    R16(0x8200) = 0; R16(0x8202) = 0xFFF; R16(0x8204) = 0x210; R16(0x8206) = 0x888;
    R16(0x83E0) = 0;
    {   static const char __far G[] = "0123456789"; u16 k;
        for (i = 0; i < 10; ++i) { for (k = 0; k < NFONT && ORDER[k] != (u8)G[i]; ++k) ;
            for (j = 0; j < 8; ++j) R16(0xA000 + (T_DIG + i) * 16 + j * 2) = ((const u16 __far *)FONT)[k * 8 + j]; } }
    ax = 40; ay = 0; az = 0; dd = 360; demo = 1;
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x20) = 0x81;   /* Timer0 counts the H-blanks: INTT0 = the DMA */
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    last = frame;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        { u16 a = ligne(); dt = frame - last; last = frame; if (dt > 4) dt = 4; if (!dt) dt = 1;
          jeu(); tj = ligne() - a; render(); t_loop = ligne() - a; }
        ready = 1;
        while (ready) R8(0x6F) = 0x4E;
    }
}

#pragma section code f_ramc
static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame; ++per;
    R16(0x83E0) = 0;
    R32(0x58C0) = (u32)(GRAD + 1); dma1_arm();
    if (ready) {
        shown ^= 1;
        if (shown) { R8(0x8035) = YV; R8(0x8033) = YH; } else { R8(0x8033) = YV; R8(0x8035) = YH; }
        sh_ax = rax; sh_ay = ray; sh_az = raz; sh_d = rdd; ++nimg; fps = per; per = 0;
        for (i = 0; i < 8; ++i) { R16(0x8800 + i * 4) = i < on ? oam[i * 2] : 0; R16(0x8802 + i * 4) = oam[i * 2 + 1]; R8(0x8C00 + i) = 0; }
        ready = 0;
    } else ++late;
    son_vblank();
}

#pragma section code f_code
static void spr(u16 t, u16 x, u16 y) { oam[on * 2] = t | 0x1800; oam[on * 2 + 1] = x | (y << 8); ++on; }
static void jeu(void)
{
    u16 k, n;
    k = R8(0x6F82) & 0x7F;
    if (demo) { if (k) { demo = 0; idle = 0; } }
    else if (k) idle = 0; else if ((idle += dt) > 360) demo = 1;
    if (demo) {                                     /* 3 axes at 3 speeds, the distance breathes (360 +- 40) */
        ax = (ax + 3 * dt) & 1023; ay = (ay + 5 * dt) & 1023; az = (az + 2 * dt) & 1023;
        tz = (tz + dt) & 1023; dd = 360 + (SN[tz] >> 9) + (SN[tz] >> 11) + (SN[tz] >> 12);
    } else {
        if (k & 4) ay = (ay - 8 * dt) & 1023;
        if (k & 8) ay = (ay + 8 * dt) & 1023;
        if (k & 1) ax = (ax - 8 * dt) & 1023;
        if (k & 2) ax = (ax + 8 * dt) & 1023;
        if ((k & 0x10) && dd > 320) dd -= 4 * dt;
        if ((k & 0x20) && dd < 600) dd += 4 * dt;
        if (dd < 320) dd = 320;
        if (dd > 600) dd = 600;
    }
    on = 0;                                          /* the HUD: lines of the last image, images per second */
    n = t_loop; spr(T_DIG + n / 100 % 10, 2, VY + 2); spr(T_DIG + n / 10 % 10, 9, VY + 2); spr(T_DIG + n % 10, 16, VY + 2);
    n = fps ? 60 / fps : 0; spr(T_DIG + n / 10 % 10, 142, VY + 2); spr(T_DIG + n % 10, 149, VY + 2);
}

/* ------------------------------------------------------------------ the cube (cube.asm: _render_asm) */
#pragma section code f_ramc
static void render(void)
{
    u16 p;
    rax = ax; ray = ay; raz = az; rdd = dd;
    p = shown ? 0 : 1;                               /* the hidden plane: 0 = plane 1 (0x9000), 1 = plane 2 (0x9800) */
    R16(0x5400) = rax; R16(0x5402) = ray; R16(0x5404) = raz; R16(0x5406) = rdd;
    R16(0x5408) = p ? 241 : 1; R16(0x540A) = p ? 0x9800 : 0x9000; R32(0x540C) = RECT + p * 4;
    render_asm();
}
