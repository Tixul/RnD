/* VOXEL_OBLIQUE - R&D 21/12/2026. A landscape anyone can read: the height map is projected in OBLIQUE view on the PC
 * (voxel columns: the nearest point hides what is behind it), cut into tiles (3 colours + backdrop, 16 palettes for
 * the whole world) and the hardware scroll does the rest: free flight over 1024 x 1024 px, 60 images/s.
 * The height map stays in the cartridge (1 byte / 4x4 px): the helicopter climbs over the relief, its shadow follows
 * the ground, nothing flies through a mountain. The scene never holds more than 21 x 20 cells = 420 tile slots,
 * slot = (column mod 21) + 21 (row mod 20): one column and / or one row is replaced per frame, in VBlank.
 * Pad: 8 directions. A = missile (locks the nearest target ahead). B = climb. 5 s untouched: demonstration. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "monde.h"
#include "sprites.h"
#include "font.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define HAUT ((const u8 __far *)0x230000)
#define CARTE ((const u16 __far *)0x240000)
#define PAL ((const u8 __far *)0x248000)
#define TUILES 0x250000UL
#define W 21
#define HH 20
#define T_BLANK 420
#define T_HELI 421          /* 9 body, 9 glass + rotor, 9 shadow */
#define T_TANK 448          /* 4 headings x 4 */
#define T_WRECK 464
#define T_BOOM 468
#define T_ARROW 476
#define T_SHOT 477
#define T_PUFF 478
#define T_FONT 479
#define PMASK 16383         /* positions: 1/16 px on the torus */
#define LISTE 0x5D00
#define NSHOT 6             /* 0..2 ours, 3..5 theirs */
#define NBOOM 3
static const s16 __far SIN[16] = {0,6,11,15,16,15,11,6,0,-6,-11,-15,-16,-15,-11,-6};
#define COS(d) SIN[((d) + 4) & 15]
static const u8 __far KEYDIR[16] = {255,0,8,255,12,14,10,255,4,2,6,255,255,255,255,255};

volatile u16 frame, ready, late, work_max;
u16 px, py, pz, spd, dir, camx, camy, tx, ty, slx, sly;  /* px, py, pz: 1/16 px */
u16 ncell;
u16 newcx, newcy, turn_t, idle, demo, state, state_t, keys, prev, shield, left, hurt, near_i, near_d, scan_i, scan_d, scan_best, lock, shotc, rot, lines, kills, chk_x, chk_y;
s16 ndx, ndy;
u8 dead[NCIB], tank_t[NCIB];
u16 sx[NSHOT], sy[NSHOT], sl[NSHOT], sg[NSHOT]; s16 svx[NSHOT], svy[NSHOT];
u16 bx[NBOOM], by[NBOOM], bt[NBOOM];
u16 oam[128]; u8 opal[64]; u16 on, on_prev;
u16 hud[20], hud_dirty, msg_on, msg_dirty; const char __far *msg_txt;

static void __interrupt vblank(void);
static void world_all(void);
static void follow(void);
extern void cells(void);
extern void blk(void);
static void new_game(void);
static void play(void);
static void draw(void);
static void hud_text(u16 c, const char __far *s);
static u16 glyph(u8 c);

void main(void)
{
    u16 i;
    for (i = 0x4000; i < 0x5800; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    R8(0x6F) = 0x4E; R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x8118) = 0x80; R8(0x8012) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152; R8(0x8030) = 0;
    R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8020) = 0; R8(0x8021) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 128; ++i) R16(0x8800 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + T_BLANK * 16 + i * 2) = 0;
    for (i = 0; i < 1024; ++i) R16(0x9000 + i * 2) = T_BLANK;
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = PALS[i];
    R16(0x83E0) = FOND;
    R16(0x8202) = 0x215; R16(0x8204) = 0x23D; R16(0x8206) = 0x5AF;   /* 0 the helicopter */
    R16(0x820A) = 0x211; R16(0x820C) = 0xBAA; R16(0x820E) = 0xFEB;   /* 1 glass, rotor */
    R16(0x8212) = 0x131;                                             /* 2 shadow */
    R16(0x821A) = 0x333; R16(0x821C) = 0x689; R16(0x821E) = 0xADE;   /* 3 tank */
    R16(0x8222) = 0x02D; R16(0x8224) = 0x0AF; R16(0x8226) = 0xCFF;   /* 4 fire */
    R16(0x822A) = 0x111; R16(0x822C) = 0x00F; R16(0x822E) = 0x23F;   /* 5 red arrow */
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x311; R16(0x8286) = 0x3DF;   /* text */
    for (i = 0; i < 128; ++i) R16(0xA000 + T_TANK * 16 + i * 2) = ((const u16 __far *)S_TANK)[i];
    for (i = 0; i < 120; ++i) R16(0xA000 + T_WRECK * 16 + i * 2) = ((const u16 __far *)S_FIX)[i];
    for (i = 0; i < sizeof(FONT) / 2; ++i) R16(0xA000 + T_FONT * 16 + i * 2) = ((const u16 __far *)FONT)[i];
    new_game(); demo = 1;
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        play();
        follow();
        draw();
        i = R8(0x8009); if (i < 152 && i > work_max) work_max = i;
        ready = 1;
        while (ready) R8(0x6F) = 0x4E;
    }
}

