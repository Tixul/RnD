/* POLYGONES_RASTER - R&D 20/12/2026. FILLED, SHADED 3D polygons with NO pixel drawn.
 * Plane 2 rows = pairs of solid colours (a | b) split at plane x 128, plane 1 rows = (clear | c);
 * every line, micro-DMA ch0 writes the scroll of both planes (0x8032, 4 bytes: which pair, where
 * the edge falls) and ch1 writes the WINDOW (0x8002, 4 bytes: the silhouette, outside = one
 * colour). 4 edges per line = up to 3 faces of a convex object per line. The CPU only computes,
 * once per frame, the 152 x 8 bytes (rotation, projection, culling, light, edge walk).
 * Cadence: 60 frames/s. A compute takes ~147 lines on average but up to ~203 (a frame = 199):
 * THREE buffers in a queue, the light frames pay in advance for the heavy ones.
 * Modes 6 s each in a loop (A: next mode, B: text on/off):
 *   0 CUBE        cube tumbling freely, 3 faces lit;
 *   1 PYRAMIDE    square pyramid (pitch limited: 4 sides on one line would need 5 edges);
 *   2 LES PLANS   the cube's tables with the window held open: the trick laid bare.
 * Python twin: convert.compute(mode, f) gives the same tables to the byte (bench.py).
 * Fixed RAM: 0x6000..0x6013 (dma.asm), 0x6020..0x605F (poly.asm, kernel in RAM 0x5B00),
 * 0x6080..0x653F (third buffer). Text = sprites on lines 136..151 (window always open). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef signed char s8;
typedef short s16;
typedef long s32;
#include "font.h"
#include "tables.h"
#define FONT_BASE 448
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 360
#define NMODES 3
#define BACK 0x0521            /* background: dark blue (backdrop + outside of the window) */

extern void dma_arm(void);
extern void dma_stop(void);
extern u16 dma_left0(void);
extern u16 dma_left1(void);

volatile u16 frame, t, mode, want_mode, next_req, text_on, fdraw;
volatile u16 front, have_front, made, taken, wr, shown_f, shown_mode, missed;
volatile u16 cost, cost_max, cost_acc, cost_last, cost_n, left_max;
volatile u16 tab_f[3], tab_mode[3];
u8 buf0[1216], buf1[1216], winfull[608];   /* scroll table + window table; not static (map) */
#define BUF2 0x6080UL                     /* third buffer: above the fixed RAM */
u8 *bufs[3];
u16 pal[3][NSLOT];
s16 sxy[16];                              /* 8 sx then 8 sy (xform_run) */
#define sx sxy
#define sy (sxy + 8)
s16 cut[2 + 4 * NSLOT];                   /* interval limits */
u8 ne[NSLOT], eleft[4 * NSLOT];           /* boundary edges of face s: [4s .. 4s+ne[s]) */
s16 eyt[4 * NSLOT], eyb[4 * NSLOT], ext[4 * NSLOT], esl[4 * NSLOT];
s16 fnext[NSLOT];
s16 fy0[NSLOT], fy1[NSLOT];               /* first / past-the-end line of face s */
u16 cl[NSLOT], cr[NSLOT];                 /* its current left / right edge (0xFFFF: none) */
u8 used[8];                               /* vertex on a visible face -> its height is a cut */
s16 drawn0[3], drawn1[3];                 /* lines the object occupies in each buffer */
extern void poly_run(void);
extern void poly_end(void);
extern void xform_run(void);
u32 xform_ram;                            /* its address in RAM */
#define RAM_POLY 0x5B00UL                 /* poly.asm copied here at boot */
u16 poly_size;

extern const u8 _RamcROM_START;
extern const u8 _RamcROM_END;
extern u8 _RamcRAM_START;

#pragma section code f_ramc
/* x of edge e at line y, 8.8 (wraps like the kernel's adds) ; ebs = its value at line 0.
 * Twin: convert at(). */
