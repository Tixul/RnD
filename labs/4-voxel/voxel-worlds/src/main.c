/* VOXEL_MONDES - R&D 21/12/2026. ../../4-voxel/voxel-combat in four worlds of one material each (mondes.py): canyon,
 * moon, volcano, night city. OPTION = next world; the demonstration changes every 15 s. A dogfight: enemies cut out
 * pixel by pixel by the mountains in front of them, music and effects on the Z80, richer scenery.
 * 40 columns of 4 px, 88 lines, 29 samples per column (vox.asm, in RAM), 30 images/s locked.
 * Hiding: while it draws, the kernel records the top of every column at 5 distances; vox_ray walks
 * the last samples up to the object's own distance; its picture (13 sizes in ROM) is then trimmed
 * column by column in RAM and sent to character RAM at the flip (4 objects x 4 tiles).
 * Plane 2: clouds and far range (scroll = heading), then the panel: the end interrupt of the backdrop
 * DMA (line ~112) puts the scroll back to 0. Backdrop table: 8 phases, the sea glitters.
 * Pad: left/right turn, up/down climb/dive, A fire, B faster. 5 s untouched: demonstration.
 * Fixed RAM: 0x4400..0x51E7 rows, 0x51F0.. kernel, 0x5B80..0x64FF the hottest C (section f_ramc), 0x6500..0x6553 parameters, ..0x69FF record of tops. */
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
#define CUT_AT 350                      /* lines per image (2 frames = 398) */
#define CUT2_AT 358
#define CUT3_AT 343
#define CLEAR 24                        /* lowest flight above the ground ahead */
#define PULSE 0x04Bu
#define NREC (NSEG - 1)                 /* words recorded per column */
#define NOBJ 4                          /* 0..2 enemies, 3 their shot */
#define O_SIGHT 6                       /* sprites: 0..5 the plane */
#define O_SHOT 10
#define O_FLAME 12
#define O_OBJ 14
#define O_RADAR 30
#define O_PART 34
#define NPART 8
#define NSPR 42
#define objb ((u16 *)0x6560)            /* the trimmed pictures (4 objects x 4 tiles) */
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
extern void vox_hm(void);
extern void vox_mask(void);
extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, ready, front, last_flip, missed, images, images_s, left_max, isr_max, tc_n, tc_line;
volatile u16 made_seg, shown_seg, far_cut, made_stop, shown_stop, rushed;   /* stop: first column cut short by the watch */
volatile u16 made_u, made_v, made_a, made_h, shown_u, shown_v, shown_a, shown_h, shown_n;
volatile u16 cost, cost_max, cost_acc, cost_n, cost_avg, vox_size, idle, autop, ship_x, bank;
u16 cu, cv, ang, speed;                 /* position 8.8, heading 8.8, 1/256 texel per image */
s16 cam, turn;
u16 tick, rnd;
u16 ptop[80];                           /* row of the last top of each column, per tile set */
s16 cam_done;
u32 ray_at, copy_at, mask_at;
/* objects: type 0 none, 1 enemy, 2 explosion, 3 shot */
u16 otype[NOBJ], ou[NOBJ], ov[NOBJ], oa[NOBJ], otime[NOBJ], ohit[NOBJ];
s16 oh[NOBJ], oz[NOBJ], ox[NOBJ];       /* height ; distance and side, 1/8 texel */
s16 osx[NOBJ], osy[NOBJ];
u16 ovis[NOBJ];                         /* its middle can be seen */
s16 fdu, fdv, fdh, fh;                  /* the enemy shot: steps ; height in 1/16 */
u16 inf[NOBJ * 8], shown_inf[NOBJ * 8]; /* kind + 1, u, v, h, z8, sx, sy, size: for the bench */
u16 oam[NSPR * 2], opal[NSPR / 2], pr[NPART * 2], ship_on;   /* pr: distances, then directions */
u16 light;                              /* 0..7: 4 worlds, then the same in another light */
u16 world, optkey, stay, card;          /* OPTION held ; frames in this world ; its number shown */
u16 wave, left, waves, ship_y, bank_up, change;    /* enemies left ; waves done ; bank in VRAM ; 1 + world asked for */
u16 msgid; volatile u16 msgk; u8 msg[8];
volatile u16 fade, fade_dir;            /* 0 full light .. 4 black ; 1 = darker */
volatile u16 veil;                      /* 1 black, 2 black until the next flip */
u32 hmap;
u16 score, shield, safe, over, locked, shot, reload, kills, hurt, caught;

