/* L'HELIOSTAT - boss final (NADIR, sequence 5). Moteur issu des travaux R&D de Tixul (coeur redessine a chaque image, balles sur le Z80).
 * Plan 1 : bandeau (rangee 0, fixe) puis couronne et faisceau (rangees 8 a 25), defiles par le boss a partir de la ligne 8 (Timer1).
 * Plan 2 : etoiles, planete. Sprites : 0..15 coeur, 16..53 balles (42..53 = 2 debris en phases 2 et 3), 54..59 vaisseau, 60..63 tirs.
 * Le coeur est devant les balles : la lentille n'est jamais cachee.
 * RAM : 4000 variables ; 4380 code C chaud ; 6500 sprites, 6600 leurs palettes ; 6680, 6700 file d'ecritures video ; 6780 rz.asm ; 6900 ses parametres. */
#include "nadir.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "assets.h"
#include "z80img.h"
#include "son.h"
#pragma section code f_ramc
#include "son.inc"
#include "son_rapide.inc"
#pragma section code f_code
#include "bandeau.h"
#include "martinet.h"
#include "heliostat.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define RAM_RZ 0x6780UL
#define RAM_FIN 0x6500UL
#define SHO 0x6500
#define SHPAL 0x6600
#define QA ((volatile u16 *)0x6680)
#define QV ((volatile u16 *)0x6700)
#define TEX_ADDR (NADIR_BASE + 0x10000UL)
#define S_COEUR 0
#define S_BALLE 16
#define S_DEB 42
#define S_NAV 54
#define S_TIR 60
#define T_COEUR 432
#define ROW0 8                           /* la couronne : rangees 8 a 19 du plan 1 */
#define K_UP 1
#define K_DOWN 2
#define K_LEFT 4
#define K_RIGHT 8
#define K_A 0x10
#define K_B 0x20
#define K_OPT 0x40
#define PAL_S(n) (0x8200 + (n) * 8)
#define PAL_1(n) (0x8280 + (n) * 8)
#define PAL_2(n) (0x8300 + (n) * 8)
/* ---- reglages */
#define EXPO_MAX ((u16)6400)
#define CH_ABRI ((u16)20)
#define CH_REPOS ((u16)1)
#define T_ANNONCE 48                     /* comme dans le reste du jeu */
#define T_OUVERT 60
#define T_GARDE ((u16)3600)              /* une phase qui traine : les coups comptent double */
#define ZOOM ((u16)280)
#define DEB_Y 104

enum { ST_OPEN, ST_PLAY, ST_EXIT, ST_DYING, ST_PAUSE };
enum { B_ENTRE, B_FEU, B_GLISSE, B_ANNONCE, B_TIR, B_OUVERT, B_MORT };
enum { M_VIF, M_BRULANT, M_MORT, M_REFLET };

/* [facile, normal, difficile] */
static const u8 __far D_PV[3][3] = { { 42, 38, 34 }, { 48, 46, 42 }, { 54, 50, 46 } };       /* coups sur la lentille, par phase */
static const u8 __far D_CAD[3] = { 96, 76, 58 };        /* images entre deux eventails */
static const u16 __far D_BALLE[3] = { 1920, 1920, 2048 };   /* jauge : 30, 30, 32 points par balle */
static const u8 __far D_FAIS[3] = { 96, 96, 96 };       /* 1,5 point par image dans le faisceau */
static const u8 __far D_TIR[3] = { 120, 150, 170 };      /* duree du faisceau qui suit */
static const u16 __far TUE[2] = { 0x00A0, 0x0505 };      /* miroirs qui meurent a l'entree des phases 2 et 3 */
static const u8 __far ATN[17] = { 0,1,1,2,2,3,4,4,5,5,6,6,7,7,7,8,8 };

extern void rz_draw(void);
extern void rz_end(void);
extern void vcopy(void);
extern const u8 _RamcROM_START;
extern const u8 _RamcROM_END;
extern u8 _RamcRAM_START;

volatile u16 frame, oam_ready, rz_ready, rz_front, late, lat_x, lat_y, qn;
volatile u16 m_used, m_isr;
volatile u16 e_px, e_py, e_dans, e_feu;                  /* ce que montre l'ecran (banc) */
u16 state, st_t, steps, keys, prev, press, dif, phase, bo, bo_t, ph_t, pv;
u16 rz_ang, rz_z, vif, rf, rf_t, rf_arret, tir_t, feu_t, feu_n, dx_t;
s16 bx, by, px, py, cx, cy, lx, ly, sens, bal;             /* coin de la couronne, joueur, coeur, lentille */
s16 dbx[2], shx[4], shy[4];
u16 she[4], shi[4];                                      /* effet (images restantes), son dessin */
u16 fl[4], fa[4], vuln, f_on, dans, abri, coups, touches_b;           /* fin de chaque colonne du faisceau (rangee de couronne), 0 rien 1 pointille 2 feu */
u16 sous[16];                                            /* cases de la couronne sous le faisceau */
u16 expo, invul, flash, eclat, hits_vu, coque_px, bar_px, pal_px, pause_k, pause_c, quitte, ha_px;
s16 cligno_b;                                            /* inclinaison du vaisseau, -2 a 2 */
u8 mpv[12];
u8 zp_n, zp_astep, zp_tab, zp_ang, zp_ex, zp_ey, zp_px, zp_py, zp_clear, zp_en, zp_lim, zp_bord;
u8 rb0[256], rb1[256];
#define RB(b) ((b) ? rb1 : rb0)