u16 ebs[4 * NSLOT];
#define at(e, y) ((u16)(ebs[e] + (u16)((u16)esl[e] * (u16)(y))))

static void __interrupt vblank(void);
static void empty(u8 *buf, s16 y0, s16 y1);

/* Absolute line number: frames (counted at the VBlank start, line 152) * 199 + lines since. */
static u16 now_line(void)
{
    u16 f, t;
    /* line 152: the VBlank interrupt may not have counted the frame yet -> wait it out */
    do { f = frame; t = R8(0x8009); } while (t == 152 || t == 153 || f != frame);
    return (u16)(f * 199u + (t >= 152 ? t - 152 : t + 47));
}
void compute(u16 m, u16 f, u16 b);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void number(u16 cell, u16 v);

#pragma section code f_code

void main(void)
{
    u16 i, b, t0, t1, d;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6540; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* no sound in this experiment */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) {                          /* tile 0 blank, tiles 1..3 solid colour */
        R16(0xA000 + i * 2) = 0;
        R16(0xA010 + i * 2) = 0x5555; R16(0xA020 + i * 2) = 0xAAAA; R16(0xA030 + i * 2) = 0xFFFF;
    }
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    /* plane 2 row r = (a | b), a = r / NSLOT + 1, b = r % NSLOT + 1 ; row R2BLANK stays blank.
     * Slot k: palette (k-1)/3, colour (k-1)%3+1 -> map entry = tile | palette << 9. */
    for (i = 0; i < NSLOT * NSLOT; ++i) {
        u16 a, bb, c, ea, eb;
        a = (u16)(i / NSLOT); bb = (u16)(i % NSLOT);
        ea = (u16)((a % 3 + 1) | ((a / 3) << 9));
        eb = (u16)((bb % 3 + 1) | ((bb / 3) << 9));
        for (c = 0; c < 32; ++c) R16(0x9800 + (i * 32 + c) * 2) = c < 16 ? ea : eb;
    }
    /* plane 1 row k (1..NSLOT) = (clear | slot k) ; row 0 stays blank */
    for (i = 1; i <= NSLOT; ++i) {
        u16 c, e;
        e = (u16)(((i - 1) % 3 + 1) | (((i - 1) / 3) << 9));
        for (c = 16; c < 32; ++c) R16(0x9000 + (i * 32 + c) * 2) = e;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8202) = 0xFFF; R16(0x8204) = BACK;           /* sprite palette 0: the text */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = BACK;
    for (i = 0; i < 8; ++i) R16(0x83F0 + i * 2) = BACK;
    for (i = 0; i < 152; ++i) { winfull[i * 4 + 2] = 160; winfull[i * 4 + 3] = 152; }
    bufs[0] = buf0; bufs[1] = buf1; bufs[2] = (u8 *)BUF2;
    for (i = 0; i < 152; ++i) {               /* constant part of the buffers (convert.prefill) */
        for (b = 0; b < 3; ++b) bufs[b][608 + i * 4 + 3] = 152;
    }
    for (b = 0; b < 3; ++b) for (i = HUD; i < 152; ++i) {
        u8 *p;
        if (i + DS < 152) {
            p = bufs[b] + (u16)((i + DS) * 4);
            p[0] = 128; p[1] = (u8)(4 - i); p[2] = 128; p[3] = (u8)(8 * R2BLANK + 4 - i);
        }
        if (i + DW < 152) bufs[b][608 + (i + DW) * 4 + 2] = 160;
    }
    {   /* hot C (section f_ramc, ngpc.lcf) copied to its RAM address 0x4DC0 */
        const u8 __far *s_;
        u8 *d_;
        s_ = (const u8 __far *)&_RamcROM_START; d_ = &_RamcRAM_START;
        while (s_ < (const u8 __far *)&_RamcROM_END) *d_++ = *s_++;
    }
    {   /* hot RAM: the cartridge is slow to fetch code from (poly.asm) */
        const u8 __far *src;
        src = (const u8 __far *)poly_run;
        poly_size = (u16)((u32)poly_end - (u32)poly_run);
        xform_ram = RAM_POLY + ((u32)xform_run - (u32)poly_run);
        for (i = 0; i < poly_size; ++i) R8(RAM_POLY + i) = src[i];
    }
    for (b = 0; b < 3; ++b) {
        empty(bufs[b], 0, HUD);
        for (i = 0; i < 4; ++i) bufs[b][608 + i] = bufs[b][608 + DW * 4 + i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0; text_on = 1;
    show_text();
    /* Timer0: HBlank pin (T0CLK 00), TREG0 = 1 -> INTT0 every line. Timer1: Timer0's matches
     * (T1CLK 00), TREG1 = 1 -> INTT1 every line. Both taken by the DMA only (level 0). */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    R8(0x20) = 0x83;                                   /* Timer0 + Timer1 run */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        if ((keys & 0x20) && !(previous & 0x20)) { text_on ^= 1; show_text(); }
        previous = keys;
        if (want_mode != mode) {
            mode = want_mode;
            show_text();
        }
        /* one buffer on screen, at most two waiting ; made/taken: one writer each */
        if ((u16)(made - taken) < 2) {
            b = wr;
            t0 = now_line();
            compute(mode, fdraw, b);
            t1 = now_line();
            d = (u16)(t1 - t0);                         /* lines spent computing */
            cost = d;
            if (d > cost_max && frame > 8) cost_max = d;
            cost_acc += d; ++cost_n;
            tab_f[b] = fdraw; tab_mode[b] = mode;
            ++fdraw;
            wr = (u16)(b == 2 ? 0 : b + 1);
            ++made;
        }
    }
}

