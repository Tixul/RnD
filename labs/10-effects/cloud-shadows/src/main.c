/* DIORAMA_TOURNE - R&D 25/12/2026: the world of DIORAMA_GEANT seen from 4 SIDES: OPTION = a quarter turn (4 prerendered
 * views of one square ground, camera 0.25; the demonstration turns every 512 images). DIORAMA_GEANT: (v2: 4 x 2 = 8 x the area,
 * a 4 MB ROM: tiles in the second chip). Below, the header of VOXEL_AVION.
 * VOXEL_AVION (seaplane) - R&D 22/12/2026. The prerendered 3/4 world of VOXEL_DIORAMA (terraces rendered ONCE on the
 * PC, streamed as tiles by the hardware scroll: 1024 x 1024 px torus, 21 x 20 tile slots, one column and/or one row per
 * frame, in VBlank; cloud on SCR1, chimney smoke, water cycled by palette) with a SEAPLANE that flies over it, 60 images/s:
 *   - real altitude (1/16 px, 0..230 px; v8: relief 1.4 x higher, heights on 8 bits): its shadow lies on the relief under it, it passes BEHIND what stands in front
 *     (OCC table + masque.asm: the hidden pixels become a dark silhouette), it crashes into the relief, floats on water;
 *   - sprite from a 3D mock-up (avion.py): 16 headings x 3 bank angles x 2 propeller frames, 24 x 24, 3 layers;
 *   - three events (rings, crystals, water landing), an altimeter, a clock, scores out of 100 and medals;
 *   - menu and result screens on SCR1 without a lost frame (the camera glides back to the start, text in 8 steps).
 * Menu: up / down, A take off. Flight: pad = direction to head for, A climb, B dive. 6 s untouched in the menu: demo. */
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
#include "epreuves.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
u16 ck_i[3], ck_k[3], ck_r[3], kk; u16 vue, noir; u32 g_haut, g_carte, g_pal, g_occz, g_tuiles, g_gt, g_cl;        /* the view shown (0..3) and its blocks in the ROM */
const u16 __far *CRI; const u16 __far *RING; const u8 __far *MCEL; const u16 __far *EAU;
#define HAUT g_haut
#define CARTE g_carte
#define PAL g_pal
#define OCCZ g_occz
#define TUILES g_tuiles
#define DEP_X DEPV[vue * 2]
#define DEP_Y DEPV[vue * 2 + 1]
#define BOUEE_X BOUEV[vue * 2]
#define BOUEE_G BOUEV[vue * 2 + 1]
/* the world (monde.h): 2^LXB x 2^LYB px, a torus; 4 views of it (DIORAMA_TOURNE: quarter turns) */
#define WMX ((u16)((1UL << LXB) - 1))           /* px masks */
#define WMY ((u16)((1UL << LYB) - 1))
#define CSHX (LXB - 3)                          /* tile cells: CWX x CWY */
#define CWX (1U << CSHX)
#define CWY (1U << (LYB - 3))
#define HSHX (LXB - 2)                          /* height map: NHX x NHY cells of 4 px */
#define NHX (1U << HSHX)
#define NHY (1U << (LYB - 2))
#define NCOD ((1U << (LXB - 2)) + 8)            /* OCCZ: per band, 2-bit codes of WS + 32 columns, then a checkpoint every 64 */
#define NCHK ((1U << (LXB - 6)) + 1)
/* HAUT, CARTE, PAL, PERSO, OCCZ, TUILES: monde.h (monde.py places them in the ROM). Tile number: 17 bits = the word of
 * CARTE + bit 4 of the byte of PAL (bits 0..3 = palette) */
#define W 21
#define HH 20
#define T_BLANK 420
#define T_ACT 421           /* 36: layers A, B, C x 12 */
#define T_HUD 448           /* 8: ring (2, mirrored), ring icon, buoy, gauge body, gauge top, plane mark, level mark */
#define T_DP 456            /* the colon of the clock */
#define T_OMB 457           /* 2 */
#define T_CRI 459           /* 3 crystals x 2 */
#define T_FLE 465
#define T_FONT 466         /* 11 glyphs: 0123456789/ */
#define T_ICO 477           /* 2: the crystal of the counter */
#define T_SH 479            /* OMBRES: 2 screens of the cloud shadows on SCR1 (25 %, 50 %) */
#define T_NUA 479           /* NNT: the cloud and its shadow (SCR1) */
#define T_FUM 508           /* 4: smoke of the chimneys */
#define NCV 3               /* crystals shown at once */
#define LISTE 0x5D00
#define ABUF 0x5A00         /* 44 tiles = 704 bytes rewritten every frame, sent in VBlank */
#define PMX ((u16)(WMX << 4) | 15)  /* positions in 1/16 px on the torus */
#define PMY ((u16)(WMY << 4) | 15)

volatile u16 frame, ready, late, work_max, lines, t_play, t_follow, t_draw, t_omb;   /* bench */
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
u16 fum_ph, cnt_shown, cnt_dirty, hd, dem_hd, srch, held, bank, bank_t, dem_z, ep, rn, dist, mode, sel, brevet, total, chr_s, sc[3], tm[3]; s16 ebs;   /* mode: 0 menu, 1 flight, 2 result */   /* ep: 0 rings, 1 crystals, 2 landing */
u16 hdf; s16 wt, la_x, la_y;   /* v10: heading in 1/16, turn speed (1/16 per image); v11: the speed of the plane (1/256 px per image), late on its heading; the camera: CAMZ */
u16 nua_x, nua_y, nua_on, nua_off, nua_dirty, cmode, pri;   /* v7: cmode 1 = high clouds in parallax (OPTION: 0 = the low cloud and its shadow); pri: sprite priority */     /* v5: the cloud of SCR1 (1/16 px), shown, off the screen, to rewrite */
u16 cvis[NCV], ncv, aim;
u16 wvx, wvy, oxp, ocy, nqx, nqy, sqx, sqy, su0, sv0, srr, sh_full, sh_skip, voile, sh_ph;   /* OMBRES: the wind (1/16 texel, world frame), the cloud offset in the view, SCR1 offset (next / shown), SCR1 window, rolling row */
u16 bt, cur_s, mdl_t, pas, dep_dirty; u8 lidx[24];               /* v5: best brevet total (+1), the score just made, time of the medal's fall, letters in the font */

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];
extern const u8 __far RamoRom[];
extern const u8 __far RamoSize[];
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
static void hauts(u16 vis);
static void compteur(void);
static void jauge(u16 vis);
static void ecran(void);
static void menu(void);
static void lettres(void);
static void extras(s16 X, s16 Y);
static void medailles(void);
static void ombre(s16 sx, s16 sy, u16 g);
static void efface(void);
static void fumees(void);
static void set_vue(void);
static void tourne(void);
static void ombres(void);
static void ombres_tout(void);
static void vide(void);