void __interrupt vblank(void);
void __interrupt coupe(void);
void coeur(void);
void sprites(void);
void faisceau(void);
void step(void);
void boss(void);
void tirs(void);
void hud(void);
void peint(u16 k, u16 etat);
static void phase_debut(void);
static void bruit(u16 id, u16 pr);
#define sinv(a) ((s16)SIN[(u8)(a)])

/* pal : 4 couleurs ; directement en memoire video, hors jeu seulement */
static void debut(void)
{
    u16 i;
    dif = (u16)(NAD.difficulte > 2 ? 2 : NAD.difficulte);
    phase = NAD.relais < 3 ? NAD.relais : 0;
    vif = (u16)(0xFFF & ~(NAD.travail[0] | ((u16)NAD.travail[1] << 8)));
    for (i = 0; i < 12; ++i) mpv[i] = 3;
    for (i = 0; i < 4; ++i) { shy[i] = 200; fl[i] = 8; fa[i] = 0; }
    for (i = 0; i < 16; ++i) sous[i] = HC_CARTE[(8 + (i >> 2)) * 12 + 4 + (i & 3)];
    px = 80; py = 128; bx = 32; by = 12; bal = 0; rz_ang = 0; rz_z = 1600;
    dbx[0] = 24; dbx[1] = 116; coque_px = 99; bar_px = 99; pal_px = 99; ha_px = 99;
    for (i = 0; i < 12; ++i) peint(i, M_MORT);
    for (i = 0; i < qn; ++i) R16(QA[i]) = QV[i];
    qn = 0;
    phase_debut();
    state = ST_OPEN;
}

void main(void)
{
    u16 i, f0;
    {
        const u8 __far *s_; u8 *d_;
        s_ = (const u8 __far *)&_RamcROM_START; d_ = &_RamcRAM_START;
        while (s_ < (const u8 __far *)&_RamcROM_END) *d_++ = *s_++;
        if ((u32)d_ > RAM_FIN) for (;;) ;               /* code chaud trop gros : arret net (banc) */
        s_ = (const u8 __far *)rz_draw; f0 = (u16)((u32)rz_end - (u32)rz_draw);
        for (i = 0; i < f0; ++i) R8(RAM_RZ + i) = s_[i];
    }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 0; R8(0x8005) = 0; R8(0x8012) = 0; R16(0x83F0) = 0;
    for (i = 0; i < HC_NT * 8; ++i) R16(0xA010 + i * 2) = HC_TUILES[i];
    for (i = 0; i < HA_NT * 8; ++i) R16(0xA000 + T_ASTRE * 16 + i * 2) = HA_TUILES[i];
    for (i = 0; i < 104; ++i) R16(0xA000 + T_BD * 16 + i * 2) = BANDEAU_TUILES[i];
    for (i = 0; i < NFX * 8; ++i) R16(0xA000 + T_FX * 16 + i * 2) = FX_T[i];
    for (i = 0; i < 80; ++i) R16(0xA000 + T_LET * 16 + i * 2) = FONT[i];
    for (i = 0; i < NSPT * 8; ++i) R16(0xA000 + T_SPR * 16 + i * 2) = SPR_T[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 144; ++i) R16(0x9000 + ((ROW0 + i / 12) * 32 + i % 12) * 2) = HC_CARTE[i];
    for (i = 0; i < 300; ++i) R16(0x9800 + (i / 20 * 32 + i % 20) * 2) = CIEL[i] ? CIEL[i] | (1 << 9) : 0;
    for (i = 0; i < 80; ++i) R16(0x9800 + ((15 + i / 20) * 32 + i % 20) * 2) = HA_CARTE[i] ? HA_CARTE[i] + T_ASTRE - 1 : 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < 20; ++i) R16(PAL_1(0) + i * 2) = HC_PAL[i];
    for (i = 0; i < 4; ++i) { R16(PAL_1(5) + i * 2) = BANDEAU_PAL_FROIDE[i]; R16(PAL_1(6) + i * 2) = BANDEAU_PAL_CHAUDE[i]; R16(PAL_1(7) + i * 2) = FPAL[i]; }
    R16(PAL_2(1) + 2) = 0xCA9; R16(PAL_2(1) + 4) = 0x633; R16(PAL_2(1) + 6) = 0xFFB;      /* 3 : lettres */
    for (i = 0; i < 12; ++i) R16(PAL_S(1) + i * 2) = SPAL[i];
    for (i = 0; i < 64; ++i) { R16(SHO + i * 4) = 0; R16(SHO + 2 + i * 4) = 0; R8(SHPAL + i) = (u8)(i < S_BALLE ? 4 : i < S_NAV ? 1 : i < S_TIR ? 0 : 2); }
    for (i = 0; i < 16; ++i) { R8(SHO + (S_COEUR + i) * 4) = (u8)(T_COEUR + i); R8(SHO + 1 + (S_COEUR + i) * 4) = (u8)(0x18 | ((T_COEUR + i) >> 8)); }
    R16(0x83E0) = 0x300; R8(0x8118) = 0x80; R8(0x8030) = 0;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    son_init(Z80_IMAGE, Z80_IMAGE_LEN);                /* AVANT toute ecriture en RAM du Z80 */
    for (i = 0; i < NB; ++i) {
        R8(Z_BUF0 + i * 4) = (u8)T_SPR; R8(Z_BUF0 + i * 4 + 1) = (u8)(0x18 | (T_SPR >> 8));
        R8(Z_BUF1 + i * 4) = (u8)T_SPR; R8(Z_BUF1 + i * 4 + 1) = (u8)(0x18 | (T_SPR >> 8));
    }
    R8(Z_PER) = 1; R8(Z_TABH) = 5; R8(Z_NLIM) = NB; R8(Z_ENABLE) = 1;
    if (!(NAD.options & 1)) son_musique(SONG_HELIOSTAT, SONG_HELIOSTAT_LEN, SONG_HELIOSTAT_LOOP);
    debut();
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 9;
    R32(0x6FCC) = (u32)vblank; R32(0x6FD8) = (u32)coupe;
    R8(0x8000) = 0xC0; R8(0x20) = 0x81;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    for (;;) {
        f0 = frame;
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
        step();
        faisceau();
        sprites();
        hud();
        coeur();
        rz_ready = 1; oam_ready = 1;
        i = R8(0x8009);
        if (frame != f0) { ++late; m_used = 199; } else m_used = (u16)(i >= 152 ? i - 152 : i + 47);
        while (frame == f0) ;
    }
}

