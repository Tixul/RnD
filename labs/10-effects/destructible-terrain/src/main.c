/* TERRAIN_DESTRUCTIBLE - R&D 24/12/2026: a terrain destroyed AT THE PIXEL (Worms / Lemmings), 1024 x 152 px, scrolled.
 * Every screen cell of SCR2 owns a fixed tile SLOT in VRAM (22 columns x 19 rows); a column entering the screen is copied
 * into its slots from the ROM (shared tiles) or, for a damaged cell, from its own tile in a RAM POOL (copy on write).
 * An explosion carves a disc (colour 0 = transparent: the hole shows the parallax background of SCR1) with a burnt rim
 * (colour 1 of the cell's palette), in the pool and, if the cell is on the screen, in its slot. An emptied cell frees its
 * pool tile (DMG = 255). Bombs fall and hit the ground at the pixel; balls roll on it and fall into the holes.
 * Pad left / right: the sight; A: bomb, B: big bomb; OPTION: the terrain again. 6 s untouched: demonstration. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "terrain.h"
#include "font.h"
#include "son.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#include "son.inc"
#define DMG 0x4C00                  /* TW x TH bytes: 0 intact (ROM tile), 255 empty, else its pool tile (0x4400: hot code) */
#define POOL 0x5580                 /* pool tile d at POOL + d * 16 (d = 1..254) */
#define FREE 0x6580                 /* stack of the free pool tiles */
#define EXL 0x6680                  /* bench: the explosions done (x, y, r), 64 in a ring; EXN counts them */
#define NQ 4                        /* explosions waiting to be carved (a few cells per image) */
#define NPOOL 254
#define NSL 22                      /* slot columns */
#define T_BG 419
#define T_VIS 464
#define T_BOM 465
#define T_BIL 466
#define T_ECL 467
#define T_DIG 479
#define WMAX (TW * 8 - 160)
#define NB 4
#define NBI 3

volatile u16 frame, ready, late, t_loop, carving, exn;
s16 qx[NQ], qy[NQ], qr[NQ]; u16 nq, qcx, qcy, qcxa, qcxb, qcyb, qt0;   /* the queue; the cell being carved; the box of the first */
u16 camx, newcx, cx0, nfree, used, keys, prev, idle, demo, vx, cible, tir, pool_plein, rebuilds;
s16 bx[NB], by[NB], br[NB], ex[NB], ey[NB], et[NB];
s16 ix[NBI], iy[NBI], ivy[NBI], idir[NBI];
u16 oam[64]; u8 opal[32]; u16 on, on_prev;

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];
static void __interrupt vblank(void);
static void terrain_neuf(void);
static void colonne(u16 wx);
static void creuse(s16 x, s16 y, s16 R);
static void creuse_pas(void);
static u16 solide(s16 x, s16 y);
static void jeu(void);
static void sprites(void);

static u16 ligne(void) { u16 i, f; do { f = frame; i = R8(0x8009); } while (f != frame); return f * 199 + (i >= 152 ? i - 152 : i + 47); }

void main(void)
{
    u16 i, j;
    for (i = 0x4000; i < 0x6800; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x4400 + i) = RamcRom[i];   /* hot code: RAM is ~1.7 x faster */
    R8(0x6F) = 0x4E; R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x8118) = 0x80; R8(0x8012) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152; R8(0x8030) = 0x80;   /* SCR2 (the terrain) in front */
    R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0; R8(0x8020) = 0; R8(0x8021) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    for (i = 0; i < 128; ++i) R16(0x8800 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;                                  /* tile 0: empty (an empty plane shows it) */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 24; ++i) R16(0x8300 + i * 2) = PAL2[i];
    for (i = 0; i < 8; ++i) R16(0x8280 + i * 2) = PAL1[i];
    for (i = 0; i < 16; ++i) R16(0x8200 + i * 2) = SPAL[i];
    R16(0x83E0) = CIEL;
    for (i = 0; i < NBT * 8; ++i) R16(0xA000 + T_BG * 16 + i * 2) = BTILES[i];
    for (j = 0; j < TH; ++j) for (i = 0; i < 32; ++i) { u16 v = BMAP[j * 32 + i]; R16(0x9000 + (j * 32 + i) * 2) = v == 0xFFFF ? 0 : v + T_BG; }
    for (i = 0; i < 15 * 8; ++i) R16(0xA000 + T_VIS * 16 + i * 2) = STILES[i];
    {   static const char __far G[] = "0123456789/"; u16 k;
        for (i = 0; i < 11; ++i) { for (k = 0; k < NFONT && ORDER[k] != (u8)G[i]; ++k) ;
            for (j = 0; j < 8; ++j) R16(0xA000 + (T_DIG + i) * 16 + j * 2) = ((const u16 __far *)FONT)[k * 8 + j]; } }
    vx = 80; camx = newcx = 0; terrain_neuf();
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        { u16 a = ligne(); qt0 = a; jeu(); sprites(); creuse_pas(); t_loop = ligne() - a; }
        ready = 1;
        while (ready) R8(0x6F) = 0x4E;
    }
}