void main(void)
{
    u16 i, j, e;
    for (i = 0x4000; i < 0x5800; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x4400 + i) = RamcRom[i];   /* hot code: RAM is ~1.7 x faster */
    for (i = 0; i < (u16)(u32)RamoSize; ++i) R8(0x6000 + i) = RamoRom[i];   /* OMBRES: ombres.asm */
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
    set_vue(); for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = PALS[i];
    for (i = 0; i < 32; ++i) R16(0x8200 + i * 2) = SPAL[i];
    for (i = 0; i < 8; ++i) R16(0x8288 + i * 2) = NUA_P[i];       /* SCR1 palettes 1 and 2: the cloud, its shadow */
    for (i = 0; i < NNT * 8; ++i) R16(0xA000 + T_NUA * 16 + i * 2) = NUA_T[i];
    for (i = 0; i < 16; ++i) R16(0xA000 + T_ICO * 16 + i * 2) = ((const u16 __far *)S_DIV)[i];
    for (i = 0; i < 32; ++i) R16(0xA000 + T_FUM * 16 + i * 2) = FUM_T[i];
    for (i = 0; i < 4; ++i) R16(0x8240 + i * 2) = FUM_P[i];
    for (i = 0; i < 12; ++i) R16(0x8248 + i * 2) = HPAL[i];            /* sprite palettes 9, 10, 11 */
    for (i = 0; i < 64; ++i) R16(0xA000 + T_HUD * 16 + i * 2) = ((const u16 __far *)S_HUD)[i];
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x211; R16(0x8286) = 0x3DF;     /* SCR1 palette 0: the text of the menu */
    R16(0x83E0) = FOND;
    for (i = 0; i < 8; ++i) R16(0xA000 + T_FLE * 16 + i * 2) = ((const u16 __far *)S_DIV)[80 + i];
    for (i = 0; i < 16; ++i) R16(0xA000 + T_OMB * 16 + i * 2) = ((const u16 __far *)S_DIV)[64 + i];   /* v6: the shadow, never masked */
    cmode = 0; pri = 0x1800;                                              /* OMBRES: no high clouds, SCR1 carries the shadows */
    for (i = 0; i < 8; ++i) { R16(0xA000 + T_SH * 16 + i * 2) = (i & 1) ? 0 : 0x4444; R16(0xA000 + (T_SH + 1) * 16 + i * 2) = (i & 1) ? 0x1111 : 0x4444; }
    R16(0x5FB0) = T_BLANK; R16(0x5FB2) = T_SH | 0x600; R16(0x5FB4) = (T_SH + 1) | 0x600;   /* OMBRES: the 3 map values, for ombres.asm */
    R16(0x829A) = FOND;                                                    /* SCR1 palette 3: the shadow, the deepest colour of the world */                                     /* (RAM is cleared above: no initialised globals) */
    glyphs(); nua_x = 40 << 4; nua_y = 60 << 4; nua_on = 1; nua_off = 0; nuage();
    new_game(); demo = 0; lettres(); menu();          /* (the font is searched once, before the screen is on) */
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        { u16 a, b, c, e; a = ligne(); play(); b = ligne(); follow(); c = ligne(); if (mode == 1) ombres(); t_omb = ligne() - c; c += t_omb; draw(); e = ligne();
          t_play = b - a; t_follow = c - b; t_draw = e - c; }
        i = R8(0x8009); if (i < 152 && i > work_max) work_max = i;
        ready = 1;
        while (ready) R8(0x6F) = 0x4E;
    }
}

/* ------------------------------------------------------------------ scenery streaming (VOXEL_OBLIQUE) */
#define CELL(k, slot, m) { u8 pb = *(const u8 __far *)(PAL + (k)); \
    *(u32 *)q = TUILES + ((u32)*(const u16 __far *)(CARTE + ((k) << 1)) << 4) + ((u32)(pb & 16) << 16); q[2] = 0xA000 + ((slot) << 4); q[3] = (m); \
    q[4] = (slot) | ((u16)(pb & 15) << 9); q += 5; }   /* k: u32 (up to 131071 cells) */

static void column(u16 i)
{
    u16 j, s, m; u16 *q; u16 t; u32 k;
    q = (u16 *)(LISTE + ncell * 10);
    t = (u16)((tx + i) & (CWX - 1)); s = slx + i; if (s >= W) s -= W;
    s += sly * W; k = ((u32)ty << CSHX) + t; m = 0x9800 + (((ty & 31) << 6) | ((t & 31) << 1));
    for (j = HH; j; --j) {
        CELL(k, s, m)
        k = (k + CWX) & ((u32)CWX * CWY - 1); m += 64; if (m >= 0xA000) m -= 0x800;
        s += W; if (s >= W * HH) s -= W * HH;
    }
    ncell += HH;
}

static void row(u16 j)
{
    u16 i, s, m, e, y; u16 *q; u32 k;
    q = (u16 *)(LISTE + ncell * 10);
    y = (u16)((ty + j) & (CWY - 1)); s = sly + j; if (s >= HH) s -= HH;
    s *= W; e = s + W; s += slx; k = ((u32)y << CSHX) + tx; m = 0x9800 + (((y & 31) << 6) | ((tx & 31) << 1));
    for (i = W; i; --i) {
        CELL(k, s, m)
        ++k; if (!((u16)k & (CWX - 1))) k -= CWX;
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
        if (((a - tx) & (CWX - 1)) < CWX / 2) { if (++slx >= W) slx = 0; c = W - 1; }
        else { slx = slx ? slx - 1 : W - 1; c = 0; }
        tx = a;
    }
    if (b != ty) {
        if (((b - ty) & (CWY - 1)) < CWY / 2) { if (++sly >= HH) sly = 0; r = HH - 1; }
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
        for (i = 0; i < (nb > nbv ? nb : nbv); ++i) blit(bsrc[i], bdst[i], blen[i]);   /* plane, shadow, crystals (also the first image after the menu) */
        snt_k = act_k; snt_g = act_g; snt_sx = act_sx; snt_sy = act_sy; snt_cx = act_cx; snt_cy = act_cy; ++snt_n;
        i = on > on_prev ? on : on_prev;
        if (i) { blit((u32)oam, 0x8800, i * 2); blit((u32)opal, 0x8C00, (i + 1) >> 1); }
        on_prev = on; nbv = nb;
        if (mode == 1) { sqx = nqx; sqy = nqy; R8(0x8032) = (u8)(camx - sqx); R8(0x8033) = (u8)(camy - sqy); }   /* OMBRES: SCR1 = the ground, moved by the wind (even px: the dither stays on the ground's grid) */   /* v7: high clouds, nearer the eye: 1.25 x the ground (1280 = 5 x 256: no jump at the wrap) */
        else { R8(0x8032) = 0; R8(0x8033) = 0; }                    /* menu and results: the text stands still */
        if (dep_dirty) { dep_dirty = 0; jauge(1); }        /* v5: the screen changes with its sprites, at the same image */
        if (nua_dirty) { nua_dirty = 0; nuage(); }
        if (cnt_dirty) { cnt_dirty = 0; compteur(); }
        if (!(frame & 15)) { static const u16 __far CYC[6] = {0xFB7, 0xFB7, 0xFB7, 0xE95, 0xC73, 0xE95};   /* v7: the water breathes */
            i = CYC[(frame >> 4) % 6]; if (!noir) { u16 k; for (k = 0; k < NEAU; ++k) R16(EAU[k]) = i; } }
        R8(0x8005) = 152;
        ready = 0;
    } else ++late;
    {   /* TRANSPARENCE: VOILE = the dither changes phase at every image (60 Hz): the eye mixes, the screen sees a veil, not a grid */
        u16 r, p; p = voile && mode == 1 ? frame & 1 : 0;
        if (p != sh_ph) for (r = 0, sh_ph = p; r < 8; ++r) {   /* (TRAME: nothing to write) */ R16(0xA000 + T_SH * 16 + r * 2) = (r & 1) == p ? (p ? 0x1111 : 0x4444) : 0;
            R16(0xA000 + (T_SH + 1) * 16 + r * 2) = ((r ^ p) & 1) ? 0x1111 : 0x4444; }
    }
    son_vblank();
    i = R8(0x8009); if (i < 152) i += 199;
    if (i - 152 > lines) lines = i - 152;
}

/* ------------------------------------------------------------------ the relief for the game (hot code: in RAM) */
#pragma section code f_ramc
static u16 height(u16 x, u16 g) { return *(const u8 __far *)(HAUT + ((u32)((g >> 2) & (NHY - 1)) << HSHX) + ((x >> 2) & (NHX - 1))); }   /* v8: 0..255 px, no wall bit */
#define CAMZ(z) ((z) > 100 ? (z) - 50 : (z) >> 1)          /* v11: the middle of the screen, under a plane at height z (px): half way, at most 50 px */
#define WRAPX(d) ((s16)((u16)(d) << (16 - LXB)) >> (16 - LXB))   /* -WS/2..WS/2-1 */
#define WRAPY(d) ((s16)((u16)(d) << (16 - LYB)) >> (16 - LYB))
/* v2: the OCC table is compressed (monde.py occ_code): n values of band b from column x (0..WS-1) decoded by
 * src/masque.asm (_occdec) into RAM 0x5F00 (from the checkpoint before x: at most 63 + n bytes) */
