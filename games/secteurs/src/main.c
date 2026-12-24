/* SECTEURS - R&D 24/12/2026: a 3D engine with SECTORS (original, in the style of Doom / Build): convex sectors joined
 * by portals, slanted walls, floors and ceilings at any height (stairs, a window with sill and lintel, a pillar, a pit),
 * textured walls with exact perspective (1/z and u/z interpolated across the wall). Floor and ceiling: the background
 * colour, one per line (micro-DMA), so they cost nothing. 80 columns of 2 px x 96 lines in the tiles of the hidden plane
 * (two planes swapped at the VBlank). render(): the sectors front to back through the portals (a queue), each wall
 * transformed / clipped / projected in C (in RAM), its columns drawn by mur.asm with a window of lines per column.
 * Pad: up / down walk, left / right turn, A held: run. 6 s untouched: the demonstration walks the level. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
/* #define CACHETEST : va() compares geo.asm's cache with the computation, at every call (0x6A04: faults, 0x6A06: calls) */
/* #define GEOTEST : main() first compares geo.asm with the C it replaced (0x6A04: faults, 0x6A0A = 0x7E57 done ; test build only) */
#include "gen.h"
const NIV __far *N; const u32 __far *rtab;       /* the current level (gen.py: NIVEAUX), its tables for render.asm */
u16 niv, rniv; volatile u16 sh_niv;
u8 cles; u16 opris, gagne;                               /* the keys held (bits 1 red, 2 blue, 4 yellow) ; the objects taken (bit j) ; + 1 at the LAST exit (the end screen) */
#define VX (N->vx)
#define VYW (N->vy)
#define W1 (N->w1)
#define W2 (N->w2)
#define WN (N->wn)
#define WL (N->wl)
#define SW0 (N->sw0)
#define SNW (N->snw)
#define SFL sfl                                 /* the floors in RAM (the lifts move) ; N->sfl: the level's */
#define SCE (N->sce)
#define SLT (N->slt)
#define DX (N->dx)
#define DY (N->dy)
#define NSECT (N->nsect)
#define NDEMO (N->ndemo)
#include "font.h"
#include "son.h"
#include "son_ids.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#pragma section code f_ramc
#include "son.inc"
#pragma section code f_code
#define YT 0x5CC0                   /* the window of each column: first line, end line (bytes) */
#define YB 0x5D10
#define P 0x5800                    /* the parameters of mur.asm */
#define T_DIG 481
#define YV 228
#define YH 100
#define NEAR 16
#define QMAX 32

volatile u16 tj, frame, ready, late, t_loop, shown, nimg, per;
volatile s16 sh_px, sh_py, sh_pa, sh_eye, sh_sec;
s16 px, py, pa, eye, sec, rpx, rpy, rpa, reye, rsec;
u16 idle, demo, last, dt, fps, wp, nq, det, rdet, opt;
volatile u16 sh_det;
volatile s16 sh_porte[NPMAX]; s16 rporte[NPMAX];   /* the doors' ceilings of the image (the bench) */
volatile u16 sh_phase; u16 phase, rphase;       /* the lights' clock (one step per game step) */
u8 slt[NSMAX];                                   /* the sectors' darkness in RAM: animated (lumieres) */
s16 sce[NSMAX], sfl[NSMAX]; u8 ltgt[NLMAX]; u16 psec;   /* + the floors (lifts), each lift's goal (1 up) */
volatile s16 sh_lift[NLMAX]; s16 rlift[NLMAX];      /* the lifts' floors of the image (the bench) */
                                   /* the ceilings in RAM: the DOOR's one moves */
u16 oam[16]; u16 on;
u8 qs[QMAX], qa[QMAX], qb[QMAX];
s16 TZ[NVMAX], TX[NVMAX]; u16 TS[NVMAX], rid;     /* each vertex turned once per image */

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];
extern const u8 __far RamfRom[];
extern const u8 __far RamfSize[];
extern const u8 __far RamoRom[];
extern const u8 __far RamoSize[];

