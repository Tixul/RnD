/* VOXEL_CHASSE - R&D 21/12/2026. A dogfight over the voxel landscape of ../../4-voxel/voxel-flight: enemies cut out
 * pixel by pixel by the mountains in front of them, music and effects on the Z80, richer scenery.
 * 40 columns of 4 px, 88 lines, 29 samples per column (vox.asm, in RAM), 30 images/s locked.
 * Hiding: while it draws, the kernel records the top of every column at 5 distances; vox_ray walks
 * the last samples up to the object's own distance; its picture (13 sizes in ROM) is then trimmed
 * column by column in RAM and sent to character RAM at the flip (4 objects x 4 tiles).
 * Plane 2: clouds and far range (scroll = heading), then the panel: the end interrupt of the backdrop
 * DMA (line ~112) puts the scroll back to 0. Backdrop table: 8 phases, the sea glitters.
 * Pad: left/right turn, up/down climb/dive, A fire, B faster. 5 s untouched: demonstration.
 * Fixed RAM: 0x4400..0x5A3F rows, 0x5A80.. kernel, 0x6500..0x6553 parameters, ..0x69FF record of tops. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "data.h"
#include "son_chasse.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SET_ADDR(s) ((s) ? 0xA000UL + SETB * 16UL : 0xA000UL + SETA * 16UL)
#define AUTO_AFTER 300
#define CUT_AT 346                      /* lines per image (2 frames = 398) */
#define CUT2_AT 360
#define CLEAR 24                        /* lowest flight above the ground ahead */
#define NREC (NSEG - 1)                 /* words recorded per column */
#define NOBJ 4                          /* 0..2 enemies, 3 their shot */
#define NSPR 30
#define FRONT 0x1800u
#define AIMX 80
#define AIMY HZ

extern void vox_draw(void);
extern void vox_end(void);
extern void vox_run(void);
extern void vox_run2(void);
extern void vox_cam(void);
extern void vox_seg(void);
extern void vox_ray(void);
extern void vox_copy(void);
extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, ready, front, last_flip, missed, images, images_s, left_max, isr_max, tc_n, tc_line;
volatile u16 made_seg, shown_seg, far_cut;
volatile u16 made_u, made_v, made_a, made_h, shown_u, shown_v, shown_a, shown_h, shown_n;
volatile u16 cost, cost_max, cost_acc, cost_n, cost_avg, vox_size, idle, autop, ship_x, bank;
u16 cu, cv, ang, speed;                 /* position 8.8, heading 8.8, 1/256 texel per image */
s16 cam, turn;
u16 tick, rnd;
u16 ptop[80];                           /* row of the last top of each column, per tile set */
s16 cam_done;
u32 ray_at, copy_at;
/* objects: type 0 none, 1 enemy, 2 explosion, 3 shot */
u16 otype[NOBJ], ou[NOBJ], ov[NOBJ], oa[NOBJ], otime[NOBJ], ohit[NOBJ];
s16 oh[NOBJ], oz[NOBJ], ox[NOBJ];       /* height ; distance and side, 1/8 texel */
s16 osx[NOBJ], osy[NOBJ];
u16 ovis[NOBJ];                         /* its middle can be seen */
s16 fdu, fdv, fdh, fh;                  /* the enemy shot: steps ; height in 1/16 */
u16 objb[NOBJ * 32];                    /* the trimmed pictures (4 tiles each) */
u16 inf[NOBJ * 8], shown_inf[NOBJ * 8]; /* kind + 1, u, v, h, z8, sx, sy, size: for the bench */
u16 oam[NSPR * 2], opal[16];
u16 score, shield, safe, over, locked, shot, reload, kills, hurt;

static void __interrupt vblank(void);
static void __interrupt line112(void);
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

static u16 dice(void)
{
    rnd = (u16)((rnd >> 1) ^ ((rnd & 1) ? 0xB400u : 0u));
    return rnd;
}