static void __interrupt vblank(void);
static void __interrupt line112(void);
static void color3(u16 at, u16 a, u16 b, u16 c);
static void num(u16 cell, u16 v, u16 digits);

static u16 now_line(void)
{
    u16 f, l;
    do { f = frame; l = R8(0x8009); } while (l == 152 || l == 153 || f != frame);
    return (u16)(f * 199u + (l >= 152 ? l - 152 : l + 47));
}

static u16 ground(u16 u, u16 v)
{
    return ((const u8 __far *)hmap)[(u32)(u16)((v & 0xFF00) | (u >> 8))];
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
    score = 0; shield = 5; over = 0; safe = 60; kills = 0; waves = 0; wave = 1; left = 4; card = 45;
}

/* An enemy comes in ~84 texels ahead, 45 degrees either side. */
static void spawn(u16 k)
{
    u16 a, g;
    a = (u16)((ang >> 8) + (dice() & 63) - 32) & 255;
    ou[k] = (u16)(cu + (u16)(SIN[a] * 84));
    ov[k] = (u16)(cv - (u16)(SIN[(a + 64) & 255] * 84));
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
        if (otype[k] == 2) {
            if (++otime[k] >= 14) {
                otype[k] = 0; otime[k] = (u16)(20 + (dice() & 31));
                if (shield < 5 && !over && (dice() & 1)) {     /* it leaves a capsule: one shield back */
                    otype[k] = 4; otime[k] = 300; oh[k] = (s16)(ground(ou[k], ov[k]) + 26);
                }
            }
            continue;
        }
        if (otype[k] == 4) {
            f = 0;
            if (absw((s16)(ou[k] - cu)) < 2300 && absw((s16)(ov[k] - cv)) < 2300 && absw((s16)(oh[k] - cam)) < 18) {
                f = 1; if (shield < 5 && !over) ++shield; ++caught; son_sfx(SFX_BONUS, 2);
            }
            if (--otime[k] == 0 || f) { otype[k] = 0; otime[k] = 30; }
            continue;
        }
        if (absw((s16)(ou[k] - cu)) > 29000 || absw((s16)(ov[k] - cv)) > 29000) { spawn(k); continue; }
        oa[k] = (u16)(oa[k] + (u16)(SIN[(u16)(tick * 2 + k * 85) & 255] >> 1));
        a = oa[k] >> 8;
        ou[k] = (u16)(ou[k] + (u16)((s16)(SIN[a] * 3) >> 3));
        ov[k] = (u16)(ov[k] - (u16)((s16)(SIN[(a + 64) & 255] * 3) >> 3));
        g = (s16)(ground(ou[k], ov[k]) + 10);
        w = (s16)((cam + g + 12 + (s16)(k * 6)) >> 1);  /* between our height and the relief: the chase comes down */
        if (w > 138) w = 138;
        if (w < g) w = g;
        if (oh[k] < g) oh[k] += 2; else if (oh[k] < w) ++oh[k]; else if (oh[k] > w) --oh[k];
        if (ohit[k] && --ohit[k] == 0) {
            otype[k] = 2; otime[k] = 0; score += 100; ++kills; son_sfx(SFX_BOUM, 2);
            if (left && --left == 0) {                 /* the wave is over: +500 and on to the next world */
                score += 500; ++waves; ++wave; left = (u16)(wave > 5 ? 8 : 3 + wave); change = (u16)(((light + 1) & 7) + 1);
            }
            continue;
        }
        /* it shoots at where we will be */
        if (otype[3] == 0 && !over && ovis[k] && oz[k] > 200 && oz[k] < 640 && (dice() & (wave > 3 ? 15 : wave > 1 ? 31 : 63)) == 0) {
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
            f = 1; safe = 40; hurt = 24;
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
        for (k = 0; k < 3; ++k) if (otype[k] == 1 || otype[k] == 4) {
            d = (s16)(absw((s16)(ou[k] - cu)) >> 1) + (s16)(absw((s16)(ov[k] - cv)) >> 1);
            if (otype[k] == 4) d >>= 2;                /* a capsule first */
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
    ship_x = (u16)(68 + (turn >> 5)); ship_y = (u16)(94 + (SIN[(tick * 5) & 255] >> 7) + (keys & 1 ? -2 : keys & 2 ? 2 : 0));
    bank = turn > 150 ? 4 : turn > 50 ? 3 : turn < -150 ? 0 : turn < -50 ? 1 : 2;   /* the inner wing down */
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
static const u8 __far FLOOR[5] = { 0, 32, 36, 40, 85 };   /* never believe a segment cheaper than this */
static void adapt(void)
{
    static u16 before, was, was_cost, price[5], slow, hold;   /* price[w] = lines saved by going from w - 1 to w */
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
        hold = 20;                                     /* no way back for half a second */
        if (k > FLOOR[want] + 20) k = (u16)(FLOOR[want] + 20);
        price[want] = k; if (want > was + 1) price[want - 1] = k;
    }
    else if (want < was && cost > was_cost + 60) price[was] = (u16)(FLOOR[was] + 20);   /* reopened: dearer than thought */
    was = want; was_cost = cost;
    if (++slow & 1) for (k = 1; k < 5; ++k) if (price[k] > FLOOR[k]) --price[k]; else price[k] = FLOOR[k];   /* forgotten slowly */
    if (hold) --hold;
    if (est > CUT_AT) for (k = est; k > CUT_AT && want < 3; k -= 16) ++want;      /* a segment is worth 16 lines at least */
    if (est > CUT3_AT && was == 3) want = 4;           /* skimming a cliff: rare, 36 texels */
    else if (est <= CUT_AT && want && (!hold || want == 4) && est + price[want] < (want == 4 ? CUT3_AT : CUT_AT)) --want;       /* back only if it fits: no flicker */
    far_cut = want; stop = (u8)(cam - 128);
    p = (const u16 __far *)vox_seg;
    for (k = 2; k < NSEG; ++k) R8(KER + p[k - 2]) = (u8)(k >= NSEG - want ? stop : WPAR[(u16)(light * 12 + 7)]);
}

static void draw(u16 set)
{
    if (cam != cam_done) {                             /* patch `sub b,cam - 128` in the 32 samples */
        const u16 __far *p; u8 v;
        p = (const u16 __far *)vox_cam; v = (u8)(cam - 128);
        while (*p) { R8(KER + *p) = v; ++p; }
        cam_done = cam;
    }
    R16(0x6500) = cu; R16(0x6502) = cv; R8(0x6524) = (u8)(cam - 128);
    R8(0x6525) = CLOCK0; R8(0x6526) = (u8)(last_flip + 1); R8(0x6527) = 0;     /* the kernel's watch (v_pair) */
    R32(0x6504) = SET_ADDR(set);
    R32(0x6508) = PROJ + 96 + ((u32)(ang & 0xFF00));
    R16(0x650C) = set ? (u16)(u32)(ptop + 40) : (u16)(u32)ptop;
    ((void (*)(void))KER)();
    made_stop = (u16)(40 - R8(0x6527)); if (made_stop < 40) ++rushed;
}

#pragma section code f_ramc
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
    else kind = (u16)(otype[k] + 1);                   /* 3 shot, 4 capsule */
    o = objb + (u16)(k << 5);
    copy((const void *)(FRAMES + (u32)(u16)(world * FRAME_LEN + ((u16)(kind * 13 + size) << 6))), (u32)o, 32);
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
        r = last[col]; lim = (s16)(TOPL + VIEW_H - (s16)R8(r + LINE) - y0);
        if (lim >= past) continue;
        i = (u16)(col * NREC);
        r = seg ? R16(REC - 2 * (i + seg)) : ROWS;
        lim = (s16)(TOPL + VIEW_H - (s16)R8(r + LINE) - y0);
        if (more && lim > first && col < (s16)made_stop) {                     /* (already hidden: no need to walk further) */
            R32(0x6518) = rays + (u32)(u16)(col * 4); R16(0x6520) = r;
            R8(0x6522) = SEGK[seg]; R8(0x6523) = (u8)more;
            ((void (*)(void))ray_at)();
            r = R16(0x6520);
        }
        lim = (s16)(TOPL + VIEW_H - (s16)R8(r + LINE) - y0);
        if (col == (s16)(sx >> 2) && lim < 9) ovis[k] = 0;
        if (lim >= past) continue;
        if (lim < first) lim = first;
        {
            i = (u16)(col * 4 - x0 + 3); R16(0x653A) = KEEPL[i]; R16(0x653C) = KEEPR[i];
            r = (u16)lim; R8(0x6538) = (u8)r; R8(0x6539) = (u8)(past - lim); R32(0x6534) = (u32)(o + (u16)(r + (r & 8)));
            ((void (*)(void))mask_at)();
        }
    }
    p[0] = (u16)(kind + 1); p[1] = ou[k]; p[2] = ov[k]; p[3] = (u16)oh[k];
    p[4] = (u16)z; p[5] = (u16)sx; p[6] = (u16)sy; p[7] = size;
}