static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) {
        camx = newcx;
        R8(0x8034) = (u8)camx; R8(0x8032) = (u8)(camx >> 1);    /* the background: half the speed (256 px loop) */
        i = on > on_prev ? on : on_prev;
        for (; i; --i) { R16(0x8800 + (i - 1) * 4) = oam[(i - 1) * 2]; R16(0x8802 + (i - 1) * 4) = oam[(i - 1) * 2 + 1]; R8(0x8C00 + i - 1) = opal[i - 1]; }
        on_prev = on;
        ready = 0;
    } else ++late;
    son_vblank();
}

/* ------------------------------------------------------------------ the terrain (hot code: in RAM) */
#pragma section code f_ramc
#define SLOT(wx, r) (1 + ((wx) % NSL) * TH + (r))
static void tuile(u16 wx, u16 r)                 /* the cell (wx, r) into its slot and the map (wx is on the screen or next to it) */
{
    u16 k, d, i, s; const u16 __far *src;
    k = r * TW + wx; d = R8(DMG + k); s = SLOT(wx, r);
    if (d == 255) { R16(0x9800 + ((r << 5) + (wx & 31)) * 2) = 0; return; }
    if (d) for (i = 0; i < 8; ++i) R16(0xA000 + s * 16 + i * 2) = R16(POOL + d * 16 + i * 2);
    else { src = TTILES + ((u32)CARTE[k] << 3); for (i = 0; i < 8; ++i) R16(0xA000 + s * 16 + i * 2) = src[i]; }
    R16(0x9800 + ((r << 5) + (wx & 31)) * 2) = s | ((u16)TPAL[k] << 9);
}
static void colonne(u16 wx) { u16 r; if (wx < TW) for (r = 0; r < TH; ++r) tuile(wx, r); }
static void terrain_neuf(void)                   /* the terrain as generated: no damage, the pool empty */
{
    u16 i;
    carving = 1;
    for (i = 0; i < TW * TH; ++i) R8(DMG + i) = 0;
    for (i = 0; i < NPOOL; ++i) R8(FREE + i) = (u8)(NPOOL - i);
    nfree = NPOOL; used = 0; pool_plein = 0; ++rebuilds;
    cx0 = newcx >> 3; for (i = 0; i < NSL - 1; ++i) colonne(cx0 + i);
    R16(EXL + (exn & 63) * 6) = 0xFFFF; ++exn;                  /* bench: a rebuilt terrain */
    carving = nq != 0;
}
static u16 solide(s16 x, s16 y)                  /* is the pixel (x, y) of the world solid? (outside: air above, rock below) */
{
    u16 k, d, w;
    if (y < 0 || x < 0 || x >= TW * 8) return 0;
    if (y >= TH * 8) return 1;
    k = (u16)(y >> 3) * TW + (x >> 3); d = R8(DMG + k);
    if (d == 255) return 0;
    w = d ? R16(POOL + d * 16 + (y & 7) * 2) : TTILES[((u32)CARTE[k] << 3) + (y & 7)];
    return (w >> (14 - ((x & 7) << 1))) & 3;
}
static u16 m8(s16 lo, s16 hi, s16 p0)          /* the pixels lo..hi of the cell row starting at p0: a 2-bit mask */
{
    lo -= p0; hi -= p0; if (lo < 0) lo = 0; if (hi > 7) hi = 7;
    if (lo > hi) return 0;
    return EXP[(0xFF >> lo) & (0xFF << (7 - hi)) & 0xFF];
}
static void boite(void)                         /* the box of cells of the first explosion of the queue; its first cell */
{
    s16 x = qx[0], y = qy[0], R = qr[0], a;
    a = (x - R - 2) >> 3; qcxa = a < 0 ? 0 : a; a = (x + R + 2) >> 3; qcxb = a > TW - 1 ? TW - 1 : a;
    a = (y - R - 2) >> 3; qcy = a < 0 ? 0 : a; a = (y + R + 2) >> 3; qcyb = a > TH - 2 ? TH - 2 : a;   /* the last row stays */
    qcx = qcxa;
}
static void creuse(s16 x, s16 y, s16 R)          /* queued: a disc of radius R (transparent) and a rim of 2 px (colour 1) */
{
    while (nq == NQ) { qt0 = ligne(); creuse_pas(); }            /* (full: carve on until there is room) */
    qx[nq] = x; qy[nq] = y; qr[nq] = R; ++nq; carving = 1;
    if (nq == 1) boite();
}
static void une_case(s16 cx, s16 cy)            /* one cell of the first explosion */
{
    s16 x = qx[0], y = qy[0], R = qr[0], j, dy, a, b, p0;
    u16 k, d, w, n, c, cm, rm, chg, vide, nouv;
    {
        k = cy * TW + cx; d = R8(DMG + k);
        if (d == 255) return;
        nouv = !d;
        if (nouv) {
            if (!nfree) { pool_plein = 1; return; }
            d = R8(FREE + --nfree); ++used;
            { const u16 __far *src = TTILES + ((u32)CARTE[k] << 3); for (j = 0; j < 8; ++j) R16(POOL + d * 16 + j * 2) = src[j]; }
        }
        chg = 0; vide = 1; p0 = cx * 8;
        for (j = 0; j < 8; ++j) {
            w = R16(POOL + d * 16 + j * 2);
            dy = cy * 8 + j - y; if (dy < 0) dy = -dy;
            if (dy <= R + 2) {
                if (dy <= R) { a = ISQ[R * RN + dy]; cm = m8(x - a, x + a, p0); } else cm = 0;     /* (cc900: no "? u8 : -1") */
                b = ISQ[(R + 2) * RN + dy]; rm = m8(x - b, x + b, p0) & ~cm;
                n = w & ~cm;                                        /* the hole: colour 0 */
                c = (n | (n >> 1)) & 0x5555; c |= c << 1; c &= rm;   /* the rim: the solid pixels -> colour 1 */
                n = (n & ~c) | (c & 0x5555);
                if (n != w) { chg = 1; R16(POOL + d * 16 + j * 2) = n; w = n; }
            }
            if (w) vide = 0;
        }
        if (vide) { R8(FREE + nfree++) = (u8)d; --used; R8(DMG + k) = 255; }
        else if (nouv && !chg) { R8(FREE + nfree++) = (u8)d; --used; return; }   /* in the box, not touched: stays a ROM tile */
        else R8(DMG + k) = (u8)d;
        if (cx >= (s16)cx0 && cx < (s16)cx0 + NSL - 1) tuile(cx, cy);
    }
}
static void creuse_pas(void)                    /* cells of the queue while the loop has time (150 lines from qt0) */
{
    u16 i;
    while (nq && ligne() - qt0 < 150) {
        une_case(qcx, qcy);
        if (++qcx > qcxb) { qcx = qcxa; ++qcy; }
        if (qcy > qcyb) {                                         /* done: logged for the bench, the next one */
            R16(EXL + (exn & 63) * 6) = qx[0]; R16(EXL + (exn & 63) * 6 + 2) = qy[0]; R16(EXL + (exn & 63) * 6 + 4) = qr[0]; ++exn;
            for (i = 1; i < nq; ++i) { qx[i - 1] = qx[i]; qy[i - 1] = qy[i]; qr[i - 1] = qr[i]; }
            if (--nq) boite(); else carving = 0;
        }
    }
}