extern void mur(void);
extern void efface(void);
extern void dma1_arm(void);
static void __interrupt vblank(void);
void montre(void);
static void essaie(void);
extern void sol(void);                        /* sol.asm : the textured floor (det 1) */
extern void render(void);                     /* render.asm */
static void jeu(void);
static void lumieres(void);
static void charge(u16 n);
void hud_init(void); void hud_vbl(void); u32 hud_grad(void); void arme_change(void);   /* hud.c: the weapon, the HUD, the flash */
void obj_init(const s16 __far *o, u16 n, const s16 __far *sfl); void objets(void); u16 obj_pas(void);   /* obj.c: the objects and enemies (det 1) */

static u16 ligne(void) { u16 i, f; do { f = frame; i = R8(0x8009); } while (f != frame); return f * 199 + (i >= 152 ? i - 152 : i + 47); }

void main(void)
{
    u16 i, j;
    R8(0x8012) = 0; R16(0x83F0) = 0; R8(0x8004) = 0; R8(0x8005) = 0;   /* black at once: the start takes ~12 frames */
    for (i = 0x4000; i < 0x6A00; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x4400 + i) = RamcRom[i];   /* hot code: RAM is ~1.7 x faster */
    for (i = 0; i < (u16)(u32)RamfSize; ++i) R8(0x6600 + i) = RamfRom[i];
    for (i = 0; i < (u16)(u32)RamoSize; ++i) R8(0x62A0 + i) = RamoRom[i];   /* hot code 3 (objc.asm: the objects) */
      /* hot code 2 (sol.asm), after the floor planes */
    R8(0x6F) = 0x4E; R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x8118) = 0x80; R8(0x8012) = 0; R16(0x83F0) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 0; R8(0x8005) = 0; R8(0x8030) = 0x80;   /* no window (all black) while the video RAM is being filled */
    R8(0x8032) = 0; R8(0x8033) = YV; R8(0x8034) = 0; R8(0x8035) = YH; R8(0x8020) = 0; R8(0x8021) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    for (i = 0; i < 128; ++i) R16(0x8800 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;                                  /* tile 0: empty */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 20; ++i) for (j = 0; j < 12; ++j) {                                /* the maps never change */
        R16(0x9000 + j * 64 + i * 2) = 1 + i * 12 + j; R16(0x9800 + j * 64 + i * 2) = 241 + i * 12 + j; }
    for (i = 1; i < 481; ++i) for (j = 0; j < 8; ++j) R16(0xA000 + i * 16 + j * 2) = 0;
    R16(0x8200) = 0; R16(0x8202) = 0xFFF; R16(0x8204) = 0x210; R16(0x8206) = 0x888;
    R16(0x83E0) = 0;
    {   static const char __far G[] = "0123456789"; u16 k;
        for (i = 0; i < 10; ++i) { for (k = 0; k < NFONT && ORDER[k] != (u8)G[i]; ++k) ;
            for (j = 0; j < 8; ++j) R16(0xA000 + (T_DIG + i) * 16 + j * 2) = ((const u16 __far *)FONT)[k * 8 + j]; } }
    charge(0);
#ifdef GEOTEST
    geotest();
#endif
    hud_init();
    det = 1; demo = 1;
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x20) = 0x81;   /* Timer0 counts the H-blanks: INTT0 = the DMA */
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8004) = 160; R8(0x8005) = 152;              /* full window: WBA.V + WSI.V sets the VBlank line */
    R8(0x8000) = 0xC0;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    last = frame;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        rniv = niv; rphase = phase; for (i = 0; i < NPMAX; ++i) rporte[i] = i < N->npo ? sce[N->po[i * 4]] : 0;
        for (i = 0; i < NLMAX; ++i) rlift[i] = i < N->nli ? sfl[N->li[i * 3]] : 0;
        { u16 a = ligne(); render();
          if (rdet) { R16(0x5874) = SN[(rpa + 256) & 1023]; R16(0x5876) = SN[rpa & 1023]; R16(0x5878) = rpx << 5; R16(0x587A) = rpy << 5; sol(); objets(); }
          t_loop = ligne() - a + tj; }
        ready = 1; essaie();                         /* shown at once if the beam is outside the view, else at the */
        { u16 a = ligne(); dt = frame - last; last = frame; if (dt > 4) dt = 4; if (!dt) dt = 1;   /* first line */
          jeu(); tj = ligne() - a; }                 /* out of it (or the VBlank) ; the game moves meanwhile */
        while (ready) { R8(0x6F) = 0x4E; essaie(); }
    }
}