/* Specks that fly past us from the middle of the view: dust, stars, embers, rain. pr = distance << 4. */
static void specks(void)
{
    u16 k, a, fast;
    s16 x, y, r;
    u16 *o, *q;
    fast = speed > 200;
    k = tick & 1; o = oam + ((O_PART + k) << 1); q = pr + k;     /* one half per image */
    for (; k < NPART; k += 2, o += 4, q += 2) {
        a = *q; a += (u16)((a >> 3) + (fast ? 80 : 32));
        if (a > 1600) { q[NPART] = (u16)(dice() & 255); a = (u16)(160 + (dice() & 255)); }
        *q = a; r = (s16)(a >> 4); a = q[NPART];
        x = (s16)(80 + ((SIN[a] * r) >> 8)); y = (s16)(66 + ((SIN[(u16)(a + 64) & 255] * r) >> 8));
        if (((k & 2) && !fast) || (u16)x >= 160 || (u16)y >= 118) o[0] = 0;
        else { o[0] = DOT_BASE | FRONT; o[1] = (u16)(x | (y << 8)); }
    }
}

/* The sprite table of the image (O_... above). The fixed part is written once by sprites_init. */
static void sprites(void)
{
    u16 k, i, a;
    u16 *o, *c;
    const u16 *p;
    s16 x, y;
    a = over || (safe & 2) ? 0 : (u16)(SHIP_BASE | FRONT);
    o = oam;                                           /* the plane: 3 x 2, chained */
    if (a != ship_on) {
        ship_on = a; o[0] = a; if (a) a |= 0x600u;
        for (k = 1; k < 6; ++k) { o += 2; *o = a ? (u16)(a + k) : 0; }
        o = oam;
    }
    o[1] = (u16)(ship_x | (ship_y << 8));
    o[O_FLAME * 2] = ship_on && ((tick & 1) || speed > 200) ? (u16)(SHOT_BASE | FRONT) : 0;
    o[O_FLAME * 2 + 1] = (u16)((ship_x + 8) | ((ship_y + (speed > 200 ? 8 : 6)) << 8));
    o += O_SHOT * 2;                                   /* two shots, from the wings to the sight */
    if (shot) {
        x = (s16)ship_x; i = (u16)((100 - shot * 7) << 8);
        o[0] = SHOT_BASE | FRONT; o[1] = (u16)((x + ((76 - x) * (s16)shot) / 6) | i);
        o[2] = SHOT_BASE | FRONT; o[3] = (u16)((x + 16 + ((60 - x) * (s16)shot) / 6) | i);
    } else { o[0] = 0; o[2] = 0; }
    locked = 0;
    o = oam + O_OBJ * 2; c = opal + O_OBJ / 2; p = inf; a = DYN_BASE | FRONT;
    for (k = 0; k < NOBJ; ++k) {                       /* the objects: 2 x 2, chained */
        if (*p == 0) { o[0] = 0; o[2] = 0; o[4] = 0; o[6] = 0; }
        else {
            x = (s16)(osx[k] - 8); y = (s16)(osy[k] - 8);
            i = a; o[0] = i; o[1] = (u16)((x & 255) | (y << 8));
            i |= 0x600u; o[2] = ++i; o[4] = ++i; o[6] = ++i;   /* H.ch and V.ch */
            if (otype[k] == 1) {
                i = 0x0101u;
                if (ovis[k] && !ohit[k] && oz[k] < 720 && (u16)(x + 8 - AIMX + 12) < 25 && (u16)(y + 8 - AIMY + 12) < 25) locked = (u16)(k + 1);
            } else i = otype[k] == 4 ? 0x0404u : 0x0303u;
            c[0] = i; c[1] = i;
        }
        o += 8; c += 2; p += 8; a += 4;
    }
    i = locked ? 0x0303u : 0x0202u; opal[O_SIGHT / 2] = i; opal[O_SIGHT / 2 + 1] = i;
    for (k = 0; k < 3; ++k) {                          /* radar: 8 texels per pixel, a disc */
        o[0] = 0;
        if (otype[k] == 1 || otype[k] == 4) {
            x = ox[k] >> 6; y = oz[k] >> 6;
            if ((u16)(x + 13) < 27 && (u16)(y + 13) < 27 && (u16)(x + y + 17) < 35 && (u16)(x - y + 17) < 35) { o[0] = DOT_BASE | FRONT; o[1] = (u16)((143 + x) | ((135 - y) << 8)); }
        }
        o += 2;
    }
    specks();
    if (fade > 1) { for (k = 0; k < NSPR; ++k) if ((k < O_SIGHT || k >= O_SHOT) && (k < O_RADAR || k >= O_PART)) oam[k << 1] = 0; ship_on = 0xFFFF; }   /* the dark */
}