/* one cell of the world -> the list sent by blit.asm in the next VBlank (k = cell in the world, m = its map address) */
#define CELL(k, slot, m) { *(u32 *)q = TUILES + ((u32)CARTE[k] << 4); q[2] = 0xA000 + ((slot) << 4); q[3] = (m); q[4] = (slot) | ((u16)PAL[k] << 9); q += 5; }

static void column(u16 i)                                       /* i = 0..20 from the left edge ; from the top down */
{
    u16 j, s, k, m; u16 *q; u16 t;
    q = (u16 *)(LISTE + ncell * 10);
    t = (u16)((tx + i) & 127); s = slx + i; if (s >= W) s -= W;
    s += sly * W; k = (ty << 7) + t; m = 0x9800 + (((ty & 31) << 6) | ((t & 31) << 1));
    for (j = HH; j; --j) {
        CELL(k, s, m)
        k = (k + 128) & 16383; m += 64; if (m >= 0xA000) m -= 0x800;
        s += W; if (s >= W * HH) s -= W * HH;
    }
    ncell += HH;
}

static void row(u16 j)
{
    u16 i, s, k, m, e, y; u16 *q;
    q = (u16 *)(LISTE + ncell * 10);
    y = (u16)((ty + j) & 127); s = sly + j; if (s >= HH) s -= HH;
    s *= W; e = s + W; s += slx; k = (y << 7) + tx; m = 0x9800 + (((y & 31) << 6) | ((tx & 31) << 1));
    for (i = W; i; --i) {
        CELL(k, s, m)
        ++k; if (!(k & 127)) k -= 128;
        m += 2; if (!(m & 63)) m -= 64;
        if (++s >= e) s -= W;
    }
    ncell += W;
}

static void world_all(void)
{
    u16 j;
    if (frame) while (R8(0x8009) != 152) ;
    R8(0x8005) = 0;                                             /* dark while the 420 cells change */
    tx = camx >> 3; ty = camy >> 3; slx = 0; sly = 0;
    for (j = 0; j < HH; ++j) { ncell = 0; row(j); R16(0x5CFE) = ncell; cells(); R8(0x6F) = 0x4E; }
    ncell = 0; R8(0x8034) = (u8)camx; R8(0x8035) = (u8)camy;
}

/* the camera moves by 7 px at most: at most one new column and one new row. Prepared by the main loop. */
static void follow(void)
{
    u16 a, b, c, r;
    ncell = 0; a = newcx >> 3; b = newcy >> 3; c = 255; r = 255;
    if (a != tx) {
        if (((a - tx) & 127) < 64) { if (++slx >= W) slx = 0; c = W - 1; }
        else { slx = slx ? slx - 1 : W - 1; c = 0; }
        tx = a;
    }
    if (b != ty) {
        if (((b - ty) & 127) < 64) { if (++sly >= HH) sly = 0; r = HH - 1; }
        else { sly = sly ? sly - 1 : HH - 1; r = 0; }
        ty = b;
    }
    if (r == 0) row(0);                                         /* the top of the screen first: the beam starts there */
    if (c != 255) column(c);
    if (r == HH - 1) row(r);
    R16(0x5CFE) = ncell;
}

static void blit(u32 s, u16 d, u16 n) { R32(0x5CF0) = s; R32(0x5CF4) = d; R16(0x5CF8) = n; blk(); }

