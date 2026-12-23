/* z80-infinite-world. An INFINITE world (65536 x 65536 tiles, a torus) generated
 * on demand. The world plane (SCR2, 32 x 32 tiles) holds the window [LX, LX+WIN-1] x [LY, LY+WIN-1]
 * (WIN = 26) around the camera; when the camera moves, a WIN-tile STRIP (column or row) entering the
 * margin is requested, computed from the world function (world.py), and copied into the map
 * through LUT (code -> map word). Four modes, 10 s each, in a loop (A: next mode):
 *   0 Z80 X2   strips by the Z80 (which also plays the music), balloon at ~2 px/frame
 *   1 TLCS X2  the SAME strips computed by the TLCS-900 in C (main loop), ~2 px/frame
 *   2 Z80 X3   Z80, ~3 px/frame
 *   3 TLCS X3  TLCS-900, ~3 px/frame
 *   4 Z80 X6   Z80, ~6 px/frame
 *   5 TLCS X6  TLCS-900, ~6 px/frame
 * If the window is not ready where the camera wants to go, the camera waits (ARRETS = stalls).
 * D-pad: steer the balloon yourself (autopilot otherwise). Text on SCR1 rows 16-18. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef signed char s8;
typedef signed short s16;
typedef signed long s32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define MODE_FRAMES 600
#define NMODES 6
#define FEED_MAX 64
#define MARGX 2                 /* window: camera tile - margin ; visible 21 x 20 tiles */
#define MARGY 3
/* Z80 shared variables, as the TLCS-900 sees them (Z80 address + 0x7000) */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_IDLE 0x7F04
#define Z_ENABLE 0x7F06
#define Z_LATE 0x7F0C
#define Z_REQW 0x7F10
#define Z_REQD 0x7F11
#define Z_ENTS 0x7B00
#define MAP2 0x9800

volatile u16 frame, t, mode, want_mode, next_req, ready, warm;
volatile u16 spins, spins_acc, spins_last, underruns, pos;
volatile u16 strips_count, strips_mark, strips_sec, stalls, applied_total;
volatile u16 free_cpu[NMODES], strips_s[NMODES], stalls_m[NMODES], idle_m[NMODES];
volatile u16 z_idle_prev, z_idle_s;
volatile u32 posx, posy;                 /* balloon / camera, 1/64 pixel */
volatile u32 camx, camy;                 /* camera in pixels (what the bench reads) */
volatile u16 lx, ly, plx, ply;           /* loaded / planned windows (tile coordinates) */
volatile u16 heading, lfsr, manual;
volatile u8 posted, consumed, c_done, wr, cwork;
volatile u32 c_lines;                    /* TLCS engine: raster lines spent in c_strip (VBlanks included) */
volatile u16 c_nstrips;
volatile u8 engine;                      /* 0 Z80, 1 TLCS */
u8 p_type[2], p_dir[2];
u16 p_a[2], p_b[2];
u8 c_ents[2][72];
u8 lv0[WIN + 1], lv1[WIN + 1], bv0[WIN + 1];

static void __interrupt vblank(void);
static void feed(u16 max);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void c_strip(u8 *ent);