/* through a call, cc900 keeps the 16 x 16 instruction (written in place: C9H_mulls, not linked) */
static s32 mul16(s16 a, s16 b) { return (s32)a * (s32)b; }

static s16 absw(s16 v) { return v < 0 ? (s16)-v : v; }

static void copy(const void *src, u32 dst, u16 words)
{
    R32(0x6528) = (u32)src; R32(0x652C) = dst; R16(0x6530) = words;
    ((void (*)(void))copy_at)();
}

static void new_game(void)
{
    score = 0; shield = 5; over = 0; safe = 60; kills = 0;
}

/* An enemy comes in ~96 texels ahead, 45 degrees either side. */
static void spawn(u16 k)
{
    u16 a, g;
    a = (u16)((ang >> 8) + (dice() & 63) - 32) & 255;
    ou[k] = (u16)(cu + (u16)(SIN[a] * 96));
    ov[k] = (u16)(cv - (u16)(SIN[(a + 64) & 255] * 96));
    oa[k] = (u16)(dice() << 6);
    g = (u16)(ground(ou[k], ov[k]) + 20); if (g > 136) g = 136;
    oh[k] = (s16)g; otype[k] = 1; ohit[k] = 0; oz[k] = 0;
}

static void enemies(void)
{
    u16 k, a, f;
    s16 g, w;
    for (k = 0; k < 3; ++k) {
        if (otype[k] == 0) { if (--otime[k] == 0) spawn(k); continue; }
        if (otype[k] == 2) { if (++otime[k] >= 14) { otype[k] = 0; otime[k] = (u16)(20 + (dice() & 31)); } continue; }
        if (absw((s16)(ou[k] - cu)) > 29000 || absw((s16)(ov[k] - cv)) > 29000) { spawn(k); continue; }
        oa[k] = (u16)(oa[k] + (u16)(SIN[(u16)(tick * 2 + k * 85) & 255] >> 1));
        a = oa[k] >> 8;
        ou[k] = (u16)(ou[k] + (u16)((s16)(SIN[a] * 3) >> 3));
        ov[k] = (u16)(ov[k] - (u16)((s16)(SIN[(a + 64) & 255] * 3) >> 3));
        g = (s16)(ground(ou[k], ov[k]) + 10);
        w = (s16)(cam + (k == 0 ? -4 : k == 1 ? 6 : 1));
        if (w > 138) w = 138;
        if (w < g) w = g;
        if (oh[k] < g) oh[k] += 2; else if (oh[k] < w) ++oh[k]; else if (oh[k] > w) --oh[k];
        if (ohit[k] && --ohit[k] == 0) {
            otype[k] = 2; otime[k] = 0; score += 100; ++kills; son_sfx(SFX_BOUM, 2); continue;
        }
        /* it shoots at where we will be */
        if (otype[3] == 0 && !over && ovis[k] && oz[k] > 200 && oz[k] < 640 && (dice() & 31) == 0) {
            s16 n, s, c;
            n = (s16)(oz[k] / 20);
            s = (s16)(SIN[ang >> 8] * 5) >> 3; c = (s16)(SIN[((ang >> 8) + 64) & 255] * 5) >> 3;
            fdu = (s16)((s16)(cu - ou[k]) / n + s); fdv = (s16)((s16)(cv - ov[k]) / n - c);
            fdh = (s16)(((cam - 3 - oh[k]) * 16) / n); fh = (s16)(oh[k] * 16);
            ou[3] = ou[k]; ov[3] = ov[k]; oh[3] = oh[k]; otype[3] = 3; otime[3] = (u16)(n + 8);
        }
    }
    if (otype[3]) {
        ou[3] = (u16)(ou[3] + (u16)fdu); ov[3] = (u16)(ov[3] + (u16)fdv); fh += fdh; oh[3] = fh >> 4;
        f = 0;
        if (--otime[3] == 0 || oh[3] < (s16)ground(ou[3], ov[3])) f = 1;
        else if (!safe && !over && absw((s16)(ou[3] - cu)) < 1500 && absw((s16)(ov[3] - cv)) < 1500 && absw((s16)(oh[3] - cam)) < 14) {
            f = 1; safe = 40; hurt = 8;
            if (shield) --shield;
            if (shield == 0) { over = 120; son_sfx(SFX_PERDU, 3); } else son_sfx(SFX_TOUCHE, 2);
        }
        if (f) otype[3] = 0;
    }
}