extern void occdec(void);
u16 occ_b, occ_x, occ_n;   /* the last decoded run (occ_n 0 at boot: RAM cleared) (the shadow reuses the plane's: same band, inside it) */
static const u8 *occ(u16 b, u16 x, u16 n)
{
    u32 p; const u8 __far *q; u16 k, ni;
    p = OCCZ + *(const u32 __far *)(OCCZ + ((u32)b << 2)); k = x >> 6;
    q = (const u8 __far *)(p + NCOD + k * 3); ni = q[1] | ((u16)q[2] << 8);
    R32(0x5F80) = p + ((u32)k << 4); R32(0x5F84) = p + NCOD + NCHK * 3 + (ni >> 1);
    R8(0x5F88) = q[0]; R8(0x5F89) = (u8)(ni & 1); R16(0x5F8A) = (x & 63) + n - 1;
    occdec(); occ_b = b; occ_x = x; occ_n = n;
    return (const u8 *)(0x5F00 + (x & 63));
}

/* an object of nt x nr tiles whose top-left is (sx, sy) on the screen and whose ground line is g: masked into dst
 * by masque.asm. For every column: where the scenery in front of it begins (OCC table), as a row of the object. */
#define MP 0x58E0
extern void masque(void);
static u16 masked(u32 src, u16 dst, u16 nt, u16 nr, u16 nl, u16 sil, s16 sx, s16 sy, u16 g)
{
    u16 b; s16 v;
    b = ((g + 2) >> 2) & (NHY - 1);
    R32(MP - 16) = (u32)occ(b, (u16)(newcx + sx) & WMX, nt << 3);   /* rows of WS + 32 */
    v = WRAPY(g - newcy) - sy; R8(MP - 10) = v < 0 ? 0 : (v > 255 ? 255 : (u8)v);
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
    if (on < 51 && x > -8 && x < 160 && y > -8 && y < 152) { oam[on * 2] = t | pri; oam[on * 2 + 1] = (u16)(x & 255) | (u16)(y << 8); opal[on] = (u8)p; ++on; }
}

/* ------------------------------------------------------------------ game */
#pragma section code f_code                   /* new game and demonstration pilot: in ROM (the RAM for hot code is full) */
static void new_game(void)
{
    u16 i;
    px = DEP_X << 4; pg = DEP_Y << 4; ground = height(DEP_X, DEP_Y); pz = (ground + 40) << 4; vz = 0; hd = 0; hdf = 0; wt = 0; la_x = (s16)DXT[0] * 16; la_y = (s16)DGT[0] * 16;
    for (i = 0; i < NCRI; ++i) taken[i] = 0;
    got = 0; rn = 0; dist = 0; cnt_shown = 0xFFFF; timer = 0; state = 0; state_t = 0; aim = NCRI;
    {   /* v5: the menu and the results keep the camera near the start: the flight camera glides there, no reload */
        s16 a, b; a = WRAPX(((DEP_X - 80) & WMX) - newcx); b = WRAPY(((DEP_Y - CAMZ(ground + 40) - 76) & WMY) - newcy);
        if (!frame || a > 48 || a < -48 || b > 48 || b < -48) {
            newcx = (DEP_X - 80) & WMX; newcy = (DEP_Y - CAMZ(ground + 40) - 76) & WMY;
            camx = newcx; camy = newcy; world_all();
        }
    }
}

/* the cross gives the direction to turn to (heading 0..255, 0 = east, 64 = south: toward us) */
static const u8 __far TCAP[16] = {255, 192, 64, 255, 128, 160, 96, 255, 0, 224, 32, 255, 255, 255, 255, 255};

/* the demonstration: toward the nearest crystal not taken, high enough over what lies ahead, down to it when close */
static u16 pilot(void)
{
    u16 i, best, d, pick, k, h, hn, hmax, want, c; s16 dx, dy, ax, ay; static u16 dem_t = 255;
    pick = 0xFFFF;
    if (aim >= NCRI || taken[aim]) {                              /* a target is kept until it is taken */
        best = 0xFFFF; pick = 0;
        for (i = 0; i < NCRI; ++i) if (!taken[i]) {
            dx = WRAPX(CRI[i * 3] - (px >> 4)); dy = WRAPY(CRI[i * 3 + 1] - (pg >> 4));
            d = (u16)(dx < 0 ? -dx : dx) + (u16)(dy < 0 ? -dy : dy) * 2;
            if (d < best) { best = d; pick = i; }
        }
        aim = pick;
    }
    if (ep == 0) { if (rn != dem_t) { dem_t = rn; pick = 0; } c = RING[rn * 3]; h = RING[rn * 3 + 1]; }      /* the target of the event */
    else if (ep == 2) { c = BOUEE_X; h = BOUEE_G; if (dem_t != 99) { dem_t = 99; pick = 0; } }
    else { c = CRI[aim * 3]; h = CRI[aim * 3 + 1]; }
    dx = WRAPX(c - (px >> 4)); dy = WRAPY(h - (pg >> 4)) * 4;   /* lines -> ground units (camera 0.25) */
    ax = dx < 0 ? -dx : dx; ay = dy < 0 ? -dy : dy;
    {   s16 u = dx, v = dy, e, eb = -32767; u16 j, j0, n;            /* the heading (of 64) that points best at it */
        while (u > 255 || u < -255 || v > 255 || v < -255) { u /= 2; v /= 2; }
        if (pick != 0xFFFF) srch = 4;                                  /* a new target: all 32, over 4 images; else around */
        if (srch) { --srch; j0 = srch << 4; n = 8; if (srch != 3) eb = ebs; } else { j0 = (dem_hd >> 2) - 4; n = 5; }
        for (i = 0; i < n; ++i) { j = (j0 + i * 2) & 63; e = DXT[j] * u + DXT[(j - 16) & 63] * v; if (e > eb) { eb = e; dem_hd = j << 2; } }
        ebs = eb;
    }
    k = 1;                                                           /* any direction: the pad is not read in the demo */
    if (!(frame & 3)) {                                          /* what lies ahead: 1 image in 4 */
        d = hd >> 2; hmax = height(px >> 4, pg >> 4); hn = hmax;
        for (i = 1; i <= 4; ++i) {
            h = height((px >> 4) + DXT[d] * i, (pg >> 4) + DGT[d] * i);
            if (h > hmax) hmax = h; if (i <= 2 && h > hn) hn = h;
        }
        c = ep == 0 ? RING[rn * 3 + 2] : ep == 2 ? 0 : CRI[aim * 3 + 2] + 10;
        if (ax + ay < 80) dem_z = c > hn + 6 ? c : (hn ? hn + 6 : c); else dem_z = hmax + 16;
    }
    want = dem_z;
    if ((pz >> 4) < want) k |= 0x10; else if ((pz >> 4) > want + 3 && !(want == 0 && (pz >> 4) < 20)) k |= 0x20;   /* landing: let it sink the last metres */
    return k;
}

/* v10 (in ROM: the RAM for hot code is full): a damped turn: the turn speed grows by 5/16 a image up to 3 a image and
 * slows down near the heading; and the room ahead of the camera follows the heading LATE: the plane turns, then the land. */
static void virage(u16 t)
{
    s16 e, w;
    w = 0; if (t != 255) { e = (s16)(((t << 4) - hdf) & 4095); if (e >= 2048) e -= 4096;
        if (e > -6 && e < 6 && wt > -6 && wt < 6) { hdf = t << 4; wt = 0; } else { w = e / 5; if (w > 48) w = 48; if (w < -48) w = -48; } }
    if (wt < w) wt += w - wt > 5 ? 5 : w - wt; else if (wt > w) wt -= wt - w > 5 ? 5 : wt - w;
    hdf = (hdf + wt) & 4095; hd = hdf >> 4;
    if (wt > 10) { bank = 2; bank_t = 8; } else if (wt < -10) { bank = 1; bank_t = 8; }
}
/* v11: the plane's path follows its heading with inertia (1/8 of the gap per image): the plane turns, then the land scrolls the new way */
static void avance(void)
{
    s16 e;
    e = (s16)DXT[hd >> 2] * 16 - la_x;   /* (s16): cc900 computes s8 x const on 8 bits */ if (e > -8 && e < 8) la_x += e; else la_x += e / 8;
    e = (s16)DGT[hd >> 2] * 16 - la_y; if (e > -8 && e < 8) la_y += e; else la_y += e / 8;
}