#pragma section code f_code
static void sprites_init(void)
{
    u16 k;
    u16 *o;
    ship_on = 0xFFFF; oam[3] = 8; oam[5] = 8; oam[7] = 0x08F0u; oam[9] = 8; oam[11] = 8;      /* the plane: 3 columns, 2 rows */
    for (k = 0; k < NOBJ; ++k) {                       /* blocks: (+8,0) (-8,+8) (+8,0) */
        o = oam + (u16)((O_OBJ + k * 4) << 1);
        o[3] = 8; o[5] = 0x08F8u; o[7] = 8;
    }
    for (k = 0; k < 4; ++k)
    {
        o = oam + (u16)((O_SIGHT + k) << 1); o[0] = (u16)(CROSS_BASE | FRONT | ((k & 1) ? 0x8000u : 0u) | ((k & 2) ? 0x4000u : 0u));
        o[1] = (u16)((AIMX - 8 + (k & 1) * 8) | ((AIMY - 8 + (k >> 1) * 8) << 8));
    }
    o = oam + (O_RADAR + 3) * 2; o[0] = DOT_BASE | FRONT; o[1] = 143 | (135u << 8);
    opal[O_SHOT / 2] = 0x0303u;
    ((u8 *)opal)[O_FLAME] = 3;
    opal[O_RADAR / 2] = 0x0303u; opal[O_RADAR / 2 + 1] = 0x0203u;
    for (k = 0; k < NPART / 2; ++k) opal[O_PART / 2 + k] = 0x0404u;
    for (k = 0; k < NPART; ++k) { pr[NPART + k] = (u16)(k * 37); pr[k] = (u16)(300 + k * 150); }
}