static void fly(u8 keys)
{
    s16 want, s, c, g, k, best, d;
    u16 u, v, t;
    if (keys & 0x3F) { if (autop) new_game(); idle = 0; } else if (idle < AUTO_AFTER) idle += 2;
    autop = idle >= AUTO_AFTER;
    ++tick; dice();
    s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255];
    speed = 160; t = 3;
    if (autop) {                                       /* the demonstration hunts the nearest enemy */
        best = 32767;
        for (k = 0; k < 3; ++k) if (otype[k] == 1) {
            d = (s16)(absw((s16)(ou[k] - cu)) >> 1) + (s16)(absw((s16)(ov[k] - cv)) >> 1);
            if (d < best) { best = d; t = (u16)k; }
        }
        want = 0; keys = 0;
        if (t < 3) {
            if (oz[t] >= Z8MIN && absw(ox[t]) < oz[t]) want = (s16)((osx[t] - AIMX) * 4);
            else want = ox[t] > 0 ? 200 : -200;
            if (want > 200) want = 200;
            if (want < -200) want = -200;
            if (oh[t] > cam + 2) keys = 1; else if (oh[t] < cam - 2) keys = 2;
        }
        if (locked) keys |= 0x10;
    } else {
        want = (keys & 4) ? -200 : (keys & 8) ? 200 : 0;
        if (keys & 0x20) speed = 320;
    }
    if (turn < want) turn += 14; else if (turn > want) turn -= 14;
    if (turn < want + 14 && turn > want - 14) turn = want;
    ang = (u16)(ang + turn);
    cu = (u16)(cu + (u16)((s16)((s32)s * (s32)(s16)speed >> 8)));
    cv = (u16)(cv - (u16)((s16)((s32)c * (s32)(s16)speed >> 8)));
    /* never under the ground: the highest of 4 points ahead + a margin */
    g = 0; u = cu; v = cv;
    for (k = 0; k < 4; ++k) {
        u16 h;
        h = ground(u, v); if ((s16)h > g) g = (s16)h;
        u = (u16)(u + (u16)(s * 6)); v = (u16)(v - (u16)(c * 6));
    }
    g += CLEAR;
    if (keys & 2) { if (cam > g) cam -= 2; }
    else if (keys & 1) { cam += 2; }
    if (cam < g) cam += (s16)(g - cam > 6 ? 3 : 1);
    if (cam > 149) cam = 149;
    if (cam < (s16)ground(cu, cv) + 4) cam = (s16)(ground(cu, cv) + 4);
    ship_x = (u16)(72 + (turn >> 5)); bank = turn > 70 ? 2 : turn < -70 ? 1 : 0;   /* the inner wing down */
    if (safe) --safe;
    if (hurt) --hurt;
    if (over && --over == 0) new_game();
    if (reload) --reload;
    if (shot && ++shot > 5) shot = 0;
    if ((keys & 0x10) && !reload && !over) {
        reload = 7; shot = 1; son_sfx(SFX_TIR, 1);
        if (locked) ohit[locked - 1] = 4;
    }
}

/* The view distance follows the load: 140 texels, 108, 76 or 56. far_cut = segments
 * dropped. Before a segment the kernel tests the byte b1..b4 minus (cam - 128): the highest summit,
 * or cam - 128 itself = 0 after the subtraction = 'nothing can show': the ray stops. */