/* debut de phase : ce qui meurt, les couleurs ; le reste se fait pendant B_ENTRE */
static void phase_debut(void)
{
    u16 i;
    pv = D_PV[dif][phase]; ph_t = 0; bo = B_ENTRE; bo_t = 0; feu_t = 0; feu_n = 0; rf = 0; rf_arret = 0; rf_t = 0;
    zp_clear = 1; zp_lim = (u8)(phase ? S_DEB - S_BALLE : NB);
    for (i = S_DEB; i < S_NAV; ++i) R8(SHPAL + i) = (u8)(phase ? 3 : 1);
}

/* ---------------------------------------------------------------- CODE CHAUD EN RAM */
#pragma section code f_ramc
static void bruit(u16 id, u16 pr) { if (!(NAD.options & 2)) son_sfx(id, pr); }

void __interrupt coupe(void)
{
    R8(0x8032) = (u8)lat_x; R8(0x8033) = (u8)lat_y;
}

void __interrupt vblank(void)
{
    u16 i;
    R8(Z_EX) = zp_ex; R8(Z_EY) = zp_ey; R8(Z_PX) = zp_px; R8(Z_PY) = zp_py; R8(Z_NLIM) = zp_lim;
    if (zp_n) { R8(Z_ASTEP) = zp_astep; R8(Z_TABH) = zp_tab; R8(Z_AIMANG) = zp_ang; R8(Z_AIMREQ) = 1; R8(Z_BORD) = zp_bord; }
    R8(Z_NSPAWN) = zp_n; zp_n = 0;
    if (zp_clear) { R8(Z_CLEAR) = 1; zp_clear = 0; }
    R8(Z_ENABLE) = zp_en;
    son_vblank_r();
    R8(0x6F) = 0x4E;
    ++frame;
    R8(0x20) = 0x81; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x23) = 9; R8(0x73) = 0x50; R8(0x20) = 0x83;
    if (oam_ready) {
        i = (u16)(state == ST_PAUSE ? 0 : zp_lim);             /* en pause : balles cachees (elles sont figees dans le Z80) */
        R32(0x6920) = SHO; R32(0x6924) = 0x8800; R16(0x6928) = S_BALLE * 2; vcopy();
        if (i) { R32(0x6920) = R8(Z_READY) ? (u32)Z_BUF1 : (u32)Z_BUF0; R32(0x6924) = 0x8800 + S_BALLE * 4; R16(0x6928) = i * 2; vcopy(); }
        i += S_BALLE;
        R32(0x6920) = SHO + i * 4; R32(0x6924) = 0x8800 + i * 4; R16(0x6928) = (64 - i) * 2; vcopy();
        R32(0x6920) = SHPAL; R32(0x6924) = 0x8C00; R16(0x6928) = 32; vcopy();
        lat_x = (u16)-bx; lat_y = (u16)(ROW0 * 8 - by);
        for (i = 0; i < qn; ++i) R16(QA[i]) = QV[i];
        qn = 0; oam_ready = 0;
        e_px = (u16)px; e_py = (u16)py; e_dans = dans; e_feu = f_on;
    }
    if (rz_ready) {
        rz_front ^= 1; rz_ready = 0;
        R32(0x6920) = (u32)RB(rz_front); R32(0x6924) = 0xA000UL + T_COEUR * 16; R16(0x6928) = 128; vcopy();
    }
    i = R8(0x8009); m_isr = (u16)(i >= 152 ? i - 152 : i + 47);
}

