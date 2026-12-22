/* VOXEL_HORIZON (from VOLTIGE, lab voxel_texture) - R&D 22/12/2026: the JETPACK event became a WALK on the ground, camera low,
 * horizon at line 62, the adventurer seen from behind (3 layers, 21 sprites, in place of the little map), crystals on the ground.
 * VOLTIGE: Four flying events over voxel islands one can READ, 20 images/s locked.
 * The engine (tools/gen_vox.py, generate.py): the rays (15 samples per column of 4 pixels) only give the SHAPE of the land ; every
 * screen line then reads its own point of a 512 x 512 texture, one byte = a pattern of 4 pixels. The step per line comes from a
 * table in the cartridge. Every 8 x 8 tile picks one of 16 palettes = family + distance (haze). Too late: the far runs go plain.
 * Two projections in ROM: the horizon at line 40, or above the picture (the parachute looks down).
 * AVION: rings in order, then the runway. DELTA: climb in the warm air, then the target. JETPACK: balloons, then the target.
 * PARACHUTE: rings in free fall, open, the target. Two islands. Points out of 100, 60 to pass, the four = the licence.
 * Title left alone: the machine plays the events one after the other.
 * Fixed RAM: 0x4400 rows, 0x4F40 kernel, 0x5820 hot C, 0x6500 kernel parameters, 0x6600 palettes per sample. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "data.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define KER 0x4F40
#define RANGEES 0x2E0000UL
#define OBJETS 0x2E2000UL
#define JOUEUR 0x2E5000UL
#define T_JOUEUR 1
#define T_MINI 13
#define T_ICONE 29              /* of this event: ring, balloon or warm air */
#define T_POINT 30
#define T_FLECHE 31
#define T_OMBRE 34
#define T_OBJET 476
#define T_NUAGE 492
#define T_CHIFFRE 500
#define T_POLICE 256            /* menus only: over tile set B */
#define T_LOGO 320
#define FRONT 0x1800u
#define O_JOUEUR 0              /* 12 */
#define O_FLECHE 12
#define O_ECLAT 13              /* 6 */
#define O_OMBRE 19              /* 2 */
#define O_CARTE 21              /* 10 */
#define O_VENT 31               /* the wind */
#define O_REPERE 32             /* over the target: from here on, the sprites that belong to the landscape and slide with it */
#define O_LOIN 33               /* 6 */
#define O_DECOR 39              /* 9: trees, houses, sails, and the 16 of O_OBJET when it is not used */
#define O_OBJET 48              /* 16 */
#define NSPR 64
#define NGLISSE 32
#define DECOR 0x2E6000UL
#define PLACE(u, v) (R16(0x69C0) = (u), R16(0x69C2) = (v), place())        /* a point seen from the camera: rz ahead, rx aside, 1/8 texel */
#define SCREEN(h) (R16(0x69C4) = (u16)(h), screen())            /* then on the screen, sx sy, at the height h ; 0 = out of sight */
#define rz (*(volatile s16 *)0x69C6)
#define rx (*(volatile s16 *)0x69C8)
#define sx (*(volatile s16 *)0x69CA)
#define sy (*(volatile s16 *)0x69CC)
#define CAP ((u8)((ang + 128) >> 8))                         /* the angle drawn: the nearest of the 256 */
#define AVION 0
#define DELTA 1
#define JET 2
#define PARA 3
#define DEVANT 14               /* texels from the camera to the player */
#define CAMH 12                 /* the walk: the camera, above the player's feet */
#define WSPD 300                /* walking: 1/256 texel per image ahead (backwards: half) */
#define WTURN 420
#define SAUT 330                /* the jump: about 5 texels */
#define GRAV 40
#define MARCHE 2                /* a step one walks up ; more: jump */
#define BUT_ALT 72              /* DELTA: the height to reach */
#define KMAX 15                 /* every run textured */
#define SEUIL_HAUT 540
#define SEUIL_BAS 514
#define K_HAUT 1
#define K_BAS 2
#define K_G 4
#define K_D 8
#define K_A 16
#define K_B 32

extern void vox_draw(void);
extern void vox_end(void);
extern void vox_ent(void);
extern void vox_dbl(void);
extern void vox_fil(void);
extern void vox_cam(void);
extern void vox_hm(void);
extern void vox_kts(void);
extern void vox_cams(void);
extern void vox_pente(void);
extern void blk(void);
extern void dma_arm(void);
extern u16 dma_left(void);
extern void glisse_oam(void);
extern void prend_x(void);
extern void decor(void);
extern void place(void);
extern u16 screen(void);
extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];