static void adapt(void)
{
    static u16 before, was, was_cost, price[4], slow;   /* price[w] = lines saved by going from w - 1 to w */
    u16 want, k, est;
    const u16 __far *p;
    u8 stop;
    est = cost > before ? (u16)(cost + cost - before) : cost;   /* a rising load keeps rising */
    before = cost;
    if (cam < cam_done) est += 18;                     /* diving: the ground comes nearer, it costs more */
    want = far_cut;
    if (want > was) {                                  /* a segment was dropped: what did it cost? */
        k = was_cost > cost ? (u16)(was_cost - cost) : 0;
        if (want > was + 1) k >>= 1;
        if (k < 60) k = 60;
        if (k > 130) k = 130;
        price[want] = k; if (want > was + 1) price[want - 1] = k;
    }
    else if (want < was && cost > was_cost + 60) price[was] = (u16)(cost - was_cost);   /* reopened: its price today */
    was = want; was_cost = cost;
    if ((++slow & 7) == 0) for (k = 1; k < 4; ++k) if (price[k] > 60) --price[k]; else price[k] = 60;   /* forgotten slowly */
    if (est > CUT_AT) { if (want < 3) ++want; if (est > CUT2_AT && want < 3) ++want; }
    else if (want && est + price[want] < CUT_AT) --want;       /* back only if it fits: no flicker */
    far_cut = want; stop = (u8)(cam - 128);
    p = (const u16 __far *)vox_seg;
    for (k = 2; k < NSEG; ++k) R8(KER + p[k - 2]) = (u8)(k >= NSEG - want ? stop : SUMMIT);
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
    R16(0x650C) = set ? (u16)(u32)(ptop + 40) : (u16)(u32)ptop;
    ((void (*)(void))KER)();
}

