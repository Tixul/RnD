/* VOXEL_DIORAMA - R&D 22/12/2026. A relief in terraces rendered ONCE on the PC in 3/4 view (sun, cast shadows,
 * outlines, drawn trees put with their depth), cut into tiles; the hardware scroll does the motion (engine of
 * VOXEL_OBLIQUE: 1024 x 1024 px torus, 21 x 20 tile slots, one column and/or one row per frame, in VBlank).
 * NEW: an ACTOR that lives in this relief in 3D, 60 images/s:
 *   - ground height from the cartridge (1 byte / 4 x 4 px), walks up 3 px, jumps one terrace, falls from cliffs;
 *   - HIDDEN AT THE PIXEL by what stands in front of him: a table (256 depths x 1024 columns) gives, for his ground
 *     line, where the scenery in front begins in every column; the sprite tiles are rewritten with those pixels shown
 *     as a dark silhouette (shadow and crystals too);
 *   - his shadow sits on the ground under him.
 * Screen coordinates: X (column), G (line of the ground at height 0), Z (height): he is drawn at line G - Z.
 * Pad: 8 directions, A jump. Goal: the 12 crystals. 6 s untouched: demonstration. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "monde.h"
#include "perso.h"
#include "font.h"
#include "son.h"
#include "nuages.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define HAUT ((const u8 __far *)0x240000)
#define CARTE ((const u16 __far *)0x250000)
#define PAL ((const u8 __far *)0x258000)
#define PERSO 0x260000UL
#define OCC ((const u8 __far *)0x280000)
#define TUILES 0x3C0000UL                     /* after the paths : up to 16384 tiles */
#define CHEMINS ((const u8 __far *)0x300000)   /* 12 x 256 x 256: direction toward each crystal */
#define W 21
#define HH 20
#define T_BLANK 420
#define T_ACT 421           /* 36: layers A, B, C x 12 */
#define T_OMB 457           /* 2 */
#define T_CRI 459           /* 3 crystals x 2 */
#define T_FLE 465
#define T_FONT 466         /* 11 glyphs: 0123456789/ */
#define T_ICO 477           /* 2: the crystal of the counter */
#define T_NUA 479           /* NNT: the cloud and its shadow (SCR1) */
#define T_FUM 508           /* 4: smoke of the chimneys */
#define NCV 3               /* crystals shown at once */
#define LISTE 0x5D00
#define ABUF 0x5A00         /* 44 tiles = 704 bytes rewritten every frame, sent in VBlank */
#define PM 16383            /* positions in 1/16 px on the torus */

volatile u16 frame, ready, late, work_max, lines, t_play, t_follow, t_draw;   /* bench */
u16 ligne(void) { u16 i, f; do { f = frame; i = R8(0x8009); } while (f != frame); return f * 199 + (i >= 152 ? i - 152 : i + 47); }   /* absolute line count */
u16 camx, camy, newcx, newcy, tx, ty, slx, sly, ncell;
u16 cri_hid, px, pg, pz, ground, onground, anim, animt, face, keys, prev, idle, demo, got, timer, state, state_t, hidden_px;
s16 vz;
u8 taken[NCRI];
u16 oam[128]; u8 opal[64]; u16 on, on_prev;
u16 act_k, act_g, act_cx, act_cy, snt_k, snt_g, snt_cx, snt_cy, snt_n; s16 act_sx, act_sy, snt_sx, snt_sy;   /* bench: the actor as drawn / as sent */
u32 bsrc[5]; u16 bdst[5], blen[5], nb, nbv;            /* sprite tiles to send in VBlank: from the ROM, or masked in RAM */
static const u8 __far TCOL[12] = {0, 8, 16, 0, 8, 16, 0, 8, 16, 0, 8, 16};
static const u8 __far TROW[12] = {0, 0, 0, 8, 8, 8, 16, 16, 16, 24, 24, 24};
u16 fum_ph, cnt_shown, cnt_dirty;
u16 nua_x, nua_y, nua_on, nua_off, nua_dirty;     /* v5: the cloud of SCR1 (1/16 px), shown, off the screen, to rewrite */
u16 cvis[NCV], ncv, aim;

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];
static void __interrupt vblank(void);
static void world_all(void);
static void follow(void);
extern void cells(void);
extern void blk(void);
static void new_game(void);
static void play(void);
static void draw(void);
static void glyphs(void);
static void nuage(void);
static void compteur(void);
static void fumees(void);