volatile u16 frame, ready, front, last_flip, missed, left_max, isr_max, en_vol, noir;
volatile u16 made_u, made_v, made_a, made_h, shown_u, shown_v, shown_a, shown_h, shown_n, made_k, shown_k; u16 kt;
volatile u16 cost, cost_max, kernel_max; u16 suite, heure, fin, tard, revoir;
u16 cu, cv, ang, tick, idle, demo, mode, ile, plonge;
s16 turn, cam, cam_done, hz;
u16 pu, pv, spd; s16 ph, vz, vu, vv;                    /* the player: 8.8 ; height 1/256 */
u8 ptop[80];                                            /* per tile set and column: top */
u16 ou[8], ov[8]; s16 oh[8]; u8 pris[8], vus[8];
u16 nobj, reste, prises, suivant, temps, phase, attente, eclat, hud, but, ouvert, dur, bosse, chaud, alt_max, alt_dep, monte;
u16 pts_obj, pts_pose, pts_temps, total, pose, record[8], au_sol;
s16 ex, ey;
volatile u16 vrai, made_t; u8 xs[NGLISSE]; s16 glisse;   /* the exact angle on the screen ; the x of the landscape's sprites */
u16 taille, objet_vu, image_j, image_vue, type_obj;
u32 hmap; u16 eclat_vu, ciel, houle, made_w, vrai_w;                /* houle: how far the sea has run under us, 1/256 texel */
u16 chif[10], image_a_voir;                             /* the panel's figures, ready to be copied */
u16 oam[NSPR * 2]; u8 opal[NSPR];

static void __interrupt vblank(void);
static void __interrupt line112(void);

static u16 now_line(void)
{
    u16 f, l;
    do { f = frame; l = R8(0x8009); } while (l == 152 || l == 153 || f != frame);
    return (u16)(f * 199u + (l >= 152 ? l - 152 : l + 47));
}

#pragma section code f_ramc
static u16 ground(u16 u, u16 v) { return ((const u8 __far *)hmap)[(u32)(u16)((v & 0xFF00) | (u >> 8))]; }
static s16 absw(s16 v) { return v < 0 ? (s16)-v : v; }
/* through a call, cc900 keeps the 16 x 16 instruction */
static s32 mul(s16 a, s16 b) { return (s32)a * (s32)b; }

/* Is the point hidden by the land? 12 samples of the map between it and us. */
static u16 hidden(u16 u, u16 v, s16 h)
{
    s16 du, dv, dh, y; u16 k, a, b; const u8 __far *m; m = (const u8 __far *)hmap;
    du = (s16)(u - cu) / 13; dv = (s16)(v - cv) / 13; dh = (s16)(((h - cam) << 4) / 13); y = (s16)(cam << 4); a = cu; b = cv;
    y >>= 1; dh >>= 1;                                          /* so that a height * 8 is enough */
    for (k = 12; k; --k) { a += (u16)du; b += (u16)dv; y += dh; if ((s16)((u16)m[(u32)(u16)((b & 0xFF00) | (a >> 8))] << 3) > y) return 1; }
    return 0;
}

static void put(u16 k, s16 x, s16 y, u16 t, u8 p)
{
    u16 *o; o = oam + (u16)(k << 1);
    if (x <= -8 || x >= 160 || y <= -8 || y >= 152) { o[0] = 0; return; }
    o[0] = (u16)(t | FRONT); o[1] = (u16)((x & 255) | (y << 8)); opal[k] = p;
}

#pragma section code f_code
static void draw(u16 set)
{
    u16 made_h16; made_h16 = made_k;
    if (cam != cam_done) {
        R8(0x6530) = (u8)(cam - 128); vox_cams();
        R8(KER + ((const u16 __far *)vox_hm)[7]) = (u8)(HMAX - cam + 128); cam_done = cam;
    }
    /* too dear: the farthest textured runs, two lines high, are drawn plain (kt = 15 down to 5): the distant relief first, then the fine texture */
    if (cost > SEUIL_HAUT) { u16 q; q = (u16)(1 + ((cost - SEUIL_HAUT) >> 3)); kt = kt > (u16)(5 + q) ? (u16)(kt - q) : 5; } else if (cost < SEUIL_BAS && kt < KMAX && !(made_h16 & 16)) ++kt;
    if (made_h16 & 16) kt = kt > 7 ? (u16)(kt - 2) : 5;            /* the half brake is only a stopgap: the other one takes over */
    if (kt != made_k) {
        R8(0x6531) = (u8)kt; vox_kts();
        R16(KER + ((const u16 __far *)vox_hm)[10]) = MINFS[kt];
        made_k = kt;
    }
    R16(0x6500) = cu; R16(0x6502) = cv;
    R32(0x6504) = 0xA000UL + (set ? SETB : SETA) * 16UL;
    R32(0x6508) = 0x2D0000UL + 96 + (u32)((u16)(ang + 128) & 0xFF00);
    R16(0x650C) = (u16)(u32)(ptop + (set ? 40 : 0));
    R32(0x6520) = (u16)((ang + 128) & 0xFF00); R8(KER + ((const u16 __far *)vox_hm)[4]) = (u8)(set ? 0x6A : 0x66); R8(0x650F) = (u8)(set ? 1 : 0);
    R16(0x6512) = set ? 0x9000 + 26 * 64 + 1 : 0x9000 + 10 * 64 + 1;
    {   /* half way: brake the right half only if this image, compared with the last one, is going to be late */
        s16 m; m = (s16)(R16(0x6584) + 556 - cost); if (made_h16 & 16) m -= 50; if (made_h16 & 32) m -= 25;
        if (m < 200) m = 200; if (m > 330) m = 330; R16(KER + ((const u16 __far *)vox_hm)[11]) = (u16)m;
    }
    R16(0x6580) = heure; R16(0x6582) = (u16)(u32)&frame; R8(0x652C) = 0;
    ((void (*)(void))KER)();
    made_k |= R8(0x652C); if ((u16)(now_line() - heure) + suite < 514) vox_pente(); else made_k |= 32;    /* late: this image keeps its steps */
}