/* Projection of object k, its picture trimmed by the land, 'inf' for the bench (twins: project, cut). */
static void show(u16 k, const u16 *last)
{
    s16 s, c, ru, rv, z, x, sx, sy, x0, y0, col, lim, first, past;
    u16 kind, size, n, i, r, iv, seg, more;
    u16 *o, *p;
    u32 rays;
    p = inf + (u16)(k << 3); p[0] = 0; ovis[k] = 0;
    if (otype[k] == 0) return;
    s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255];
    ru = (s16)(ou[k] - cu); rv = (s16)(ov[k] - cv);
    z = (s16)(((s32)ru * (s32)s - (s32)rv * (s32)c) >> 13);
    x = (s16)(((s32)ru * (s32)c + (s32)rv * (s32)s) >> 13);
    oz[k] = z; ox[k] = x;
    if (z < Z8MIN || z > Z8MAX) return;
    iv = INV[(u16)z];
    sx = (s16)(((s32)x * (s32)(s16)iv) >> 10);
    if (sx > 90 || sx < -90) { osx[k] = sx > 0 ? 170 : -10; return; }
    sx += 80;
    sy = (s16)(oh[k] - cam);
    sy = (s16)(mul16(sy, (s16)iv) >> 9);
    osx[k] = sx;
    if (sy > 60 || sy < -50) return;
    sy = (s16)(TOPL + VIEW_H - HOR - sy);
    osy[k] = sy;
    size = SIZE_OF[(u16)z >> 3];
    if (otype[k] == 1) kind = (u16)((((oa[k] - ang) >> 8) & 64) ? 1 : 0);
    else if (otype[k] == 2) kind = otime[k] < 6 ? 2 : 3;
    else kind = 4;
    o = objb + (u16)(k << 5);
    copy((const void *)(FRAMES + (u32)(u16)((u16)(kind * 13 + size) << 6)), (u32)o, 32);
    n = KOF[(u16)z >> 3]; r = SEGK[NSEG - far_cut]; if (n > r) n = r;
    for (seg = NSEG - 1; seg && SEGK[seg] > n; --seg) { }
    more = seg ? (u16)(n - SEGK[seg]) : 0;                       /* samples left after the recorded top */
    rays = PROJ + 96 + (u32)(u16)(ang & 0xFF00);
    R16(0x651C) = SEGZ[seg]; R16(0x651E) = SEGS_[seg]; R8(0x6524) = (u8)(cam - 128);
    x0 = sx - 8; y0 = sy - 8; ovis[k] = 1;
    /* the picture only fills a centred square of size + 4 pixels: nothing to trim outside it */
    first = (s16)((12 - size) >> 1); past = (s16)(first + size + 4);
    for (col = (s16)(x0 + first) >> 2; col <= (s16)((x0 + past - 1) >> 2); ++col) {
        if (col < 0 || col >= 40) continue;
        /* the finished column does not even reach the object: nothing to trim (most of the time) */
        r = last[col]; lim = (s16)(TOPL + VIEW_H - (s16)((u16)(r - ROWS) >> 6) - y0);
        if (lim >= past) continue;
        i = (u16)(col * NREC);
        r = seg ? R16(REC - 2 * (i + seg)) : ROWS;
        if (more) {
            R32(0x6518) = rays + (u32)(u16)(col * 4); R16(0x6520) = r;
            R8(0x6522) = SEGK[seg]; R8(0x6523) = (u8)more;
            ((void (*)(void))ray_at)();
            r = R16(0x6520);
        }
        lim = (s16)(TOPL + VIEW_H - (s16)((u16)(r - ROWS) >> 6) - y0);
        if (col == (s16)(sx >> 2) && lim < 9) ovis[k] = 0;
        if (lim >= past) continue;
        if (lim < first) lim = first;
        {
            u16 kl, kr;
            i = (u16)(col * 4 - x0 + 3); kl = KEEPL[i]; kr = KEEPR[i];
            for (r = (u16)lim; r < (u16)past; ++r) { i = (u16)(r + (r & 8)); o[i] &= kl; o[i + 8] &= kr; }
        }
    }
    p[0] = (u16)(kind + 1); p[1] = ou[k]; p[2] = ov[k]; p[3] = (u16)oh[k];
    p[4] = (u16)z; p[5] = (u16)sx; p[6] = (u16)sy; p[7] = size;
}

static void sprite(u16 n, u16 tile, s16 x, s16 y, u16 pal)
{
    u16 *o;
    o = oam + (u16)(n << 1);
    if (tile == 0 || x <= -8 || x >= 160 || y <= -8 || y >= 152) { o[0] = 0; return; }
    o[0] = tile; o[1] = (u16)((x & 255) | (y << 8));
    ((u8 *)opal)[n] = (u8)pal;
}

/* A block of 2 x 2 sprites: the last three are CHAINED (offsets from the one before), only the
 * first one holds a position. tile = 0: hidden. */
static void block(u16 n, u16 tile, s16 x, s16 y)
{
    u16 *o;
    o = oam + (u16)(n << 1);
    if (tile == 0) { o[0] = 0; o[2] = 0; o[4] = 0; o[6] = 0; return; }
    o[0] = tile; o[1] = (u16)((x & 255) | (y << 8));
    tile |= 0x600u;                                    /* H.ch and V.ch */
    o[2] = (u16)(tile + 1); o[4] = (u16)(tile + 2); o[6] = (u16)(tile + 3);
}

/* The sprite table of the image: 0..3 plane, 4..7 sight, 8..9 our shots, 10..25 objects, 26..29 radar.
 * The fixed part (offsets of the blocks, sight, palettes) is written once by sprites_init. */
