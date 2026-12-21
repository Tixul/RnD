/* LA MER DE VERRE - fuite devant l'aube (NADIR, sequence 3). Moteur de sol issu des travaux R&D de Tixul (m7.asm, dma2.asm).
 * Monde : 4096 x 4096 texels, positions en 1/16 texel (u16) ; le sol s'y repete tous les 256 texels.
 * Les ombres sont PEINTES dans le sol (cartes A et B, gen_verre.py) : aucun calcul ici ; l'abri = 1 bit par texel, fait du meme dessin.
 * RAM : 4100 code C chaud ; 5480 m7.asm ; 6000..60FF parametres ; 6100, 6200 sprites (double) ; 6300, 6330 leurs palettes (double). */
#include "nadir.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "assets.h"
#include "son.h"
#pragma section code f_ramc
#include "son.inc"
#include "son_rapide.inc"
#pragma section code f_code
#include "bandeau.h"
#include "martinet.h"
#include "martinet_plie.h"
#include "verre_horizon.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define RAM_M7 0x5480UL
#define RAM_REPERE 0x5D00UL
#define SHO(t) ((u16)((t) ? 0x6200 : 0x6100))
#define SHPAL(t) ((u16)((t) ? 0x6330 : 0x6300))
#define NSPR ((u16)36)                   /* 6 du vaisseau + 5 objets x 6 */
#define K_LEFT 4
#define K_RIGHT 8
#define K_A 0x10
#define K_B 0x20
#define K_OPT 0x40
/* ---- reglages (vitesses en 1/256 texel par image, distances en 1/16 texel) */
#define VMAX ((s16)290)
#define VPLAQ ((s16)400)                 /* plaque froide */
#define VCROIS ((s16)200)                /* sans accelerer */
#define VMIN ((s16)90)
#define CAMD 32                          /* le vaisseau est 32 texels devant la camera : ligne 140, sous sa coque */
#define NV 5                             /* objets montres */
#define EXPO_MAX ((u16)6400)
#define CH_CONTACT ((u16)56)             /* l'aube nous touche */
#define CH_OMBRE ((u16)14)               /* l'ombre refroidit : 20 points en 1,5 s */
#define CH_PLAQUE ((u16)28)
#define CH_RAYON ((u16)1920)             /* un rayon de miroir : 30 points d'un coup */
#define CH_RAYON_F ((u16)1280)           /* en facile : 20 points */
#define RAY_LOIN 20                      /* l'annonce part a 20 points (80 texels) : a fond, on arrive a l'image 72, au milieu du tir (48 a 97) */
#define RAY_ANNONCE ((u16)47)            /* duree de SFX_RAYON_ANNONCE */
#define RAY_TIR ((u16)50)                /* duree de SFX_RAYON_TIR */
#define RAY_REPOS ((u16)30)              /* miroir redevenu argent : le bon moment pour passer */
#define ECART_1 ((s16)270)               /* l'aube vise cet ecart (texels) : troncon 1, puis son dernier tiers, troncon 2, troncon 3 */
#define ECART_1B ((s16)112)
#define ECART_2 ((s16)80)
#define PT_LECON ((u16)(PT_1 - PT_1 / 3))
#define T_REPIT ((u16)60)
#define OFF 200

enum { ST_OPEN, ST_PLAY, ST_EXIT, ST_DYING, ST_PAUSE };

/* lumiere rase : points de chauffe en plus par niveau de couleur, x 16 ; [facile, normal, difficile][troncon] */
static const u8 __far CHAUFFE[3][3] = { { 10, 12, 7 }, { 12, 15, 8 }, { 13, 15, 10 } };

static const u8 __far ECART_3[3] = { 122, 124, 112 };       /* troncon 3 : l'ecart que vise l'aube, par difficulte */

