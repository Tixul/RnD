/* hud.c - SECTEURS, part E: the PISTOL (seen from behind, the hand, the sleeve), its muzzle flame, the light flash
 * of the shot and the HUD, all as hardware SPRITES (nothing in the columns: 0 render cycles). Updated at EVERY VBlank
 * (60 Hz), even when the 3D view runs at 15 frames/s: hudv.asm (in RAM) does each frame's share (walk, shot,
 * bullets, place of sprite 8); hud_rare() here only during a shot or when a digit changes.
 * The pistol (in profile, bottom right) and its flame = NW CHAINED sprites (H.ch + V.ch): moving it = writing the
 * place of sprite 8 alone. The list (tile, offset, palette) comes from hud_gen.py (hud.h): the fist first (in front),
 * then the pistol, then the flame. Then the HUD: heart, 3 life digits, cartridge, 2 bullet digits.
 * Sprites 8 .. 8 + NW + 6 (montre() keeps 0..7); tiles 491 .. 490 + NHT; sprite palettes 1..6 (0 = the digits).
 * B: shoot (1 bullet; +1 every 20 frames, 50 at most, while waiting for ammunition to pick up). The demo
 * shoots by itself. The flash: gradient (micro-DMA) and wall palettes lightened 2 frames, then half 1 frame. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "hud.h"
extern u16 niv;                     /* main.c: the current level (its colours for the flash) */
static u16 nv(void) { return niv < NNIVH ? niv : 0; }   /* (hud.h out of date: level 1's tables, never past the end) */
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define T_DIG 481                   /* the peer's digits (main.c) */
#define SPR(s) (0x8800 + (s) * 4)
#define CH 0x0600                   /* H.ch + V.ch: the place is relative to the previous sprite */
#define AMAX 50

extern s16 px, py;
extern u16 demo;
void bruit(u16 id, u16 prio);        /* main.c: a sound effect */
#include "son_ids.h"
u16 hlife, hammo, hfire, hlum, hcad;              /* public: hudv.asm (hcad: hfire at a shot, the weapon's pace) */
u16 harme, hammo2;                  /* the weapon: bit 0 = the scattergun in hand, bit 1 = it was picked up ;
                                       hammo = the ammunition of the weapon in hand, hammo2 = the other one's */
u16 hph, hb, hauto, hchg, hpx, hpy, lxy, lglow, lbolt, lammo, llife;
#define SFL (8 + FL0)                /* the flame: 2 sprites, tiles T_HUD + FL0, + 1 */
#define TFL (T_HUD + FL0)
#define SHUD (8 + NW)               /* the HUD's first sprite */

static void put(u16 s, u16 t, u16 x, u16 y, u8 pal)
{
    R16(SPR(s)) = t | 0x1800; R8(SPR(s) + 2) = (u8)x; R8(SPR(s) + 3) = (u8)y; R8(0x8C00 + s) = pal;
}
static void pals(const u16 __far *p)
{
    u16 i;
    for (i = 0; i < HPALN * 4; ++i) { R16(0x8280 + i * 2) = p[i]; R16(0x8300 + i * 2) = p[i]; }   /* the palettes in use */
}

static const u16 __far *tuiles(void) { return (harme & 1) ? HTILES2 : HTILES; }
/* the weapon a (0 pistol, 1 scattergun) in hand: its tiles (its ammunition icon too), its chained sprites, its pace */
static void arme_sprites(void)
{
    u16 i; const u8 __far *ox = (harme & 1) ? OFX2 : OFX, __far *oy = (harme & 1) ? OFY2 : OFY, __far *op = (harme & 1) ? OPAL2 : OPAL;
    const u16 __far *ht = tuiles();
    for (i = 0; i < NHT * 8; ++i) R16(0xA000 + T_HUD * 16 + i * 2) = ht[i];
    for (i = 1; i < FL0; ++i) { put(8 + i, T_HUD + i, ox[i], oy[i], op[i]); R16(SPR(8 + i)) |= CH; }
    R8(0x8C00 + 8) = op[0];
    hcad = (harme & 1) ? CAD2 : CAD1;
}
void arme_mets(u16 a)               /* (obj.c: picked up, the player's death) */
{
    u16 t;
    if ((harme & 1) == a) return;
    harme ^= 1; t = hammo; hammo = hammo2; hammo2 = t; lammo = 0xFFFF;
    arme_sprites();
}
void arme_change(void)              /* main.c jeu(): OPTION ; only with the scattergun picked up, never during a shot */
{
    if (!(harme & 2) || hfire) return;
    arme_mets((harme & 1) ^ 1); bruit(SFX_ARME, 2);
}