static void sprites(void)
{
    u16 k, i, a;
    u16 *o;
    s16 x, y;
    u8 *pal;
    pal = (u8 *)opal;
    a = over || (safe & 2) ? 0 : bank ? (u16)((SHIP_BASE + 4) | FRONT) : (u16)(SHIP_BASE | FRONT);
    block(0, a, (s16)ship_x, 92);
    if (a && bank == 2) {                              /* mirrored: the columns change places */
        o = oam; o[0] += 0x8001u; o[2] += 0x7FFFu; o[4] += 0x8001u; o[6] += 0x7FFFu;
    }
    locked = 0;
    for (k = 0; k < 3; ++k)
        if (otype[k] == 1 && ovis[k] && !ohit[k] && oz[k] < 720 && absw((s16)(osx[k] - AIMX)) < 13 && absw((s16)(osy[k] - AIMY)) < 13) locked = (u16)(k + 1);
    i = locked ? 0x0303u : 0x0202u; opal[2] = i; opal[3] = i;
    a = shot ? (u16)(SHOT_BASE | FRONT) : 0;           /* from the wings to the sight */
    x = (s16)ship_x; y = (s16)(98 - (s16)shot * 7);
    sprite(8, a, (s16)(x - 4 + ((80 - x) * (s16)shot) / 6), y, 3);
    sprite(9, a, (s16)(x + 12 + ((64 - x) * (s16)shot) / 6), y, 3);
    for (k = 0; k < NOBJ; ++k) {
        i = (u16)(k << 2);
        block((u16)(10 + i), inf[(u16)(k << 3)] ? (u16)((DYN_BASE + i) | FRONT) : 0, (s16)(osx[k] - 8), (s16)(osy[k] - 8));
        opal[(u16)(5 + (i >> 1))] = opal[(u16)(6 + (i >> 1))] = otype[k] == 1 ? 0x0101u : 0x0303u;
    }
    for (k = 0; k < 3; ++k) {                          /* radar: 8 texels per pixel */
        x = ox[k] >> 6; y = oz[k] >> 6;
        o = oam + (u16)(52 + (k << 1));
        if (otype[k] == 1 && x > -15 && x < 15 && y > -13 && y < 15) { o[0] = DOT_BASE | FRONT; o[1] = (u16)((143 + x) | ((135 - y) << 8)); }
        else o[0] = 0;
    }
}

static void sprites_init(void)
{
    u16 k, i;
    u16 *o;
    for (k = 0; k < 7; ++k) {                          /* blocks at 0, 4, 10, 14, 18, 22: (+8,0) (-8,+8) (+8,0) */
        if (k == 2) continue;
        o = oam + (u16)((k < 2 ? k * 4 : k * 4 - 2) << 1);
        o[3] = 8; o[5] = 0x08F8u; o[7] = 8;
    }
    for (i = 0; i < 4; ++i)
        sprite((u16)(4 + i), (u16)(CROSS_BASE | FRONT | ((i & 1) ? 0x8000u : 0u) | ((i & 2) ? 0x4000u : 0u)),
               (s16)(AIMX - 8 + (i & 1) * 8), (s16)(AIMY - 8 + (i >> 1) * 8), 2);
    sprite(29, (u16)(DOT_BASE | FRONT), 143, 135, 2);
    opal[13] = 0x0303u; opal[14] = 0x0203u;
}

/* One image into tile set 'set', objects and sprite table included. */
static void image(u8 keys, u16 set)
{
    u16 k;
    fly(keys);
    enemies();
    adapt();
    draw(set);
    for (k = 0; k < NOBJ; ++k) show(k, set ? ptop + 40 : ptop);
    sprites();
    made_u = cu; made_v = cv; made_a = ang; made_h = (u16)cam; made_seg = (u16)(NSEG - far_cut);
}

static void color3(u16 at, u16 a, u16 b, u16 c)
{
    R16(at + 2) = a; R16(at + 4) = b; R16(at + 6) = c;
}