void main(void)
{
    u16 i, j, e;
    for (i = 0x4000; i < 0x5800; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x4400 + i) = RamcRom[i];   /* hot code: RAM is ~1.7 x faster */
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
    for (i = 0; i < 32; ++i) R16(0x8200 + i * 2) = SPAL[i];
    for (i = 0; i < 8; ++i) R16(0x8288 + i * 2) = NUA_P[i];       /* SCR1 palettes 1 and 2: the cloud, its shadow */
    for (i = 0; i < NNT * 8; ++i) R16(0xA000 + T_NUA * 16 + i * 2) = NUA_T[i];
    for (i = 0; i < 16; ++i) R16(0xA000 + T_ICO * 16 + i * 2) = ((const u16 __far *)S_DIV)[i];
    for (i = 0; i < 32; ++i) R16(0xA000 + T_FUM * 16 + i * 2) = FUM_T[i];
    for (i = 0; i < 4; ++i) R16(0x8240 + i * 2) = FUM_P[i];
    R16(0x83E0) = FOND;
    for (i = 0; i < 8; ++i) R16(0xA000 + T_FLE * 16 + i * 2) = ((const u16 __far *)S_DIV)[80 + i];
    glyphs(); nua_x = 40 << 4; nua_y = 60 << 4; nua_on = 1; nua_off = 0; nuage();
    new_game(); demo = 1;
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        { u16 a, b, c, e; a = ligne(); play(); b = ligne(); follow(); c = ligne(); draw(); e = ligne();
          t_play = b - a; t_follow = c - b; t_draw = e - c; }
        i = R8(0x8009); if (i < 152 && i > work_max) work_max = i;
        ready = 1;
        while (ready) R8(0x6F) = 0x4E;
    }
}

/* ------------------------------------------------------------------ scenery streaming (VOXEL_OBLIQUE) */
#define CELL(k, slot, m) { *(u32 *)q = TUILES + ((u32)CARTE[k] << 4); q[2] = 0xA000 + ((slot) << 4); q[3] = (m); q[4] = (slot) | ((u16)PAL[k] << 9); q += 5; }

static void column(u16 i)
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
    R8(0x8005) = 0;
    tx = camx >> 3; ty = camy >> 3; slx = 0; sly = 0;
    for (j = 0; j < HH; ++j) { ncell = 0; row(j); R16(0x5CFE) = ncell; cells(); R8(0x6F) = 0x4E; }
    ncell = 0; R8(0x8034) = (u8)camx; R8(0x8035) = (u8)camy;
}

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
    if (r == 0) row(0);
    if (c != 255) column(c);
    if (r == HH - 1) row(r);
    R16(0x5CFE) = ncell;
}

static void blit(u32 s, u16 d, u16 n) { R32(0x5CF0) = s; R32(0x5CF4) = d; R16(0x5CF8) = n; blk(); }

static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) {
        camx = newcx; camy = newcy;
        R8(0x8034) = (u8)camx; R8(0x8035) = (u8)camy;
        cells();
        for (i = 0; i < nbv; ++i) blit(bsrc[i], bdst[i], blen[i]);   /* actor, shadow, crystals */
        snt_k = act_k; snt_g = act_g; snt_sx = act_sx; snt_sy = act_sy; snt_cx = act_cx; snt_cy = act_cy; ++snt_n;
        i = on > on_prev ? on : on_prev;
        if (i) { blit((u32)oam, 0x8800, i * 2); blit((u32)opal, 0x8C00, (i + 1) >> 1); }
        on_prev = on; nbv = nb;
        R8(0x8032) = (u8)(camx - (nua_x >> 4)); R8(0x8033) = (u8)(camy - (nua_y >> 4));   /* the cloud: on the ground, with the wind */
        if (nua_dirty) { nua_dirty = 0; nuage(); }
        if (cnt_dirty) { cnt_dirty = 0; compteur(); }
        if (!(frame & 15)) { static const u16 __far CYC[6] = {0xFB7, 0xFB7, 0xFB7, 0xE95, 0xC73, 0xE95};   /* v7: the water breathes */
            i = CYC[(frame >> 4) % 6]; { u16 k; for (k = 0; k < NEAU; ++k) R16(EAU[k]) = i; } }
        R8(0x8005) = 152;
        ready = 0;
    } else ++late;
    son_vblank();
    i = R8(0x8009); if (i < 152) i += 199;
    if (i - 152 > lines) lines = i - 152;
}