#pragma section code f_ramc
static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame; ++per;
    R16(0x83E0) = 0;
    { u32 g = hud_grad(); R32(0x58C0) = g ? g : (u32)(N->grad + 1); } dma1_arm();
    if (ready) montre(); else ++late;
    son_vblank();
    hud_vbl();
}
/* the finished image goes on screen: the 2 planes swap (scroll). Outside the view's lines (VY .. VY + 95) both planes
 * show only empty tiles, so the swap may happen there at any line, not only in the VBlank: no wait of up to a frame */
void montre(void)
{
    u16 i;
    shown ^= 1;
    if (shown) { R8(0x8035) = YV; R8(0x8033) = YH; } else { R8(0x8033) = YV; R8(0x8035) = YH; }
    sh_px = rpx; sh_py = rpy; sh_pa = rpa; sh_eye = reye; sh_sec = rsec; sh_det = rdet; sh_phase = rphase; sh_niv = rniv;
    for (i = 0; i < NPMAX; ++i) sh_porte[i] = rporte[i];
    for (i = 0; i < NLMAX; ++i) sh_lift[i] = rlift[i];
    ++nimg; fps = per; per = 0;
    for (i = 0; i < 8; ++i) { R16(0x8800 + i * 4) = i < on ? oam[i * 2] : 0; R16(0x8802 + i * 4) = oam[i * 2 + 1]; R8(0x8C00 + i) = 0; }
    ready = 0;
}
static void essaie(void)
{
    u8 l;
    __asm(" di"); l = R8(0x8009);                 /* no interrupt between the line read and the swap */
    if (ready && (l < VY - 2 || l >= VY + 96)) montre();
    __asm(" db 0x06, 0x00");
}

#pragma section code f_code
static void spr(u16 t, u16 x, u16 y) { oam[on * 2] = t | 0x1800; oam[on * 2 + 1] = x | (y << 8); ++on; }
/* the GEOMETRY of the moves (geo.asm, in RAM: 2 native multiplies per wall through render's wall records ; the C
 * that did it called the 32-bit library from the cartridge: the enemies took up to half the time) */
extern void g_dedans(void), g_ouva(void);
/* geo.asm's cache of ou_va (16 x 8 bytes: k, r, e, the result, x, y) : the same question in the same world, the same
 * answer (an enemy against a wall asks it again at every step) ; gc_inv = 1 : the world changed (a level, a door, a
 * lift moved), geo.asm empties it before the next question */
u8 gcache[128], gc_inv;
#define G_K 0x5DE8                               /* geo.asm's parameters, after render's locals */
#define G_X 0x5DEA
#define G_Y 0x5DEC
#define G_R 0x5DEE
#define G_E 0x5DF0
#define G_RES 0x5DF2
/* inside the convex sector k (clockwise: the inside is on the right of every wall) */
static u16 dedans(u16 k, s16 x, s16 y) { R16(G_K) = k; R16(G_X) = x; R16(G_Y) = y; g_dedans(); return R16(G_RES); }
/* from sector k to (x, y): the sector it falls in (k or a neighbour through a portal: at most 24 up, 40 down unless it
 * is e, 64 of headroom), r at least from every plain wall of it ; 255 = refused */