void main(void)
{
    u16 i, r, c, t0, d;
    for (i = 0x4000; i < 0x6A00; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_CHASSE, SONG_CHASSE_LEN, SONG_CHASSE_LOOP);
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(GLYPH); ++i) R8(0xA000 + FONT_BASE * 16 + i) = GLYPH[i];
    for (i = 0; i < sizeof(SHIP); ++i) R8(0xA000 + SHIP_BASE * 16 + i) = SHIP[i];
    for (i = 0; i < sizeof(MISC); ++i) R8(0xA000 + CROSS_BASE * 16 + i) = MISC[i];
    for (i = 0; i < sizeof(FARTILES); ++i) R8(0xA000 + FAR_BASE * 16 + i) = FARTILES[i];
    for (r = 0; r < 11; ++r)                           /* set 0 at rows 0..10, set 1 at 16..26 */
        for (c = 0; c < 20; ++c) {
            R16(0x9000 + (r * 32 + c) * 2) = (u16)(SETA + c * 11 + r);
            R16(0x9000 + ((r + 16) * 32 + c) * 2) = (u16)(SETB + c * 11 + r);
        }
    for (i = 0; i < 256; ++i) R16(0x9800 + i * 2) = FARMAP[i] ? (u16)((FAR_BASE - 1 + FARMAP[i]) | 0x400u) : 0;
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    color3(0x8200, 0x222, 0x23E, 0xFFF);               /* the plane */
    color3(0x8208, 0x413, 0xD4A, 0xFEF);               /* enemies */
    color3(0x8210, 0x666, 0xBBB, 0xFFF);               /* sight, own dot */
    color3(0x8218, 0x02B, 0x0AF, 0x5FF);               /* fire */
    R16(0x8282) = CDARK; R16(0x8284) = TERDMA[0]; R16(0x8286) = TERDMA[1];
    color3(0x8300, 0xFFF, 0x311, 0); color3(0x8308, 0xFFF, 0x241, 0);   /* plane 2: panel, radar */
    color3(0x8310, HAZY[0], HAZY[1], HAZY[2]);                          /* range, clouds */
    R16(0x83E0) = SKYDMA[0];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (r = 15; r < 19; ++r) for (c = 0; c < 32; ++c) R16(0x9800 + (r * 32 + c) * 2) = (u16)(c >= 16 && c < 20 ? FONT_BASE | 0x200u : FONT_BASE);
    text(15 * 32 + 1, "SCORE 00000"); text(17 * 32 + 1, "ALT     CAP"); text(18 * 32 + 1, "   I/S     %");
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = (u8)(0 - 32); R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {
        const u8 __far *src;
        src = (const u8 __far *)vox_draw;
        vox_size = (u16)((u32)vox_end - (u32)vox_draw);
        for (i = 0; i < vox_size; ++i) R8(KER + i) = src[i];
        ray_at = KER + ((u32)vox_ray - (u32)vox_draw); copy_at = KER + ((u32)vox_copy - (u32)vox_draw);
        src = (const u8 __far *)ROWS_ROM;
        for (i = 0; i < (VIEW_H + 1) * 64; ++i) R8(ROWS + i) = src[i];
        for (i = 0; i <= VIEW_H; ++i)                  /* where each line's store is */
            {
            R16(ROWS + i * 64 + ENT) = (u16)((u16)KER + (u16)((u32)vox_run - (u32)vox_draw) - i * 3);
            R8(ROWS + i * 64 + ENT - 1) = 0x1A; R8(ROWS + i * 64 + ENT2 - 1) = 0x1A;   /* jp */
            R16(ROWS + i * 64 + ENT2) = (u16)((u16)KER + (u16)((u32)vox_run2 - (u32)vox_draw) - i * 3);
            }
        for (i = 0; i < 80; ++i) ptop[i] = ROWS;
        cam_done = -1;
    }
    rnd = 0x1D2B; cu = 40 << 8; cv = 60 << 8; ang = 0; cam = 100; idle = AUTO_AFTER; autop = 1;
    new_game(); sprites_init();
    otime[0] = 1; otime[1] = 20; otime[2] = 45;
    image(0, 0);
    copy(objb, 0xA000UL + DYN_BASE * 16UL, NOBJ * 32); copy(inf, (u32)shown_inf, NOBJ * 8);
    shown_u = cu; shown_v = cv; shown_a = ang; shown_h = (u16)cam; shown_seg = made_seg;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    /* Timer0: HBlank pin, TREG0 = 1 ; Timer1: Timer0's matches, TREG1 = 1. Level 0: DMA only. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FF4 = (u32)line112;            /* INTTC1: end of DMA channel 1 */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x79) = 0x50;                                   /* INTTC1 level 5 */
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (ready) continue;
        t0 = now_line();
        image(R8(0x6F82), (u16)(front ^ 1));
        d = (u16)(now_line() - t0);
        cost = d; if (d > cost_max) cost_max = d;
        cost_acc += d; ++cost_n;
        ready = 1;
    }
}