/* ------------------------------------------------------------------ the relief for the game (hot code: in RAM) */
#pragma section code f_ramc
static u16 height(u16 x, u16 g) { return HAUT[(u16)(((g >> 2) & 255) << 8) + ((x >> 2) & 255)]; }   /* bit 7 = wall */
static s16 wrap(u16 d) { d &= 1023; return d >= 512 ? (s16)d - 1024 : (s16)d; }
#define WRAP(d) ((s16)((u16)(d) << 6) >> 6)               /* -512..511 */

/* an object of nt x nr tiles whose top-left is (sx, sy) on the screen and whose ground line is g: masked into dst
 * by masque.asm. For every column: where the scenery in front of it begins (OCC table), as a row of the object. */
#define MP 0x58E0
extern void masque(void);
static u16 masked(u32 src, u16 dst, u16 nt, u16 nr, u16 nl, u16 sil, s16 sx, s16 sy, u16 g)
{
    u16 b; s16 v;
    b = ((g + 2) >> 2) & 255;
    R32(MP - 16) = (u32)OCC + ((u32)b << 10) + ((u32)b << 5) + ((u16)(newcx + sx) & 1023);   /* rows of 1056 */
    v = WRAP(g - newcy) - sy; R8(MP - 10) = v < 0 ? 0 : (v > 255 ? 255 : (u8)v);
    R32(MP) = src; R32(MP + 4) = dst; R8(MP + 8) = (u8)nt; R8(MP + 9) = (u8)nr; R8(MP + 10) = (u8)nl; R8(MP + 11) = (u8)sil;
    R16(MP + 12) = nt * nr;
    masque();
    bdst[nb] = 0xA000 + T_ACT * 16 + (dst - ABUF);               /* same layout as ABUF */
    blen[nb] = (nt * nr * nl) << 3;
    bsrc[nb] = R16(MP + 14) ? (u32)dst : src; ++nb;
    return R16(MP + 14);
}

static void spr(s16 x, s16 y, u16 t, u16 p)
{
    if (on < 57 && x > -8 && x < 160 && y > -8 && y < 152) { oam[on * 2] = t | 0x1800; oam[on * 2 + 1] = (u16)(x & 255) | (u16)(y << 8); opal[on] = (u8)p; ++on; }
}

/* ------------------------------------------------------------------ game */
static void new_game(void)
{
    u16 i;
    px = DEP_X << 4; pg = DEP_Y << 4; ground = height(DEP_X, DEP_Y) & 127; pz = ground << 4; vz = 0; onground = 1;
    for (i = 0; i < NCRI; ++i) taken[i] = 0;
    got = 0; cnt_shown = 0xFFFF; timer = 0; state = 0; state_t = 0; face = 0; anim = 0; aim = NCRI;
    newcx = (DEP_X - 80) & 1023; newcy = (DEP_Y - ground - 84) & 1023;
    camx = newcx; camy = newcy; world_all();
}