static void ecrit(u16 a, u16 v) { if (qn < 64) { QA[qn] = a; QV[qn] = v; ++qn; } }

void coeur(void)
{
    s16 c, s;
    c = (s16)(((s32)sinv((rz_ang >> 8) + 64) * (s32)rz_z) >> 8);
    s = (s16)(((s32)sinv(rz_ang >> 8) * (s32)rz_z) >> 8);
    R16(0x6900) = (u16)(128 * 256 + 128 - 16 * c + 16 * s); R16(0x6902) = (u16)(128 * 256 + 128 - 16 * s - 16 * c);
    R16(0x6904) = (u16)c; R16(0x6906) = (u16)s; R16(0x6908) = (u16)(-s); R16(0x690A) = (u16)c;
    R32(0x690C) = (u32)RB(rz_front ^ 1); R32(0x6910) = TEX_ADDR;
    ((void (*)(void))RAM_RZ)();
}

/* angle (0..63, y vers le bas) de (x0, y0) vers le joueur */
static u16 vise(s16 x0, s16 y0)
{
    s16 dx, dy;
    u16 ax, ay, k;
    dx = (s16)(px - x0); dy = (s16)(py - y0);
    ax = (u16)(dx < 0 ? -dx : dx); ay = (u16)(dy < 0 ? -dy : dy);
    if (!ax && !ay) return 16;
    if (ax >= ay) k = ATN[ay * 16U / ax]; else k = (u16)(16 - ATN[ax * 16U / ay]);
    if (dx >= 0) return dy >= 0 ? k : (u16)((64 - k) & 63);
    return dy >= 0 ? (u16)(32 - k) : (u16)(32 + k);
}

/* bord : les balles naissent au bord du coeur (18 points), pas au centre */
static void feu(s16 x, s16 y, u16 n, u16 ang, u16 pas, u16 vit, u16 bord)
{
    zp_bord = (u8)bord;
    zp_ex = (u8)(x - 4); zp_ey = (u8)(y - 4); zp_n = (u8)n; zp_ang = (u8)(ang & 63); zp_astep = (u8)pas; zp_tab = (u8)(4 + vit);
}

/* un miroir change d'etat : ses cases ; celles que couvre le faisceau attendent dans sous[] */
void peint(u16 k, u16 etat)
{
    u16 i, r, c, v;
    for (i = HC_DEBUT[k]; i < HC_DEBUT[k + 1]; ++i) {
        v = HC_CASE[i]; r = v >> 8; c = v & 255;
        v = etat == M_MORT ? HC_MORT[i] : (u16)(HC_VIF[i] + (etat == M_BRULANT ? 0x0200 : etat == M_REFLET ? 0x0600 : 0));
        if (r >= 8 && c >= 4 && c < 8) { sous[(r - 8) * 4 + c - 4] = v; if (r < fl[c - 4]) continue; }
        ecrit((u16)(0x9000 + ((ROW0 + r) * 32 + c) * 2), v);
    }
}
#define ETAT_VIF (phase == 2 ? M_BRULANT : M_VIF)

static void casse(u16 k)
{
    vif &= (u16)~(1 << k); mpv[k] = 0;
    NAD.travail[0] = (u8)~vif; NAD.travail[1] = (u8)(~vif >> 8 & 15);
    peint(k, M_MORT); bruit(SFX_BRISE, 4);
}

/* le reflet saute les miroirs morts ; plus de miroir vif : coupe */
static void reflet(void)
{
    u16 n;
    if (vif & (1 << rf)) peint(rf, ETAT_VIF);
    for (n = 0; n < 12; ++n) {
        rf = sens > 0 ? (rf == 11 ? 0 : rf + 1) : (rf ? rf - 1 : 11);
        if (vif & (1 << rf)) { peint(rf, M_REFLET); return; }
    }
}

static void lentille_en_bas(u16 v)                    /* la rotation continue dans son sens et s'arrete, lentille en bas */
{
    u16 a;
    a = (u16)(sens > 0 ? 0 - rz_ang : rz_ang);
    if (a <= v) rz_ang = 0; else rz_ang += sens > 0 ? v : (u16)-v;
}

static const u16 __far ROT[3] = { 0x0140, 0x0200, 0x0480 };