/* The 8 letters of the panel: the text is chosen here, one letter per frame is drawn by the VBlank. */
static void message(void)
{
    u16 id, k;
    const char __far *t;
    if (over) id = 1;
    else if (hurt) id = 2;
    else if (card > 45) id = (u16)(16 + light);
    else if (card) id = (u16)(32 + wave);
    else if (locked) id = 3;
    else if (autop) id = (tick & 64) ? 4 : (u16)(16 + light);
    else id = (u16)(32 + wave);
    if (id == msgid) return;
    msgid = id; msgk = 8;
    t = id == 1 ? "PERDU !" : id == 2 ? "TOUCHE !" : id == 3 ? "TIREZ !" : id == 4 ? "- DEMO -" : id >= 32 ? "VAGUE" : id == 16 ? "CANYON" : id == 17 ? "LUNE" : id == 18 ? "VOLCAN" : id == 19 ? "CITE" : id == 20 ? "NUIT" : id == 21 ? "MARS" : id == 22 ? "GLACIER" : "AUBE";
    for (k = 0; k < 8; ++k) { if (*t) msg[k] = CIDX[(u16)(u8)*t++ - 32]; else msg[k] = 0; }
    if (id >= 32) { k = wave; if (k > 9) { msg[6] = (u8)(k / 10 + 1); k %= 10; } msg[7] = (u8)(k + 1); }
    msgk = 0;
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
    message();
    made_u = cu; made_v = cv; made_a = ang; made_h = (u16)cam; made_seg = (u16)(NSEG - far_cut);
}