static void __interrupt line112(void)                  /* plane 2: from the sky to the panel */
{
    u8 l;
    l = R8(0x8009);
    if (l < 100 || l >= 152) return;                   /* the dummy transfer of dma2_arm, in VBlank */
    R8(0x8034) = 0; tc_line = l; ++tc_n;
}

static void __interrupt vblank(void)
{
    u16 k;
    R8(0x6F) = 0x4E;
    ++frame;
    son_vblank();                                      /* the Z80's clock first */
    if (frame > 2) {
        k = dma2_left0(); if (k > left_max) left_max = k;
        k = dma2_left1(); if (k > left_max) left_max = k;
    }
    k = (u16)((frame >> 3) & 7); k = (u16)(k * 152);
    R32(0x6540) = (u32)TERDMA; R32(0x6544) = (u32)(SKYDMA + k);
    dma2_arm();
    if ((u16)(frame - last_flip) >= 2) {               /* locked: one image every 2 frames */
        if (ready) {
            front ^= 1;
            R8(0x8033) = (u8)(front ? 96 : 0 - 32);    /* the flip: one byte */
            copy(oam, 0x8800UL, NSPR * 2); copy(opal, 0x8C00UL, 15);
            copy(objb, 0xA000UL + DYN_BASE * 16UL, NOBJ * 32);
            copy(inf, (u32)shown_inf, NOBJ * 8);
            shown_u = made_u; shown_v = made_v; shown_a = made_a; shown_h = made_h; shown_seg = made_seg; ++shown_n;
            last_flip = frame; ready = 0; ++images;
        } else if (frame > 8) ++missed;
    }
    R8(0x8034) = (u8)((shown_a >> 8) * 3);             /* sky and far range turn with us */
    if (frame % 60 == 0) { images_s = images; images = 0; }
    R16(0x8304) = hurt ? 0x22Cu : 0x311u;              /* the panel flashes when we are hit */
    k = (u16)(frame & 15);
    if (k == 0) num(17 * 32 + 5, shown_h, 3);
    else if (k == 2) num(17 * 32 + 13, (u16)(((shown_a >> 8) * 45u) >> 5), 3);
    else if (k == 4) num(18 * 32 + 1, images_s, 2);
    else if (k == 6 && cost_n >= 16) { cost_avg = (u16)(cost_acc / cost_n); cost_acc = 0; cost_n = 0; }
    else if (k == 8) num(18 * 32 + 9, (u16)((cost_avg * 50u + 99u) / 199u), 3);
    else if (k == 10) num(15 * 32 + 7, score, 5);
    else if (k == 12) { if (over) text(16 * 32 + 1, "PERDU      "); else { text(16 * 32 + 1, "BOUCLIER  "); num(16 * 32 + 10, shield, 1); } }
    else if (k == 14) text(18 * 32 + 14, autop ? "AU" : "  ");
    k = R8(0x8009); k = (u16)(k >= 152 ? k - 152 : k + 47); if (frame > 8 && k > isr_max) isr_max = k;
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