void main(void)
{
    u16 i, f0, fa, la, fb, lb;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + tables, prefill the ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(MAP2 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < NWTILES * 8; ++i) R16(0xA000 + WORLD_TILE0 * 16 + i * 2) = WTILES[i];
    for (i = 0; i < 32; ++i) R16(0xA000 + SPRITE_TILE0 * 16 + i * 2) = STILES[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < NPALS * 4; ++i) R16(0x8300 + i * 2) = WPALS[i];  /* plane 2: world */
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x000;                        /* plane 1 pal 0: text */
    R16(0x8202) = 0x22E; R16(0x8204) = 0x8CF; R16(0x8206) = 0x124;   /* sprite pal 0: balloon */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x000;
    /* the balloon: 4 sprites (16 x 16) in the middle of the world view (128 lines high) */
    for (i = 0; i < 4; ++i) {
        R16(0x8800 + i * 4) = (u16)((SPRITE_TILE0 + i) | (0x18 << 8));
        R16(0x8802 + i * 4) = (u16)((72 + (i & 1) * 8) | ((56 + (i >> 1) * 8) << 8));
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    /* the camera at the middle of the world; the window is built by WIN column strips */
    posx = (u32)0x8000 * 8 * 64; posy = (u32)0x8000 * 8 * 64;
    camx = posx >> 6; camy = posy >> 6;
    heading = 20; lfsr = 0xACE1;
    lx = plx = (u16)((u16)(camx >> 3) - MARGX - WIN);
    ly = ply = (u16)((u16)(camy >> 3) - MARGY);
    mode = 0; want_mode = 0; engine = 0; warm = 1;
    R8(Z_REQW) = 0; R8(Z_REQD) = 0;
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
        if (cwork) {                                   /* TLCS engine: one strip */
            if (engine == 1 && c_done != posted) {
                /* time = frame (counted at the top of the VBlank IRQ, line 152) and lines since
                   line 152 ; at lines 152-153 the IRQ may not have counted the frame yet: read again */
                do { do { fa = frame; la = R8(0x8009); } while (fa != frame); } while ((u16)(la - 152) < 2);
                c_strip(c_ents[c_done & 1]);
                do { do { fb = frame; lb = R8(0x8009); } while (fb != frame); } while ((u16)(lb - 152) < 2);
                la = (la >= 152) ? la - 152 : la + 46;
                lb = (lb >= 152) ? lb - 152 : lb + 46;
                c_lines += (u32)((u16)(fb - fa) * 198) + lb - la;
                ++c_nstrips;
                ++c_done;
                continue;
            }
            cwork = 0;
        }
        f0 = frame;
        while (frame == f0 && !cwork) ++spins;          /* free CPU, counted (same loop in every mode) */
    }
}

/* ---------------- the world function in C (same integers and same steps as world.py / the Z80) ---------------- */
static u16 hsh(u16 gx, u16 gy, u16 salt)
{
    u16 a;
    a = PERM[(u8)(gx + salt)];
    a = PERM[(u8)(a + (gx >> 8))];
    a = PERM[(u8)(a ^ gy)];
    return PERM[(u8)(a + (gy >> 8))];
}

static u16 vfun(u16 h, u16 vm)
{
    return vm == 0 ? (u16)((h >> 1) + (h >> 2)) : vm == 1 ? (u16)(h >> 2) : (u16)(h >> 4);
}

static u16 g_col;
static u16 e16a[4], e16b[4], e4a[10], e4b[10], eca[3], ecb[3];
static u16 s16a[4], s16b[4], s4a[10], s4b[10], sca[3], scb[3];

/* grid values of one octave for both vertex lines: one hash pair per grid point */
static void grid_oct(u16 fix, u16 alo, u16 k, u16 salt, u16 vm, u16 npts, u16 *e0s, u16 *e1s)
{
    u16 s, m, fw, gw, gw1, ga, i, g, ha, hb, e0, d;
    s = (u16)(1 << k); m = (u16)(0xFFFF >> k);
    fw = fix & (s - 1); gw = fix >> k; gw1 = (u16)((gw + 1) & m); ga = alo >> k;
    for (i = 0; i < npts; ++i) {
        g = (u16)((ga + i) & m);
        if (g_col) { ha = hsh(gw, g, salt); hb = hsh(gw1, g, salt); }
        else { ha = hsh(g, gw, salt); hb = hsh(g, gw1, salt); }
        ha = vfun(ha, vm); hb = vfun(hb, vm);
        d = (u16)(hb - ha);
        e0 = (u16)((ha << k) + d * fw);
        e0s[i] = e0;
        e1s[i] = fw == s - 1 ? (u16)(hb << k) : (u16)(e0 + d);
    }
}