static void __interrupt vblank(void)
{
    u16 i, n, a, b;
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) {
        camx = newcx; camy = newcy;
        R8(0x8034) = (u8)camx; R8(0x8035) = (u8)camy;
        cells();                                                /* first: the beam is about to read the top of the screen */
        n = on > on_prev ? on : on_prev;
        if (n) { blit((u32)oam, 0x8800, n * 2); blit((u32)opal, 0x8C00, (n + 1) >> 1); }
        on_prev = on;
        blit((u32)(S_BODY + dir * 144), 0xA000 + T_HELI * 16, 72);
        blit((u32)(S_TOP + (dir * 2 + (rot & 1)) * 144), 0xA000 + T_HELI * 16 + 144, 72);
        blit((u32)(S_SHAD + dir * 144), 0xA000 + T_HELI * 16 + 288, 72);
        if (hud_dirty) { hud_dirty = 0; for (i = 0; i < 20; ++i) R16(0x9000 + (18 * 32 + i) * 2) = hud[i]; }
        if (msg_dirty) {
            msg_dirty = 0; a = 0;
            for (i = 0; i < 20; ++i) { b = T_BLANK; if (msg_on && msg_txt[a]) b = glyph(msg_txt[a++]); R16(0x9000 + (5 * 32 + i) * 2) = b; }
        }
        R8(0x8005) = 152;                                       /* new_game had closed the window */
        ready = 0;
    } else ++late;                                              /* the main loop was not finished */
    son_vblank();
    i = R8(0x8009); if (i < 152) i += 199;
    if (i - 152 > lines) lines = i - 152;                       /* bench: length of the interrupt */
}

static u16 height(u16 x, u16 y) { return HAUT[(u16)(((y >> 2) & 255) << 8) + ((x >> 2) & 255)]; }    /* x, y in px */
static u16 dist(s16 dx, s16 dy)
{
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    return dx > dy ? dx + (dy >> 1) : dy + (dx >> 1);
}
static s16 wrap(u16 d) { d &= 1023; return d >= 512 ? (s16)d - 1024 : (s16)d; }

static void say(const char __far *s) { msg_txt = s; msg_on = s != 0; msg_dirty = 1; }

static void new_game(void)
{
    u16 i, g;
    px = 600 * 16; py = 700 * 16; g = height(600, 700); pz = (g + 30) * 16; spd = 0; dir = 0;
    for (i = 0; i < NCIB; ++i) { dead[i] = 0; tank_t[i] = (u8)(i * 11); }
    for (i = 0; i < NSHOT; ++i) sl[i] = 0;
    for (i = 0; i < NBOOM; ++i) bt[i] = 0;
    shield = 5; left = NCIB; hurt = 0; state = 0; state_t = 0; near_i = 0; near_d = 9999; scan_i = 0; scan_best = 9999; kills = 0;
    newcx = (px >> 4) - 80 & 1023; newcy = ((py - pz) >> 4) - 76 & 1023;
    camx = newcx; camy = newcy; world_all();
    hud_text(0, "CIBLES 20  VIES 5   ");
    say(0);
}

static void boom(u16 x, u16 y)
{
    u16 i, k; k = 0;
    for (i = 1; i < NBOOM; ++i) if (bt[i] < bt[k]) k = i;
    bx[k] = x; by[k] = y; bt[k] = 20; son_sfx(SFX_BOUM, 2);
}

/* a shot flies in SCREEN space, from (x, y) to (x + dx, y + dy), at about `v` px per frame */
static void shoot(u16 k, u16 x, u16 y, s16 dx, s16 dy, u16 v, u16 goal)
{
    u16 n; n = dist(dx, dy) / v + 1;
    sx[k] = x << 4; sy[k] = y << 4; svx[k] = (dx << 4) / (s16)n; svy[k] = (dy << 4) / (s16)n; sl[k] = n; sg[k] = goal;
}