#include "jeu.inc"
#include "menu.inc"

void main(void)
{
    u16 i, r, c, sel, d;
    for (i = 0x4000; i < 0x6A80; i += 2) R16(i) = 0;            /* the console does not clear RAM */
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x5820 + i) = RamcRom[i];
    R8(0x6F) = 0x4E; R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x8118) = 0x80; R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 0; R8(0x8012) = 0;
    son_init(Z80_PROG, Z80_LEN); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    load(DIVERS + 48, T_POINT, 80);
    for (r = 0; r < 11; ++r) for (c = 0; c < 20; ++c) {
        R16(0x9000 + (r * 32 + c) * 2) = (u16)(SETA + c * 11 + r); R16(0x9000 + ((r + 16) * 32 + c) * 2) = (u16)(SETB + c * 11 + r);
    }
    pal(0x8208, 0x131, 0, 0); pal(0x8218, 0x111, 0x0AF, 0xFFF); pal(0x8228, 0x115, 0x33F, 0x99F);
    pal(0x8300, 0, 0xFEC, 0xFFF); pal(0x8308, 0xA96, 0xDCA, 0xFFF); pal(0x8310, 0xC73, 0x4A5, 0x8AC); pal(0x8318, 0x136, 0x0AE, 0x9FF);
    pal(0x8238, 0x111, 0xFA4, 0xFEB); pal(0x8328, 0, 0x421, 0xFFF); pal(0x8330, 0, 0x421, 0x3DF); pal(0x8338, 0, 0x421, 0x77F); pal(0x8340, 0x412, 0x0AF, 0xBFF);
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = (u8)(0 - TOPL); R8(0x8034) = 0; R8(0x8035) = 0; R8(0x8020) = 0; R8(0x8021) = 0;
    {
        const u8 __far *src; u16 n;
        src = (const u8 __far *)vox_draw; n = (u16)((u32)vox_end - (u32)vox_draw);
        for (i = 0; i < n; ++i) R8(KER + i) = src[i];
        for (i = 0; i <= VUE; ++i) { R16(ROWS + 20 + i * 32) = (u16)(KER + ((const u16 __far *)vox_dbl)[i]); R16(ROWS + 30 + i * 32) = (u16)(KER + ((const u16 __far *)vox_ent)[i]); R16(ROWS + 26 + i * 32) = (u16)(KER + ((const u16 __far *)vox_fil)[i]); }
        for (i = 0; i < 112; ++i) { R8(0x6600 + i) = KPAL[i]; R8(0x6A00 + i) = KPAL[128 + i]; }
        for (i = 0; i < MT; ++i) { R32(0x6680 + i * 32) = PASTAB[i * 2]; R32(0x6684 + i * 32) = PASTAB[i * 2 + 1]; }
    }
    kt = KMAX; made_k = KMAX; noir = 1; R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    /* Timer0: HBlank pin, TREG0 = 1 ; Timer1: Timer0's matches, TREG1 = 1. Level 0: DMA only. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1; R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x20) = 0x83;
    *(volatile u32 *)0x6FCC = (u32)vblank; *(volatile u32 *)0x6FF4 = (u32)line112;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x79) = 0x50; R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    prepare(0, AVION); image(1); sel = 0; d = 0;
    for (;;) {
        i = titre(sel); demo = i == 100;
        if (!demo) { sel = i; vol(ile, JET); resultat(); }
        else for (;;) { vol((u16)(d & 1), JET); if (phase == 9) break; d = (u16)((d + 1) & 7); if (resultat()) break; }
        demo = 0;
    }
}

/* ---------------------------------------------------------------- interrupts */
#pragma section code f_ramc
static void __interrupt line112(void)                          /* plane 2: from the clouds to the panel */
{
    u8 l;
    l = R8(0x8009); if (l < 100 || l >= 152) return;            /* the dummy transfer of dma_arm */
    R8(0x8034) = 0;
}

