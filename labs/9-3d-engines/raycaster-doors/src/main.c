/* RAYONS_OBJETS - R&D 24/12/2026: the maze of RAYONS + OBJECTS drawn in the columns (16 billboards: 4 flying eyes that
 * wander, 6 barrels, 6 braziers; scaled like a wall at their depth, hidden by a nearer wall ray by ray, far to near).
 * RAYONS: a ray-cast maze (Wolfenstein-like): 160 x 96 px, 40 rays of 4 px, textured walls.
 * Double buffer on the two planes: each plane owns 20 x 12 tiles (a column of 12 contiguous tiles per 8 px), one ray
 * is ONE BYTE of every tile row (4 pixels of the same colour). The plane being drawn is scrolled away (it shows map rows
 * 16..27: empty), the VBlank swaps the two scrolls. Empty cells point to tile 0 (transparent): the ceiling and the floor
 * are the BACKGROUND colour, changed on every line by the micro-DMA (zero CPU). 16 palettes: 2 tints x 2 faces x 4 fogs.
 * Pad up / down: walk; left / right: turn; B held: strafe; A held: run. 6 s untouched: the demonstration (it walks to
 * the least visited neighbouring cell: the whole maze, never a loop). */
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
#define RECL 0x5410                 /* ray.asm: parameters 0x5400..0x546F, the two ray records */
#define RECR 0x5420
#define TEXR 0x5800                 /* the 4 textures in RAM (256 bytes each: 16 columns of 16 bytes) */
#define SCRT 0x5C00                 /* scratch block: two columns of two textures */
#define MAPR 0x5D00                 /* the map in RAM */
#define T_DIG 481
#define YV 228                      /* the scroll of the visible plane (map row 0 at screen line 28) */
#define YH 100                      /* the scroll of the hidden plane (map rows 16..27: empty) */

volatile u16 sob[3 * NOBJ + 8], tj, frame, ready, late, t_loop, shown, sh_px, sh_py, sh_pa, nimg, per;
u16 px, py, pa, rpx, rpy, rpa, keys, idle, demo, last, dt, run, fps, tcx, tcy, dir;
u16 oam[16]; u16 on;
u16 obs[3 * NOBJ + 8], rob[3 * NOBJ + 8];   /* x[NOBJ], y[NOBJ], texture[NOBJ], 16 door openings: copied as blocks (ray.asm _snapr, _snaps) */
#define ox (obs)
#define oy (obs + NOBJ)
#define otx (obs + 2 * NOBJ)
#define dopen ((u8 *)(obs + 3 * NOBJ))   /* door i: 0 closed .. 255 open (ray.asm reads the copy _rob + 96) */
u16 etx[NOBJ], ety[NOBJ], edir[NOBJ], seed;

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];

extern void render_asm(void);
extern void snapr(void);
extern void snaps(void);
extern u16 yeux(void);
extern void portes(void);
extern void dma1_arm(void);
static void __interrupt vblank(void);
static void render(void);
static void jeu(void);

static u16 ligne(void) { u16 i, f; do { f = frame; i = R8(0x8009); } while (f != frame); return f * 199 + (i >= 152 ? i - 152 : i + 47); }