static void play(void)
{
    u16 i, k, x, y, g, t, z, want, d; s16 dx, dy;
    keys = R8(0x6F82) & 0x7F;
    if (keys) { if (demo) { demo = 0; new_game(); } idle = 0; } else if (idle < 300) ++idle; else if (!demo) { demo = 1; new_game(); }
    x = px >> 4; y = py >> 4;
    /* nearest target: one checked per frame */
    if (!dead[scan_i]) {
        d = dist(wrap(CIB[scan_i * 3] - x), wrap(CIB[scan_i * 3 + 1] - y));
        if (d < scan_best) { scan_best = d; scan_d = scan_i; }
    }
    if (++scan_i >= NCIB) { scan_i = 0; near_i = scan_d; scan_best = 9999; }
    ndx = wrap(CIB[near_i * 3] - x); ndy = wrap(CIB[near_i * 3 + 1] - y); near_d = left ? dist(ndx, ndy) : 9999;
    if (demo && !state) {                                       /* the demonstration flies to it */
        keys = 0;
        if (ndx > 24) keys |= 8; else if (ndx < -24) keys |= 4;
        if (ndy > 24) keys |= 2; else if (ndy < -24) keys |= 1;
        if (near_d < 90 && (frame & 31) < 2) keys |= 0x10;
        if (near_d < 60) keys &= 0xF0;
    }
    if (state) {
        keys = 0; if (++state_t > 240) { new_game(); return; }
    }
    want = KEYDIR[keys & 15];
    if (want != 255) {
        d = (want - dir) & 15;
        if (d && ++turn_t >= 3) { turn_t = 0; dir = (d < 8 ? dir + 1 : dir - 1) & 15; }
        if (d < 3 || d > 13) { if (spd < 40) ++spd; } else if (spd > 20) --spd;
    } else if (spd) --spd;
    px = (px + ((SIN[dir] * (s16)spd) >> 4)) & PMASK; py = (py - ((COS(dir) * (s16)spd) >> 4)) & PMASK;
    x = px >> 4; y = py >> 4;
    /* highest ground: here, ahead, and south of us (never hidden behind a summit) */
    g = height(x, y);
    for (i = 12; i < 60; i += 12) { t = height(x + ((SIN[dir] * (s16)i) >> 4), y - ((COS(dir) * (s16)i) >> 4)); if (t > g) g = t; }
    for (i = 8; i < 72; i += 8) { t = height(x, y + i); if (t > i && t - i > g) g = t - i; }
    z = (g + ((keys & 0x20) ? 52 : 22)) << 4;
    if (pz < z) { pz += 28; if (pz > z) pz = z; } else { pz = pz > z + 14 ? pz - 14 : z; }
    y = (y - (pz >> 4)) & 1023;                                 /* from here on: the screen position in the world */
    /* A: missile, on the nearest target if it is ahead, else on the ground 90 px ahead */
    if ((keys & 0x10) && !(prev & 0x10)) for (k = 0; k < 3; ++k) if (!sl[k]) {
        dx = (SIN[dir] * 90) >> 4; dy = -((COS(dir) * 90) >> 4); i = 255;
        if (near_d < 130 && ndx * SIN[dir] - ndy * COS(dir) > -100) { i = near_i; dx = ndx; dy = ndy - CIB[near_i * 3 + 2] + (pz >> 4) - 3; }
        else { t = height(x + dx, (py >> 4) + dy); dy = dy - (s16)t + (s16)(pz >> 4); }
        shoot(k, x, y, dx, dy, 5, i); son_sfx(SFX_TIR, 1); break;
    }
    prev = keys;
    for (k = 0; k < NSHOT; ++k) if (sl[k]) {
        sx[k] = (sx[k] + svx[k]) & PMASK; sy[k] = (sy[k] + svy[k]) & PMASK;
        if (k >= 3 && !hurt && !state && dist(wrap((sx[k] >> 4) - x), wrap((sy[k] >> 4) - y)) < 8) {
            sl[k] = 0; hurt = 90; if (shield) --shield; boom(x, y); hud[16] = glyph((u8)('0' + shield)); hud_dirty = 1;
            if (!shield) { state = 2; say("  APPAREIL PERDU"); }
            continue;
        }
        if (--sl[k] == 0 && k < 3) {
            boom(sx[k] >> 4, sy[k] >> 4);
            if (sg[k] != 255 && !dead[sg[k]]) {
                dead[sg[k]] = 1; --left; ++kills; near_d = 9999; scan_i = 0; scan_best = 9999;
                hud[7] = glyph((u8)('0' + left / 10)); hud[8] = glyph((u8)('0' + left % 10)); hud_dirty = 1;
                if (!left) { state = 1; say("  MISSION REUSSIE"); }
            }
        }
    }
    if (hurt) --hurt;
    /* the nearest tank answers */
    if (!state && left && near_d < 110 && !dead[near_i] && ++tank_t[near_i] > 110) {
        tank_t[near_i] = 0;
        for (k = 3; k < NSHOT; ++k) if (!sl[k]) {
            shoot(k, CIB[near_i * 3], CIB[near_i * 3 + 1] - CIB[near_i * 3 + 2] - 6, -(ndx + (ndx >> 1)), -((ndy - CIB[near_i * 3 + 2] + (pz >> 4) - 6) * 3 / 2), 2, 255);
            son_sfx(SFX_CANON, 0); break;
        }
    }
    for (i = 0; i < NBOOM; ++i) if (bt[i]) --bt[i];
    /* camera: the machine, a little ahead of it */
    dx = wrap(x + ((SIN[dir] * (s16)spd) >> 5) - 80 - newcx); dy = wrap(y - ((COS(dir) * (s16)spd) >> 5) - 74 - newcy);
    dx = dx / 8; dy = dy / 8; if (dx > 7) dx = 7; if (dx < -7) dx = -7; if (dy > 7) dy = 7; if (dy < -7) dy = -7;
    newcx = (newcx + dx) & 1023; newcy = (newcy + dy) & 1023;
    if ((frame & 1) == 0) ++rot;
}