static void blit(u32 s, u16 d, u16 n) { R32(0x65A0) = s; R32(0x65A4) = d; R16(0x65A8) = n; blk(); }

/* Between two images the land slides sideways, 60 times a second, by what we turn: 128 pixels per radian, 1/81 pixel per unit of
 * angle, a little more for the sides of the picture (1/72). It also hides the 256 steps of the drawn angle. */
static void glissement(u8 flip)
{
    s16 a, d; u16 k; u8 g;
    k = (u16)(frame - last_flip); if (k > 2) k = 2;
    a = (s16)(vrai - shown_a);                                  /* what the drawn angle missed */
    if (k) { d = (s16)(ang - vrai); if (d > 600) d = 600; if (d < -600) d = -600; a += (s16)(d * (s16)k) / 3; }
    d = (s16)(a + (a < 0 ? -36 : 36)) / 72; if (d > 7) d = 7; if (d < -7) d = -7;
    if (!flip && d == glisse) return;
    glisse = d; g = (u8)d; R8(0x8032) = g;
    R32(0x65B0) = (u32)xs; if (flip) { R16(0x65B4) = (u16)(u32)(oam + O_REPERE * 2 + 1); prend_x(); }
    R16(0x65B4) = 0x8802 + O_REPERE * 4; R8(0x65B6) = g; glisse_oam();
}

/* the backdrop, one colour per line: the sky, and the sea with its waves in perspective. One table in the cartridge per height
 * and per step of half a texel: the sea runs under us 60 times a second at no cost. */
static u32 mer(void)
{
    u16 k, n;
    if (!en_vol) return (u32)(CIEL + ciel);
    k = (u16)(frame - last_flip); if (k > 2) k = 2;             /* this frame's place, between two images */
    k = (u16)((u16)(vrai_w + (u16)((s16)((s16)(houle - vrai_w) * (s16)k) / 3)) >> 7) & 15;
    n = shown_h < 24 ? 0 : (u16)(shown_h - 21) / 6; if (n >= NIVEAUX) n = NIVEAUX - 1;
    if (ciel >= 240) n += NIVEAUX * 2;
    if (plonge) n += NIVEAUX;
    return 0x270000UL + ((u32)(u16)(((n << 4) + k) * 15) << 4);
}

static void __interrupt vblank(void)
{
    u16 k; u8 flip;
    R8(0x6F) = 0x4E; ++frame; flip = 0;
    k = dma_left(); if (frame > 2 && k > left_max) left_max = k;
    R32(0x6544) = mer(); dma_arm();
    if (ready && (u16)(frame - last_flip) >= 3) {               /* locked: one image every 3 frames */
        front ^= 1; R8(0x8033) = (u8)(front ? 128 - TOPL : 0 - TOPL);
        blit((u32)oam, 0x8800, NSPR * 2); blit((u32)opal, 0x8C00, NSPR / 2);
        k = (u16)(type_obj * 11 + taille);
        if (taille && k != objet_vu) { objet_vu = k; blit(OBJETS + ((u32)(k - 1) << 8), 0xA000 + T_OBJET * 16, 128); }
        image_a_voir = image_j; flip = 1;
        shown_u = made_u; shown_v = made_v; shown_a = made_a; shown_h = made_h; shown_k = made_k; vrai = made_t; vrai_w = made_w; ++shown_n;
        last_flip = frame; ready = 0;
    } else if (en_vol && !noir && (u16)(frame - last_flip) == 3) ++missed;
    if (en_vol) glissement(flip);
    if (!flip && image_a_voir != image_vue) { image_vue = image_a_voir; blit(JOUEUR + (u32)(u16)(image_vue * 336), 0xA000 + T_JOUEUR * 16, 168); }
    son_vblank();
    R8(0x8005) = noir ? 0 : 152;
    if (en_vol) {
        k = (u16)(shown_a + (u16)(glisse * 72)); R8(0x8034) = (u8)((k >> 8) * 3 + (((k & 255) * 3) >> 8));                  /* the clouds turn with us */
        k = frame & 7;
        if (k < 3 && !flip) { R16(0x9800 + (17 * 32 + 3 + k) * 2) = chif[k]; if (mode != DELTA && mode != PARA) R16(0x9800 + (17 * 32 + 8 + k) * 2) = chif[k + 3]; }
        else if (k < 6 && !flip) R16(0x9800 + (15 * 32 + 3 + k) * 2) = chif[k + 3];
        else if (k == 6) cell(3, 15, chif[9]);
    } else R8(0x8034) = 0;
    k = R8(0x8009); k = (u16)(k >= 152 ? k - 152 : k + 47); if (frame > 8 && k > isr_max) isr_max = k;
}