void boss(void)
{
    u16 v, k;
    s16 d;
    ++bo_t; ++ph_t;
    v = ROT[phase];
    sens = (s16)(phase == 2 ? -1 : 1);
    zp_en = (u8)(bo == B_MORT ? 1 : invul ? 1 : 2);
    if (bo == B_ENTRE) {
        rz_ang += sens > 0 ? 0x500 : (u16)-0x500;
        if (phase == 0) { if ((bo_t & 3) == 0 && bo_t <= 48) { k = (u16)((bo_t >> 2) - 1); if (vif & (1 << k)) peint(k, M_VIF); } }
        else if ((bo_t & 3) == 0 && bo_t <= 48) {
            k = (u16)((bo_t >> 2) - 1);
            if (vif & (1 << k)) { if ((TUE[phase - 1] | (phase == 2 ? TUE[0] : 0)) & (1 << k)) casse(k); else peint(k, ETAT_VIF); }
        }
        if (bo_t > 60) { bo = B_FEU; bo_t = 0; feu_t = 40; }
    } else if (bo == B_FEU) {
        rz_ang += sens > 0 ? v : (u16)-v;
        if (rf_arret) {                                /* le reflet s'est arrete : c'est ce miroir qui tire */
            if (--rf_arret == 0) {
                if (vif & (1 << rf)) { d = (s16)(cx + (s16)MIR_X[rf]); k = (u16)(cy + (s16)MIR_Y[rf]); } else { d = cx; k = (u16)cy; }
                rf_t = (u16)(d == cx);
                if (phase == 2) feu(d, (s16)k, 3, (u16)(vise(d, (s16)k) - 3), 3, (u16)(dif == 2 ? 3 : 2), rf_t); else feu(d, (s16)k, 5, (u16)(vise(d, (s16)k) - 4), 2, (u16)(dif == 2 ? 2 : 1), rf_t);
                ++feu_n;
            }
        } else {
            if (++rf_t >= (phase == 2 ? 3 : phase ? 5 : 7)) { rf_t = 0; reflet(); }
            if (++feu_t >= (u16)(phase == 2 ? D_CAD[dif] >> 1 : D_CAD[dif])) { feu_t = 0; rf_arret = 30; }
            else if (feu_t == (u16)(D_CAD[dif] >> 1) && phase < 2) feu(cx, cy, 8, (u16)(steps & 7), 8, 0, 1);
        }
        if (phase && feu_n >= (phase == 2 ? 4 : 3)) { bo = B_GLISSE; bo_t = 0; feu_n = 0; }
    } else if (bo == B_GLISSE) {
        lentille_en_bas((u16)(v + 0x200));
        if (bo_t > 24 && rz_ang == 0 && (phase == 2 ? (bx <= -36 || bx >= 100) : bo_t > 50 || (bx + 48 - px < 3 && px - bx - 48 < 3)))
            { bo = B_ANNONCE; bo_t = 0; f_on = 1; dx_t = (u16)(bx < 32); bruit(SFX_FAISCEAU_ANNONCE, 5); }
    } else if (bo == B_ANNONCE) {
        if (bo_t >= T_ANNONCE) { bo = B_TIR; bo_t = 0; f_on = 2; bruit(SFX_FAISCEAU, 6); }
    } else if (bo == B_TIR) {
        if (!sfx_on) bruit(SFX_FAISCEAU_TENUE, 1);
        if (phase == 2 ? (dx_t ? bx >= 100 : bx <= -36) : bo_t >= D_TIR[dif]) { bo = B_OUVERT; bo_t = 0; f_on = 0; if (sfx_prio == 1) sfx_prio = 0; }
    } else if (bo == B_OUVERT) {
        if (bo_t >= T_OUVERT) { bo = B_FEU; bo_t = 0; feu_t = 30; }
    } else {                                           /* il meurt : il s'emballe, retrecit, les miroirs s'eteignent */
        rz_ang += sens > 0 ? 0x900 : (u16)-0x900;
        if (rz_z < 3000) rz_z += 14;
        if ((bo_t & 7) == 0) for (k = 0; k < 12; ++k) if (vif & (1 << k)) { vif &= (u16)~(1 << k); peint(k, M_MORT); break; }
        if (bo_t % 5 == 0 && bo_t < 130) {             /* eclats en chaine, de miroir en miroir */
            k = (u16)((bo_t / 5) & 3); d = (s16)(bo_t * 7 % 12);
            shx[k] = (s16)(cx - 4 + ((s16)MIR_X[d] * (s16)(1 + (k & 1)) >> 1)); shy[k] = (s16)(cy - 4 + ((s16)MIR_Y[d] * (s16)(1 + (k & 1)) >> 1));
            shi[k] = T_SPR + 1; she[k] = 14; if (k == 0) eclat = 3;
        }
        if (bo_t > 150) { state = ST_EXIT; st_t = 0; }
    }
    /* zoom : naissance, puis repos ; en phase 3 il bat */
    if (bo != B_MORT) {
        k = (u16)(phase == 2 ? 300 + ((sinv(steps << 2) * 44) >> 8) : ZOOM);
        if (rz_z > k + 12) rz_z -= rz_z > 700 ? 40 : 12; else rz_z = k;
    }
    /* place : il se balance ; il vient au-dessus du joueur ; il balaie */
    if (bo == B_GLISSE) d = (s16)(phase == 2 ? (px > 80 ? 104 : -40) : px - 48);
    else if (bo == B_TIR) d = (s16)(phase == 2 ? (dx_t ? 104 : -40) : px - 48);
    else if (bo == B_ANNONCE || bo == B_OUVERT) d = bx;
    else d = (s16)(32 + ((sinv(bal) * 26) >> 8));
    if ((steps & 1) && bo <= B_FEU) ++bal;
    if (bo == B_GLISSE) k = 3; else if (bo == B_TIR) k = (u16)(phase == 2 ? 1 + (steps & 1 & (dif > 0)) : 1); else k = 2;
    if (d > bx) { bx += (s16)k; if (bx > d) bx = d; } else if (d < bx) { bx -= (s16)k; if (bx < d) bx = d; }
    if (bx < -40) bx = -40;
    if (bx > 104) bx = 104;
    by = (s16)(12 + ((sinv(steps) * 3) >> 8));
    cx = (s16)(bx + 48); cy = (s16)(by + 48);
    d = (s16)(rz_z < 512 ? 2560U / rz_z : 0);
    lx = (s16)(cx + ((sinv(rz_ang >> 8) * d) >> 8)); ly = (s16)(cy + ((sinv((rz_ang >> 8) + 64) * d) >> 8));
    vuln = (u16)(ly >= cy && bo != B_TIR && bo != B_ENTRE && bo != B_MORT);
}