extern void m7_draw(void);
extern void m7_end(void);
extern const u16 __far m7_choix[20];     /* octets a changer dans m7.asm selon la carte */
extern void vcopy(void);
extern void dma2_arm(void);
extern void repere(void);
extern void carte_sol(void);             /* plan 1, rangees 11 a 18 : le jeu de tuiles de (0x60C0) */
extern void repere_end(void);
extern const u8 _RamcROM_START;
extern const u8 _RamcROM_END;
extern u8 _RamcRAM_START;

struct objet { u16 i, x, y; u8 t, d; };
#define OBJ ((const struct objet __far *)OBJ_ADDR)
#define PX ((const u16 __far *)PX_ADDR)
#define PY ((const u16 __far *)PY_ADDR)
#define PA ((const u8 __far *)PA_ADDR)

volatile u16 frame, need, busy, ready, front, shown, late, made_ob, made_niv;
volatile u16 m_t0, m_end, m_game, m_isr;   /* mesures, en lignes */
volatile u16 mes_n;                                   /* images de jeu finies (banc) */
u16 state, st_t, steps, cur, troncon;
u16 wx, wy, wfx, wfy, ka, pidx;                       /* vaisseau : 1/16 texel + reste en 1/256, cap 8.8, point du trajet */
s16 spd, steer, pose_f, lat;
u16 cam_x, cam_y;                                     /* camera, 1/16 texel */
u16 cam_u, cam_v, cam_uf, cam_vf, m7a;                /* la meme pour le sol (8.8, repli de 256) */
u16 made_a, made_u, made_v, made_uf, made_vf, made_ug, made_vg;         /* camera de l'image montree (banc) */
u32 aube;                                             /* position de l'aube sur le trajet, 1/256 texel */
s16 ecart; u16 niv, niv_c;                            /* avance sur l'aube (texels) ; niveau de couleurs 0..31, vise puis montre */
u16 expo, a_ombre, vu_ombre, flash, repit, turbo, bump, touche, brule, ray, ray_t;
u16 obj0;                                             /* premier objet montre */
u16 carte, eclair, hz_px, mir_or, ch_ray, chf[3];
s16 ecart_3;                                    /* 0 = A (file), 1 = B (isoles) ; passage froid du relais, qui cache le changement */
u16 bar_px, coque_px, pal_px, pause_k, keys, prev, press, relais_vu;

void __interrupt vblank(void);
void step(void);
void camera(void);
void place_objects(void);
void hud(void);
static void image(void);
static void draw_floor(u16 set);
static void horizon(void);

static u16 vpos(void) { u16 l; l = R8(0x8009); return (u16)(l >= 152 ? l - 152 : l + 47); }
#define sn(a) ((s16)SIN[(u8)(a)])
#define cs(a) ((s16)SIN[(u8)((a) + 64)])

static void bruit(u16 id, u16 pr) { if (!(NAD.options & 2)) son_sfx(id, pr); }



static void cartes(void);
static void regle(void);

static void debut(void)
{
    u16 i;
    troncon = NAD.relais < 3 ? NAD.relais : 0;
    pidx = troncon == 0 ? 4 : troncon == 1 ? PT_1 : PT_2;
    wx = PX[pidx]; wy = PY[pidx]; ka = (u16)((u16)PA[pidx] << 8);
    spd = 200; relais_vu = troncon;
    aube = ((u32)pidx << 10) - ((u32)260 << 8);        /* l'aube part 260 texels derriere : peut etre "negatif", on compare en ecart signe */
    for (obj0 = 0; obj0 < NOBJ && OBJ[obj0].i < pidx + 6; ++obj0) ;
    carte = (u16)(troncon != 1); eclair = 0; cartes();
    for (ray = 0; RAYONS[ray] < pidx; ++ray) ;
    ray_t = 0; brule = 0;
    niv = 8; niv_c = 8; bar_px = 99; coque_px = 99; pal_px = 99;
    state = ST_OPEN;
}