static u16 va(u16 k, s16 x, s16 y, s16 r, u16 e)
{
    R16(G_K) = k; R16(G_X) = x; R16(G_Y) = y; R16(G_R) = r; R16(G_E) = e; g_ouva();
#ifdef CACHETEST
    {   extern void g_ouva0(void); u16 a = R16(G_RES); g_ouva0();
        if (R16(G_RES) != a) ++R16(0x6A04); ++R16(0x6A06); R16(0x6A0A) = 0x7E57; }
#endif
    return R16(G_RES);
}
/* the player's move to (x, y), 24 from the walls ; the EXIT can always be dropped into ; refused: no move */
static void bouge(s16 x, s16 y) { u16 k = va(sec, x, y, 24, N->sortie); if (k != 255) { px = x; py = y; sec = k; } }
/* (obj.c, the game) the same rule for an ENEMY */
u16 ou_va(u16 k, s16 x, s16 y, s16 r) { return va(k, x, y, r, 255); }
#ifdef GEOTEST
/* the C it replaces (the reference) and the test: random points near the walls of every sector of every level */
static u16 dedans_c(u16 k, s16 x, s16 y)
{
    u16 w;
    for (w = SW0[k]; w < SW0[k] + SNW[k]; ++w) {
        s16 x1 = VX[W1[w]], y1 = VYW[W1[w]], x2 = VX[W2[w]], y2 = VYW[W2[w]];
        if ((s32)(x2 - x1) * (y - y1) - (s32)(y2 - y1) * (x - x1) > 0) return 0;
    }
    return 1;
}
static u16 va_c(u16 k, s16 x, s16 y, s16 r, u16 e)
{
    u16 w, m = 255;
    if (dedans_c(k, x, y)) m = k;
    else for (w = SW0[k]; w < SW0[k] + SNW[k]; ++w) {
        u16 n = WN[w];
        if (n == 255 || !dedans_c(n, x, y)) continue;
        if (SFL[n] > SFL[k] + 24 || (SFL[n] < SFL[k] - 40 && n != e) || sce[n] - SFL[n] < 64) return 255;
        m = n; break;
    }
    if (m == 255) return 255;
    for (w = SW0[m]; w < SW0[m] + SNW[m]; ++w) {
        s16 x1 = VX[W1[w]], y1 = VYW[W1[w]], x2 = VX[W2[w]], y2 = VYW[W2[w]];
        s32 cr;
        if (WN[w] != 255) continue;
        cr = (s32)(x2 - x1) * (y - y1) - (s32)(y2 - y1) * (x - x1);
        if (-cr < (s32)r * WL[w]) {
            s32 d1 = (s32)(x - x1) * (x2 - x1) + (s32)(y - y1) * (y2 - y1);
            if (d1 > -(s32)r * WL[w] && d1 < (s32)WL[w] * WL[w] + (s32)r * WL[w]) return 255;
        }
    }
    return m;
}
static void charge(u16 n);
static void geotest(void)
{
    u16 n, i, h = 12345, bad = 0, nok = 0, nin = 0;
    for (n = 0; n < NNIV; ++n) {
        charge(n);
        for (i = 0; i < 4000; ++i) {
            u16 k, w, r, e, a, b; s16 x, y;
            R8(0x6F) = 0x4E;                         /* the watchdog */
            h = h * 25173 + 13849; k = (h >> 8) % NSECT;
            h = h * 25173 + 13849; w = SW0[k] + (h >> 8) % SNW[k];
            h = h * 25173 + 13849; x = VX[W1[w]] + (s16)((h >> 4) % 97) - 48;
            h = h * 25173 + 13849; y = VYW[W1[w]] + (s16)((h >> 4) % 97) - 48;
            h = h * 25173 + 13849; r = (h >> 8) & 1 ? 24 : (h >> 9) & 1 ? 20 : 4;
            e = (h >> 10) & 1 ? 255 : N->sortie;
            if (dedans(k, x, y) != dedans_c(k, x, y)) ++bad; else nin += dedans_c(k, x, y);
            a = va(k, x, y, r, e); b = va_c(k, x, y, r, e);
            if (a != b) ++bad; else if (a != 255) ++nok;
        }
    }
    R16(0x6A04) = bad; R16(0x6A06) = nok; R16(0x6A08) = nin; R16(0x6A0A) = 0x7E57;
    charge(0);
}
#endif
s16 sol_de(u16 k) { return SFL[k]; }
void bruit(u16 id, u16 prio) { son_sfx(id, prio); }
/* the LIGHTS (Doom's sector effects), per sector (gen.py: effets): a LIGHTHOUSE of 8 sectors (8 + i: one lit sector
 * that turns every 8 steps, its trail half lit, the rest darker) ; 1 PULSES (0, 1, 2, 1 every 16 steps) ; 2 FLICKERS
 * (a pseudo-random 0 / 2 now and then). modele.py: lumieres */