static void gagne_coup(void)
{

    if (pv) --pv;
    if (ph_t > T_GARDE && pv) --pv;
    eclat = 3; ++coups; bruit(SFX_LENTILLE, 2);
    if (!pv) {
        if (f_on) f_on = 0;
        zp_clear = 1; rf_arret = 0;
        if (phase == 2) { bo = B_MORT; bo_t = 0; bruit(SFX_DESTRUCTION, 7); }
        else { ++phase; NAD.relais = (u8)phase; phase_debut(); bruit(SFX_PHASE, 5); }
    }
}

void tirs(void)
{
    u16 i, k, m;
    s16 x, y, d;
    if (tir_t) --tir_t;
    if ((keys & K_A) && !tir_t && bo != B_MORT) for (i = 0; i < 4; ++i) if (shy[i] == 200 && !she[i]) {
        shx[i] = (s16)(px - 4); shy[i] = (s16)(py - 14); shi[i] = T_SPR + 8; tir_t = 7; bruit(SFX_TIR, 0); break;
    }
    for (i = 0; i < 4; ++i) {
        if (she[i]) { if (--she[i] == 0) shy[i] = 200; continue; }
        if (shy[i] == 200) continue;
        shy[i] -= 6;
        if (shy[i] < 8) { shy[i] = 200; continue; }
        x = (s16)(shx[i] + 4); y = (s16)(shy[i] + 2);
        /* un debris arrete aussi les tirs */
        if (phase && y > DEB_Y + 1 && y < DEB_Y + 13) for (k = 0; k < 2; ++k) if (x > dbx[k] + 1 && x < dbx[k] + 23) { she[i] = 6; shi[i] = T_RIC; }
        if (she[i]) continue;
        d = (s16)(x - cx);
        if (d < -48 || d > 48 || y > cy + 50) continue;
        if (d > -15 && d < 15 && y < cy + 13 && y > cy - 14 && bo != B_MORT) {
            she[i] = 6; shi[i] = T_RIC;
            if (vuln && x - lx <= 5 && lx - x <= 5) { shi[i] = T_SPR + 1; gagne_coup(); }
            else bruit(SFX_BLINDAGE, 1);
            continue;
        }
        if ((steps ^ i) & 1) continue;                 /* les miroirs : un tir sur deux par image (12 points de course, 15 de miroir) */
        for (k = 0, m = vif; m; ++k, m >>= 1) if (m & 1) {
            d = (s16)(x - cx - (s16)MIR_X[k]);
            if (d < -7 || d > 7) continue;
            d = (s16)(y - cy - (s16)MIR_Y[k]);
            if (d < -7 || d > 7) continue;
            she[i] = 6; shi[i] = T_RIC;
            if (bo != B_ENTRE && bo != B_MORT && --mpv[k] == 0) casse(k); else bruit(SFX_BLINDAGE, 1);
            break;
        }
    }
}