#pragma section code f_ramc
static void play(void)
{
    u16 i, k, h, t, d; s16 dx, dy;
    keys = R8(0x6F82) & 0x7F;
    if (mode != 1) { ecran(); return; }                            /* menu, results (in ROM) */
    if (demo) { if (keys) { demo = 0; menu(); return; } keys = pilot(); if ((frame & 511) == 256) keys |= 0x40; }
    if (state == 1) { keys = 0; if (++state_t > 120) { ecran(); return; } }   /* the event is over: its result */
    if (state == 2) { if (++state_t > 90) { state = 0; pz = (ground + 30) << 4; } }       /* crashed: back in the air */
    else if (!(state == 1 && ep == 2)) {                                /* (landed: it floats where it is) */
        t = demo ? dem_hd : TCAP[keys & 15];                         /* steering: toward the direction of the cross */
        virage(t);
        if (bank_t) --bank_t; else bank = 0;                         /* it leans in a turn: 1 left, 2 right (kept 8 images) */
        avance(); px = (px + la_x / 16) & PMX; pg = (pg + la_y / 16) & PMY;
        if (keys & 0x10) vz = 10; else if (keys & 0x20) vz = -14;         /* A climbs, B dives (1/16 px; v8: x1.4 like the relief) */
        else vz = (ep == 2 && !ground && pz < (24 << 4)) ? -3 : 0;        /* landing: low over the water, it sinks gently */
        pz += vz; if ((s16)pz < 0) pz = 0; if (pz > (230 << 4)) pz = 230 << 4;
        ground = height(px >> 4, pg >> 4);
        if (pz > ((ground + 120) << 4)) pz -= pz - ((ground + 120) << 4) > 32 ? 32 : pz - ((ground + 120) << 4);   /* v8: at most 120 px over the ground (plane and shadow on the screen): sinks 2 px/image */
        if ((s16)pz < (s16)(ground << 4)) {
            if (!ground) pz = 0;                                      /* on the water: a seaplane floats */
            else if (!state) { state = 2; state_t = 0; son_sfx(SFX_TIR, 1); } else pz = ground << 4;
        }
        if (ep == 2 && !state && !ground && !pz) {                    /* the landing: distance to the buoy, + 40 if it hit hard */
            dx = WRAPX(BOUEE_X - (px >> 4)); dy = WRAPY(BOUEE_G - (pg >> 4)) * 4;
            dist = (u16)(dx < 0 ? -dx : dx) + (u16)(dy < 0 ? -dy : dy) + (vz <= -10 ? 40 : 0); if (dist > 999) dist = 999;
            state = 1; state_t = 0; son_sfx(SFX_TIR, 1);
        }
    }
    if (keys & ~prev & 0x40) tourne();                              /* TOURNE: OPTION = a quarter turn of the world */
    prev = keys;
    /* rings: through the next one, in order */
    if (ep == 0 && !state) { dx = WRAPX(RING[rn * 3] - (px >> 4)); dy = WRAPY(RING[rn * 3 + 1] - (pg >> 4)); h = RING[rn * 3 + 2];
        if (dx > -10 && dx < 10 && dy > -6 && dy < 6 && (s16)(pz >> 4) - (s16)h < 10 && (s16)h - (s16)(pz >> 4) < 10) {
            ++rn; son_sfx(SFX_TIR, 1); if (rn == NRING) { state = 1; state_t = 0; } } }
    /* crystals: fly through them */
    if (state != 2) for (k = 0; k < ncv; ++k) { i = cvis[k]; if (taken[i]) continue;
        dx = WRAPX(CRI[i * 3] - (px >> 4)); dy = WRAPY(CRI[i * 3 + 1] - (pg >> 4)); h = CRI[i * 3 + 2] + 10;
        if (dx > -11 && dx < 11 && dy > -7 && dy < 7 && (s16)(pz >> 4) - (s16)h < 12 && (s16)h - (s16)(pz >> 4) < 12) {
            taken[i] = 1; ++got; son_sfx(SFX_TIR, 1);
            if (got == NCRI) { state = 1; state_t = 0; }
        }
    }
    if (!state && ++timer > 59999) timer = 59999;
    /* camera: between the plane and its shadow */
    k = CAMZ(pz >> 4);                                             /* v11: the camera follows the PLANE, not the relief under it (no slide at a cliff):
                                                                     * its middle at half the height, at most 50 px under it (the shadow, <= 120 px lower, stays on the screen) */
    dx = WRAPX((px >> 4) - 80 + la_x * 5 / 64 - newcx);          /* room ahead: ~30 px in the way it flies */
    dy = WRAPY((pg >> 4) - k - 76 + la_y * 5 / 64 - newcy);
    dx = dx / 6; dy = dy / 6; if (dx > 7) dx = 7; if (dx < -7) dx = -7; if (dy > 7) dy = 7; if (dy < -7) dy = -7;
    dx = (newcx + dx) & WMX; dy = (newcy + dy) & WMY;
    if (((u16)dx >> 3) != tx && ((u16)dy >> 3) != ty) dy = newcy;      /* never a row AND a column of tiles in one frame */
    if (t_draw > 100 && held < 3 && (((u16)dx >> 3) != tx || ((u16)dy >> 3) != ty)) { dx = newcx; dy = newcy; ++held; } else held = 0;   /* heavy image: the next tile waits (3 images at most) */
    newcx = dx; newcy = dy;
    /* v5: the wind pushes the cloud east; each time it is wholly off the screen, it comes back 3 times in 4 */
    nua_x += 3; nua_y += 1;
    dx = (newcx - (nua_x >> 4)) & 255; dy = (newcy - (nua_y >> 4)) & 255;      /* SCR1 scroll: the block is at -dx, -dy */
    i = ((256 - dx) & 255) >= 160 && ((256 - dx) & 255) + NBW * 8 <= 256 || ((256 - dy) & 255) >= 152 && ((256 - dy) & 255) + NBH * 8 <= 256;
    if (i && !nua_off && !cmode) { k = (frame * 7 + (px >> 4) + (pg >> 6)) & 3; if ((k < 3) != nua_on) { nua_on = k < 3; nua_dirty = 1; } }
    nua_off = i;
}

/* v6: smoke of the chimneys: 3 puffs per house (3 houses at most) that rise and drift with the wind; a puff is not
 * drawn while the scenery in front of the house stands higher than its foot (OCC table, as for the actor) */
#pragma section code f_code                   /* v2: in ROM (the RAM for hot code is full) */
static void set_vue(void)
{
    g_haut = VHAUT[vue]; g_carte = VCARTE[vue]; g_pal = VPAL[vue]; g_occz = VOCCZ[vue]; g_tuiles = VTUILES[vue]; g_gt = VGT[vue]; g_cl = VCL[vue];
    CRI = CRIV + vue * (NCRI * 3); RING = RINGV + vue * (NRING * 3); MCEL = MCELV + vue * (NCX * NCY + 1); EAU = EAUV + vue * NEAU;
}
/* a quarter turn: the world turns under the plane (texel (x, y) -> (y, N - x)); the plane keeps its place on the
 * ground and its true heading (-64), the camera jumps over it and the 420 tiles are reloaded under black palettes */
static void tourne(void)
{
    u16 i; u32 x, y; s16 t;
    while (R8(0x8009) != 152) ;                                  /* in VBlank: all palettes black at once */
    noir = 1; for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = FOND;   /* (noir: the water does not breathe in the dark) */
    for (i = 0; i < on_prev; ++i) R16(0x8800 + i * 4) = 0;       /* the plane and the crystals too (the gauges stay) */
    x = px; y = (u32)pg << 2;                                     /* 1/16 texel (ground: 4 texels a line) */
    px = (u16)y & PMX; pg = (u16)((((u32)NSOL << 4) - x) >> 2) & PMY;
    t = la_x; la_x = la_y * 4; la_y = -t / 4;
    hdf = (hdf - 1024) & 4095; hd = hdf >> 4; dem_hd = (dem_hd - 64) & 255;
    vue = (vue + 1) & 3; set_vue(); ck_i[0] = ck_i[1] = ck_i[2] = 0; ground = height(px >> 4, pg >> 4);
    newcx = ((px >> 4) - 80 + la_x * 5 / 64) & WMX; newcy = ((pg >> 4) - CAMZ(pz >> 4) - 76 + la_y * 5 / 64) & WMY;
    camx = newcx; camy = newcy; world_all();
    ombres_tout();
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = PALS[vue * 64 + i];
    noir = 0;
    son_sfx(SFX_TIR, 1);
}
static void fumees(void)   /* v2: only the houses of the 4 cells of 256 px under the camera (MCEL, monde.py) */
{
    u16 i, n, t, k, c, e, q, cx, cy; u8 oc; s16 X, Y; const u16 __far *m;
    if (++fum_ph >= 96) fum_ph = 0;
    cx = ((newcx - 8) & WMX) >> 8; cy = ((newcy + 14) & WMY) >> 8; k = 0;
    for (q = 0; q < 4; ++q) {
        c = ((cy + (q >> 1)) & (NCY - 1)) * NCX + ((cx + (q & 1)) & (NCX - 1));
        for (i = MCEL[c], e = MCEL[c + 1]; i < e; ++i) {
            m = MAI + i * 4;
            X = WRAPX(m[0] - newcx); if ((u16)(X + 8) > 176) continue;
            Y = WRAPY(m[1] - newcy) - 14; if ((u16)Y > 190) continue;
            oc = MOC[i]; t = fum_ph + m[3]; if (t >= 96) t -= 96;
            for (n = 3; n; --n) {
                if (FH[t] + m[2] >= oc) spr(X + FX[t], Y + FY[t], T_FUM + FT[t], 8);
                t += 32; if (t >= 96) t -= 96;
            }
            if (++k == 3) return;
        }
    }
}
#pragma section code f_ramc