static u8 fxl[NSMAX]; static u16 nfx;                 /* the sectors with a light effect (charge) */
static void lumieres(void)
{
    static const u8 __far PUL[4] = { 0, 1, 2, 1 };
    const u8 __far *fx = N->sfx, __far *sl = N->slt; u8 *d = slt;
    u16 j, k = (phase >> 3) & 7, k1 = (k - 1) & 7, t0 = (phase >> 2) * 13; u8 pu = PUL[(phase >> 4) & 3];
    for (j = 0; j < nfx; ++j) {                      /* only the sectors with an effect (charge: fxl) ; the others keep SLT */
        u16 i = fxl[j], f = fx[i], t = t0 + i * 7; u8 l = sl[i];   /* t = (phase >> 2) * 13 + i * 7 (u16) */
        if (f >= 8) { f -= 8; l = f == k ? 0 : f == k1 ? 1 : 2; }
        else if (f == 1) l = pu;
        else if (f == 2) { u16 v = t % 11; if (v == 0) l = 0; else if (v < 3) l = 2; }
        d[i] = l;
    }
}
/* a LEVEL: its tables, the ceilings (doors closed), the start, the keys and objects reset */
static void charge(u16 n)
{
    u16 i;
    niv = n; N = NIVS; for (i = 0; i < n; ++i) ++N;   /* (no 32-bit multiply: not in the library) */
    rtab = N->rtab;
    for (i = 0; i < NSECT; ++i) { sce[i] = SCE[i]; sfl[i] = N->sfl[i]; }
    for (i = 0; i < NLMAX; ++i) ltgt[i] = 0;
    for (i = 0; i < N->npo; ++i) sce[N->po[i * 4]] = SFL[N->po[i * 4]];       /* closed */
    gc_inv = 1;
    px = N->x0; py = N->y0; pa = N->a0; sec = N->dsec; eye = SFL[sec] + EYE; psec = sec; wp = 1; cles = 0; opris = 0;
    for (i = 0; i < 64; ++i) { R16(0x8280 + i * 2) = N->pal[i]; R16(0x8300 + i * 2) = N->pal[i]; }   /* its colours */
    for (i = nfx = 0; i < NSECT; ++i) { slt[i] = SLT[i]; if (N->sfx[i]) fxl[nfx++] = (u8)i; }
    obj_init(N->obj, N->nobj, SFL);                  /* obj.c: the level's objects (after its palettes: the objects' ones) */
    lumieres();
}
static void jeu(void)
{
    u16 k, i, j; s16 c, s, sp;
    k = R8(0x6F82) & 0x7F;
#ifdef DET_OPTION
    if ((k & 0x40) && !opt) det ^= 1;              /* test build: OPTION = 80 columns of 2 px <-> 40 columns of 4 px */
#else
    if ((k & 0x40) && !opt && !demo) arme_change();           /* OPTION in play: the 2nd weapon (hud.c, the other session) ; the
                                                      benches set det in RAM (banc_secteurs.py) */
#endif
    opt = k & 0x40; k &= 0x3F;
    if (demo) { if (k) { demo = 0; idle = 0; } }
    else if (k) idle = 0; else if ((idle += dt) > 360) demo = 1;
    for (i = 0; i < dt; ++i) {
        c = SN[(pa + 256) & 1023]; s = SN[pa & 1023];
        if (demo) {                               /* to the next point: turn toward it, walk when facing it */
            s16 tx = DX[wp] - px, ty = DY[wp] - py; s32 cr, dot;
            cr = (s32)c * ty - (s32)s * tx; dot = (s32)c * tx + (s32)s * ty;
            if (cr > (dot >> 4) + 8000) pa = (pa + 10) & 1023;
            else if (cr < -(dot >> 4) - 8000) pa = (pa - 10) & 1023;
            else if (cr > 0) pa = (pa + 2) & 1023;
            else if (cr < 0) pa = (pa - 2) & 1023;
            if (dot > 0) { px += (s16)(((s32)c * 3) >> 14); py += (s16)(((s32)s * 3) >> 14);
                if (!dedans(sec, px, py)) { u16 w; for (w = SW0[sec]; w < SW0[sec] + SNW[sec]; ++w)
                    if (WN[w] != 255 && dedans(WN[w], px, py)) { sec = WN[w]; break; } } }
            if ((s32)tx * tx + (s32)ty * ty < 24 * 24) { if (wp + 1 < NDEMO) ++wp; else { charge(niv + 1 < NNIV ? niv + 1 : 0); continue; } }
        } else {
            sp = (k & 0x10) ? 6 : 3;
            if (k & 4) pa = (pa + 12) & 1023;
            if (k & 8) pa = (pa - 12) & 1023;
            if (k & 1) bouge(px + (s16)(((s32)c * sp) >> 14), py + (s16)(((s32)s * sp) >> 14));
            if (k & 2) bouge(px - (s16)(((s32)c * sp) >> 14), py - (s16)(((s32)s * sp) >> 14));
        }
        ++phase;
        for (j = 0; j < N->npo; ++j) {   /* the DOORS (Doom): one opens when one comes near (with its key ; the demonstration
                                             opens them all), closes once one is gone; nobody is crushed */
            const s16 __far *po = N->po + j * 4; u16 d = po[0];
            s16 dx = px - po[1], dy = py - po[2], o0 = sce[d]; if (dx < 0) dx = -dx; if (dy < 0) dy = -dy;
            if (dx + dy < 160 && (demo || (cles & po[3]) == po[3])) { if (sce[d] == SFL[d]) bruit(SFX_PORTE, 1); if ((sce[d] += 8) > SCE[d]) sce[d] = SCE[d]; }
            else if (sec != d && dx + dy > 200) { if ((sce[d] -= 4) < SFL[d]) sce[d] = SFL[d]; }
            if (sce[d] != o0) gc_inv = 1; }
        for (j = 0; j < N->nli; ++j) {   /* the LIFTS: one goes up when one steps on it from below, down when from above ;
                                             off it, it goes to the player's side (up if one stands up there) */
            const s16 __far *li = N->li + j * 3; u16 d = li[0]; s16 o0 = sfl[d];
            if (sec == d) { if (psec != d) ltgt[j] = sfl[psec] < (li[1] + li[2]) >> 1; }   /* came from below: up */
            else ltgt[j] = sfl[sec] >= li[2] - 24;
            if (ltgt[j]) { if ((sfl[d] += 2) > li[2]) sfl[d] = li[2]; }
            else { if ((sfl[d] -= 2) < li[1]) sfl[d] = li[1]; }
            if (sfl[d] != o0) gc_inv = 1; }
        psec = sec;
        if (!demo) {                                 /* the KEYS (picked up within 32) ; the EXIT: the next level */
            for (j = 0; j < N->nobj; ++j) {
                const s16 __far *o = N->obj + j * 4; s16 dx = px - o[1], dy = py - o[2];
                if (o[0] > 3 || (opris & (1 << j))) continue;
                if (dx < 0) dx = -dx; if (dy < 0) dy = -dy;
                if (dx + dy < 32) { opris |= 1 << j; cles |= 1 << (o[0] - 1); bruit(SFX_CLE, 2); } }
            if (sec == N->sortie) { if (niv + 1 >= NNIV) ++gagne; charge(niv + 1 < NNIV ? niv + 1 : 0); continue; } }
        if (obj_pas()) { charge(niv); continue; }    /* obj.c: the enemies, the shots, the pick-ups ; dead: the level again */
        { s16 t = SFL[sec] + EYE; if (eye < t) eye += (t - eye + 3) >> 2; else if (eye > t) eye -= (eye - t + 3) >> 2; }
    }
    lumieres();
    on = 0;                                          /* the HUD: lines of the last image, images per second */
    { u16 n = t_loop; spr(T_DIG + n / 100 % 10, 2, VY + 2); spr(T_DIG + n / 10 % 10, 9, VY + 2); spr(T_DIG + n % 10, 16, VY + 2);
      n = fps ? 60 / fps : 0; spr(T_DIG + n / 10 % 10, 142, VY + 2); spr(T_DIG + n % 10, 149, VY + 2); }
}

/* the sectors: render.asm (modele.py: image) ; its ROM tables: rtab = the level's RTAB_n (gen.h), in the order RT_* there */