void step(void)
{
    u16 t;
    keys = R8(0x6F82); press = (u16)(keys & ~prev); prev = keys;
    if (state == ST_PAUSE) {
        if (press & K_OPT) { state = ST_PLAY; pause_k = 20; }
        if (press & K_B) { state = ST_DYING; st_t = 0; quitte = 1; }
        return;
    }
    ++st_t; ++steps;
    if (state == ST_OPEN) { cx = (s16)(bx + 48); cy = (s16)(by + 48); lx = cx; ly = cy; if (st_t > 20) { state = ST_PLAY; st_t = 0; } return; }
    if (state != ST_PLAY) return;
    if (press & K_OPT) { state = ST_PAUSE; zp_en = 3; if (!pause_k) pause_c = px >= 80 ? 0 : 11; pause_k = 0; return;   /* lettres du cote oppose au vaisseau */ }
    ++NAD.temps;
    t = keys & K_B ? 1 : 2;
    if (keys & K_LEFT && px > 12) px -= t; else if (keys & K_RIGHT && px < 148) px += t;
    if (keys & K_UP && py > 92) py -= t; else if (keys & K_DOWN && py < 138) py += t;
    if (phase && steps % 3 == 0) for (t = 0; t < 2; ++t) if (++dbx[t] >= 160) dbx[t] = -24;
    boss();
    if (state != ST_PLAY) return;
    tirs();
    zp_px = (u8)(px - 4); zp_py = (u8)(py - 4);
    /* ---- exposition */
    if (flash) --flash;
    if (invul) --invul;
    t = R8(Z_HITS);
    if ((u8)(t - hits_vu)) { hits_vu = t; if (!invul && bo != B_MORT) { ++touches_b; expo += D_BALLE[dif]; invul = 45; flash = 4; bruit(SFX_TOUCHE, 7); } }
    if (dans && !invul) { expo += D_FAIS[dif]; if ((steps & 7) == 0) flash = 3; }
    else if (abri) expo = expo > CH_ABRI ? (u16)(expo - CH_ABRI) : 0;
    else if (expo > CH_REPOS) expo -= CH_REPOS;
    if (expo >= EXPO_MAX) {
        expo = EXPO_MAX / 2; --NAD.coque; ++NAD.touches; flash = 6; invul = 60; bruit(SFX_TOUCHE, 7);
        if (!NAD.coque) { state = ST_DYING; st_t = 0; }
    }
    NAD.expo = (u8)(expo >> 6);
    if ((steps & 63) == 0) { NAD.expo_somme += expo >> 6; ++NAD.expo_n; }
}

/* 4 colonnes sous le coeur (cases 4 a 7 de la couronne, a partir de sa rangee 8) ; un debris coupe celles qu'il couvre.
 * Ce qui brule est lu dans fl[] : exactement ce qui est peint. */
void faisceau(void)
{
    u16 c, r, fin, i, a, v, et, lo, tard;
    s16 x;
    dans = 0; abri = 0;
    if (state == ST_PAUSE) return;
    if (!f_on && !fa[0] && !fa[1]) return;
    /* le feu s'allume et s'eteint au centre, puis aux bords l'image suivante : ecritures etalees sur deux images */
    tard = (u16)(f_on != 1 && fa[1] != f_on);
    for (c = 0; c < 4; ++c) {
        et = tard && (c == 0 || c == 3) ? fa[c] : f_on;
        if (!et && !fa[c]) continue;
        x = (s16)(bx + 32 + c * 8); fin = 8;
        if (et) {
            fin = 18;
            if (phase) for (i = 0; i < 2; ++i) if (dbx[i] <= x + 4 && dbx[i] + 24 > x + 4) fin = (u16)((DEB_Y + 8 - by) >> 3);
        }
        if (et == 2 && px >= x && px < x + 8) { if (py < by + (s16)fin * 8) dans = 1; else abri = 1; }
        v = (u16)((et == 1 ? T_FX + 2 : c == 0 ? T_FX : c == 3 ? T_FX | 0x8000 : T_FX + 1) | (7 << 9));
        if (et == 1 && (c == 1 || c == 2)) fin = 8;                            /* annonce : un pointille a chaque bord */
        lo = fl[c]; r = et && et != fa[c] ? 8 : lo;
        a = (u16)(0x9000 + ((ROW0 + r) * 32 + 4 + c) * 2);
        for (; r < fin; ++r) { ecrit(a, v); a += 64; }
        a = (u16)(0x9000 + ((ROW0 + fin) * 32 + 4 + c) * 2);
        for (r = fin; r < lo; ++r) { ecrit(a, r < 12 ? sous[(r - 8) * 4 + c] : 0); a += 64; }
        fl[c] = fin; fa[c] = et;
    }
}

static void bloc(u16 s, u16 tl, s16 x, s16 y, u16 n, u16 w)
{
    u8 *o;
    u16 i, c;
    o = (u8 *)(SHO + s * 4); c = 0;
    for (i = 0; i < n; ++i) {
        o[0] = (u8)tl; o[1] = (u8)(0x18 | (tl >> 8)); o[2] = (u8)(x + c); o[3] = (u8)y;
        ++tl; o += 4; c += 8;
        if (c == w) { c = 0; y += 8; }
    }
}