/* ------------------------------------------------------------------ drawing: masked sprites */
static void draw(void)
{
    u16 i, t, L, m, x, g, k, hm, mA, n; s16 X, Y, sx, sy;
    const u16 __far *f;
    on = 0; x = px >> 4; g = pg >> 4; hidden_px = 0; pri = 0x1800;
    if (mode != 1) {                                             /* menu / results: only the cursor */
        nb = 0; if (mode == 0) { spr(10, 52 + sel * 16, T_ICO, 4); spr(10, 60 + sel * 16, T_ICO + 1, 4); }
        medailles();
        for (i = on; i < on_prev; ++i) { oam[i * 2] = 0; oam[i * 2 + 1] = 0; }
        return;
    }
    X = WRAPX(x - newcx); Y = WRAPY(g - (pz >> 4) - newcy);
    if (cmode) pri = 0x1000;                                     /* v7: the world passes UNDER the high clouds */
    /* the plane: 24 x 24 frame (3 x 3 tiles), its middle at (12, 12); 16 headings x 3 leanings x 2 images of the propeller */
    sx = X - 12; sy = Y - 12;
    k = ((((hd + 8) >> 4) & 15) * 3 + bank) * 2 + ((frame >> 1) & 1);
    f = (const u16 __far *)(PERSO + ((u32)k << 9) + ((u32)k << 7));    /* 640 bytes */
    nb = 0; act_k = k; act_g = g; act_sx = sx; act_sy = sy; act_cx = newcx; act_cy = newcy;
    if (state == 2) {                                            /* crashed: it blinks in its smoke */
        for (i = 0; i < 3; ++i) { t = (state_t + i * 30) % 96; spr(X + FX[t] + (s16)i * 5 - 5, Y + 4 + FY[t], T_FUM + FT[t], 8); }
        if (frame & 4) { sx = 200; act_sx = sx; }               /* the bench is told where it really is */
    }
    hm = masked((u32)f, ABUF, 3, 3, 3, 1, sx, sy, g) != 0;
    if (hm) ++hidden_px;
    mA = f[288] | (hm ? f[291] : 0);
    for (L = 3; L-- > 0;) {                                    /* C, B then A: the first sprite is in front */
        m = L == 0 ? mA : f[288 + L];
        if (sx >= 0 && sx < 136 && sy >= 0 && sy < 128 && on < 28) {      /* all on the screen: no test per sprite */
            u16 *o; u8 *q; o = oam + (on << 1); q = opal + on;
            for (t = 0; t < 9; ++t, m >>= 1) if (m & 1) { *o++ = (T_ACT | pri) + L * 9 + t; *o++ = (u16)(sx + TCOL[t]) | ((u16)(sy + TROW[t]) << 8); *q++ = (u8)L; ++on; }
        } else for (t = 0; t < 9; ++t, m >>= 1) if (m & 1) spr(sx + TCOL[t], sy + TROW[t], T_ACT + L * 9 + t, L);
    }
    /* his shadow on the ground under him (hidden like him) */
    sy = WRAPY(g - ground - newcy) - 4; sx = X - 8;
    ombre(sx, sy, g);                                            /* v6: no pixel masking for the shadow */
    /* crystals on the screen (3 at most), hidden by the scenery in front of them */
    n = ABUF + 608; ncv = 0;
    if (ep == 1) { const u16 __far *c; u32 src; s16 bob;      /* v6: pointer walk */
      for (i = 0, c = CRI; i < NCRI && ncv < NCV; ++i, c += 3) if (!taken[i]) {
        sx = WRAPX(c[0] - newcx) - 4; if ((u16)(sx + 8) > 168) continue;
        kk = frame + ncv * 3; src = (u32)S_DIV + ((kk >> 3) & 1) * 64; bob = 18 + (s16)(((kk + ncv * 2) >> 4) & 1);   /* TOURNE: out of step: one remask per image */
        sy = WRAPY(c[1] - c[2] - newcy) - bob; if ((u16)(sy + 16) > 168) continue;
        kk = ((kk >> 3) & 1) | ((u16)bob << 1);                   /* TOURNE: its mask does not depend on the camera: kept */
        if (ck_i[ncv] == i + 1 && ck_k[ncv] == kk) { bdst[nb] = 0xA000 + T_ACT * 16 + (n - ABUF); blen[nb] = 16; bsrc[nb] = ck_r[ncv] ? (u32)n : src; ++nb; }
        else { ck_r[ncv] = masked(src, n, 1, 2, 1, 1, sx, sy, c[1]); ck_i[ncv] = i + 1; ck_k[ncv] = kk; }
        if (ck_r[ncv]) ++cri_hid;   /* silhouette too */
        spr(sx, sy, T_CRI + ncv * 2, 4); spr(sx, sy + 8, T_CRI + ncv * 2 + 1, 4); cvis[ncv] = i;
        n += 32; ++ncv;
    } }
    extras(X, Y);                                                /* rings, buoy, arrow, altimeter (in ROM) */
    if (ep == 1 && !demo && (frame & 31) == 0) { aim = 0; { u16 b = 0xFFFF, dd; s16 a, c; for (i = 0; i < NCRI; ++i) if (!taken[i]) {
        a = WRAPX(CRI[i * 3] - x); c = WRAPY(CRI[i * 3 + 1] - g); dd = (u16)(a < 0 ? -a : a) + (u16)(c < 0 ? -c : c); if (dd < b) { b = dd; aim = i; } } } }
    /* the counter (sprites 57..63, written in VBlank only when it changes: SCR1 scrolls with the cloud); it blinks at the end */
    i = (!state || (frame & 16)) ? (ep << 12) | (ep == 0 ? rn : ep == 1 ? got : state ? dist + 1 : 0) : 0xFFFE;
    if (i != cnt_shown) { cnt_shown = i; cnt_dirty = 1; }
    if (chr_s != timer / 60) chr_s = timer / 60;                 /* the clock, top left: M:SS */
    spr(2, 2, T_FONT + chr_s / 600 % 10, 6); spr(9, 2, T_FONT + chr_s / 60 % 10, 6);   /* digits first: in front of the */
    spr(21, 2, T_FONT + chr_s % 60 / 10, 6); spr(28, 2, T_FONT + chr_s % 10, 6); spr(15, 2, T_DP, 6);   /* dark of the colon */
    if (cmode) pri = 0x1000; fumees();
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
    for (k = 0; k < NFONT && ORDER[k] != ':'; ++k) ;
    for (j = 0; j < 8; ++j) R16(0xA000 + T_DP * 16 + j * 2) = ((const u16 __far *)FONT)[k * 8 + j];
}
static void compteur(void)                       /* icon of the event + 00/08, 00/12 or the landing distance ; 0xFFFE: nothing */
{
    static const u8 __far CX[7] = {2, 2, 12, 19, 26, 33, 40}, CY[7] = {135, 143, 143, 143, 143, 143, 143};
    u16 i, t[7], p[7], e, v;
    e = cnt_shown >> 12; v = cnt_shown & 0xFFF;
    for (i = 0; i < 7; ++i) { t[i] = 0; p[i] = 6; }
    if (e == 1) { t[0] = T_ICO; t[1] = T_ICO + 1; p[0] = p[1] = 4; } else { t[1] = e == 0 ? T_HUD + 2 : T_HUD + 3; p[1] = 9; }
    if (e == 2) { if (v) { --v; t[2] = T_FONT + v / 100; t[3] = T_FONT + v / 10 % 10; t[4] = T_FONT + v % 10; } }
    else { t[2] = T_FONT + v / 10; t[3] = T_FONT + v % 10; t[4] = T_FONT + 10; i = e == 0 ? NRING : NCRI; t[5] = T_FONT + i / 10; t[6] = T_FONT + i % 10; }
    for (i = 0; i < 7; ++i) {
        R16(0x8800 + (57 + i) * 4) = (cnt_shown == 0xFFFE || !t[i]) ? 0 : t[i] | 0x1800;
        R16(0x8802 + (57 + i) * 4) = (u16)CX[i] | ((u16)CY[i] << 8); R8(0x8C00 + 57 + i) = (u8)p[i];
    }
}
#define JX 146                                   /* the altimeter: a bar at the right, 0..230 over 48 px (lines 48..95) */
static void jauge(u16 vis)                       /* its 6 sprites never change: slots 51..56 (hidden in the menu) */
{
    u16 i;
    for (i = 0; i < 6; ++i) {
        R16(0x8800 + (51 + i) * 4) = vis ? (i ? T_HUD + 4 : T_HUD + 5) | 0x1800 : 0;
        R16(0x8802 + (51 + i) * 4) = JX | ((48 + i * 8) << 8); R8(0x8C00 + 51 + i) = 10;
    }
}
/* v6: the shadow under the plane: a dithered blob does not need pixel occlusion. Each of its 2 tiles is shown when the
 * scenery in front leaves at least its upper half visible (one OCC read at the middle of the tile, as masque.asm step 0) */