/* one sprite at (x, y) on the screen */
static void spr(s16 x, s16 y, u16 t, u16 p)
{
    if (on < 64 && x > -8 && x < 160 && y > -8 && y < 144) { oam[on * 2] = t | 0x1000; oam[on * 2 + 1] = (u16)(x & 255) | (u16)(y << 8); opal[on] = (u8)p; ++on; }
}
static void block(s16 x, s16 y, u16 t, u16 p, u16 n)            /* n x n cells, centred */
{
    u16 i, j; x -= n * 4; y -= n * 4;
    if (on < 55 && x >= 0 && x < 136 && y >= 0 && y < 120) {    /* entirely on the screen: written straight away */
        u16 *o; u8 *q; o = oam + (on << 1); q = opal + on; t |= 0x1000; i = (u16)x | (u16)(y << 8);
        for (y = n; y; --y) { for (x = n; x; --x) { *o++ = t++; *o++ = i; i += 8; *q++ = (u8)p; } i += (u16)(0x800 - (n << 3)); }
        on += n * n; return;
    }
    for (j = 0; j < n; ++j) for (i = 0; i < n; ++i) spr(x + (s16)(i * 8), y + (s16)(j * 8), t++, p);
}

static void draw(void)
{
    u16 i, h, x, y, a; s16 X, Y;
    on = 0; x = px >> 4; y = py >> 4;
    X = wrap(x - newcx); Y = wrap(y - (pz >> 4) - newcy);
    chk_x = X; chk_y = Y;
    if (!(hurt & 4) && state != 2) { block(X, Y, T_HELI + 9, 1, 3); block(X, Y, T_HELI, 0, 3); }
    for (i = 0; i < NSHOT; ++i) if (sl[i]) spr(wrap((sx[i] >> 4) - newcx) - 4, wrap((sy[i] >> 4) - newcy) - 4, i < 3 ? T_PUFF : T_SHOT, i < 3 ? 1 : 4);
    for (i = 0; i < NBOOM; ++i) if (bt[i]) block(wrap(bx[i] - newcx), wrap(by[i] - newcy), T_BOOM + (bt[i] < 10 ? 4 : 0), 4, 2);
    if (left && near_d > 96 && (frame & 8)) {                   /* which way to the nearest target */
        s16 u, v; u = ndx; v = ndy; while (u > 40 || u < -40 || v > 40 || v < -40) { u /= 2; v /= 2; }
        spr(X + u - 4, Y + v - 4, T_SHOT, 4);
    }
    for (i = 0; i < NCIB; ++i) {
        s16 U, V; U = wrap(CIB[i * 3] - newcx); if (U < -8 || U > 168) continue;
        V = wrap(CIB[i * 3 + 1] - CIB[i * 3 + 2] - newcy); if (V < -8 || V > 170) continue;
        if (dead[i]) block(U, V - 3, T_WRECK, 3, 2);
        else { spr(U - 4, V - 20 - (s16)((frame >> 3) & 1), T_ARROW, 5); block(U, V - 3, T_TANK + ((i & 3) << 2), 3, 2); }
    }
    if (state != 2) {                                           /* the shadow slides over the relief, away from the sun */
        a = (pz >> 4) - height(x, y); if (a > 64) a = 64;
        x += a >> 1; y += a >> 2; h = height(x, y);
        block(wrap(x - newcx), wrap(y - h - newcy), T_HELI + 18, 2, 3);
    }
    for (i = on; i < on_prev; ++i) { oam[i * 2] = 0; oam[i * 2 + 1] = 0; }
}

static u16 glyph(u8 c)
{
    u16 i;
    for (i = 0; i < NFONT; ++i) if (ORDER[i] == c) return T_FONT + i;
    return T_FONT;
}
static void hud_text(u16 c, const char __far *s) { while (*s) { hud[c] = glyph((u8)*s++); ++c; } hud_dirty = 1; }