void hud_init(void)
{
    u16 i;
    for (i = 0; i < NHT * 8; ++i) R16(0xA000 + T_HUD * 16 + i * 2) = HTILES[i];
    for (i = 0; i < NHPAL * 4; ++i) R16(0x8208 + i * 2) = HPAL[i];
    for (i = 8; i < 64; ++i) R16(SPR(i)) = 0;
    for (i = 0; i < NW; ++i) put(8 + i, T_HUD + i, OFX[i], OFY[i], OPAL[i]);
    R8(SPR(8) + 2) = WX + X0; R8(SPR(8) + 3) = WY + Y0;
    for (i = 1; i < NW; ++i) R16(SPR(8 + i)) |= CH;
    for (i = 0; i < 2; ++i) R16(SPR(SFL + i)) = (TFL + i) | CH;                         /* the flame: hidden (PR 00) */
    put(SHUD, T_HUD + NW, 8, 134, 4); put(SHUD + 4, T_HUD + NW + 1, 128, 134, 3);
    for (i = 0; i < 3; ++i) put(SHUD + 1 + i, T_DIG, 19 + i * 7, 134, 0);
    for (i = 0; i < 2; ++i) put(SHUD + 5 + i, T_DIG, 139 + i * 7, 134, 0);
    hlife = 100; hammo = AMAX; hfire = 0; hlum = 0; hph = 0; hb = 1; hauto = 0; hchg = 0; harme = 0; hammo2 = 0; hcad = CAD1;
    lxy = lglow = lbolt = lammo = llife = 0xFFFF;
}

void hud_tuiles(void)                /* (ecran.c) the weapon's tiles again, after a screen's letters */
{
    u16 i;
    const u16 __far *ht = tuiles();
    for (i = 0; i < NHT * 8; ++i) R16(0xA000 + T_HUD * 16 + i * 2) = ht[i];
}

/* the micro-DMA's gradient for the next frame: 0 = the normal one (GRAD of main.c) */
u32 hud_grad(void)
{
    return hlum == 2 ? LGRADF1[nv()] + 2 : hlum == 1 ? LGRADF2[nv()] + 2 : 0;     /* (+ 2: from line 1) */
}

/* called by hudv.asm only when something rarer moves: a shot in progress (hfire was > 0), the ammunition or the life */
void hud_rare(void)
{
    u16 n, b;
    b = hfire ? hcad - hfire : 99;                            /* frames since the shot (1 = the first) */
    n = b <= 2 ? 2 : b == 3 ? 1 : 0;                          /* the light of the shot: 2 frames full, 1 half */
    if (n != hlum) { hlum = n; pals((const u16 __far *)(n == 2 ? LPALF1[nv()] : n == 1 ? LPALF2[nv()] : LPALN[nv()])); }
    n = b == 1 ? 3 : b == 2 ? 5 : 0;                          /* the flame: angular, then white, then gone */
    if (n != lbolt) {
        lbolt = n;
        for (b = 0; b < 2; ++b) { R16(SPR(SFL + b)) = (TFL + b) | CH | (n ? 0x1800 : 0); R8(0x8C00 + SFL + b) = (u8)n; }
    }
    if (hammo != lammo) { lammo = hammo; R16(SPR(SHUD + 5)) = (T_DIG + hammo / 10) | 0x1800; R16(SPR(SHUD + 6)) = (T_DIG + hammo % 10) | 0x1800; }
    if (hlife != llife) {
        llife = hlife;
        R16(SPR(SHUD + 1)) = (T_DIG + hlife / 100) | 0x1800; R16(SPR(SHUD + 2)) = (T_DIG + hlife / 10 % 10) | 0x1800;
        R16(SPR(SHUD + 3)) = (T_DIG + hlife % 10) | 0x1800;
    }
}