#pragma section code f_ramc
/* Lines [y0, y1) of a buffer back to "empty": window open, both planes on their blank row. */
static void empty(u8 *buf, s16 y0, s16 y1)
{
    if (y0 >= y1) return;
    R16(0x6028) = 0; R16(0x602A) = 0; R16(0x602C) = 0; R16(0x602E) = (u16)(160u << 8);
    R16(0x6030) = 0; R16(0x6032) = 0; R16(0x6034) = 0; R16(0x6036) = 0;
    R8(0x6026) = (u8)(4 - y0); R8(0x6027) = (u8)(8 * R2BLANK + 4 - y0);
    R32(0x6020) = (u32)(buf + (u16)((y0 + DS) * 4));
    R8(0x6024) = (u8)(4 - y1);
    ((void (*)(void))RAM_POLY)();
}

/* Left and right edges of face s from line ya on ; fnext = where the first of them ends.
 * A function of its own ON PURPOSE: written inline, cc900 -O3 kept using the address of the OLD
 * right edge after the search (wrong slope -> faces swapped on 268 frames out of 1096). */
static void next_edges(u16 s, s16 ya)
{
    u16 e, end, l, r;
    l = r = 0xFFFF;
    e = (u16)(s * 4); end = (u16)(e + ne[s]);
    for (; e < end; ++e) {
        if (eyt[e] > ya || eyb[e] <= ya) continue;
        if (eleft[e]) { if (l == 0xFFFF) l = e; } else { if (r == 0xFFFF) r = e; }
    }
    cl[s] = l; cr[s] = r; fnext[s] = ya;
    if (l != 0xFFFF && r != 0xFFFF) fnext[s] = eyb[l] < eyb[r] ? eyb[l] : eyb[r];
}

/* One frame (twin: convert.compute). Projected vertices, visible faces (signed area < 0, colour
 * slots 1..), the boundary edges of each face (a DOWNWARD edge is its left side), the vertex
 * heights cut [0, HUD) into INTERVALS where the faces' order is constant; per interval the 4
 * boundary lines (L, E1, E2, R) go to the RAM kernel (poly.asm) which writes the entries. */