void sprites(void)
{
    u16 i, f;
    u8 *o;
    if ((steps & 3) == 0) { s16 v; v = (s16)(keys & K_LEFT ? -2 : keys & K_RIGHT ? 2 : 0); if ((s16)pause_k == 0) { if (cligno_b < v) ++cligno_b; else if (cligno_b > v) --cligno_b; } }
    i = (u16)(cligno_b < 0 ? -cligno_b : cligno_b);
    f = (u16)(i * 3 + (keys & K_UP ? 2 : keys & K_DOWN ? 1 : 0));
    f = (u16)(T_SPR + 9 + f * 6);
    bloc(S_NAV, f, (s16)(px - 12), (s16)(state == ST_DYING && st_t & 2 ? 200 : py - 8), 6, 24);
    if (cligno_b > 0) {                                /* penche a droite : le dessin retourne */
        o = (u8 *)(SHO + S_NAV * 4);
        for (i = 0; i < 6; ++i) { o[1] |= 0x80; o[2] = (u8)(px + 4 - (i % 3) * 8); o += 4; }
    }
    for (i = 0; i < 4; ++i) bloc(S_TIR + i, shi[i], shx[i], shy[i], 1, 8);
    if (phase) { bloc(S_DEB, T_SPR + 2, dbx[0], DEB_Y, 6, 24); bloc(S_DEB + 6, T_RIC + 1, dbx[1], DEB_Y, 6, 24); }
    o = (u8 *)(SHO + S_COEUR * 4 + 2);
    for (i = 0; i < 16; ++i) { o[0] = (u8)(cx - 16 + (i & 3) * 8); o[1] = (u8)(cy - 16 + (i >> 2) * 8); o += 4; }
}

/* ---------------------------------------------------------------- bandeau, couleurs, pause : une petite chose par image */
#define HT(t, p) ((u16)((u16)(t) | ((u16)(p) << 9)))
void hud(void)
{
    u16 i, n, v;
    if (state == ST_OPEN || state == ST_EXIT || state == ST_DYING) {      /* rideau noir */
        n = state == ST_OPEN ? st_t * 4 : st_t > 20 ? 0 : 80 - st_t * 4;
        if (n > 76) n = 76;
        R8(0x8004) = (u8)(n ? 160 : 0); R8(0x8003) = (u8)(76 - n); R8(0x8005) = (u8)(n * 2);
        if (state != ST_OPEN && st_t > 24) NADIR_FIN(state == ST_EXIT ? RES_GAGNE : quitte ? RES_QUITTE : RES_PERDU);
    }
    /* couleurs du coeur : son etat, eclair blanc quand la lentille est touchee. Lentille OR = vulnerable, ARGENT = ricochet */
    if (eclat) --eclat;
    v = (u16)((bo == B_ANNONCE || bo == B_TIR ? 2 : bo == B_OUVERT ? 0 : phase) | (vuln << 2)); if (eclat) v = 9;
    if (v != ha_px) {
        ha_px = v;
        for (i = 1; i < 4; ++i) ecrit((u16)(PAL_S(4) + i * 2), v == 9 && i > 1 ? (i == 3 ? 0xFFF : 0xEC9) : i == 3 ? (v & 4 ? 0x2BF : 0xBA9) : HC_COEUR_PAL[(v & 3) * 4 + i]);
        for (i = 1; i < 4; ++i) ecrit((u16)(PAL_2(0) + i * 2), HA_PAL[phase * 4 + i]);
    }
    if (state == ST_PAUSE && pause_k < 14) {
        if (pause_k < 5) ecrit((u16)(0x9800 + (15 * 32 + 2 + pause_c + pause_k) * 2), HT(M_PAUSE[pause_k], 1));
        else ecrit((u16)(0x9800 + (17 * 32 - 5 + pause_c + pause_k) * 2), M_QUIT[pause_k - 5] ? HT(M_QUIT[pause_k - 5], 1) : 0);
        ++pause_k; return;
    }
    if (state == ST_PLAY && pause_k >= 20) {
        u16 r, c;
        i = (u16)(pause_k - 20);
        r = i < 5 ? 15 : 17; c = (u16)(pause_c + (i < 5 ? 2 + i : i - 5));
        v = HA_CARTE[(r - 15) * 20 + c]; ecrit((u16)(0x9800 + (r * 32 + c) * 2), v ? v + T_ASTRE - 1 : 0);
        if (++pause_k == 34) pause_k = 0;
        return;
    }
    v = flash ? 4 : expo >> 6 > 80 ? 3 : expo >> 6 > 55 ? 2 : expo >> 6 > 30 ? 1 : 0;
    if (v != pal_px) { pal_px = v; for (i = 1; i < 4; ++i) ecrit((u16)(PAL_S(0) + i * 2), v == 4 ? 0xFFF : MARTINET_PAL[v * 4 + i]); return; }
    if (NAD.coque != coque_px) {
        coque_px = NAD.coque;
        for (i = 0; i < 4; ++i) ecrit((u16)(0x9000 + i * 2), HT(T_BD + (i < NAD.coque ? BD_COQUE_PLEINE : BD_COQUE_VIDE), 5));
        ecrit(0x9000 + 20, HT(T_BD + BD_SOLEIL, 5)); ecrit(0x9000 + 38, HT(T_BD + BD_FIN, 6));
        return;
    }
    n = (u16)((u16)((expo >> 6) * 164) >> 8);
    if (n != bar_px) {
        bar_px = n;
        for (i = 0; i < 8; ++i) { v = n > 8 ? 8 : n; ecrit((u16)(0x9000 + 22 + i * 2), HT(T_BD + BD_CASE_0 + v, i < 6 ? 5 : 6)); n = (u16)(n - v); }
    }
}
#pragma section code f_code