/* the demonstration: the nearest crystal not taken, along its map of directions (monde.py); jumps up the terraces */
static const u8 __far DKEY[8] = {8, 10, 2, 6, 4, 5, 1, 9};
static const s8 __far DDX[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const s8 __far DDY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
static u16 pilot(void)
{
    u16 i, best, d, k, x, g, h, pick; s16 dx, dy;
    if (aim >= NCRI || taken[aim]) {                              /* a target is kept until it is taken */
        best = 0xFFFF; pick = 0;
        for (i = 0; i < NCRI; ++i) if (!taken[i]) {
            dx = WRAP(CRI[i * 3] - (px >> 4)); dy = WRAP(CRI[i * 3 + 1] - (pg >> 4));
            d = (u16)(dx < 0 ? -dx : dx) + (u16)(dy < 0 ? -dy : dy);
            if (d < best) { best = d; pick = i; }
        }
        aim = pick;
    }
    x = (px >> 6) & 255; g = (pg >> 6) & 255;
    k = CHEMINS[((u32)aim << 16) + (g << 8) + x];
    if (k > 7) return (frame & 64) ? 8 : 2;                       /* off the paths: move a little */
    h = HAUT[(((g + DDY[k]) & 255) << 8) + ((x + DDX[k]) & 255)] & 127;
    if (k == 0 || k == 4) { d = (pg >> 4) & 3; i = d == 0 ? 2 : d == 3 ? 1 : 0; }      /* keep to the middle of the cell: the edges can be cliffs */
    else if (k == 2 || k == 6) { d = (px >> 4) & 3; i = d == 0 ? 8 : d == 3 ? 4 : 0; } else i = 0;
    k = DKEY[k] | i;
    if (h > (pz >> 4) + 3 && onground && (frame & 3) == 0) k |= 0x10;   /* the next cell is higher: jump */
    return k;
}

static u16 try_move(s16 dx, s16 dy)                              /* 1/16 px ; 1 if done */
{
    u16 nx, ng, h;
    nx = (u16)(px + dx) & PM; ng = (u16)(pg + dy) & PM;
    h = height(nx >> 4, ng >> 4);
    if (h & 128) return 0;
    if (h > (pz >> 4) + (onground ? 3 : 0)) return 0;          /* a wall: walk up 3 px, else jump */
    px = nx; pg = ng; return 1;
}

static void play(void)
{
    u16 i, k, h, moved; s16 dx, dy;
    keys = R8(0x6F82) & 0x7F;
    if (keys) { if (demo) { demo = 0; new_game(); } idle = 0; } else if (idle < 360) ++idle; else if (!demo) { demo = 1; new_game(); }
    if (demo) keys = pilot();
    if (state) { keys = 0; if (++state_t > 300) { new_game(); return; } }
    dx = 0; dy = 0;
    if (keys & 8) dx = 20; else if (keys & 4) dx = -20;
    if (keys & 2) dy = 9; else if (keys & 1) dy = -9;                  /* the ground is seen at 0,42 (camera low) */
    if (dx && dy) { dx = dx * 3 / 4; dy = dy * 3 / 4; }
    moved = 0;
    if (dx) moved |= try_move(dx, 0);
    if (dy) moved |= try_move(0, dy);
    if (keys & 8) face = 2; else if (keys & 4) face = 3; else if (keys & 2) face = 0; else if (keys & 1) face = 1;
    /* height */
    ground = height(px >> 4, pg >> 4) & 127;
    if (onground) {
        if ((keys & 0x10) && !(prev & 0x10)) { vz = 54; onground = 0; }
        else if ((ground << 4) + 48 < pz) onground = 0;           /* walked off a cliff */
        else pz = ground << 4;                                  /* follows the slope */
    }
    if (!onground) {
        pz += vz; vz -= 4; if (vz < -80) vz = -80;
        if ((s16)pz <= (s16)(ground << 4)) { pz = ground << 4; vz = 0; onground = 1; }
    }
    prev = keys;
    if (moved && onground) { if (++animt >= 8) { animt = 0; anim = (anim + 1) & 3; } }
    else { anim = 0; animt = 0; }
    /* crystals */
    for (k = 0; k < ncv; ++k) { i = cvis[k]; if (taken[i]) continue;
        dx = WRAP(CRI[i * 3] - (px >> 4)); dy = WRAP(CRI[i * 3 + 1] - (pg >> 4)); h = CRI[i * 3 + 2];
        if (dx > -9 && dx < 9 && dy > -6 && dy < 6 && (s16)(pz >> 4) - (s16)h < 14) {
            taken[i] = 1; ++got; son_sfx(SFX_TIR, 1);
            if (got == NCRI) state = 1;
        }
    }
    if (!state && ++timer > 59999) timer = 59999;
    /* camera: on him, a little more room ahead */
    dx = WRAP((px >> 4) - 80 - newcx); dy = WRAP((pg >> 4) - (pz >> 4) - 84 - newcy);
    dx = dx / 6; dy = dy / 6; if (dx > 7) dx = 7; if (dx < -7) dx = -7; if (dy > 7) dy = 7; if (dy < -7) dy = -7;
    dx = (newcx + dx) & 1023; dy = (newcy + dy) & 1023;
    if (((u16)dx >> 3) != tx && ((u16)dy >> 3) != ty) dy = newcy;      /* never a row AND a column of tiles in one frame */
    newcx = dx; newcy = dy;
    /* v5: the wind pushes the cloud east; each time it is wholly off the screen, it comes back 3 times in 4 */
    nua_x += 3; nua_y += 1;
    dx = (newcx - (nua_x >> 4)) & 255; dy = (newcy - (nua_y >> 4)) & 255;      /* SCR1 scroll: the block is at -dx, -dy */
    i = ((256 - dx) & 255) >= 160 && ((256 - dx) & 255) + NBW * 8 <= 256 || ((256 - dy) & 255) >= 152 && ((256 - dy) & 255) + NBH * 8 <= 256;
    if (i && !nua_off) { k = (frame * 7 + (px >> 4) + (pg >> 6)) & 3; if ((k < 3) != nua_on) { nua_on = k < 3; nua_dirty = 1; } }
    nua_off = i;
}

/* v6: smoke of the chimneys: 3 puffs per house (3 houses at most) that rise and drift with the wind; a puff is not
 * drawn while the scenery in front of the house stands higher than its foot (OCC table, as for the actor) */
static void fumees(void)
{
    u16 i, n, t, k; u8 oc; s16 X, Y; const u16 __far *m;
    if (++fum_ph >= 96) fum_ph = 0;
    for (i = 0, k = 0, m = MAI; i < NMAI; ++i, m += 4) {
        X = WRAP(m[0] - newcx); if ((u16)(X + 8) > 176) continue;
        Y = WRAP(m[1] - newcy) - 14; if ((u16)Y > 190) continue;
        oc = OCC[MAO[i]]; t = fum_ph + m[3]; if (t >= 96) t -= 96;
        for (n = 3; n; --n) {
            if (FH[t] + m[2] >= oc) spr(X + FX[t], Y + FY[t], T_FUM + FT[t], 8);
            t += 32; if (t >= 96) t -= 96;
        }
        if (++k == 3) break;
    }
}

/* ------------------------------------------------------------------ drawing: masked sprites */
static void draw(void)
{
    u16 i, t, L, m, x, g, k, hm, mA, n; s16 X, Y, sx, sy;
    const u16 __far *f;
    on = 0; x = px >> 4; g = pg >> 4; hidden_px = 0;
    X = WRAP(x - newcx); Y = WRAP(g - (pz >> 4) - newcy);
    /* the actor: 24 x 32 frame, feet on line 29 */
    sx = X - 12; sy = Y - 29;
    k = face * 6 + (onground ? (anim ? 2 + anim : (frame >> 5) & 1) : 3);
    f = (const u16 __far *)(PERSO + ((u32)k << 9) + ((u32)k << 8) + ((u32)k << 6));    /* 832 bytes */
    nb = 0; act_k = k; act_g = g; act_sx = sx; act_sy = sy; act_cx = newcx; act_cy = newcy;
    hm = masked((u32)f, ABUF, 3, 4, 3, 1, sx, sy, g) != 0;
    if (hm) ++hidden_px;
    mA = f[384] | (hm ? f[387] : 0);
    for (L = 3; L-- > 0;) {                                    /* C, B then A: the first sprite is in front */
        m = L == 0 ? mA : f[384 + L];
        if (sx >= 0 && sx < 136 && sy >= 0 && sy < 120 && on < 28) {      /* all on the screen: no test per sprite */
            u16 *o; u8 *q; o = oam + (on << 1); q = opal + on;
            for (t = 0; t < 12; ++t, m >>= 1) if (m & 1) { *o++ = (T_ACT | 0x1800) + L * 12 + t; *o++ = (u16)(sx + TCOL[t]) | ((u16)(sy + TROW[t]) << 8); *q++ = (u8)L; ++on; }
        } else for (t = 0; t < 12; ++t, m >>= 1) if (m & 1) spr(sx + TCOL[t], sy + TROW[t], T_ACT + L * 12 + t, L);
    }
    /* his shadow on the ground under him (hidden like him) */
    sy = WRAP(g - ground - newcy) - 4; sx = X - 8;
    masked((u32)S_DIV + 128, ABUF + 576, 2, 1, 1, 0, sx, sy, g);
    spr(sx, sy, T_OMB, 3); spr(sx + 8, sy, T_OMB + 1, 3);
    /* crystals on the screen (3 at most), hidden by the scenery in front of them */
    n = ABUF + 608; ncv = 0;
    for (i = 0; i < NCRI && ncv < NCV; ++i) if (!taken[i]) {
        sx = WRAP(CRI[i * 3] - newcx) - 4; if (sx < -8 || sx > 160) continue;
        sy = WRAP(CRI[i * 3 + 1] - CRI[i * 3 + 2] - newcy) - 18 - (s16)((frame >> 4) & 1); if (sy < -16 || sy > 152) continue;
        if (masked((u32)S_DIV + ((frame >> 3) & 1) * 64, n, 1, 2, 1, 1, sx, sy, CRI[i * 3 + 1])) ++cri_hid;   /* silhouette too */
        spr(sx, sy, T_CRI + ncv * 2, 4); spr(sx, sy + 8, T_CRI + ncv * 2 + 1, 4); cvis[ncv] = i;
        n += 32; ++ncv;
    }
    /* which way to the nearest crystal, when none is on the screen */
    if (!ncv && !state && (frame & 16)) {
        s16 u, v; u = WRAP(CRI[aim * 3] - x); v = WRAP(CRI[aim * 3 + 1] - CRI[aim * 3 + 2] - g + (pz >> 4));
        while (u > 36 || u < -36 || v > 36 || v < -36) { u /= 2; v /= 2; }
        spr(X + u - 4, Y - 14 + v - 4, T_FLE, 5);
    }
    if (!demo && (frame & 31) == 0) { aim = 0; { u16 b = 0xFFFF, dd; s16 a, c; for (i = 0; i < NCRI; ++i) if (!taken[i]) {
        a = WRAP(CRI[i * 3] - x); c = WRAP(CRI[i * 3 + 1] - g); dd = (u16)(a < 0 ? -a : a) + (u16)(c < 0 ? -c : c); if (dd < b) { b = dd; aim = i; } } } }
    /* the counter (sprites 57..63, written in VBlank only when it changes: SCR1 scrolls with the cloud); it blinks at the end */
    i = (!state || (frame & 16)) ? got : 0xFF; if (i != cnt_shown) { cnt_shown = i; cnt_dirty = 1; }
    fumees();
    for (i = on; i < on_prev; ++i) { oam[i * 2] = 0; oam[i * 2 + 1] = 0; }
}

#pragma section code f_code
static void glyphs(void)                         /* the 11 glyphs of the counter, from the font */
{
    u16 i, j, k; static const char __far G[] = "0123456789/";
    for (i = 0; i < 11; ++i) {
        for (k = 0; k < NFONT && ORDER[k] != (u8)G[i]; ++k) ;
        for (j = 0; j < 8; ++j) R16(0xA000 + (T_FONT + i) * 16 + j * 2) = ((const u16 __far *)FONT)[k * 8 + j];
    }
}
static void compteur(void)                       /* the crystal and 00/12, or nothing (0xFF) */
{
    static const u8 __far CX[7] = {2, 2, 12, 19, 26, 33, 40}, CY[7] = {135, 143, 143, 143, 143, 143, 143}, CP[7] = {4, 4, 6, 6, 6, 6, 6};
    u16 i, t[7];
    t[0] = T_ICO; t[1] = T_ICO + 1; t[2] = T_FONT + cnt_shown / 10; t[3] = T_FONT + cnt_shown % 10; t[4] = T_FONT + 10;
    t[5] = T_FONT + NCRI / 10; t[6] = T_FONT + NCRI % 10;
    for (i = 0; i < 7; ++i) {
        R16(0x8800 + (57 + i) * 4) = cnt_shown == 0xFF ? 0 : t[i] | 0x1800;
        R16(0x8802 + (57 + i) * 4) = (u16)CX[i] | ((u16)CY[i] << 8); R8(0x8C00 + 57 + i) = CP[i];
    }
}
static void nuage(void)                          /* the cloud block, at the top-left of SCR1, shown or blank */
{
    u16 i, j, v;
    for (j = 0; j < NBH; ++j) for (i = 0; i < NBW; ++i) {
        v = NUA_M[j * NBW + i];
        R16(0x9000 + (j * 32 + i) * 2) = (v && nua_on) ? v + (T_NUA - 1) : T_BLANK;
    }
}