static void ombre(s16 sx, s16 sy, u16 g)
{
    u16 i, b, hr; s16 v; u8 oc; const u8 *o;
    b = ((g + 2) >> 2) & (NHY - 1);
    i = (u16)(newcx + sx + 4) & WMX; hr = (i - occ_x) & WMX;
    o = b == occ_b && hr + 9 <= occ_n ? (const u8 *)(0x5F00 + (occ_x & 63) + hr) : occ(b, i, 9);
    v = WRAPY(g - newcy) - sy; if (v < 0) v = 0; if (v > 255) v = 255;
    for (i = 0; i < 2; ++i) {
        oc = o[i * 8];
        hr = !oc ? 255 : (u16)v >= oc ? (u16)v - oc : 0;
        if (hr >= 4) spr(sx + i * 8, sy, T_OMB + i, 3);
    }
}
/* the rings (the next one bright, the two after it grey), the buoy, the arrow toward the target, the marks of the altimeter */
static void extras(s16 X, s16 Y)
{
    u16 i, p, a; s16 sx, sy, u, v, tz; u16 tx_, tg_;
    if (ep == 0) for (i = rn; i < rn + 3 && i < NRING; ++i) {
        sx = WRAPX(RING[i * 3] - newcx) - 8; sy = WRAPY(RING[i * 3 + 1] - RING[i * 3 + 2] - newcy) - 8;
        if (sx < -16 || sx > 160 || sy < -16 || sy > 152) continue;
        p = i == rn ? 9 : 10;
        if (i == rn) { u = WRAPY(RING[i * 3 + 1] - (height(RING[i * 3], RING[i * 3 + 1])) - newcy) - 4;   /* its shadow on the ground */
            spr(sx, u, T_OMB, 3); spr(sx + 8, u, T_OMB + 1, 3); }
        spr(sx, sy, T_HUD, p); spr(sx, sy + 8, T_HUD + 1, p); spr(sx + 8, sy, T_HUD | 0x8000, p); spr(sx + 8, sy + 8, (T_HUD + 1) | 0x8000, p);
    }
    if (ep == 2) spr(WRAPX(BOUEE_X - newcx) - 4, WRAPY(BOUEE_G - newcy) - 7 + (s16)((frame >> 5) & 1), T_HUD + 3, 9);
    if (ep == 0) { tx_ = RING[rn * 3]; tg_ = RING[rn * 3 + 1]; tz = RING[rn * 3 + 2]; }
    else if (ep == 2) { tx_ = BOUEE_X; tg_ = BOUEE_G; tz = 0; }
    else { tx_ = CRI[aim * 3]; tg_ = CRI[aim * 3 + 1]; tz = CRI[aim * 3 + 2] + 10; }
    pri = 0x1800;                                                /* v7: arrow, altimeter, clock: on top */
    if (!state && (frame & 16)) {                                /* the arrow, when the target is off the screen */
        u = WRAPX(tx_ - newcx); v = WRAPY(tg_ - tz - newcy);
        if (u < 0 || u > 159 || v < 0 || v > 151) {
            u = WRAPX(tx_ - (px >> 4)); v = WRAPY(tg_ - tz - (pg >> 4) + (pz >> 4));
            while (u > 36 || u < -36 || v > 36 || v < -36) { u /= 2; v /= 2; }
            spr(X + u - 4, Y - 14 + v - 4, T_FLE, 5);
        }
    }
    a = pz >> 4; spr(JX + 6, 92 - (s16)((a * 27) >> 7), T_HUD + 6, 11);       /* the plane */
    spr(JX, 92 - (s16)((ground * 27) >> 7), T_HUD + 7, 11);                    /* the ground under it */
    if (ep == 0 && !state) spr(JX, 92 - (s16)((tz * 27) >> 7), T_HUD + 7, 9);  /* the height of the ring */
}
/* ------------------------------------------------------------------ menu and results: text on SCR1 (still), letters in the plane's tiles */
static const char __far LET[] = " ABCDEGHILMNOPRSTUVXZ";         /* loaded at T_ACT (the plane is not drawn here) */
#define NLET 21
#define T_MR (T_ACT + NLET)                                     /* v5: the medal: its ribbon, its disc */
#define T_MD (T_ACT + NLET + 1)
static const u16 __far ZG[8] = {0xAAAA, 0x955A, 0xAA9A, 0xAA6A, 0xA9AA, 0xA6AA, 0x9AAA, 0x955A};   /* Z: not in the font */
static const u16 __far MEDT[16] = {                               /* ribbon (blue | red), disc (outline, metal, light) */
    0x2AFC, 0x2AFC, 0x1AF4, 0x0AF0, 0x0AF0, 0x06D0, 0x02C0, 0x0140,
    0x0550, 0x1FA4, 0x7EA9, 0x7AA9, 0x6AA9, 0x6AA5, 0x1A94, 0x0550};