static void color3(u16 at, u16 a, u16 b, u16 c)
{
    R16(at + 2) = a; R16(at + 4) = b; R16(at + 6) = c;
}

/* Another world: its far plane, its colours, the page of its maps in the kernel, a new start. Screen black. */
static void load_world(u16 l)
{
    u16 w;
    u16 i, k;
    const u16 __far *p;
    const u8 __far *f;
    light = l; world = w = l & 3; stay = 0; card = 110;
    for (i = 0; i < 9; ++i) if (i != 2 && i != 5) R16(0x8304 + i * 8) = WHUD[(u16)(l * 3)];   /* the display stays black */
    R16(0x8306) = WHUD[(u16)(l * 3 + 1)]; color3(0x8220, 0x431, 0xD92, WHUD[(u16)(l * 3 + 2)]);
    hmap = WORLD0 + (u32)w * 0x30000UL;
    p = (const u16 __far *)vox_hm;
    for (i = 0; i < 2; ++i) R8(KER + p[i]) = (u8)(hmap >> 16);
    R8(KER + p[2]) = (u8)WPAR[(u16)(l * 12 + 11)];     /* which table rounds off the skyline */
    f = FARTILES + (u16)(w * FAR_LEN);
    for (i = 0; i < FAR_LEN; ++i) R8(0xA000 + FAR_BASE * 16 + i) = f[i];
    f = FARMAP + (u16)(w << 8);
    for (i = 0; i < 256; ++i) { k = f[i]; R16(0x9800 + i * 2) = k ? (u16)((FAR_BASE - 1 + (k & 127)) | 0x400u | (k & 128 ? 0x8000u : 0u)) : 0; }
    p = WPAR + (u16)(l * 12);
    color3(0x8208, p[4], p[5], p[6]);
    cu = (u16)(p[8] << 8); cv = (u16)(p[9] << 8); ang = (u16)(p[10] << 8); cam = 110; turn = 0; far_cut = 3;
    for (i = 0; i < NOBJ; ++i) { otype[i] = 0; ohit[i] = 0; }
    otime[0] = 1; otime[1] = 20; otime[2] = 45; locked = 0;
}

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];