void compute(u16 m, u16 f, u16 b)
{
    const s8 __far *V;
    const u8 __far *FF;
    const u8 __far *C;
    const s8 __far *N;
    u8 *buf;
    u16 a, pb, i, j, k, nvis, cx, cy, ncut, ci;
    s16 z, nx, ny, nz, kk, lvl, ca, sa, cb, sb;
    if (m == 1) { V = PYR_V; FF = PYR_F; C = PYR_C; N = PYR_N; }
    else { V = CUBE_V; FF = CUBE_F; C = CUBE_C; N = CUBE_N; }
    a = (u16)(f & 255);
    if (m == 1) pb = (u16)(((SIN[(f * 2) & 255] >> 5) - 16) & 255);
    else pb = (u16)((f + (f >> 1)) & 255);
    cx = PATHX[f & 255]; cy = PATHY[f & 255];
    ca = SIN[(a + 64) & 255]; sa = SIN[a]; cb = SIN[(pb + 64) & 255]; sb = SIN[pb];
    R32(0x6040) = (u32)V; R32(0x6054) = (u32)sxy; R32(0x6058) = (u32)RECIP;
    R16(0x6044) = (u16)ca; R16(0x6046) = (u16)sa; R16(0x6048) = (u16)cb; R16(0x604A) = (u16)sb;
    R16(0x604C) = cx; R16(0x604E) = cy; R16(0x605E) = DCAM; R16(0x6050) = (u16)(m == 1 ? 5 : 8);
    ((void (*)(void))xform_ram)();
    /* the light turned into the object's frame (inverse rotation), once: the normals stay put */
    z = (s16)(cb * LIZ - sb * LIY) >> 8;
    nx = (s16)(ca * LIX + sa * z) >> 8;
    ny = (s16)(cb * LIY + sb * LIZ) >> 8;
    nz = (s16)(ca * z - sa * LIX) >> 8;
    nvis = 0;
    for (i = 0; i < 8; ++i) used[i] = 0;
    for (j = 0; j < 6; ++j) {
        const u8 __far *fi;
        s32 area;
        fi = FF + j * 4;
        {   /* visible = signed area of the PROJECTED polygon < 0 ; for 4 points it is exactly the
             * cross product of the diagonals (2 products instead of 8) */
            u16 p0, p1, p2, p3;
            p0 = fi[0]; p1 = fi[1]; p2 = fi[2]; p3 = fi[3];
            area = (s32)(s16)(sx[p2] - sx[p0]) * (s32)(s16)(sy[p3] - sy[p1])
                 - (s32)(s16)(sx[p3] - sx[p1]) * (s32)(s16)(sy[p2] - sy[p0]);
        }
        /* (area = twice the surface ; under 64 px2 the face is a sliver: a dotted edge) */
        if (area > -128 || nvis == NSLOT) continue;
        kk = (s16)(-(N[j * 3] * nx + N[j * 3 + 1] * ny + N[j * 3 + 2] * nz)) >> 8;
        lvl = (s16)(6 + (((kk > 0 ? kk : 0) * 10) >> 4));
        {
            u16 c0, c1, c2;
            c0 = (u16)((C[j * 3] * lvl) >> 4); if (c0 > 15) c0 = 15;
            c1 = (u16)((C[j * 3 + 1] * lvl) >> 4); if (c1 > 15) c1 = 15;
            c2 = (u16)((C[j * 3 + 2] * lvl) >> 4); if (c2 > 15) c2 = 15;
            pal[b][nvis] = (u16)(c0 | (c1 << 4) | (c2 << 8));
        }
        /* the face's boundary edges + the cuts */
        ne[nvis] = 0; fy0[nvis] = 32767; fy1[nvis] = -32767; fnext[nvis] = -32767;
        for (k = 0; k < 4; ++k) {
            u16 p, q, e;
            p = fi[k]; q = fi[(k + 1) & 3];
            used[p] = 1;
            if (sy[p] < fy0[nvis]) fy0[nvis] = sy[p];
            if (sy[p] > fy1[nvis]) fy1[nvis] = sy[p];
            if (sy[p] == sy[q]) continue;
            e = (u16)(nvis * 4 + ne[nvis]);
            eleft[e] = (u8)(sy[p] < sy[q]);
            if (!eleft[e]) { u16 tmp; tmp = p; p = q; q = tmp; }
            eyt[e] = sy[p]; eyb[e] = sy[q]; ext[e] = sx[p];
            esl[e] = (s16)(((s32)(s16)(sx[q] - sx[p]) * (s32)INV[(u16)(sy[q] - sy[p])]) >> 7);
            ebs[e] = (u16)(((u16)ext[e] << 8) + (u16)(esl[e] >> 1) - (u16)esl[e] * (u16)eyt[e]);
            ++ne[nvis];
        }
        ++nvis;
    }
    for (k = nvis; k < NSLOT; ++k) pal[b][k] = 0;
    /* the cuts: distinct heights of the vertices in use, sorted. The object stays inside
     * [0, HUD) (checked for the whole loop by convert.py). */
    ncut = 0;
    for (i = 0; i < 8; ++i) {
        s16 v;
        if (!used[i]) continue;
        v = sy[i];
        for (j = ncut; j > 0 && cut[j - 1] > v; --j) { }
        if (j > 0 && cut[j - 1] == v) continue;
        for (k = ncut; k > j; --k) cut[k] = cut[k - 1];
        cut[j] = v; ++ncut;
    }
    buf = bufs[b];
    /* lines this buffer showed the object on and that it leaves: back to empty. The others are
     * empty already, nothing to write. */
    empty(buf, drawn0[b], cut[0] < drawn1[b] ? cut[0] : drawn1[b]);
    empty(buf, cut[ncut - 1] > drawn0[b] ? cut[ncut - 1] : drawn0[b], drawn1[b]);
    drawn0[b] = cut[0]; drawn1[b] = cut[ncut - 1];
    for (ci = 0; ci + 1 < ncut; ++ci) {
        s16 ya, yb, ym;
        u16 n, s, la[NSLOT], ra[NSLOT], sl[NSLOT];
        u16 key[NSLOT];
        ya = cut[ci]; yb = cut[ci + 1];
        ym = (s16)((ya + yb - 1) >> 1);
        n = 0;
        for (s = 0; s < nvis; ++s) {
            u16 l, r, h;
            if (fy0[s] > ya || fy1[s] <= ya) continue;
            /* an edge serves until its bottom vertex: search only when one has ended */
            if (fnext[s] <= ya) next_edges(s, ya);
            l = cl[s]; r = cr[s];
            if (l == 0xFFFF || r == 0xFFFF) continue;
            /* insertion by (centre at ym, slot): stable, same as the twin's sort */
            {
                u16 kv;
                kv = (u16)((at(l, ym) >> 1) + (at(r, ym) >> 1));
                for (h = n; h > 0 && key[h - 1] > kv; --h) {
                    key[h] = key[h - 1]; la[h] = la[h - 1]; ra[h] = ra[h - 1]; sl[h] = sl[h - 1];
                }
                key[h] = kv; la[h] = l; ra[h] = r; sl[h] = (u16)(s + 1);
            }
            ++n;
        }
        if (n > 3) { la[3] = la[n - 1]; ra[3] = ra[n - 1]; sl[3] = sl[n - 1]; n = 4; }
        if (n == 0) { empty(buf, ya, yb); continue; }
        {
            u16 lr, e1, e2, c1, r1, r2;
            lr = ra[n - 1];
            e1 = n >= 2 ? ra[0] : lr;
            e2 = n >= 3 ? ra[1] : lr;
            R16(0x6028) = at(la[0], ya); R16(0x6030) = (u16)esl[la[0]];
            R16(0x602A) = at(e1, ya); R16(0x6032) = (u16)esl[e1];
            R16(0x602C) = at(e2, ya); R16(0x6034) = (u16)esl[e2];
            R16(0x602E) = at(lr, ya); R16(0x6036) = (u16)esl[lr];
            c1 = n >= 2 ? sl[1] : sl[0];
            r2 = (u16)((sl[0] - 1) * NSLOT + (c1 - 1));
            r1 = n >= 3 ? sl[2] : 0;
            R8(0x6026) = (u8)(8 * r1 + 4 - ya); R8(0x6027) = (u8)(8 * r2 + 4 - ya);
        }
        R32(0x6020) = (u32)(buf + (u16)((ya + DS) * 4));
        R8(0x6024) = (u8)(R8(0x6026) - (yb - ya));
        ((void (*)(void))RAM_POLY)();
    }
    for (k = 0; k < 4; ++k) buf[608 + k] = buf[608 + DW * 4 + k];   /* window entry 0 = line 0's */
}