static void steps(const u16 *e, u16 *st, u16 n, u16 sh)
{
    u16 g;
    for (g = 0; g < n; ++g) st[g] = (u16)((u16)(e[g + 1] - e[g]) << sh);
}

/* WIN + 1 vertices of a line: height (2 accumulators) + climate -> cap -> class ; biome kept if bio */
static void vline(u8 *out, u8 *bio, const u16 *e16, const u16 *st16, const u16 *e4, const u16 *st4,
                  const u16 *ec, const u16 *stc, u16 alo)
{
    u16 a16, a4, ac, i16, i4, ic, c, i, h, ct, cap;
    a16 = (u16)((e16[0] << 4) + (alo & 15) * st16[0]);
    a4 = (u16)((e4[0] << 6) + (alo & 3) * st4[0]);
    ac = (u16)((ec[0] << 6) + (alo & 63) * stc[0]);
    i16 = 0; i4 = 0; ic = 0; c = alo & 255;
    for (i = 0; i < WIN + 1; ++i) {
        h = (u16)((u16)(a16 + a4) >> 8);
        ct = CT[(u8)(ac >> 8)];
        cap = ct & 63;
        if (cap != 63 && h > (cap << 2)) h = (u16)(cap << 2);
        out[i] = CLASS[(u8)h];
        if (bio) bio[i] = (u8)(ct >> 6);
        a4 += st4[i4]; a16 += st16[i16]; ac += stc[ic];
        c = (c + 1) & 255;
        if (!(c & 3)) { ++i4; if (!(c & 15)) { ++i16; if (!(c & 63)) ++ic; } }
    }
}

static void c_strip(u8 *ent)
{
    u16 a, b, j, c0, c1, c2, c3, lo, m, x, y, bi;
    a = (u16)((u16)ent[1] | ((u16)ent[2] << 8));
    b = (u16)((u16)ent[3] | ((u16)ent[4] << 8));
    g_col = ent[0] == 0;
    grid_oct(a, b, 4, SALT16, 0, NP16, e16a, e16b);
    grid_oct(a, b, 2, SALT4, 1, NP4, e4a, e4b);
    grid_oct(a, b, 6, SALTC, 2, NPC, eca, ecb);
    steps(e16a, s16a, NP16 - 1, 0); steps(e16b, s16b, NP16 - 1, 0);
    steps(e4a, s4a, NP4 - 1, 4); steps(e4b, s4b, NP4 - 1, 4);
    steps(eca, sca, NPC - 1, 0); steps(ecb, scb, NPC - 1, 0);
    vline(lv0, bv0, e16a, s16a, e4a, s4a, eca, sca, b);
    vline(lv1, (u8 *)0, e16b, s16b, e4b, s4b, ecb, scb, b);
    for (j = 0; j < WIN; ++j) {
        if (g_col) { c0 = lv0[j]; c1 = lv1[j]; c2 = lv0[j + 1]; c3 = lv1[j + 1]; x = a; y = (u16)(b + j); }
        else { c0 = lv0[j]; c1 = lv0[j + 1]; c2 = lv1[j]; c3 = lv1[j + 1]; x = (u16)(b + j); y = a; }
        bi = bv0[j];
        lo = c0; if (c1 < lo) lo = c1; if (c2 < lo) lo = c2; if (c3 < lo) lo = c3;
        m = (u16)((c0 > lo) | ((c1 > lo) << 1) | ((c2 > lo) << 2) | ((c3 > lo) << 3));
        if (!m && hsh(x, y, SALTD) < DENS[(u16)(bi * 8 + lo)]) m = 15;
        ent[8 + j] = (u8)(lo * 16 + m);
        ent[40 + j] = (u8)bi;
    }
}