#pragma section code f_code
/* ------------------------------------------------------------------ the game */
static u16 hasard(void) { static u16 h = 12345; h = h * 25173 + 13849; return h >> 4; }
static void jeu(void)
{
    u16 kp, i, c, d; s16 v;
    keys = R8(0x6F82) & 0x7F;
    if (demo) { if (keys) { demo = 0; idle = 0; } }
    else if (keys) idle = 0; else if (++idle > 360) demo = 1;
    if (demo) {                                                   /* the demonstration: the sight wanders, drops bombs */
        keys = 0;
        if (!(frame & 127)) cible = hasard() % (TW * 8 - 16) + 8;
        if (vx + 4 < cible) keys |= 8; else if (vx > cible + 4) keys |= 4;
        if (!(frame & 31)) keys |= (hasard() & 7) ? 0x10 : 0x20;
        if (pool_plein && !(frame & 63)) keys |= 0x40;
    }
    kp = keys & ~prev; prev = keys;
    if (keys & 4) vx = vx > 2 ? vx - 2 : 0;
    if (keys & 8) vx = vx < TW * 8 - 3 ? vx + 2 : TW * 8 - 1;
    if (kp & 0x40) { for (i = 0; i < NB; ++i) br[i] = 0; nq = 0; terrain_neuf(); }
    if (kp & 0x30) for (i = 0; i < NB; ++i) if (!br[i]) { bx[i] = vx; by[i] = -4; br[i] = (kp & 0x20) ? 20 : 12; break; }
    for (i = 0; i < NB; ++i) {                                   /* bombs: 2 px per image, they burst on the first solid pixel */
        if (et[i]) --et[i];
        if (!br[i]) continue;
        by[i] += 2;
        if (solide(bx[i], by[i] + 3) || by[i] > TH * 8) { creuse(bx[i], by[i], br[i]); ex[i] = bx[i]; ey[i] = by[i]; et[i] = 18; br[i] = 0; son_sfx(SFX_BOUM, 1); }
    }
    for (i = 0; i < NBI; ++i) {                                  /* balls: they fall, roll down the slopes, climb 1 px */
        if (!ivy[i] && !ix[i]) { ix[i] = 100 + i * 300; iy[i] = 0; idir[i] = i & 1 ? 1 : -1; }
        if (!solide(ix[i], iy[i] + 1)) { ivy[i] += 1; if (ivy[i] > 24) ivy[i] = 24; v = ivy[i] >> 3;
            for (; v > 0 && !solide(ix[i], iy[i] + 1); --v) ++iy[i]; if (iy[i] > TH * 8) { ix[i] = 0; ivy[i] = 0; } continue; }
        ivy[i] = 0;
        if (frame & 1) continue;
        c = ix[i] + idir[i];
        if (c < 4 || c > TW * 8 - 4) { idir[i] = -idir[i]; continue; }
        if (!solide(c, iy[i])) ix[i] = c;
        else if (!solide(c, iy[i] - 1)) { ix[i] = c; --iy[i]; }
        else idir[i] = -idir[i];
    }
    /* the camera follows the sight; a new column of tiles enters before it is seen */
    v = (s16)vx - 80; if (v < 0) v = 0; if (v > WMAX) v = WMAX;
    d = newcx; if ((s16)d < v - 6) d += 6; else if ((s16)d > v + 6) d -= 6; else d = v;
    newcx = d;
    c = newcx >> 3;
    if (c > cx0) { colonne(c + NSL - 2); cx0 = c; } else if (c < cx0) { cx0 = c; colonne(c); }
}
static void spr(u16 t, s16 x, s16 y, u16 p)
{
    x -= (s16)newcx;                             /* drawn for the camera of the next image */ if (x < -8 || x > 160 || y < -8 || y > 152) return;
    oam[on * 2] = t | 0x1800; oam[on * 2 + 1] = (u16)(x & 255) | ((u16)(y & 255) << 8); opal[on] = (u8)p; ++on;
}
static void sprites(void)
{
    u16 i, n, f;
    on = 0;
    spr(T_VIS, vx - 4, 2, 0);
    for (i = 0; i < NB; ++i) if (br[i]) spr(T_BOM, bx[i] - 4, by[i] - 4, 1);
    for (i = 0; i < NBI; ++i) if (ix[i]) spr(T_BIL, ix[i] - 4, iy[i] - 7, 2);
    for (i = 0; i < NB; ++i) if (et[i]) { f = et[i] > 12 ? 0 : et[i] > 6 ? 1 : 2;
        spr(T_ECL + f * 4, ex[i] - 8, ey[i] - 8, 3); spr(T_ECL + f * 4 + 1, ex[i], ey[i] - 8, 3);
        spr(T_ECL + f * 4 + 2, ex[i] - 8, ey[i], 3); spr(T_ECL + f * 4 + 3, ex[i], ey[i], 3); }
    n = used; f = newcx + 104;                                    /* the pool: nnn/254 tiles in RAM */
    spr(T_DIG + n / 100 % 10, f, 143, 0); spr(T_DIG + n / 10 % 10, f + 7, 143, 0); spr(T_DIG + n % 10, f + 14, 143, 0);
    spr(T_DIG + 10, f + 21, 143, 0); spr(T_DIG + 2, f + 28, 143, 0); spr(T_DIG + 5, f + 35, 143, 0); spr(T_DIG + 4, f + 42, 143, 0);
}