#pragma section code f_code

static void __interrupt vblank(void)
{
    u16 k;
    R8(0x6F) = 0x4E;
    ++frame;
    if (frame > 4 && dma_left0() > left_max) left_max = dma_left0();
    if (made != taken) {
        if (have_front) front = (u16)(front == 2 ? 0 : front + 1);
        have_front = 1; ++taken;
    } else if (have_front) ++missed;
    if (have_front) {
        shown_f = tab_f[front]; shown_mode = tab_mode[front];
        R32(0x6000) = (u32)bufs[front];
        R32(0x6004) = shown_mode == 2 ? (u32)winfull : (u32)(bufs[front] + 608);
        for (k = 0; k < NSLOT; ++k) {
            u16 o;
            o = (u16)((k / 3) * 8 + (k % 3 + 1) * 2);
            R16(0x8280 + o) = pal[front][k];
            R16(0x8300 + o) = pal[front][k];
        }
        dma_arm();
    }
    if ((frame & 31) == 0 && cost_n) {
        cost_last = (u16)(cost_acc / cost_n); cost_acc = 0; cost_n = 0;
        if (text_on) number(18 * 32 + 12, (u16)((cost_last * 100u + 198u) / 199u));
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
}

/* Text = sprites 0..39 (rows 17-18, 20 columns), palette 0, in front. */
static void put(u16 cell, u16 tile)
{
    u16 row, col, n;
    row = (u16)(cell >> 5); col = (u16)(cell & 31);
    n = (u16)((row - 17) * 20 + col);
    R16(0x8800 + n * 4) = tile ? (u16)((tile & 0xFF) | ((0x18 | ((tile >> 8) & 1)) << 8)) : 0;
    R16(0x8802 + n * 4) = (u16)((col * 8) | ((row * 8) << 8));
}

static void show_text(void)
{
    u16 c;
    for (c = 0; c < 20; ++c) { put(17 * 32 + c, 0); put(18 * 32 + c, 0); }
    if (!text_on) return;
    if (mode == 0) text(17 * 32, "CUBE PLEIN 0 PIXEL");
    else if (mode == 1) text(17 * 32, "PYRAMIDE 0 PIXEL");
    else text(17 * 32, "LES PLANS SEULS");
    text(18 * 32, "60 I/S  CPU    %");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;
    while (*s) { c = (u16)(u8)*s++; put(cell, c == ' ' ? 0 : (u16)(c + FONT_BASE - 32)); ++cell; }
}

static void number(u16 cell, u16 v)
{
    put(cell, v >= 100 ? (u16)('0' + v / 100 + FONT_BASE - 32) : 0);
    put(cell + 1, v >= 10 ? (u16)('0' + (v / 10) % 10 + FONT_BASE - 32) : 0);
    put(cell + 2, (u16)('0' + v % 10 + FONT_BASE - 32));
}