void main(void)
{
    u16 i, j;
    for (i = 0x4000; i < 0x6800; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x4280 + i) = RamcRom[i];   /* hot code: RAM is ~1.7 x faster */
    for (i = 0; i < 1024; ++i) { R8(TEXR + i) = TCOL[i]; R8(MAPR + i) = MAP[i]; }
    for (i = 0; i < 256; ++i) { R8(0x6100 + i) = DCOL[i]; R8(0x6300 + i) = DCOL[256 + i]; }   /* t 9 the door, t 11 its frame */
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
    for (i = 0; i < NOBJ; ++i) { ox[i] = OBJX[i]; oy[i] = OBJY[i]; etx[i] = ox[i] >> 8; ety[i] = oy[i] >> 8; edir[i] = i & 3; otx[i] = OBJT[i]; }
    seed = 12345;
    px = SX; py = SY; pa = SA; demo = 1; tcx = SX >> 8; tcy = SY >> 8; dir = 0;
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
    R32(0x54C0) = (u32)(GRAD + 1); dma1_arm();
    if (ready) {
        shown ^= 1;
        if (shown) { R8(0x8035) = YV; R8(0x8033) = YH; } else { R8(0x8033) = YV; R8(0x8035) = YH; }
        sh_px = rpx; sh_py = rpy; sh_pa = rpa; ++nimg; fps = per; per = 0;
        snaps();
        for (i = 0; i < 8; ++i) { R16(0x8800 + i * 4) = i < on ? oam[i * 2] : 0; R16(0x8802 + i * 4) = oam[i * 2 + 1]; R8(0x8C00 + i) = 0; }
        ready = 0;
    } else ++late;
    son_vblank();
}