static const u16 __far MEDP[16] = {0, 0x211, 0xC62, 0x33E,  0, 0x036, 0x0BF, 0x9FF,  0, 0x544, 0xBAA, 0xFFF,  0, 0x125, 0x37B, 0x9CF};
static u16 lettre(u8 c)
{
    u16 k;
    if (c >= '0' && c <= '9') return T_FONT + c - '0';
    if (c == '/') return T_FONT + 10;
    if (c == ':') return T_DP;
    for (k = 0; LET[k] && LET[k] != c; ++k) ;
    return T_ACT + (LET[k] ? k : 0);
}
static void lettres(void)                                         /* 21 letters + the medal: 23 tiles, the font found once */
{
    u16 i, j, k; const u16 __far *s;
    if (!lidx[0]) for (i = 0; i < NLET; ++i) { for (k = 0; k < NFONT && ORDER[k] != (u8)LET[i]; ++k) ; lidx[i] = (u8)(k + 1); }
    for (i = 0; i < NLET + 2; ++i) {
        s = i >= NLET ? MEDT + (i - NLET) * 8 : lidx[i] > NFONT ? ZG : (const u16 __far *)FONT + ((u16)lidx[i] - 1) * 8;
        for (j = 0; j < 8; ++j) R16(0xA000 + (T_ACT + i) * 16 + j * 2) = s[j];
    }
    for (j = 0; j < 4; ++j) { R16(0x8238 + j * 2) = MEDP[j]; R16(0x8260 + j * 2) = MEDP[12 + j]; R16(0x8268 + j * 2) = MEDP[8 + j]; R16(0x8270 + j * 2) = MEDP[4 + j]; }
}
static const u8 __far RTXT[8] = {3, 4, 7, 9, 11, 13, 15, 17};  /* the rows that carry text: only they are cleared */
static void efface(void) { u16 i, j, a; for (j = 0; j < 8; ++j) { a = 0x9000 + (u16)RTXT[j] * 64; for (i = 0; i < 20; ++i, a += 2) R16(a) = T_BLANK; } }
static void ligne_txt(u16 r, const char __far *t)               /* a whole band of 20 cells: the text on the dark of the font */
{
    u16 i;
    for (i = 0; i < 20; ++i) { R16(0x9000 + (r * 32 + i) * 2) = lettre(*t ? (u8)*t : ' '); if (*t) ++t; }
}
static void mots(u16 r, u16 c, const char __far *t) { while (*t) { R16(0x9000 + (r * 32 + c) * 2) = lettre((u8)*t); ++t; ++c; } }
static void nombre(u16 r, u16 c, u16 v, u16 n)                   /* v in n digits at row r, column c */
{
    while (n--) { R16(0x9000 + (r * 32 + c + n) * 2) = T_FONT + v % 10; v /= 10; }
}
/* medals: 3 gold, 2 silver, 1 bronze, 0 none (a score of an event /100, or the total of the brevet /300) */
static u16 medaille(u16 s, u16 brv) { if (brv) s /= 3; return s >= 90 ? 3 : s >= 70 ? 2 : s >= 40 ? 1 : 0; }
static const char __far * const __far MNOM[4] = {"AUCUNE", "BRONZE", "ARGENT", "OR"};
static void une(s16 x, s16 y, u16 m) { if (m) { spr(x, y - 8, T_MR, 7); spr(x, y, T_MD, 11 + m); } }   /* palettes 12 bronze 13 silver 14 gold */
static void medailles(void)                                      /* sprites of the menu and the results (called by draw) */
{
    u16 i; s16 d;
    if (mode == 0) {
        for (i = 0; i < 3; ++i) if (sc[i]) une(152, (7 + i * 2) * 8, medaille(sc[i] - 1, 0));
        if (bt) une(152, 13 * 8, medaille(bt - 1, 1));
    } else if (mode == 2) {                                      /* it falls in, then stays */
        d = mdl_t < 24 ? (s16)(24 - mdl_t) * (s16)(24 - mdl_t) / 6 : 0;
        une(136, 11 * 8 - d, medaille(cur_s, 0));
        if (brevet && ep == 2) une(136, 13 * 8 - (mdl_t < 48 ? (s16)(48 - mdl_t) * 3 : 0), medaille(total, 1));
    }
}
static const char __far * const __far NOM[3] = {"   ANNEAUX", "   CRISTAUX", "   AMERRISSAGE"};
static void menu(void)
{
    mode = 0; demo = 0; idle = 0; prev = 0xFF; nbv = 0;          /* (no plane tiles sent over the letters) */ cnt_shown = 0xFFFE; cnt_dirty = 1; jauge(0);
    pas = 1; nua_on = 0; nua_dirty = 1; dep_dirty = 0; vide();           /* v5: the screen is written over 8 images (no lost image) */
}
static void menu_pas(u16 p)
{
    if (p == 3) ligne_txt(3, "  BREVET DE PILOTE");
    else if (p < 7) { p -= 4; ligne_txt(7 + p * 2, NOM[p]); if (sc[p]) nombre(7 + p * 2, 16, sc[p] - 1, 3); }
    else if (p == 7) { ligne_txt(13, "   LES TROIS"); if (bt) nombre(13, 16, bt - 1, 3); ligne_txt(15, voile ? "   OMBRE : VOILE" : "   OMBRE : TRAME"); }
    else { ligne_txt(17, "  A : DECOLLER"); pas = 0; }
}
static void depart(void)                                         /* into the air: the cloud back, the plane, the gauge */
{
    { u16 i; for (i = 0; i < on_prev; ++i) R16(0x8800 + i * 4) = 0; }   /* a clean cut: text and medals go at once */
    efface(); sh_full = 1; mode = 1; pas = 0; nua_on = 1; nua_dirty = !cmode; dep_dirty = 1; new_game();   /* (high clouds: nothing to write) */
}
static void resultat(void)
{
    u16 t, s, v;
    t = timer / 60;
    if (ep == 0) { v = rn; s = t <= 20 ? 100 : t >= 65 ? 10 : 100 - (t - 20) * 2; }
    else if (ep == 1) { v = got; s = t <= 45 ? 100 : t >= 135 ? 10 : 100 - (t - 45); }
    else { v = dist; s = dist >= 100 ? 0 : 100 - dist; }
    tm[ep] = t; total += s; if (s + 1 > sc[ep]) sc[ep] = s + 1;      /* the best of each event (shown in the menu) */
    if (brevet && ep == 2 && total + 1 > bt) bt = total + 1;
    cur_s = s; mdl_t = 0;
    mode = 2; state_t = 0; prev = 0xFF; nbv = 0; cnt_shown = 0xFFFE; cnt_dirty = 1; jauge(0);
    pas = 1; nua_on = 0; nua_dirty = 1; vide();
}
static void resultat_pas(u16 p)
{
    u16 t, v, s, m;
    t = tm[ep]; v = ep == 0 ? rn : ep == 1 ? got : dist; s = cur_s;
    if (p == 3) ligne_txt(4, NOM[ep]);
    else if (p == 4) { ligne_txt(7, "   CHRONO"); R16(0x9000 + (7 * 32 + 13) * 2) = T_FONT + t / 60 % 10; R16(0x9000 + (7 * 32 + 14) * 2) = T_DP; nombre(7, 15, t % 60, 2);
    }
    else if (p == 5) { if (ep == 2) { ligne_txt(9, "   DISTANCE"); nombre(9, 13, v, 3); }
    else { ligne_txt(9, "   RESULTAT"); nombre(9, 12, v, 2); R16(0x9000 + (9 * 32 + 14) * 2) = T_FONT + 10; nombre(9, 15, ep ? NCRI : NRING, 2); } }
    else if (p == 6) { ligne_txt(11, "   SCORE"); nombre(11, 13, s, 3); }
    else if (p == 7) { if (brevet && ep == 2) { ligne_txt(13, "   TOTAL"); nombre(13, 13, total, 3); m = medaille(total, 1); ligne_txt(15, "   BREVET"); mots(15, 10, MNOM[m]); }
    else { m = medaille(s, 0); ligne_txt(15, "   MEDAILLE"); mots(15, 12, MNOM[m]); } }
    else { ligne_txt(17, brevet && ep < 2 ? "  A : CONTINUER" : "  A : MENU"); pas = 0; }
}
/* v5: out of the flight the camera glides back near the start (the menu sways around it): the next flight needs no reload */
static void glisse(void)
{
    s16 a, b, s, t; u16 g0, nx, ny;
    g0 = height(DEP_X, DEP_Y);
    t = (s16)((frame >> 1) & 127); t = t < 64 ? t : 127 - t;       /* the menu: +-32 px, 0.5 px per image */
    a = WRAPX(((DEP_X - 80 + (mode == 0 ? t - 32 : 0)) & WMX) - newcx); b = WRAPY(((DEP_Y - CAMZ(g0 + 40) - 76) & WMY) - newcy);
    s = (a < 0 ? -a : a) >> 3; if (s > 7) s = 7; if (!s) s = 1; if (a > s) a = s; if (a < -s) a = -s;
    s = (b < 0 ? -b : b) >> 3; if (s > 7) s = 7; if (!s) s = 1; if (b > s) b = s; if (b < -s) b = -s;
    nx = (newcx + a) & WMX; ny = (newcy + b) & WMY;
    if ((nx >> 3) != tx && (ny >> 3) != ty) ny = newcy;            /* never a row AND a column of tiles in one frame */
    newcx = nx; newcy = ny;
}
static void ecran(void)
{
    u16 kp;
    if (mode == 1) { resultat(); return; }                        /* called by play() when the event is over */
    kp = keys & ~prev; prev = keys;
    glisse();
    if (pas) { if (pas == 1) lettres(); else if (pas == 2) efface(); else if (mode == 0) menu_pas(pas); else resultat_pas(pas);
        if (pas) ++pas; kp &= ~0x10; }                          /* A waits for the whole screen */
    if (mode == 0) {
        if (kp & 1) sel = sel ? sel - 1 : 3; if (kp & 2) sel = sel == 3 ? 0 : sel + 1;
        if ((kp & 12) && !pas) { voile ^= 1; ligne_txt(15, voile ? "   OMBRE : VOILE" : "   OMBRE : TRAME"); }   /* TRANSPARENCE: left / right */
        if (keys) idle = 0; else if (++idle > 360) { demo = 1; brevet = 1; ep = 0; total = 0; depart(); return; }
        if (kp & 0x10) { brevet = sel == 3; ep = brevet ? 0 : sel; total = 0; depart(); }
    } else {
        if (mdl_t < 60) { ++mdl_t; if (mdl_t == 24 && medaille(cur_s, 0)) son_sfx(SFX_TIR, 1); }
        if ((kp & 0x10) || (demo && ++state_t > 240)) {
            if (brevet && ep < 2) { ++ep; depart(); } else menu();
        }
        else if (demo && keys) menu();
    }
}
static void nuage(void) { }                      /* OMBRES: no cloud block (SCR1 carries the shadows) */
/* v7: the high clouds (cmode 1), without shadow, one in 2 mirrored (v8: 4, the same tiles). They sit where SCR1 is NOT seen at scroll 0,0 (columns 20-31
 * or rows 19-31): menus and results never show them and never touch them, so they are written once, not at every take-off. */