/* reglages de la difficulte, une fois, a la fin de l'ouverture */
static void regle(void)
{
    u16 d, i;
    d = (u16)(NAD.difficulte > 2 ? 2 : NAD.difficulte);
    for (i = 0; i < 3; ++i) chf[i] = CHAUFFE[d][i];
    ecart_3 = (s16)ECART_3[d]; ch_ray = d ? CH_RAYON : CH_RAYON_F;
}

void main(void)
{
    u16 i, r, c;
    {
        const u8 __far *s_; u8 *d_;
        s_ = (const u8 __far *)&_RamcROM_START; d_ = &_RamcRAM_START;
        while (s_ < (const u8 __far *)&_RamcROM_END) *d_++ = *s_++;
        if ((u32)d_ > RAM_M7) for (;;) ;               /* code chaud trop gros : arret net (banc) */
    }
    for (i = 0; i < 192; ++i) R16(0xA010 + i * 2) = MARTINET_PLIE[i];
    for (i = 0; i < VH_NT * 8; ++i) R16(0xA000 + HZ0 * 16 + i * 2) = VH_TUILES[i];
    for (i = 0; i < NTILES * 8; ++i) R16(0xA000 + TILE0 * 16 + i * 2) = TILES[i];
    for (i = 0; i < 80; ++i) R16(0xA000 + FONT0 * 16 + i * 2) = FONT[i];
    for (i = 0; i < 104; ++i) R16(0xA000 + BD0 * 16 + i * 2) = BANDEAU_TUILES[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0x8300 + i * 2) = VH_PAL[i];
    R16(0x8286) = FROID;                               /* sol : couleur 3 fixe ; 1 et 2 par DMA */
    for (i = 0; i < 4; ++i) { R16(0x8288 + i * 2) = BANDEAU_PAL_FROIDE[i]; R16(0x8290 + i * 2) = BANDEAU_PAL_CHAUDE[i]; }
    for (i = 0; i < 4; ++i) R16(0x8200 + i * 2) = MARTINET_PAL[i];
    for (i = 0; i < 28; ++i) R16(0x8208 + i * 2) = OPAL[i];
    for (i = 0; i < 64; ++i) { R16(SHO(0) + i * 4) = 0; R16(SHO(0) + 2 + i * 4) = 0; R16(SHO(1) + i * 4) = 0; R16(SHO(1) + 2 + i * 4) = 0; R8(0x6300 + i) = 0; R8(0x6320 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 0; R8(0x8005) = 0;      /* ferme : tout est hors fenetre, couleur 0 noire */
    R8(0x8012) = 0; R16(0x83F0) = 0; R8(0x8118) = 0x80; R8(0x8030) = 0;
    {
        const u8 __far *src;
        u16 n;
        src = (const u8 __far *)m7_draw; n = (u16)((u32)m7_end - (u32)m7_draw);
        for (i = 0; i < n; ++i) R8(RAM_M7 + i) = src[i];
        src = (const u8 __far *)repere; n = (u16)((u32)repere_end - (u32)repere);
        for (i = 0; i < n; ++i) R8(RAM_REPERE + i) = src[i];
    }
    R8(0x6F) = 0x4E;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    son_init(Z80_PROG, Z80_LEN);
    if (!(NAD.options & 1)) son_musique(SONG_VERRE, SONG_VERRE_LEN, SONG_VERRE_LOOP);
    debut();
    camera();
    for (hz_px = 0; hz_px < 8; ) horizon();
    R16(0x6034) = MIP_MJ; R32(0x6070) = (u32)TZ; R32(0x607C) = (u32)FRAMES;
    R16(0x6010) = 0; R16(0x6016) = 32;
    R16(0x601C) = 16; R16(0x601E) = 4;
    draw_floor(0);
    need = 1;
    R32(0x6040) = CIEL0_ADDR; R32(0x6044) = CIEL1_ADDR;
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
    R32(0x6FCC) = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (need) image();
    }
}

/* ---------------------------------------------------------------- CODE CHAUD EN RAM (f_ramc, 0x4100) */
#pragma section code f_ramc
void __interrupt vblank(void)
{
    son_vblank_r();
    R8(0x6F) = 0x4E;
    ++frame;
    dma2_arm();                                        /* avant la ligne 198 : l'entree 0 y tombe */
    if (ready) {
        front ^= 1;
        R32(0x60C0) = front ? SET_B * 65537UL + 0x10000UL : SET_A * 65537UL + 0x10000UL;       /* deux cases : tuiles n et n + 1 */
        ((void (*)(void))(RAM_REPERE + (u16)((u32)carte_sol - (u32)repere)))();
        R16(0x8286) = made_niv < NIV || (made_niv - NIV) % 3 == 0 ? FROID : NUIT;
        R8(0x8034) = (u8)(48 + (((s16)(s8)made_a * 5) >> 1));      /* horizon : 160 points pour 64 crans, VESPER droit devant au cap 0 */
        R32(0x6020) = (u32)SHO(made_ob); R32(0x6024) = 0x8800UL; R16(0x6028) = NSPR * 2; vcopy();
        R32(0x6020) = (u32)SHPAL(made_ob); R32(0x6024) = 0x8C00UL; R16(0x6028) = NSPR / 2; vcopy();
        {   /* couleurs du ciel et du sol pour l'image suivante */
            u16 n;
            n = made_niv;
            R32(0x6040) = CIEL0_ADDR + n * 256; R32(0x6044) = CIEL1_ADDR + n * 304;
        }
        {   /* miroir : argent au repos, or des l'annonce */
            const u16 __far *mp;
            mp = MIR_PAL + (mir_or ? 4 : 0);
            R16(0x822A) = mp[1]; R16(0x822C) = mp[2]; R16(0x822E) = mp[3];
        }
        ready = 0; ++shown;
        need = 1;
    } else if (busy) ++late;
    m_isr = vpos();
}

void camera(void)
{
    s16 c, s;
    c = cs(ka >> 8); s = sn(ka >> 8);
    cam_x = (u16)(wx - ((CAMD * c) >> 4)); cam_y = (u16)(wy - ((CAMD * s) >> 4));
    cam_u = (u16)((wx << 4) + wfx - CAMD * c); cam_v = (u16)((wy << 4) + wfy - CAMD * s);
    /* carte lointaine : meme point, a l'echelle 1/2 (periode 128) */
    cam_uf = (u16)((cam_u >> 1) + 0x4000); cam_vf = (u16)((cam_v >> 1) + 0x4000);
    m7a = ka >> 8;
}

static void draw_floor(u16 set)
{
    R16(0x6000) = cam_u; R16(0x6002) = cam_v; R16(0x603C) = (u16)((cam_u >> 2) + 0x2000); R16(0x603E) = (u16)((cam_v >> 2) + 0x2000); R16(0x6038) = cam_uf; R16(0x603A) = cam_vf;
    R32(0x6004) = set ? 0xA000UL + SET_B * 16 : 0xA000UL + SET_A * 16;
    R32(0x600C) = ROWS_ADDR + ((u32)m7a << 8);
    ((void (*)(void))RAM_M7)();
}

static void cartes(void)
{
    u16 g;
    R32(0x602C) = FOND_ADDR; R32(0x6008) = PRES_ADDR + ((u32)carte << 16); R32(0x6030) = R32(0x6018) = LOIN_ADDR + ((u32)carte << 16);
    for (g = 0; g < 20; ++g) R8(RAM_M7 + m7_choix[g]) = (u8)(carte ? 0x31 : 0x30);      /* 8x2 : set 7,a (B) ou res 7,a (A) */
}

/* une image : le sol dans le jeu cache, puis le jeu */
static void image(void)
{
    u16 f0;
    need = 0; busy = 1;
    f0 = frame;
    m_t0 = vpos();
    draw_floor((u16)(front ^ 1));
    made_a = m7a; made_u = cam_u; made_v = cam_v; made_uf = cam_uf; made_vf = cam_vf; made_ug = R16(0x603C); made_vg = R16(0x603E);
    made_ob = cur; made_niv = eclair ? (u16)(NIV + (niv_c >> 2) * 3 + (eclair < 3 ? eclair - 1 : eclair > 6 ? 8 - eclair : 2)) : niv_c;
    m_end = (u16)(frame == f0 ? vpos() : 199 + vpos());
    ready = 1;
    cur ^= 1;
    step(); camera(); place_objects();
    hud();
    m_game = (u16)(frame == f0 ? vpos() : 199 + vpos());
    ++mes_n;
    busy = 0;
}

/* point du trajet le plus proche, dans une petite fenetre vers l'avant */
void suit_trajet(void)
{
    u16 k, j, best, d, bd;
    s16 dx, dy;
    best = pidx; bd = 0xFFFF; j = (u16)(pidx - 1);
    for (k = 0; k < 4; ++k, ++j) {
        dx = (s16)(wx - PX[j]) >> 4; dy = (s16)(wy - PY[j]) >> 4;
        d = (u16)(dx * dx + dy * dy);
        if (d < bd) { bd = d; best = j; }
    }
    pidx = best;
    {   /* ecart de cote : positif a droite */
        u16 h;
        h = PA[best];
        dx = (s16)(wx - PX[best]) >> 2; dy = (s16)(wy - PY[best]) >> 2;
        lat = (s16)(((s32)dy * cs(h) - (s32)dx * sn(h)) >> 10);
    }
}

void step(void)
{
    u16 t;
    s16 c, s, d, da;
    keys = R8(0x6F82); press = (u16)(keys & ~prev); prev = keys;
    if (state == ST_PAUSE) {
        if (press & K_OPT) { state = ST_PLAY; pause_k = 20; }
        if (press & K_B) { state = ST_DYING; st_t = 0; relais_vu = 99; }
        return;
    }
    ++st_t; ++steps;
    if (state == ST_OPEN) { if (st_t > 20) { state = ST_PLAY; st_t = 0; regle(); } return; }
    if (state != ST_PLAY) return;
    if (press & K_OPT) { state = ST_PAUSE; pause_k = 0; return; }
    ++NAD.temps;
    /* ---- vitesse : le sol sous le vaisseau (1 octet = code x 5) */
    c = (s16)((wy & 0xFF0) << 4 | ((wx >> 4) & 255));             /* texel sous le vaisseau, y puis x */
    t = *(const u8 __far *)((PRES_ADDR + ((u32)carte << 16)) + (u16)c);
    a_ombre = (u16)(*(const u8 __far *)(ABRI_ADDR + (carte ? 8192U : 0) + ((u16)c >> 3)) & (1 << (c & 7)));
    d = keys & K_B ? VMIN : keys & K_A ? VMAX : VCROIS;
    if (press & K_A && !(keys & K_B)) bruit(SFX_ACCEL, 1); else if (press & K_B) bruit(SFX_FREIN, 1);
    if (turbo) { --turbo; if (!(keys & K_B)) d = VPLAQ; }
    if (spd < d) spd += turbo ? 12 : 4; else if (spd > d) spd -= keys & K_B ? 7 : 2;
    if (t == 15 && !a_ombre) { if (!turbo) bruit(SFX_PLAQUE, 3); turbo = 24; }
    else if (t == 0 && !a_ombre && !turbo) { if (spd > 150) spd -= 22; if (!touche) bruit(SFX_FISSURE, 1); touche = 6; }
    if (touche) --touche;
    if (bump) --bump;
    /* ---- cap : borne a 45 degres de part et d'autre du trajet ; mains libres, il y revient doucement */
    steer = (s16)((keys & K_LEFT) ? -1 : (keys & K_RIGHT) ? 1 : 0);
    da = (s16)(ka - ((u16)PA[pidx] << 8));
    if (steer) ka = (u16)(ka + (steer > 0 ? 0x130 : -0x130));
    else if (da > 0x100) ka -= 0x80; else if (da < -0x100) ka += 0x80;
    if (da > 0x2000) ka -= 0x180; else if (da < -0x2000) ka += 0x180;
    if (lat > 80 && da > -0x400) ka -= 0x200; else if (lat < -80 && da < 0x400) ka += 0x200;
    if ((steps & 3) == 0) { if (pose_f < steer * 2) ++pose_f; else if (pose_f > steer * 2) --pose_f; }
    /* ---- avance : 1/256 texel -> 1/16 + reste */
    c = cs(ka >> 8); s = sn(ka >> 8);
    d = (s16)(((s32)c * spd >> 8) + (s16)wfx); wfx = (u16)(d & 15); wx = (u16)(wx + (d >> 4));
    d = (s16)(((s32)s * spd >> 8) + (s16)wfy); wfy = (u16)(d & 15); wy = (u16)(wy + (d >> 4));
    if (steps & 1) suit_trajet();                      /* 1,13 texel par image, 1 point = 4 texels : une image sur deux suffit */
    if (pidx >= NPT) { state = ST_EXIT; st_t = 0; return; }
    if (pidx >= (troncon ? PT_2 : PT_1) && troncon < 2) { ++troncon; NAD.relais = (u8)troncon; bruit(SFX_RELAIS, 5); eclair = 9; }
    if (eclair) { --eclair; if (eclair == 8) hz_px = 0;
        if (eclair == 5) { carte = (u16)(troncon != 1); cartes(); } }
    /* ---- l'aube : elle vise un ecart par troncon, ralentit si on souffre, accelere si on la distance */
    {
        s16 v;
        ecart = (s16)((s32)(((u32)pidx << 10) - aube) >> 8);
        v = (s16)(ecart - (troncon == 0 ? (pidx < PT_LECON ? ECART_1 : ECART_1B) : troncon == 1 ? ECART_2 : ecart_3));
        if (troncon) v <<= troncon == 1 ? 3 : 1;                     /* troncon 2 : elle colle a la vitesse du joueur, foncer ne suffit pas */
        v = (s16)(238 + v);
        if (v > 340) v = 340;
        if (v < 150) v = 150;
        if (repit) v = 60;
        aube += (u32)v;
        t = ecart >= 400 ? 0 : ecart <= 0 ? 31 : (u16)(31 - ((u16)ecart * 20 >> 8));
        niv = t;
        if ((steps & 3) == 0) { if (niv_c < niv) ++niv_c; else if (niv_c > niv) --niv_c; }
    }
    /* ---- miroirs : annonce (pointille) 47 images, tir 50, et ainsi de suite ; on contourne ou on freine */
    if (brule) --brule;
    if (RAYONS[ray] + 1 < pidx) { ++ray; ray_t = 0; }
    if (ray_t || pidx + RAY_LOIN >= RAYONS[ray]) {
        if (++ray_t > RAY_ANNONCE + RAY_TIR + RAY_REPOS) ray_t = 1;
        if (ray_t == 1) bruit(SFX_RAYON_ANNONCE, 5); else if (ray_t == RAY_ANNONCE + 1) bruit(SFX_RAYON_TIR, 6);
        else if (ray_t == RAY_ANNONCE + 20 && sfx_prio == 6) sfx_prio = 0;      /* l'attaque passe devant ; la tenue du rayon cede a tout */
    }
    mir_or = (u16)(ray_t && ray_t <= RAY_ANNONCE + RAY_TIR);
    R16(0x6058) = (u16)(!mir_or ? 2 : ray_t > RAY_ANNONCE);      /* 0 pointille, 1 tir, 2 repos : rien au sol */
    /* ---- exposition : trois cas distincts. Contact = vite ; lumiere rase (la limite chaude du sol a atteint la ligne du vaisseau) = lent ; ombre = descend */
    if (flash) --flash;
    if (repit) --repit;
    if (a_ombre && !vu_ombre) bruit(SFX_OMBRE, 2); else if (vu_ombre && !a_ombre) bruit(SFX_SORTIE, 1);
    vu_ombre = a_ombre;
    if (a_ombre || turbo) { t = turbo ? CH_PLAQUE : CH_OMBRE; expo = expo > t ? (u16)(expo - t) : 0; }
    else if (repit) ;
    else if (ecart <= 0) expo += CH_CONTACT;
    else if (niv_c >= NIV_CHAUD) expo += (u16)(3 + ((niv_c - NIV_CHAUD) * chf[troncon] >> 4));
    else if (expo > 3) expo -= 3;
    if (ecart <= 0 && !sfx_on) bruit(SFX_AUBE_TOUCHE, 4);
    if (expo >= EXPO_MAX) {
        expo = EXPO_MAX / 2; --NAD.coque; ++NAD.touches; flash = 4; repit = T_REPIT; bruit(SFX_BRULE, 8);
        if (!NAD.coque) { state = ST_DYING; st_t = 0; }
    }
    NAD.expo = (u8)(expo >> 6);
    if ((steps & 63) == 0) { NAD.expo_somme += expo >> 6; ++NAD.expo_n; }
}

void place_objects(void)
{
    s16 x, y;
    u16 so, t, f;
    const u8 __far *p;
    so = SHO(cur);
    while (OBJ[obj0].i + 1 < pidx) ++obj0;             /* depasse ; la derniere sentinelle ne l'est jamais */
    R16(0x6060) = cam_x; R16(0x6062) = cam_y; R16(0x6064) = (u16)cs(m7a); R16(0x6066) = (u16)sn(m7a);
    R32(0x6068) = OBJ_ADDR + (obj0 << 3); R16(0x606C) = NV; R32(0x6074) = (u32)(so + 24); R32(0x6078) = (u32)(SHPAL(cur) + 6);
    ((void (*)(void))RAM_REPERE)();
    if (R16(0x606E) & 2 && R16(0x6058) == 1 && !brule && state == ST_PLAY) { brule = 45; expo += ch_ray; flash = 4; if (expo > EXPO_MAX) expo = EXPO_MAX; }
    if (R16(0x606E) & 1 && !bump && state == ST_PLAY) { bump = 40; spd >>= 1; turbo = 0; bruit(SFX_CHOC, 7); }
    /* le vaisseau */
    f = (u16)(pose_f == 0 ? keys & K_B ? MARTINET_PLIE_FREIN : MARTINET_PLIE_DROIT : (pose_f == 1 || pose_f == -1) ? MARTINET_PLIE_INCLINE : MARTINET_PLIE_SERRE);
    t = (u16)(pose_f > 0);                              /* le dessin penche a gauche : retourne a droite */
    x = (s16)(68 + (bump & 2)); y = (s16)(128 + ((steps >> 4) & 1));
    if (state == ST_DYING && (st_t & 2)) y = OFF;
    p = NAVIRE + (t ? 96 : 0) + f * 24;
    R32(so) = *(const u32 __far *)p; R32(so + 4) = *(const u32 __far *)(p + 4); R32(so + 8) = *(const u32 __far *)(p + 8);
    R32(so + 12) = *(const u32 __far *)(p + 12); R32(so + 16) = *(const u32 __far *)(p + 16); R32(so + 20) = *(const u32 __far *)(p + 20);
    R8(so + 2) = (u8)(p[2] + x); R8(so + 3) = (u8)y;
}

/* ---------------------------------------------------------------- bandeau : une petite chose par image */
#define HT(t, p) ((u16)((u16)(t) | ((u16)(p) << 9)))
/* plan 2, rangees 7 a 10 : une demi-rangee par appel, la carte du troncon (VESPER grandit) */
static void horizon(void)
{
    u16 i, m;
    const u16 __far *p;
    volatile u16 *q;
    p = VH_CARTE[troncon] + hz_px * 16; q = (volatile u16 *)(0x9800 + 7 * 64 + hz_px * 32);
    for (i = 0; i < 16; ++i) { m = *p++; if (m) m += HZ0 - 1; *q++ = m; }
    ++hz_px;
}

#define BD_ECRIT(o, m) R16(0x9000 + (o)) = (m)
void hud(void)
{
    u16 i, n, v;
    if (hz_px < 8 && state == ST_PLAY && eclair != 5) { horizon(); return; }      /* relais : l'horizon change sous le passage froid, une demi-rangee par image */
    if (state == ST_OPEN || state == ST_EXIT || state == ST_DYING) {      /* rideau noir */
        n = state == ST_OPEN ? st_t * 4 : st_t > 20 ? 0 : 80 - st_t * 4;
        if (n > 76) n = 76;
        R8(0x8004) = (u8)(n ? 160 : 0); R8(0x8003) = (u8)(76 - n); R8(0x8005) = (u8)(n * 2);
        if (state != ST_OPEN && st_t > 24) NADIR_FIN(state == ST_EXIT ? RES_GAGNE : relais_vu == 99 ? RES_QUITTE : RES_PERDU);
        if (relais_vu == 99) ++st_t;
    }
    if (state == ST_PAUSE && pause_k < 14) {
        if (pause_k < 5) R16(0x9000 + (4 * 32 + 7 + pause_k) * 2) = HT(M_PAUSE[pause_k], 1);
        else R16(0x9000 + (6 * 32 + pause_k) * 2) = HT(M_QUIT[pause_k - 5], 1);
        ++pause_k; return;
    }
    if (state == ST_PLAY && pause_k >= 20) {
        if (pause_k < 34) { i = (u16)(pause_k - 20); R16(0x9000 + (i < 5 ? 4 * 32 + 7 + i : 6 * 32 + i) * 2) = 0; ++pause_k; return; }
        pause_k = 0;
    }
    if (state == ST_PLAY && steps & 1) return;         /* images impaires : suit_trajet ; paires : le bandeau */
    /* chaleur du vaisseau : une de ses 4 palettes, blanche pendant l'eclair */
    v = flash ? 4 : expo >> 6 > 80 ? 3 : expo >> 6 > 55 ? 2 : expo >> 6 > 30 ? 1 : 0;
    if (v != pal_px) {
        pal_px = v;
        for (i = 1; i < 4; ++i) R16(0x8200 + i * 2) = v == 4 ? 0xFFF : MARTINET_PAL[v * 4 + i];
    }
    if (NAD.coque != coque_px) {
        coque_px = NAD.coque;
        for (i = 0; i < 4; ++i) BD_ECRIT(i * 2, HT(BD0 + (i < NAD.coque ? BD_COQUE_PLEINE : BD_COQUE_VIDE), 1));
        for (i = 4; i < 10; ++i) BD_ECRIT(i * 2, HT(TILE0 + NTILES - 1, 1));
        BD_ECRIT(20, HT(BD0 + BD_SOLEIL, 1)); BD_ECRIT(38, HT(BD0 + BD_FIN, 2));
        return;
    }
    n = (u16)((u16)((expo >> 6) * 164) >> 8);
    if (n != bar_px) {
        bar_px = n;
        for (i = 0; i < 8; ++i) { v = n > 8 ? 8 : n; BD_ECRIT(22 + i * 2, HT(BD0 + BD_CASE_0 + v, i < 6 ? 1 : 2)); n = (u16)(n - v); }
    }
}
#pragma section code f_code