/* ---------------- strips: post, apply ---------------- */
static void post(u16 type, u16 dir, u16 a, u16 b)
{
    u16 k;
    k = posted & 1;
    p_type[k] = (u8)type; p_dir[k] = (u8)dir; p_a[k] = a; p_b[k] = b;
    if (engine == 0) {
        R8(Z_ENTS + k * 128) = (u8)type;
        R8(Z_ENTS + k * 128 + 1) = (u8)a; R8(Z_ENTS + k * 128 + 2) = (u8)(a >> 8);
        R8(Z_ENTS + k * 128 + 3) = (u8)b; R8(Z_ENTS + k * 128 + 4) = (u8)(b >> 8);
        ++posted;
        R8(Z_REQW) = posted;
    } else {
        c_ents[k][0] = (u8)type;
        c_ents[k][1] = (u8)a; c_ents[k][2] = (u8)(a >> 8);
        c_ents[k][3] = (u8)b; c_ents[k][4] = (u8)(b >> 8);
        ++posted;
    }
}

static void apply(void)
{
    u16 k, j, col, row, a, b;
    k = consumed & 1; a = p_a[k]; b = p_b[k];
    if (p_type[k] == 0) {
        col = a & 31;
        if (engine == 0) {
            for (j = 0; j < WIN; ++j) R16(MAP2 + ((((b + j) & 31) << 5) + col) * 2) = LUT[(u16)R8(Z_ENTS + k * 128 + 40 + j) * NCODES + (u16)R8(Z_ENTS + k * 128 + 8 + j)];
        } else {
            for (j = 0; j < WIN; ++j) R16(MAP2 + ((((b + j) & 31) << 5) + col) * 2) = LUT[(u16)c_ents[k][40 + j] * NCODES + (u16)c_ents[k][8 + j]];
        }
        if (p_dir[k]) ++lx; else --lx;
    } else {
        row = (u16)((a & 31) << 5);
        if (engine == 0) {
            for (j = 0; j < WIN; ++j) R16(MAP2 + (row + ((b + j) & 31)) * 2) = LUT[(u16)R8(Z_ENTS + k * 128 + 40 + j) * NCODES + (u16)R8(Z_ENTS + k * 128 + 8 + j)];
        } else {
            for (j = 0; j < WIN; ++j) R16(MAP2 + (row + ((b + j) & 31)) * 2) = LUT[(u16)c_ents[k][40 + j] * NCODES + (u16)c_ents[k][8 + j]];
        }
        if (p_dir[k]) ++ly; else --ly;
    }
    ++consumed; ++strips_count; ++applied_total;
}

static u16 sabs(s16 v) { return (u16)(v < 0 ? -v : v); }

/* Plan strips towards the window wanted around the camera (MARGX / MARGY tiles of margin), 4 in flight max. */
static void plan(void)
{
    s16 dx, dy;
    while ((u8)(posted - consumed) < 2) {
        dx = (s16)((u16)((u16)(camx >> 3) - MARGX) - plx);
        dy = (s16)((u16)((u16)(camy >> 3) - MARGY) - ply);
        if (warm) dy = 0;
        if (!dx && !dy) break;
        if (sabs(dx) >= sabs(dy)) {
            if (dx > 0) { post(0, 1, (u16)(plx + WIN), ply); ++plx; }
            else { --plx; post(0, 0, plx, ply); }
        } else {
            if (dy > 0) { post(1, 1, (u16)(ply + WIN), plx); ++ply; }
            else { --ply; post(1, 0, ply, plx); }
        }
    }
}

static u8 done_count(void)
{
    return engine == 0 ? R8(Z_REQD) : c_done;
}