#define NHC 4
static const u8 __far NPOS[NHC * 2] = {21, 4, 1, 21, 22, 12, 13, 27};
static void hauts(u16 vis)
{
    u16 i, j, k, v, a;
    for (k = 0; k < NHC; ++k) for (j = 0; j < 3; ++j) {
        a = 0x9000 + (((u16)NPOS[k * 2 + 1] + j) * 32 + NPOS[k * 2]) * 2;
        for (i = 0; i < NBW; ++i, a += 2) {
            v = vis ? NUA_M[j * NBW + ((k & 1) ? NBW - 1 - i : i)] : 0;
            R16(a) = v ? (v + (T_NUA - 1)) | ((k & 1) ? 0x8000 : 0) : T_BLANK;
        }
    }
}

/* ------------------------------------------------------------------ OMBRES: the shadows of the clouds, on the relief
 * SCR1 follows SCR2, moved by the wind (an even number of px). A cell (u, v) of SCR1 covers the screen point (X, Y) of the
 * world; GT gives the line of the GROUND seen there (cells of 8 texels, from the render: it follows the relief); CL is the
 * cloud field on the ground (N/8 x N/8, 0 none, 1 edge 25 %, 2 core 50 %), moved by the wind. Each frame: the new row or
 * column of the window, and 1 row of the 20 again (the wind changes them slowly). */
#pragma section code f_ramo                   /* OMBRES: in the 2nd hot RAM (0x6000): from ROM the C cost 6 lines */
static void vent(void)
{
    u16 ox, oy;
    if (vue == 0) { ox = wvx; oy = wvy; } else if (vue == 1) { ox = wvy; oy = -wvx; } else if (vue == 2) { ox = -wvx; oy = -wvy; } else { ox = -wvy; oy = wvx; }
    ox &= 0x7FFF; oy &= 0x7FFF;                                  /* the world frame -> the view: (dx, dy) -> (dy, -dx) per quarter turn */
    oxp = ox >> 4; ocy = oy >> 7; nqx = oxp & 0xFFFE; nqy = (oy >> 6) & 0xFFFE;   /* texels; cloud cells; screen px (y = ground / 4) */
}
extern void shrow(void);
extern void shcol(void);
#if LXB != 11 || LYB != 9
#error "ombres.asm: CWX = 256 and CWY = 64"
#endif
static void sh_row(u16 v, u16 u)                 /* 21 cells of the row v (SCR1 cells, absolute) from the column u: ombres.asm, in runs */
{
    u16 Y, X, n, k, gx, cx; u32 gr;
    Y = ((v << 3) + 4 + nqy) & WMY; X = ((u << 3) + 4 + nqx) & WMX;
    gr = g_gt + ((u32)(Y >> 3) << CSHX); gx = X >> 3; cx = ((X - oxp) & WMX) >> 3;
    R32(0x5FA4) = g_cl; R8(0x5FAC) = (u8)ocy;
    for (n = 21; n; n -= k) {
        k = 32 - (u & 31); if (k > 256 - gx) k = 256 - gx; if (k > n) k = n;
        R32(0x5FA0) = gr + gx; R16(0x5FA8) = 0x9000 + ((v & 31) << 6) + ((u & 31) << 1); R8(0x5FAB) = (u8)cx; R8(0x5FAD) = (u8)k; shrow();
        u += k; gx = (gx + k) & 255; cx = (cx + k) & 255;
    }
}
static void sh_col(u16 u, u16 v)                 /* 20 cells of the column u from the row v */
{
    u16 Y, X, n, k, gy;
    Y = ((v << 3) + 4 + nqy) & WMY; X = ((u << 3) + 4 + nqx) & WMX; gy = Y >> 3;
    R32(0x5FA4) = g_cl; R8(0x5FAC) = (u8)ocy; R8(0x5FAB) = (u8)(((X - oxp) & WMX) >> 3);
    for (n = 20; n; n -= k) {
        k = 32 - (v & 31); if (k > 64 - gy) k = 64 - gy; if (k > n) k = n;
        R32(0x5FA0) = g_gt + ((u32)gy << CSHX) + (X >> 3); R16(0x5FA8) = 0x9000 + ((v & 31) << 6) + ((u & 31) << 1); R8(0x5FAD) = (u8)k; shcol();
        v += k; gy = (gy + k) & 63;
    }
}
static void ombres(void)
{
    u16 u0, v0, bord;
    if (sh_full) { ombres_tout(); return; }
    wvx = (wvx + 3) & 0x7FFF; wvy = (wvy + 4) & 0x7FFF;          /* the wind: 3/16 px east, 1/16 px south (on the screen of view 0) per image */
    vent(); u0 = ((newcx - nqx) & WMX) >> 3; v0 = ((newcy - nqy) & WMY) >> 3; bord = u0 != su0 || v0 != sv0;
    while (u0 != su0) {
        if (((u0 - su0) & (CWX - 1)) < CWX / 2) { su0 = (su0 + 1) & (CWX - 1); sh_col(su0 + 20, sv0); }
        else { su0 = (su0 - 1) & (CWX - 1); sh_col(su0, sv0); }
    }
    while (v0 != sv0) {
        if (((v0 - sv0) & (CWY - 1)) < CWY / 2) { sv0 = (sv0 + 1) & (CWY - 1); sh_row(sv0 + 19, su0); }
        else { sv0 = (sv0 - 1) & (CWY - 1); sh_row(sv0, su0); }
    }
    if (((srr - sv0) & (CWY - 1)) >= 20) srr = sv0;                 /* 1 row again per image, in the WORLD's order (a moving window skips none) */
    if ((bord || t_draw > 95) && (sh_skip ^= 1)) return;         /* an edge written, or a heavy image: the row waits, one image in 2 at most (a cell <= 40 images old) */
    sh_row(srr, su0); srr = (srr + 1) & (CWY - 1);
}
static void vide(void) { u16 i, j, a; for (j = 0; j < 19; ++j) { a = 0x9000 + j * 64; for (i = 0; i < 20; ++i, a += 2) R16(a) = T_BLANK; } }   /* menus: no shadow under the text */
#pragma section code f_code
static void ombres_tout(void)                    /* the whole window (420 cells): the take-off, a quarter turn */
{
    u16 j;
    vent(); su0 = ((newcx - nqx) & WMX) >> 3; sv0 = ((newcy - nqy) & WMY) >> 3;
    for (j = 0; j < 20; ++j) sh_row(sv0 + j, su0);
    sh_full = 0; srr = sv0; sqx = nqx; sqy = nqy;
    R8(0x8032) = (u8)(camx - sqx); R8(0x8033) = (u8)(camy - sqy);    /* at once: the next images may come late (the take-off, a turn) */
}