#pragma section code f_code
/* ------------------------------------------------------------------ the game: walk, turn, the demonstration */
#define MAP ((volatile u8 *)MAPR)
#define VIS ((volatile u8 *)0x6400)         /* the demonstration: visits per cell */
/* a wall, a barrel / brazier (solid: gen.py puts them in dead ends), or a door not open enough */
static u16 BLOQ(u16 k) { u16 m = MAP[k]; if (m & 0x80) return dopen[m & 15] < 240; return m | OSOL[k]; }
#define BLOQE(k) (MAP[k] | OSOL[k])         /* the eyes: the doors are walls */
#define BLOQD(k) ((MAP[k] & 0x7F && !(MAP[k] & 0x80)) || OSOL[k])   /* the demonstration's path: the doors are open */
static u16 libre(s16 x, s16 y)
{
    if (BLOQ(((y - 64) >> 8) * 32 + ((x - 64) >> 8)) || BLOQ(((y - 64) >> 8) * 32 + ((x + 64) >> 8))) return 0;
    if (BLOQ(((y + 64) >> 8) * 32 + ((x - 64) >> 8)) || BLOQ(((y + 64) >> 8) * 32 + ((x + 64) >> 8))) return 0;
    return 1;
}
static void marche(s16 mx, s16 my)
{
    if (libre(px + mx, py)) px += mx;
    if (libre(px, py + my)) py += my;
}
static void spr(u16 t, u16 x, u16 y) { oam[on * 2] = t | 0x1800; oam[on * 2 + 1] = x | (y << 8); ++on; }
static void jeu(void)
{
    s16 sp, c, s, d; u16 k, n, i;
    k = R8(0x6F82) & 0x7F;
    if (demo) { if (k) { demo = 0; idle = 0; } }
    else if (k) idle = 0; else if ((idle += dt) > 360) { demo = 1; tcx = px >> 8; tcy = py >> 8; dir = ((pa + 128) >> 8) & 3; }
    if (demo) {                                     /* the right hand on the wall, from cell centre to cell centre */
        s16 tx = tcx * 256 + 128, ty = tcy * 256 + 128, ex = tx - (s16)px, ey = ty - (s16)py;
        if (ex > -12 && ex < 12 && ey > -12 && ey < 12) {   /* the least visited neighbour (VIS: a count per cell) */
            static const s16 __far DX[4] = {1, 0, -1, 0}, DY[4] = {0, 1, 0, -1};
            static const u8 __far OFF[4] = {0, 1, 3, 2};         /* straight, right, left, back */
            u16 best = 0xFFFF, v, q;
            for (i = 0; i < 4; ++i) { q = (dir + OFF[i]) & 3; k = (tcy + DY[q]) * 32 + tcx + DX[q];
                if (!BLOQD(k)) { v = VIS[k] + (i == 3 ? 200 : 0); if (v < best) { best = v; n = q; } } }
            k = (tcy + DY[n]) * 32 + tcx + DX[n]; if (VIS[k] < 250) ++VIS[k];
            dir = n; tcx += DX[n]; tcy += DY[n];
        }
        d = (s16)((dir * 256 - pa) & 1023); if (d > 512) d -= 1024;
        if (d > 12 * (s16)dt) pa = (pa + 12 * dt) & 1023; else if (d < -12 * (s16)dt) pa = (pa - 12 * dt) & 1023; else pa = dir * 256;
        k = tcy * 32 + tcx;
        if (d > -96 && d < 96 && !((MAP[k] & 0x80) && dopen[MAP[k] & 15] < 240)) {   /* a door ahead: wait for it */
            sp = 10 * dt;
            if (ex > sp) ex = sp; else if (ex < -sp) ex = -sp;
            if (ey > sp) ey = sp; else if (ey < -sp) ey = -sp;
            px += ex; py += ey;
        }
    } else {
        sp = (k & 0x10) ? 28 : 16;
        c = (MCOS[pa] * sp) >> 8; s = (MSIN[pa] * sp) >> 8;
        if (k & 0x20) {                             /* B held: strafe */
            if (k & 4) marche(s * dt, -c * dt);
            if (k & 8) marche(-s * dt, c * dt);
        } else {
            if (k & 4) pa = (pa - 10 * dt) & 1023;
            if (k & 8) pa = (pa + 10 * dt) & 1023;
        }
        if (k & 1) marche(c * dt, s * dt);
        if (k & 2) marche(-c * dt, -s * dt);
    }
    {   static const s16 __far EX[4] = {1, 0, -1, 0}, EY[4] = {0, 1, 0, -1};   /* the flying eyes wander from cell to cell */
        u16 at = yeux();                             /* ray.asm: the glide; bit i = eye i on its centre */
        for (i = 0; i < NEYE; ++i) if (at & (1 << i)) {
            u16 q, t2, m;
            seed = seed * 25173 + 13849; m = seed >> 14;           /* 0..3: the turn tried first */
            for (t2 = 0; t2 < 4; ++t2) { q = (edir[i] + (t2 == 0 ? m : t2 == 3 ? 2 : (m + t2) & 3)) & 3;
                if (q == ((edir[i] + 2) & 3) && t2 < 3) continue;
                if (!BLOQE((ety[i] + EY[q]) * 32 + etx[i] + EX[q])) break; }
            if (t2 == 4) q = (edir[i] + 2) & 3;
            edir[i] = q; etx[i] += EX[q]; ety[i] += EY[q];
        }
        for (i = 0; i < NEYE; ++i) otx[i] = ((frame >> 3) + i) & 1;
    }
    portes();                                        /* ray.asm: the doors open near the player, else close */
    on = 0;                                          /* the HUD: lines of the last image, images per second */
    n = t_loop; spr(T_DIG + n / 100 % 10, 2, VY + 2); spr(T_DIG + n / 10 % 10, 9, VY + 2); spr(T_DIG + n % 10, 16, VY + 2);
    n = fps ? 60 / fps : 0; spr(T_DIG + n / 10 % 10, 142, VY + 2); spr(T_DIG + n % 10, 149, VY + 2);
}

/* ------------------------------------------------------------------ the ray caster (ray.asm: _cast, _render_asm) */
#pragma section code f_ramc
static void render(void)
{
    u16 tb, mb;
    rpx = px; rpy = py; rpa = pa;
    R16(0x5400) = rpx; R16(0x5402) = rpy;
    tb = shown ? 1 : 241; mb = shown ? 0x9000 : 0x9800;   /* the hidden plane */
    R16(0x5470) = RX0[rpa]; R16(0x5472) = RY0[rpa]; R16(0x5474) = DRX[rpa]; R16(0x5476) = DRY[rpa];
    R16(0x5478) = tb; R16(0x547A) = mb;
    snapr();
    R8(0x54E1) = NOBJ; R16(0x54F6) = MCOS[rpa]; R16(0x54F8) = MSIN[rpa];
    render_asm();
}