/* The balloon moves if the window around its next camera position is loaded; else: a stall. */
static void move(void)
{
    s16 vx, vy;
    u32 nx, ny;
    u16 sp, keys, tx, ty;
    sp = mode < 2 ? 2 : mode < 4 ? 3 : 6;              /* in half steps: X2 = 2, X3 = 3, X6 = 6 */
    keys = R8(0x6F82) & 0x0F;
    if (keys) {
        manual = 120;
        vx = (keys & 8) ? 127 : (keys & 4) ? -127 : 0;
        vy = (keys & 2) ? 127 : (keys & 1) ? -127 : 0;
    } else {
        if (manual) --manual;
        if ((frame & 127) == 0) {
            lfsr = (u16)((lfsr >> 1) ^ ((lfsr & 1) ? 0xB400 : 0));
            heading = (u16)((heading + (lfsr & 63) - 32) & 255);
        }
        vx = COSB[heading]; vy = COSB[(heading + 192) & 255];
    }
    vx = (s16)((s16)(vx * (s16)sp) / 2); vy = (s16)((s16)(vy * (s16)sp) / 2);
    nx = posx + (s32)vx; ny = posy + (s32)vy;
    tx = (u16)(nx >> 9); ty = (u16)(ny >> 9);
    if ((u16)(tx - lx) <= WIN - 21 && (u16)(ty - ly) <= WIN - 20) {
        posx = nx; posy = ny;
    } else {
        ++stalls;
    }
    camx = posx >> 6; camy = posy >> 6;
}

static void __interrupt vblank(void)
{
    u16 n, z;
    u8 d;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                            /* the Z80: one music frame */
    /* camera and scroll FIRST: with a busy song and 2 strips to copy, this handler can last
       longer than the VBlank, and a late scroll write tears the top lines. move() checks the
       window as it was before this frame's copies (they only add tiles outside the view). */
    if (!warm && !(want_mode != mode)) move();
    R8(0x8034) = (u8)camx; R8(0x8035) = (u8)camy;
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    d = done_count();
    for (n = 0; n < 2 && consumed != d; ++n) apply();
    if (warm && lx == (u16)((u16)(camx >> 3) - MARGX) && consumed == posted) { warm = 0; ready = 1; }
    if (want_mode != mode) {
        if (consumed == posted) {                      /* drained: switch the engine */
            mode = want_mode; engine = (u8)(mode & 1);
            if (engine == 0) { R8(Z_REQW) = posted; R8(Z_REQD) = posted; }
            else c_done = posted;
            R8(Z_ENABLE) = (u8)(engine == 0);
            strips_count = 0; strips_mark = 0; stalls = 0;
            show_text();
        }
    } else {
        plan();
    }
    if (engine == 1 && c_done != posted) cwork = 1;
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) free_cpu[mode] = spins_last;
    }
    if ((frame & 63) == 0) {
        z = R16(Z_IDLE); z_idle_s = (u16)(z - z_idle_prev); z_idle_prev = z;
        if (t > 64) idle_m[mode] = z_idle_s;
    }
    if (frame % 60 == 0) { strips_sec = (u16)(strips_count - strips_mark); strips_mark = strips_count; }
    if (t == 540) { strips_s[mode] = strips_count; stalls_m[mode] = stalls; }
    if (ready && want_mode == mode && (next_req || ++t >= MODE_FRAMES)) {
        next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1);
    }
    if ((frame & 7) == 0) {
        num(16 * 32 + 2, (u16)(camx >> 3), 5);
        num(16 * 32 + 10, (u16)(camy >> 3), 5);
        num(17 * 32 + 17, strips_sec, 3);
        num(18 * 32 + 4, spins_last, 5);
        num(18 * 32 + 17, stalls, 3);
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
    text(16 * 32, "X       Y           ");
    text(17 * 32, mode == 0 ? "Z80  X2 " : mode == 1 ? "TLCS X2 " : mode == 2 ? "Z80  X3 " : mode == 3 ? "TLCS X3 "
                  : mode == 4 ? "Z80  X6 " : "TLCS X6 ");
    text(17 * 32 + 8, "BANDES/S    ");
    text(18 * 32, "CPU       ARRETS    ");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) {
        c = (u16)(u8)*s++;
        R16(0x9000 + cell * 2) = c == ' ' ? (u16)FONT_BASE : (u16)(c + FONT_BASE - 32);
        ++cell;
    }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9000 + (--cell) * 2) = (u16)('0' + v % 10 + FONT_BASE - 32); v /= 10; }
}