void main(void)
{
    u16 i, r, c, t0, d, k;
    for (i = 0x4000; i < 0x6A00; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x5B80 + i) = RamcRom[i];      /* the code that runs in RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_CHASSE, SONG_CHASSE_LEN, SONG_CHASSE_LOOP);
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(GLYPH); ++i) R8(0xA000 + FONT_BASE * 16 + i) = GLYPH[i];
    for (i = 0; i < 96; ++i) R8(0xA000 + SHIP_BASE * 16 + i) = SHIP[192 + i];
    for (i = 0; i < sizeof(MISC); ++i) R8(0xA000 + CROSS_BASE * 16 + i) = MISC[i];
    for (r = 0; r < 11; ++r)                           /* set 0 at rows 0..10, set 1 at 16..26 */
        for (c = 0; c < 20; ++c) {
            R16(0x9000 + (r * 32 + c) * 2) = (u16)(SETA + c * 11 + r);
            R16(0x9000 + ((r + 16) * 32 + c) * 2) = (u16)(SETB + c * 11 + r);
        }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    color3(0x8200, 0x322, 0x23E, 0xFFF);               /* the plane */
    color3(0x8210, 0x666, 0xBBB, 0xFFF);               /* sight, own dot */
    color3(0x8218, 0x02B, 0x0AF, 0x5FF);               /* fire */
    R16(0x8302) = 0xFFF;                               /* plane 2: panel, radar, lives on/off, text, enemies on/off */
    color3(0x8308, 0x5C6, 0x322, 0x130); R16(0x831A) = 0xFB3; R16(0x831E) = 0xFFF; R16(0x8322) = 0x655; R16(0x8326) = 0x544;
    R16(0x832A) = 0x4DF; R16(0x832E) = 0x9BC; R16(0x8332) = 0x35F; R16(0x8336) = 0xFFF; R16(0x833A) = 0x655; R16(0x833E) = 0x544;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (r = 15; r < 19; ++r) for (c = 0; c < 32; ++c) R16(0x9800 + (r * 32 + c) * 2) = r == 15 ? EDGE_BASE : FONT_BASE;
    for (r = 0; r < 4; ++r) for (c = 0; c < 4; ++c)    /* the round scope: one quarter, mirrored */
        R16(0x9800 + ((15 + r) * 32 + 16 + c) * 2) = (u16)((RADAR_BASE + ((r ^ (r >> 1 ? 3 : 0)) << 1) + (c ^ (c >> 1 ? 3 : 0))) | 0x200u | (c > 1 ? 0x8000u : 0u) | (r > 1 ? 0x4000u : 0u));
    for (c = 0; c < 8; ++c) R16(0x9800 + (17 * 32 + 1 + c) * 2) = (u16)((MSG_BASE + c) | 0xA00u);
    R16(0x9800 + (17 * 32 + 11) * 2) = ALT_BASE | 0x1000u; R16(0x9800 + (18 * 32 + 11) * 2) = IPS_BASE | 0x1000u;
    R16(0x8342) = 0x4DF; R16(0x8346) = 0x9BC;
    msgk = 8; bank_up = 2;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = (u8)(0 - 32); R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {
        const u8 __far *src;
        src = (const u8 __far *)vox_draw;
        vox_size = (u16)((u32)vox_end - (u32)vox_draw);
        for (i = 0; i < vox_size; ++i) R8(KER + i) = src[i];
        ray_at = KER + ((u32)vox_ray - (u32)vox_draw); copy_at = KER + ((u32)vox_copy - (u32)vox_draw);
        mask_at = KER + ((u32)vox_mask - (u32)vox_draw);
        src = (const u8 __far *)ROWS_ROM;
        for (i = 0; i < (VIEW_H + 1) * STR; ++i) R8(ROWS + i) = src[i];
        for (i = 0; i <= VIEW_H; ++i)                  /* where each line's store is */
            {
            R16(ROWS + i * STR + ENT) = (u16)((u16)KER + (u16)((u32)vox_run - (u32)vox_draw) - i * 3);
            R8(ROWS + i * STR + ENT - 1) = 0x1A; R8(ROWS + i * STR + ENT2 - 1) = 0x1A;   /* jp */
            R16(ROWS + i * STR + ENT2) = (u16)((u16)KER + (u16)((u32)vox_run2 - (u32)vox_draw) - i * 3);
            }
        for (i = 0; i < 80; ++i) ptop[i] = ROWS;
        cam_done = -1;
    }
    rnd = 0x1D2B; idle = AUTO_AFTER; autop = 1;
    new_game(); sprites_init(); load_world(0);
    image(0, 0);
    copy(objb, 0xA000UL + DYN_BASE * 16UL, NOBJ * 32); copy(inf, (u32)shown_inf, NOBJ * 8);
    shown_u = cu; shown_v = cv; shown_a = ang; shown_h = (u16)cam; shown_seg = made_seg; shown_stop = made_stop;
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
        t0 = R8(0x6F82) & 0x40; k = t0 && !optkey; optkey = t0;
        if (k || (autop && stay > 480)) change = (u16)(((light + 1) & 7) + 1);
        if (change && over) change = 0;
        if (change && !fade_dir && !fade) fade_dir = 1;   /* the view darkens while we fly on */
        if (change && fade == 4) {
            k = change; change = 0; veil = 1; i = frame;
            while ((u16)(frame - i) < 2) ;
            load_world((u16)(k - 1));
        }
        ++stay; if (card) --card;
        t0 = now_line();
        image(R8(0x6F82), (u16)(front ^ 1));
        d = (u16)(now_line() - t0);
        cost = d; if (d > cost_max) cost_max = d;
        if (veil) veil = 2;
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
    if (fade_dir) { if (fade < 4 && (frame & 3) == 0) ++fade; }
    else if (fade && (frame & 3) == 0) --fade;
    if (fade == 4) { R32(0x6540) = (u32)NOIR; R32(0x6544) = (u32)NOIR; }
    else if (fade) { u16 q; q = (u16)(light * 3 + fade - 1); R32(0x6540) = (u32)(FTER + q * 304u); R32(0x6544) = (u32)(FSKY + q * 152u); }
    else { R32(0x6540) = (u32)(TERDMA + light * 304u); R32(0x6544) = (u32)(SKYDMA + light * 1216u + k); }
    dma2_arm();
    if ((u16)(frame - last_flip) >= 2) {               /* locked: one image every 2 frames */
        if (ready) {
            front ^= 1;
            R8(0x8033) = (u8)(front ? 96 : 0 - 32);    /* the flip: one byte */
            copy(oam, 0x8800UL, NSPR * 2); copy(opal, 0x8C00UL, NSPR / 2);
            for (k = 0; k < NOBJ; ++k) if (inf[(u16)(k << 3)]) copy(objb + (u16)(k << 5), 0xA000UL + DYN_BASE * 16UL + (u16)(k << 6), 32);
            copy(inf, (u32)shown_inf, NOBJ * 8);
            shown_u = made_u; shown_v = made_v; shown_a = made_a; shown_h = made_h; shown_seg = made_seg; shown_stop = made_stop; ++shown_n;
            last_flip = frame; ready = 0; ++images;
            if (veil == 2) { veil = 0; fade_dir = 0; } /* and the light comes back */
            if (bank != bank_up) { bank_up = bank; copy((const void *)(SHIP + bank_up * 96), 0xA000UL + SHIP_BASE * 16UL, 48); }
        } else if (frame > 8 && !veil) ++missed;
    }
    R8(0x8034) = (u8)((shown_a >> 8) * 3);             /* sky and far range turn with us */
    if (frame % 60 == 0) { images_s = images; images = 0; }
    {
        const u16 __far *p;
                  
        p = FPAL + (u16)(light * 20 + fade * 4); R16(0x8286) = p[0];
        color3(0x8310, p[1], p[2], light == 2 && !fade && (frame & 32) ? PULSE : p[3]);   /* the craters breathe */
    }
    if (frame & 1) {                                   /* the panel flashes when we are hit */
        u16 q;
        q = hurt & 4 ? 0x22Cu : WHUD[(u16)(light * 3)];
        R16(0x8304) = q; R16(0x830C) = q; R16(0x831C) = q; R16(0x8324) = q; R16(0x8334) = q; R16(0x833C) = q; R16(0x8344) = q;
    }
    if (msgk < 8) {                                    /* not copy(): the main program may be using it */
        const u16 __far *p; volatile u16 *q;
        do {                                           /* two letters */
            p = (const u16 __far *)(LETTRE + ((u16)msg[msgk] << 4)); q = (volatile u16 *)(0xA000 + (MSG_BASE + msgk) * 16);
            for (k = 0; k < 8; ++k) q[k] = p[k];
            ++msgk;
        } while (msgk & 1);
    }
    k = (u16)(frame & 15);
    if (k == 0) num(17 * 32 + 12, shown_h, 3);
    else if (k == 4) num(18 * 32 + 13, images_s, 2);
    else if (k == 6 && cost_n >= 16) { cost_avg = (u16)(cost_acc / cost_n); cost_acc = 0; cost_n = 0; }
    else if (k == 10) num(16 * 32 + 10, score, 5);
    else if (k == 12) for (k = 0; k < 5; ++k) R16(0x9800 + (16 * 32 + 1 + k) * 2) = (u16)(CELL_BASE | (k < shield ? 0x600u : 0x800u));
    else if (k == 14) for (k = 0; k < 8; ++k) R16(0x9800 + (18 * 32 + 1 + k) * 2) = k >= 3 + wave ? FONT_BASE : (u16)(FOE_BASE | (k < left ? 0xC00u : 0xE00u));
    k = R8(0x8009); k = (u16)(k >= 152 ? k - 152 : k + 47); if (frame > 8 && k > isr_max) isr_max = k;
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9800 + (--cell) * 2) = (u16)(FONT_BASE + 1 + v % 10); v /= 10; }
}
