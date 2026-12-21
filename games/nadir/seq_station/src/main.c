/* NADIR - STATION VESTA (salles : salles.py, une salle = un relais). Nour a pied, dans le noir. Contrat avec le socle : socle/commun/nadir.h.
 * Z80 : musique (anneau 0x7E00) + chemins (parcours en largeur 16x13).
 * TLCS-900 : jeu + LUMIERE. La table de fenetre (152 x 4 octets, deux tampons) est ecrite ici puis
 * versee ligne par ligne dans 0x8002..0x8005 par le micro-DMA canal 0 (win.asm).
 * Regle de la fenetre (une seule plage par ligne) : soit halo + cone de la lampe (64 angles), soit
 * RAYON du Veilleur + halo ; jamais les deux, donc jamais de vide eclaire.
 * Plan 2 = decor, plan 1 = rebords + bandeau (lignes 0..7, coupure Timer1 a la ligne 8), sprites entre les deux.
 * Les y de jeu sont relatifs au haut de la VUE (ligne 8 de l'ecran), haute de 144 lignes.
 * RAM fixe : 0x5600..0x573F OAM fantome, 0x4C00.. code chaud (f_ramc), 0x6000..0x6013 win.asm,
 * 0x6020..0x6033 parametres de lum.asm. */
#include "nadir.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "assets.h"
#include "son.h"
#include "bandeau.h"
#include "z80img.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SHOAM 0x5600
#define SHPAL 0x5700
#define NOIR 0x200                       /* hors lumiere : RGB 0x002, absent des palettes (banc) */
#define HUD_ROW ((u16)28)
#define WT0 (4 * (HUD_H + 1))               /* 1re entree de la vue : entree k = ligne k - 1 */

extern void win_arm(void);
extern void fog_arm(void);
extern void oam_flush(void);
/* noyaux de lumiere (lum.asm), executes en RAM */
extern void lt_rows(void);
extern void lt_rowsm(void);
extern void lt_arcl(void);
extern void lt_arcr(void);
extern void lt_linel(void);
extern void lt_liner(void);
extern void lt_fill(void);
extern void lt_vitel(void);
extern void lt_viter(void);
#define LT(f) f()
extern u8 __far _RamcROM_START[], _RamcROM_END[], _RamcRAM_START[];
#define LT_SRC R32(0x6020)
#define LT_DST R32(0x6024)
#define LT_CX R16(0x6028)
#define LT_N R16(0x602A)
#define LT_X R32(0x602C)
#define LT_DX R32(0x6030)

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20
#define K_OPT 0x40

enum { ST_OPEN, ST_PLAY, ST_PAN, ST_EXIT, ST_DYING, ST_PAUSE, ST_DEMO };
enum { V_DORT, V_REVEIL, V_CHASSE, V_CHERCHE, V_RENTRE, V_GARDE, V_RECUL };
enum { T_DORMEUR, T_PATH, T_PATV, T_SENTI };
enum { M_RIEN, M_PAUSE, M_QUITTER };

/* ---- reglages du jeu (une seule table) */
#define VIT ((s16)20)                           /* marche : 1/16 px par image */
#define VIT_RECUL ((s16)15)
#define VIT_CHASSE ((s16)16)
#define VIT_CHERCHE ((s16)11)
#define PORTEE ((s16)124)                       /* un oeil ouvert voit la lampe a cette distance (px) */
#define PRES ((s16)30)                          /* ... et Nour sans lampe a celle-ci */
#define T_REVEIL ((u16)50)
#define T_VISEE ((u16)51)                       /* le rayon arrive : images entre l'annonce et la chaleur */
#define T_PERDU ((u16)24)
#define T_CHERCHE ((u16)170)
#define T_ALLUME ((u16)420)
#define VIT_LUM ((s16)8)                        /* station rallumee : le dormeur eveille marche, sans arret */
#define VIT_PAT ((s16)8)
#define T_TOURNE ((u16)150)                     /* sentinelle : duree d'un regard, dont T_ANNONCE d'annonce */
#define T_ANNONCE ((u16)36)
#define T_FLASH ((u16)4)                        /* eclair de coque perdue : 4 images  */
#define T_FROID ((u16)60)                       /* salle 6 : apres une coque perdue, l'aube ne chauffe pas pendant 60 images */
#define T_REPIT ((u16)130)                      /* apres une coque perdue : yeux fermes, ils s'ecartent, on passe au travers */
#define VIT_ECART ((s16)20)
#define PORTEE_LUM ((s16)112)
#define EXPO_MAX ((u16)6400)
#define EXPO_PLUS ((u16)50)                     /* 0 -> 100 en 128 images */
#define EXPO_NOIR ((u16)92)                     /* salles 2 a 4 : 70 images. La premiere reste douce */
#define EXPO_MOINS ((u16)18)

volatile u16 frame;
volatile u16 ready;
u16 win_front, win_back;
u8 wt[2][608];                           /* tables de fenetre */
s16 ext0[2], ext1[2];                    /* lignes allumees dans chaque tampon */
u16 state, st_t, keys, prev, press, lag, worst, lastl, light_cost, lt_t0;
s16 px16, py16, hx, hy;                  /* centre de Nour, pixels de la salle */
s16 cam_x, cam_y, cx16, cy16;
volatile u16 split_scr;
const u16 __far *fond, *fond_aff;           /* salle 6 : couleur hors fenetre de chaque ligne, lue en ROM par le canal 1 */
u16 out_cx, out_cy, out_out, out_pal, cur_pal;
u16 face, lamp_a, lamp_on, strafe, walk, moving;
u16 expo, held, held_t, dite;
u16 fuse, plein, porte_t, porte_ok, vu_visite, allume, iris, near_obj, a_lock;
u16 msg, hud_dirty, bar_px, temps, flash, repit;    /* repit : apres une coque perdue, pas de double chaleur */
/* les Veilleurs : le code travaille sur le Veilleur COURANT (cur) ; v_prend(i) range l'ancien et charge l'autre */
#define NV ((u16)3)
#define SANS ((u16)9)
struct veil {
    s16 z_vx16, z_vy16, z_vx, z_vy;
    u16 z_vst, z_vt, z_vlit, z_vgx, z_vgy, z_vaim, z_vlost, z_vmoving, z_vtx, z_vty, z_voit, z_tic_t;
    u16 z_vtyp, z_vdir, z_vvu, z_vsx, z_vsy, z_vd, z_vsuiv;   /* genre T_..., regard 1..4 (gauche droite haut bas), vue gardee, case d'origine, distance */
};
struct veil cur, tab[3];
#define vx16 cur.z_vx16
#define vy16 cur.z_vy16
#define vx cur.z_vx
#define vy cur.z_vy
#define vst cur.z_vst
#define vt cur.z_vt
#define vlit cur.z_vlit
#define vgx cur.z_vgx
#define vgy cur.z_vgy
#define vaim cur.z_vaim
#define vlost cur.z_vlost
#define vmoving cur.z_vmoving
#define vtx cur.z_vtx
#define vty cur.z_vty
#define voit cur.z_voit
#define tic_t cur.z_tic_t
#define vtyp cur.z_vtyp
#define vdir cur.z_vdir
#define vvu cur.z_vvu
#define vsx cur.z_vsx
#define vsy cur.z_vsy
#define vd cur.z_vd
u16 vi, nv, viseur, vtour, zqui, eveil, vise, colle;  /* courant, nombre, celui qui vise, tour de vue, celui qui attend le Z80, un oeil ouvert */
u16 jauge_inv;
u16 demo_vu;                             /* salle 4 : etat du panneau a dessiner a l'image suivante */
u16 nspr, oeil_vu;                       /* icone de l'oeil : 0 dort, 1 se reveille, 2 ouvert */
u8 col[16 * 32];
u8 pos[16];                              /* cases remarquables de la salle, voir P_... */
u16 salle, genre, haut, camy_max, rang_vu; /* rang_vu : 1re rangee de cases presente en memoire video */
u16 lamp_l, lamp_k, lamp_m;              /* cone : longueur (0..NLONG-1), entree de table, miroir */
const u8 __far *cases;

/* textes : une seule table (version anglaise possible) */
static const char __far T_FR[3][7] = { "", "PAUSE ", "B: FIN" };

#ifdef PROFIL
u16 prof[16];
static void profl(u16 i) { u16 l; l = R8(0x8009); prof[i] = (u16)(l >= 152 ? l - 152 : l + 47); }
#define PROF(i) profl(i)
#else
#define PROF(i)
#endif
static void __interrupt vblank(void);
static void __interrupt split_isr(void);
static void start_room(void);
static void fuite_debut(void);
static void fuite(void);
static void fuite_camera(void);
static void fuite_sprites(void);
static void fuite_lumiere(s16 nx, s16 ny);
static void game(void);
static void draw(void);
static void hud(void);
static void spr(u16 f, s16 x, s16 y, u16 mir);
static void camera(s16 tx, s16 ty, u16 sh);
static void bruit(u16 id, u16 pr);

static s16 iabs(s16 v) { return v < 0 ? (s16)-v : v; }

void main(void)
{
    u16 i, f0, l;
    for (i = 0; i < NTILES * 8; ++i) R16(0xA010 + i * 2) = TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < BANDEAU_NB_TUILES * 8; ++i) R16(0xA000 + BD_BASE * 16 + i * 2) = BANDEAU_TUILES[i];
    for (i = 0; i < 4; ++i) { R16(0x82C8 + i * 2) = BANDEAU_PAL_FROIDE[i]; R16(0x82D0 + i * 2) = BANDEAU_PAL_FROIDE[i]; R16(0x82D8 + i * 2) = BANDEAU_PAL_CHAUDE[i]; }
    R8(0x6F) = 0x4E;
    for (i = 0; i < 16; ++i) R16(0x82E0 + i * 2) = HUDPAL[i];
    for (i = 0; i < NSPAL; ++i) R16(0x8200 + i * 2) = SPAL[i];
    R8(0x8030) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = NOIR;
    R16(0x83F0) = NOIR;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    salle = NAD.relais < NSALLES ? NAD.relais : 0;
    for (i = 0; i < 152; ++i) {                        /* entree k = ligne k - 1 ; bandeau toujours ouvert */
        R32((u32)&wt[0][i * 4]) = i <= HUD_H ? 0x98A00000UL : 0x98000000UL;
        R32((u32)&wt[1][i * 4]) = i <= HUD_H ? 0x98A00000UL : 0x98000000UL;
    }
    cur_pal = 99; out_out = NOIR;
    i = (u16)((u32)_RamcROM_END - (u32)_RamcROM_START);
    while (i--) _RamcRAM_START[i] = _RamcROM_START[i];     /* code chaud : ROM -> RAM */
    son_init(Z80_IMAGE, Z80_IMAGE_LEN);
    if (!(NAD.options & 1)) son_musique(SONG_STATION, SONG_STATION_LEN, SONG_STATION_LOOP);
    start_room();
    R8(0x22) = 1; R8(0x23) = HUD_H + 2;
    R32(0x6FCC) = (u32)vblank;
    R32(0x6FD8) = (u32)split_isr;
    R8(0x20) = 0x81;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        f0 = frame;
        while (frame == f0) ;
        keys = R8(0x6F82);
        press = (u16)(keys & ~prev);
        prev = keys;
        game();
        PROF(4);
        if (state != ST_PAUSE) { draw(); ready = 1; }  /* en pause, la derniere image de jeu reste affichee */
        PROF(7);
        if ((u16)(frame - f0) > 1) ++lag;
        else {
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            if (l > worst) worst = l;
            lastl = l;
        }
    }
}

/* ------------------------------------------------------------------ interruptions */
static void __interrupt split_isr(void)
{
    R16(0x8032) = split_scr;                           /* fin du bandeau : le plan 1 suit la camera */
}

static void __interrupt vblank(void)
{
    u16 i;
    const u16 __far *p;
    R8(0x20) = 0x81;                                   /* Timer1 remis a 0 */
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) {
        oam_flush();
        win_front = win_back;
        ready = 0;
        R16(0x83F0) = out_out; fond_aff = fond;
        if (out_pal != cur_pal) {
            cur_pal = out_pal;
            p = cur_pal == 0 ? DP_NUIT : cur_pal == 1 ? DP_OEIL : DP_LUM;
            for (i = 0; i < NDP; ++i) R16(0x8300 + i * 2) = p[i];
            R16(0x8282) = p[NDP + 1]; R16(0x8284) = p[NDP + 2]; R16(0x8286) = p[NDP + 3];
        }
        R16(0x8206) = held ? ((frame & 4) ? 0x4DF : 0x2AF) : SPAL[3];   /* lisere dore de Nour */
        /* au-dessus de 75 : la jauge echange ses deux palettes (9 froide, 11 chaude ; la coque a la 10) */
        i = (u16)(expo >= 4800 && (frame & 8));
        if (i != jauge_inv) {
            jauge_inv = i;
            p = i ? BANDEAU_PAL_CHAUDE : BANDEAU_PAL_FROIDE;
            R16(0x82CA) = p[1]; R16(0x82CC) = p[2]; R16(0x82CE) = p[3];
            p = i ? BANDEAU_PAL_FROIDE : BANDEAU_PAL_CHAUDE;
            R16(0x82DA) = p[1]; R16(0x82DC) = p[2]; R16(0x82DE) = p[3];
        }
        split_scr = (u16)(out_cx | ((out_cy - HUD_H) << 8));
        R16(0x8034) = split_scr;
        if (genre == 1) split_scr = 0;                      /* salle haute : plan 1 immobile, sinon le bandeau entre dans la vue */
    }
    R16(0x8032) = (HUD_ROW * 8) << 8;                  /* bandeau : rangee 28 du plan 1 a la ligne 0 */
    R32(0x6000) = (u32)&wt[win_front][0];
    win_arm();
    if (genre == 1 && fond_aff) {                      /* pas de coupure : le plan 1 ne porte que le bandeau. Timer1 = chaque ligne -> canal 1 */
        R32(0x6004) = (u32)fond_aff;
        fog_arm();
        R8(0x23) = 1;
        R8(0x20) = 0x83;
        return;
    }
    R8(0x23) = HUD_H + 2;
    R8(0x73) = 0x50;                                   /* INTT1 niveau 5 ; INTT0 est pris par la DMA */
    R8(0x20) = 0x83;
}

/* ------------------------------------------------------------------ LUMIERE (code chaud, en RAM) */
#pragma section code f_ramc
static void lt_dst(s16 y0, s16 n) { LT_DST = (u32)&wt[win_back][WT0 + y0 * 4]; LT_N = (u16)n; }

static void lt_etendue(s16 y0, s16 y1)
{
    if (y0 < 0) y0 = 0;
    if (y1 > HUD_LINE) y1 = HUD_LINE;
    ext0[win_back] = y0; ext1[win_back] = y1;
}

/* apres le dessin : ferme les lignes que ce tampon allumait et que la nouvelle forme n'allume plus */
static void ferme(s16 y0, s16 y1)
{
    if (y1 > y0) { lt_dst(y0, (s16)(y1 - y0)); LT_CX = 0; LT(lt_fill); }
}

static void lt_reste(s16 a0, s16 a1)
{
    s16 b0, b1;
    b0 = ext0[win_back]; b1 = ext1[win_back];
    if (b1 <= b0) { ferme(a0, a1); return; }
    ferme(a0, a1 < b0 ? a1 : b0);
    ferme(a0 > b1 ? a0 : b1, a1);
}

/* lignes (bord gauche, bord droit) signees relatives a cx */
static void lt_table(s16 cx, s16 y0, s16 n, const u8 __far *t)
{
    if (y0 < 0) { t -= y0 * 2; n = (s16)(n + y0); y0 = 0; }
    if (y0 + n > HUD_LINE) n = (s16)(HUD_LINE - y0);
    if (n <= 0) return;
    LT_SRC = (u32)t; LT_CX = (u16)cx; lt_dst(y0, n);
    LT(lt_rows);
    lt_etendue(y0, (s16)(y0 + n));
}

static const u8 __far *lhalo;
static s16 lr;
static void arc(s16 cx, s16 y0, s16 n, s16 k, u16 d)   /* n lignes du disque lhalo, a partir de sa ligne k */
{
    if (y0 < 0) { k = (s16)(k - y0); n = (s16)(n + y0); y0 = 0; }
    if (y0 + n > HUD_LINE) n = (s16)(HUD_LINE - y0);
    if (n <= 0) return;
    LT_SRC = (u32)(lhalo + k * 2 + d); LT_CX = (u16)cx; lt_dst(y0, n);
    if (d) LT(lt_arcr); else LT(lt_arcl);
}

/* cone + halo de la lampe a l'angle lamp_a, longueur lamp_l */
static void lt_lampe(s16 cx, s16 cy)
{
    s16 y0, n;
    const u8 __far *t;
    y0 = (s16)(cy + LAMPE_Y[lamp_k]); n = LAMPE_N[lamp_k];
    if (!lamp_m) { lt_table(cx, y0, n, LAMPE_D + LAMPE_ST[lamp_k]); return; }
    t = LAMPE_D + LAMPE_ST[lamp_k];
    if (y0 < 0) { t -= y0 * 2; n = (s16)(n + y0); y0 = 0; }
    if (y0 + n > HUD_LINE) n = (s16)(HUD_LINE - y0);
    if (n <= 0) return;
    LT_SRC = (u32)t; LT_CX = (u16)(cx + 1); lt_dst(y0, n);
    lt_rowsm();
    lt_etendue(y0, (s16)(y0 + n));
}

/* l'axe du cone suit la carte par pas de 6 px : le cone s'arrete au premier mur (une longueur par image) */
static void lampe_mur(void)
{
    s16 x, y, dx, dy;
    u16 l, but;
    dx = (s16)(COS16[lamp_a] * 6); dy = (s16)(COS16[lamp_a + 48 >= 64 ? lamp_a - 16 : lamp_a + 48] * 6);
    x = (s16)(hx << 6); y = (s16)(hy << 5);
    for (l = 0; l < 14; ++l) {
        x = (s16)(x + dx); y = (s16)(y + (dy >> 1));
        if (col[((y >> 5) & 0x1F0) + (x >> 10)]) break;
    }
    l = (u16)(l * 6 + 20);                             /* le mur touche reste visible */
    for (but = 0; but < NLONG - 1 && LONGS[but] < l; ++but) ;
    if (lamp_l < but) ++lamp_l; else if (lamp_l > but) --lamp_l;
    lamp_m = (u16)(lamp_a > 16 && lamp_a < 48);
    lamp_k = (u16)(lamp_l * 33 + LAMPE_IX[lamp_a]);
}

/* un cote (d : 0 gauche, 1 droit) de la capsule : arc du haut, tangente, arc du bas. oy = hauteur du point de
 * tangence. Une ligne de la tangente couvre un pas de pente : on garde l'extremite EXTERIEURE du pas. */
static void cote(s16 tx, s16 ty, s16 bx, s16 by, s16 ox, s16 oy, s16 pente, u16 d)
{
    s16 y, n, k, x0, x1;
    s32 x, p;
    k = (s16)(d ? pente > 0 : pente < 0);              /* 1 : la pente va vers l'exterieur */
    arc(tx, (s16)(ty - lr), (s16)(oy + lr + 1 - k), 0, d);
    y = (s16)(ty + oy + 1 - k); n = (s16)(by - ty);
    x0 = (s16)(tx + ox + (s16)d); x1 = (s16)(bx + ox + (s16)d);
    arc(bx, (s16)(by + oy + 1 - k), (s16)(lr - oy + k), (s16)(lr + 1 + oy - k), d);
    if (n <= 0) return;
    x = ((s32)x0 << 16) + 0x8000; p = (s32)pente << 9;
    if (k) x += p;
    if (y < 0) { x += p * -y; n = (s16)(n + y); y = 0; }
    if (y + n > HUD_LINE) n = (s16)(HUD_LINE - y);
    if (n <= 0) return;
    LT_DX = (u32)p;
    if (x0 >= 1 && x0 < 160 && x1 >= 1 && x1 < 160 && n >= 4) {
        LT_X = (u32)x; lt_dst(y, (s16)(n >> 2));
        if (d) LT(lt_viter); else LT(lt_vitel);
        n &= 3;
        if (!n) return;
        LT_N = (u16)n;                                 /* suite : adresse et x laisses par le noyau */
    } else { LT_X = (u32)x; lt_dst(y, n); }
    if (d) LT(lt_liner); else LT(lt_linel);
}

/* rayon : enveloppe convexe de deux disques egaux, l'oeil et Nour ; il gonfle (12 -> 16) quand il chauffe */
static void lt_beam(s16 ax, s16 ay, s16 bx, s16 by, u16 fort)
{
    s16 dx, dy, l, m, ox, oy, t;
    lr = fort ? 16 : 12; lhalo = fort ? HALO_16 : HALO_12;
    if (ay > by || (ay == by && ax > bx)) { t = ax; ax = bx; bx = t; t = ay; ay = by; by = t; }
    dx = (s16)(bx - ax); dy = (s16)(by - ay);
    l = iabs(dx); m = dy;
    if (l < m) { t = l; l = m; m = t; }
    t = (s16)((l * 7 >> 3) + (m >> 1));
    if (t > l) l = t;
    if (l < 1) l = 1;
    ox = (s16)((dy * lr + (l >> 1)) / l); oy = (s16)((dx * lr + (dx < 0 ? -(l >> 1) : (l >> 1))) / l);
    if (oy > lr) oy = lr;
    if (oy < -lr) oy = (s16)-lr;
    t = dy ? (s16)((dx << 7) / dy) : dx;
    cote(ax, ay, bx, by, (s16)-ox, oy, t, 0);          /* la gauche d'abord : la droite en deduit la largeur */
    cote(ax, ay, bx, by, ox, (s16)-oy, t, 1);
    lt_etendue((s16)(ay - lr), (s16)(by + lr + 1));
}

static void lt_rect(s16 x0, s16 y0, s16 x1, s16 y1)
{
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > 160) x1 = 160;
    if (y1 > HUD_LINE) y1 = HUD_LINE;
    if (y1 <= y0) return;
    LT_CX = (u16)(x0 | ((x1 - x0) << 8)); lt_dst(y0, (s16)(y1 - y0));
    LT(lt_fill);
    lt_etendue(y0, y1);
}

#pragma section code f_code
/* le point (dx, dy) relatif a Nour est-il dans le halo + cone de la lampe ? (la table affichee) */
static u16 in_lamp(s16 dx, s16 dy)
{
    s16 r;
    const u8 __far *t;
    r = (s16)(dy - LAMPE_Y[lamp_k]);
    if (r < 0 || r >= (s16)LAMPE_N[lamp_k]) return 0;
    t = LAMPE_D + LAMPE_ST[lamp_k] + r * 2;
    if (lamp_m) dx = (s16)-dx;
    return (u16)(dx >= (s16)(s8)t[0] && dx < (s16)(s8)t[1]);
}

/* ------------------------------------------------------------------ salle */
static void put4(u16 cx, u16 cy, const u16 __far *m)
{
    u16 a;
    a = (u16)(0x9800 + (cy & 15) * 128 + cx * 4);
    R16(a) = m[0]; R16(a + 2) = m[1]; R16(a + 64) = m[2]; R16(a + 66) = m[3];
}

static void rangee(u16 y)                              /* une rangee de cases -> plan 2 (et rebords du plan 1) */
{
    u16 x, a, f;
    const u8 __far *c;
    const u16 __far *m;
    c = cases + (y << 4);
    a = (u16)(0x9800 + (y & 15) * 128);
    for (x = 0; x < 16; ++x) {
        m = MT + (u16)*c * 4;
        R16(a) = m[0]; R16(a + 2) = m[1]; R16(a + 64) = m[2]; R16(a + 66) = m[3];
        if (genre != 1) {
            f = (MT_F[*c] & 1) ? T_REBORD : 0;
            R16(a - 0x800 + 64) = f; R16(a - 0x800 + 66) = f;
        }
        a += 4; ++c;
    }
}

static void start_room(void)
{
    u16 i, n;
    genre = S_GENRE[salle]; haut = S_H[salle]; cases = S_CASES + S_ST[salle];
    for (i = 0; i < 16; ++i) pos[i] = S_POS[salle * 16 + i];
    n = (u16)(haut << 4);
    for (i = 0; i < n; ++i) col[i] = (u8)(MT_F[cases[i]] & 0x80);
    R8(Z_ENABLE) = 0;
    if (genre != 1) for (i = 0; i < n; ++i) R8(Z_WALLS + i) = col[i];
    for (i = 0; i < 28 * 32; ++i) R16(0x9000 + i * 2) = 0;
    camy_max = (u16)(n - 144);
    rang_vu = haut > 16 ? (u16)(haut - 11) : 0;
    for (i = rang_vu; i < haut; ++i) rangee(i);
    px16 = (s16)((P_DEP_X * 16 + 8) << 4); py16 = (s16)((P_DEP_Y * 16 + 8) << 4);
    hx = (s16)(px16 >> 4); hy = (s16)(py16 >> 4);
    nv = 0; vi = 0; viseur = SANS; vise = 0; vtour = 0; zqui = SANS; eveil = 0;
    for (i = 0; i < NV; ++i) {
        const u8 __far *q;
        q = S_VEI + (u16)(salle * 9 + i * 3);
        vtyp = q[2]; vsx = q[0]; vsy = q[1]; vgx = vsx; vgy = vsy; vtx = vsx; vty = vsy;
        vx = (s16)(vsx * 16 + 8); vy = (s16)(vsy * 16 + 8); vx16 = (s16)(vx << 4); vy16 = (s16)(vy << 4);
        vst = V_DORT; vt = 0; vlit = 0; vaim = 0; vlost = 0; vmoving = 0; tic_t = 0; voit = 0; vvu = 0; vd = 999;
        vdir = vtyp == T_PATH ? 1 : vtyp == T_SENTI ? 2 : 4;
        if (vtyp < 4) ++nv;
        if (genre == 0 && vtyp && vtyp < 4) { vst = V_GARDE; vt = vtyp == T_SENTI ? T_TOURNE : 0; }   /* deja a son poste */
        tab[i] = cur;
    }
    cur = tab[0];
    held = 0; held_t = 0; flash = 0; repit = 0;
    fuse = 0; plein = 0; porte_t = 0; porte_ok = 0; allume = 0; iris = 0; near_obj = 0; walk = 0; strafe = 0;
    cx16 = 0; cam_x = 0; cy16 = (s16)(camy_max << 4); cam_y = (s16)camy_max;
    face = genre == 1 ? 2 : 1; lamp_a = genre == 1 ? 0 : 48; lamp_on = 1; lamp_l = 0; lampe_mur();
    a_lock = 1; hud_dirty = 1; bar_px = 0xFFFF; msg = 0; fond = 0;
    state = ST_OPEN; st_t = 0;
    vu_visite = (u16)((NAD.travail[0] >> salle) & 1);
    NAD.relais = (u8)salle;
    if (salle == S_LEURRE && !NAD.travail[2]) {        /* une seule fois par partie : le panneau attire la sentinelle */
        NAD.travail[2] = 1; state = ST_DEMO; demo_vu = 0;
        for (i = 0; i < nv; ++i) { v_prend(i); if (vtyp == T_SENTI) break; }
        cx16 = 56 << 4; cam_x = 56; cy16 = 0; cam_y = 0;
    }
    if (genre == 1) fuite_debut();
    else {
        R8(Z_PX) = (u8)vgx; R8(Z_PY) = (u8)vgy;
        R8(Z_ENABLE) = 1;
    }
}

/* en ligne : appele 20 a 40 fois par image */
#define mur(x, y) ((u16)col[((u16)(y) & 0x1F0) + ((u16)(x) >> 4)])

static void v_prend(u16 i) { if (i != vi) { tab[vi] = cur; cur = tab[i]; vi = i; } }

/* ---- la demonstration de la salle 4 (la sentinelle est le Veilleur courant) : elle descend de 2 cases, puis 3 a droite */
#define DM_PANN 34                       /* le panneau gresille */
#define DM_VA 58                         /* il tient : elle y va */
#define DM_LA 112                        /* elle le regarde */
#define DM_CREVE 146                     /* il s'eteint : elle revient */
#define DM_POSTE 200
#define DM_FIN 228
static u16 demo_lit(void) { return (u16)(st_t >= DM_VA ? st_t < DM_CREVE : st_t >= DM_PANN && ((0xB5Au >> ((st_t - DM_PANN) >> 1)) & 1)); }
static void demo(void)
{
    s16 s;
    if (st_t == DM_PANN || st_t == DM_CREVE - 8) bruit(SFX_GRESILLE, 5);
    if (st_t == DM_VA + 6) bruit(SFX_TIC, 5);
    if (st_t == DM_CREVE) bruit(SFX_CLIC, 6);
    put4(PANN_X, PANN_Y, demo_vu ? E_PANNEAU + 4 : E_PANNEAU); demo_vu = demo_lit();   /* une image apres : la fenetre calculee maintenant ne se voit qu'a la prochaine */
    s = st_t < DM_VA ? 0 : st_t < DM_CREVE ? (s16)((s16)(st_t - DM_VA) * 3 / 2) : (s16)(80 - (s16)(st_t - DM_CREVE) * 3 / 2);
    if (s < 0) s = 0;
    if (s > 80) s = 80;
    vx = (s16)(vsx * 16 + 8 + (s > 32 ? s - 32 : 0)); vy = (s16)(vsy * 16 + 8 + (s > 32 ? 32 : s));
    vdir = st_t < DM_VA ? 4 : st_t < DM_CREVE ? (s < 32 ? 4 : s < 80 ? 2 : 3) : (s > 32 ? 1 : s ? 3 : 4);
    if (st_t < DM_FIN && !(st_t > 10 && (press & K_A))) return;
    put4(PANN_X, PANN_Y, E_PANNEAU);                   /* tout est remis comme si rien ne s'etait passe */
    vx = (s16)(vx16 >> 4); vy = (s16)(vy16 >> 4); vdir = 2; v_prend(0);
    cx16 = 0; cam_x = 0; cy16 = (s16)(camy_max << 4); cam_y = (s16)camy_max;
    a_lock = 1; state = ST_OPEN; st_t = 0;
}

static u16 bloque(s16 x, s16 y)
{
    u16 i;
    const struct veil *p;
    if (colle) {                                       /* le Veilleur est solide, mais on peut s'en ecarter */
        i = (u16)(colle - 1);
        p = i == vi ? &cur : &tab[i];
        if (iabs((s16)(x - p->z_vx)) < 15 && iabs((s16)(y - p->z_vy)) < 13 &&
            iabs((s16)(x - p->z_vx)) + iabs((s16)(y - p->z_vy)) < iabs((s16)(hx - p->z_vx)) + iabs((s16)(hy - p->z_vy))) return 2;   /* 2 : pas un mur, inutile de chercher un coin */
    }
    return (u16)(mur((s16)(x - 5), (s16)(y - 3)) || mur((s16)(x + 4), (s16)(y - 3)) ||
                 mur((s16)(x - 5), (s16)(y + 6)) || mur((s16)(x + 4), (s16)(y + 6)));
}

/* ligne de vue entre l'oeil et Nour : un point tous les 6 px environ */
static u16 vue(s16 ax, s16 ay, s16 bx, s16 by)
{
    s16 dx, dy, n, x, y;
    u16 ux, uy;
    dx = (s16)(bx - ax); dy = (s16)(by - ay);
    n = iabs(dx) > iabs(dy) ? iabs(dx) : iabs(dy);
    n = (s16)(n / 6 + 1);
    dx = (s16)((dx << 4) / n); dy = (s16)((dy << 4) / n);
    x = (s16)(ax << 4); y = (s16)(ay << 4);
    ux = (u16)x; uy = (u16)y;                          /* test en ligne et sans signe : le point chaud des Veilleurs */
    do {
        if (col[((uy >> 4) & 0x1F0) + (ux >> 8)]) return 0;
        ux += (u16)dx; uy += (u16)dy;
    } while (--n);
    return 1;
}

/* ------------------------------------------------------------------ bandeau (plan 1, rangee 28)
 * colonnes 0..3 coque, 4 lampe, 5 fusible, 7..8 oeil du Veilleur, 10..19 exposition (commun a tout le jeu) */
#define HUDA(c) (0x9000 + (HUD_ROW * 32 + (c)) * 2)
#define HT(t, p) ((u16)((u16)(t) | ((u16)(p) << 9)))
static void hud(void)
{
    u16 i, c, p;
    const char __far *s;
    for (i = 0; i < 4; ++i) R16(HUDA(i)) = HT(BD_BASE + (i < NAD.coque ? BD_COQUE_PLEINE : BD_COQUE_VIDE), 10);
    if (msg) {
        s = T_FR[msg];
        for (i = 0; i < 6; ++i) { c = (u16)(u8)*s++; R16(HUDA(4 + i)) = HT(FONT_BASE + c - 32, 12); }
        return;
    }
    if (genre == 1) { for (i = 4; i < 10; ++i) R16(HUDA(i)) = HT(T_PLAQUE, 10); return; }   /* fuite : ni lampe, ni fusible, ni oeil */
    R16(HUDA(4)) = HT(lamp_on ? T_LAMPE_ON : T_LAMPE_OFF, 10);
    R16(HUDA(5)) = HT(fuse ? T_FUSIBLE : T_PLAQUE, 10);
    R16(HUDA(6)) = HT(T_PLAQUE, 10); R16(HUDA(9)) = HT(T_PLAQUE, 10);
    p = 10;
    if (oeil_vu < 2) { R16(HUDA(7)) = HT(T_OEIL_FERME_G, p); R16(HUDA(8)) = HT(T_OEIL_FERME_G ^ 0x8000, p); }
    else { R16(HUDA(7)) = HT(T_OEIL_OUVERT_G, p); R16(HUDA(8)) = HT(T_OEIL_OUVERT_G ^ 0x8000, p); }
}

static void barre(void)                               /* jauge commune : dessin de l'artiste, colonnes 10..19 */
{
    u16 i, v, n;
    n = (u16)((u16)((expo >> 6) * 164) >> 8);          /* 0..64 crans */
    if (n == bar_px) return;
    bar_px = n;
    R16(HUDA(10)) = HT(BD_BASE + BD_SOLEIL, 9);
    R16(HUDA(19)) = HT(BD_BASE + BD_FIN, 11);
    for (i = 0; i < 8; ++i) {
        v = n > 8 ? 8 : n;
        R16(HUDA(11 + i)) = HT(BD_BASE + BD_CASE_0 + v, i < 6 ? 9 : 11);
        n = (u16)(n - v);
    }
}

static void dire(u16 m) { if (msg != m) { msg = m; hud_dirty = 1; } }
static void bruit(u16 id, u16 pr) { if (!(NAD.options & 2)) son_sfx(id, pr); }

/* ------------------------------------------------------------------ Veilleur */
/* code du Z80 : direction a prendre depuis une case vers le but : 1 gauche, 2 droite, 3 haut, 4 bas */
static const s16 __far DXD[6] = { 0, -1, 1, 0, 0, 0 };
static const s16 __far DYD[6] = { 0, 0, 0, -1, 1, 0 };

/* au centre d'une case : lit la direction dans la carte du Z80, si son but est le bon (0 = attendre) */
static u16 decide(void)
{
    u16 b, d, x, y;
    b = R8(Z_READY);
    R8(Z_ACK) = (u8)b;
    x = (u16)(vx >> 4); y = (u16)(vy >> 4);
    if (R8(Z_GOALS + b * 2) != (u8)vgx || R8(Z_GOALS + 1 + b * 2) != (u8)vgy) return 0;
    d = R8(Z_CARTE0 + (b << 8) + (y << 4) + x);
    if (d < 1 || d > 4) return 5;
    return d;
}

static void v_marche(s16 v)
{
    u16 d;
    s16 tx, ty;
    if (zqui == SANS || zqui == vi) { R8(Z_PX) = (u8)vgx; R8(Z_PY) = (u8)vgy; }   /* un seul but a la fois pour le Z80 */
    if (!vmoving) {
        if ((u16)(vx >> 4) == vgx && (u16)(vy >> 4) == vgy) { if (zqui == vi) zqui = SANS; return; }
        if (zqui == SANS) zqui = vi;
        if (zqui != vi) return;
        d = decide();
        if (d == 0) return;
        zqui = SANS;
        if (d == 5) return;
        vtx = (u16)((vx >> 4) + DXD[d]); vty = (u16)((vy >> 4) + DYD[d]);
        vmoving = 1;
    }
    tx = (s16)((vtx * 16 + 8) << 4); ty = (s16)((vty * 16 + 8) << 4);
    d = (u16)(iabs((s16)(hx - vx)) + iabs((s16)(hy - vy)));
    if (d < 26 && (u16)(iabs((s16)(hx - (tx >> 4))) + iabs((s16)(hy - (ty >> 4)))) <= d) return;   /* il s'arrete a une case et demie */
    if (vx16 < tx) { vx16 = (s16)(vx16 + v); if (vx16 > tx) vx16 = tx; }
    else if (vx16 > tx) { vx16 = (s16)(vx16 - v); if (vx16 < tx) vx16 = tx; }
    if (vy16 < ty) { vy16 = (s16)(vy16 + v); if (vy16 > ty) vy16 = ty; }
    else if (vy16 > ty) { vy16 = (s16)(vy16 - v); if (vy16 < ty) vy16 = ty; }
    if (vx16 == tx && vy16 == ty) vmoving = 0;
    vx = (s16)(vx16 >> 4); vy = (s16)(vy16 >> 4);
}

static void but_nour(void) { vgx = (u16)(hx >> 4); vgy = (u16)(hy >> 4); }

static const u8 __far TOURNE[5] = { 0, 3, 4, 2, 1 };    /* sens des aiguilles : gauche->haut, droite->bas, haut->droite, bas->gauche */

/* regard d'un quart de tour : Nour est-elle devant ? */
static u16 devant(s16 dx, s16 dy)                      /* du Veilleur vers Nour */
{
    s16 t;
    if (vdir >= 3) { t = dx; dx = dy; dy = t; }        /* dx = le long du regard */
    if (vdir == 1 || vdir == 3) dx = (s16)-dx;
    return (u16)(dx > 0 && iabs(dy) <= dx);
}

static u16 suivant(void)                               /* prochain regard utile : saute un mur a deux cases */
{
    u16 k, n;
    n = vdir;
    for (k = 0; k < 4; ++k) {
        n = TOURNE[n];
        if (!mur((s16)(vx + DXD[n] * 16), (s16)(vy + DYD[n] * 16)) && !mur((s16)(vx + DXD[n] * 32), (s16)(vy + DYD[n] * 32))) break;
    }
    return n;
}

static void garde(s16 d)                               /* patrouille sur son rail, sentinelle qui tourne */
{
    if (vtyp == T_SENTI) {
        if (vt) --vt;
        else { vt = T_TOURNE; vdir = suivant(); }
        if (vt == T_ANNONCE) { cur.z_vsuiv = suivant(); bruit(SFX_TIC, 1); }
        return;
    }
    if (vt) { if (--vt == 0) vdir = (u16)(vdir & 1 ? vdir + 1 : vdir - 1); return; }   /* au bout : il se retourne */
    if (d < 26 && devant((s16)(hx - vx), (s16)(hy - vy))) return;   /* Nour devant lui : il s'arrete ; dans son dos, il continue */
    if ((vx & 15) == 8 && (vy & 15) == 8 && mur((s16)(vx + DXD[vdir] * 16), (s16)(vy + DYD[vdir] * 16))) { vt = T_ANNONCE; return; }
    vx16 = (s16)(vx16 + DXD[vdir] * VIT_PAT); vy16 = (s16)(vy16 + DYD[vdir] * VIT_PAT);
    vx = (s16)(vx16 >> 4); vy = (s16)(vy16 >> 4);
}

static u16 laisse(void)                                /* la sentinelle garde sa porte : 7 cases au plus */
{
    return (u16)(vmoving || iabs((s16)((vx >> 4) - vsx)) + iabs((s16)((vy >> 4) - vsy)) < 7);
}

/* s'ecarter : tout droit, 4 cases au plus, du cote qui eloigne le plus de Nour (une patrouille reste sur son rail) */
static void ecarte(void)
{
    vx16 = (s16)(((vx & 0x1F0) + 8) << 4); vy16 = (s16)(((vy & 0x1F0) + 8) << 4); vx = (s16)(vx16 >> 4); vy = (s16)(vy16 >> 4);
    vst = V_RECUL; vt = 1; vlit = 0; vlost = 0; vmoving = 0; vtx = (u16)(vx >> 4); vty = (u16)(vy >> 4);
    if (zqui == vi) zqui = SANS;
}

static void sonde(void)                                /* une direction (vt) par image : les quatre d'un coup coutaient 27 lignes */
{
    u16 k, n;
    s16 x, y, dx, dy, d;
    k = vt;
    if (++vt > 4) vt = 0;
    if ((vtyp == T_PATH && k > 2) || (vtyp == T_PATV && k < 3)) return;
    x = vx; y = vy; dx = (s16)(DXD[k] * 16); dy = (s16)(DYD[k] * 16);
    for (n = 0; n < 4 && !mur((s16)(x + dx), (s16)(y + dy)); ++n) { x = (s16)(x + dx); y = (s16)(y + dy); }
    d = (s16)(iabs((s16)(x - hx)) + iabs((s16)(y - hy)));
    if (d > (s16)vlit) { vlit = (u16)d; vdir = k; vtx = (u16)(x >> 4); vty = (u16)(y >> 4); }
}

static void reprend(void)                              /* les yeux se rouvrent */
{
    vlit = 0;
    if (vtyp == T_PATH || vtyp == T_PATV) { vst = V_GARDE; vt = 0; }
    else if (vtyp == T_SENTI && (u16)(vx >> 4) == vsx && (u16)(vy >> 4) == vsy) { vst = V_GARDE; vt = T_ANNONCE + 1; }   /* rien vu : elle se detourne */
    else if (vtyp == T_SENTI) { vst = V_RENTRE; vgx = vsx; vgy = vsy; }
    else if (genre == 2) vst = V_CHASSE;
    else { vst = V_CHERCHE; vt = T_CHERCHE; vgx = (u16)(vx >> 4); vgy = (u16)(vy >> 4); }
}

static void veilleur(void)
{
    s16 dx, dy, d;
    u16 v;
    dx = (s16)(vx - hx); dy = (s16)(vy - hy);
    d = iabs(dx) > iabs(dy) ? (s16)(iabs(dx) + (iabs(dy) >> 1)) : (s16)(iabs(dy) + (iabs(dx) >> 1));
    vd = (u16)d;
    if (nv == 1 || vtour == vi) {                      /* une ligne de vue par image : chacun son tour */
        vvu = (u16)((genre == 2 && allume ? d < PORTEE_LUM : (allume || d < PORTEE)) && vue(vx, vy, hx, hy));
    }
    v = vvu;
    voit = (u16)(v && (allume || lamp_on || d < PRES));
    if (repit) {                                       /* eblouis : yeux fermes ; celui qui a brule Nour s'ecarte */
        voit = 0; vaim = 0;
        if (vst == V_CHASSE) ecarte();
    }
    if (vst == V_GARDE && voit && !devant((s16)-dx, (s16)-dy)) voit = 0;
    switch (vst) {
    case V_DORT:
        if (genre == 2 && allume) { vst = V_REVEIL; vt = vtyp ? T_REVEIL + 20 : T_REVEIL + 100; vlit = 1; break; }   /* la station rallumee les reveille tous */
        if (allume > T_ALLUME - 60) break;             /* un instant pour regarder la salle allumee */
        if (v && ((lamp_on && in_lamp(dx, dy)) || d < 14 || allume)) ++vlit;
        else if (vlit) --vlit;
        if (vlit >= 10) { vst = V_REVEIL; vt = T_REVEIL; vlit = 0; bruit(SFX_REVEIL, 3); }
        break;
    case V_REVEIL:
        if (voit || (genre == 2 && allume)) vlit = 20; else if (vlit) --vlit;
        if (--vt == 0) {
            if (vlit && vtyp) { vst = V_GARDE; vt = vtyp == T_SENTI ? T_TOURNE : 0; }
            else if (vlit) { vst = V_CHASSE; but_nour(); vlost = 0; }
            else { vst = V_DORT; bruit(SFX_PERDU, 2); }    /* lampe eteinte a temps : il se rendort */
            vlit = 0;
        }
        break;
    case V_RECUL:
        if (vt) sonde();
        else if ((u16)(vx >> 4) != vtx || (u16)(vy >> 4) != vty || (vx & 15) != 8 || (vy & 15) != 8) {
            s16 tx, ty;
            tx = (s16)((vtx * 16 + 8) << 4); ty = (s16)((vty * 16 + 8) << 4);
            if (vx16 < tx) { vx16 = (s16)(vx16 + VIT_ECART); if (vx16 > tx) vx16 = tx; } else if (vx16 > tx) { vx16 = (s16)(vx16 - VIT_ECART); if (vx16 < tx) vx16 = tx; }
            if (vy16 < ty) { vy16 = (s16)(vy16 + VIT_ECART); if (vy16 > ty) vy16 = ty; } else if (vy16 > ty) { vy16 = (s16)(vy16 - VIT_ECART); if (vy16 < ty) vy16 = ty; }
            vx = (s16)(vx16 >> 4); vy = (s16)(vy16 >> 4);
        } else if (!repit) reprend();
        break;
    case V_GARDE:
        if (voit) { vst = V_CHASSE; vlost = 0; } else garde(d);
        break;
    case V_CHASSE:
        if (vtyp == T_SENTI && genre == 0) {           /* dans le noir la lampe l'attire, jusqu'a 7 cases de sa porte */
            if (lamp_on || voit) { but_nour(); vlost = 0; }
            if (d > 36 && laisse()) v_marche(VIT_LUM + 3);
            if (!voit && ++vlost > T_PERDU) { vst = V_CHERCHE; vt = 180; bruit(SFX_PERDU, 2); }
            break;
        }
        if (vtyp) {                                    /* patrouille et sentinelle : elles visent sans quitter leur place */
            if (voit) vlost = 0;
            else if (++vlost > T_PERDU) reprend();
            break;
        }
        if (genre == 2) { but_nour(); vlost = 0; if (d > 36) v_marche(viseur == vi ? VIT_LUM - 3 : VIT_LUM); break; }
        if (voit) {
            vlost = 0; but_nour();
            if (d > 36) v_marche(held ? VIT_CHASSE - 6 : VIT_CHASSE - 3);
        } else {
            if (lamp_on || allume) { but_nour(); vlost = 0; }   /* la lampe le guide, meme derriere un mur */
            v_marche(VIT_CHASSE);
            if (++vlost > T_PERDU) { vst = V_CHERCHE; vt = T_CHERCHE; bruit(SFX_PERDU, 2); }
        }
        break;
    case V_CHERCHE:
        if (voit) { vst = V_CHASSE; vlost = 0; break; }
        if (vtyp != T_SENTI || laisse()) v_marche(VIT_CHERCHE);
        if (--vt == 0) { vst = V_RENTRE; vgx = vsx; vgy = vsy; }
        break;
    case V_RENTRE:
        if (voit) { vst = V_CHASSE; vlost = 0; break; }
        v_marche(VIT_CHERCHE);
        if (!vmoving && (u16)(vx >> 4) == vsx && (u16)(vy >> 4) == vsy) {
            vst = vtyp ? V_GARDE : V_DORT; vlit = 0;
            if (vtyp) vt = T_ANNONCE + 1;              /* rien vu : elle se detourne tout de suite, l'attente paie */
        }
        break;
    }
    /* visee : le rayon part, puis chauffe */
    if (vst == V_CHASSE && voit && (viseur == SANS || viseur == vi)) {   /* un seul vise a la fois */
        viseur = vi;
        if (vaim == 0) bruit(SFX_VU, 4);
        if (vaim < T_VISEE) ++vaim;
    } else if (vaim) vaim = (u16)(vaim > 4 ? vaim - 4 : 0);
    if (!vaim && viseur == vi) viseur = SANS;
    /* oeil ouvert sans visee : tic de plus en plus rapide quand il approche */
    if (vst >= V_CHASSE && vst != V_GARDE && !vaim) {
        if (tic_t) --tic_t;
        else if (vst != V_RECUL) { bruit(SFX_TIC, 1); tic_t = (u16)(6 + (d >> 1)); }
    }
    if (vst != V_DORT) eveil = 1;
}

static void veilleurs(void)
{
    u16 i;
    eveil = 0;
    if (++vtour >= nv) vtour = 0;
    for (i = 0; i < nv; ++i) { v_prend(i); PROF(8 + i * 2); veilleur(); PROF(9 + i * 2); }
    if (viseur == SANS && nv > 1) {                    /* sinon le plus proche des eveilles */
        u16 b, k, d;
        const struct veil *p;
        b = 0; k = 9999;
        for (i = 0; i < nv; ++i) {
            p = i == vi ? &cur : &tab[i];
            d = p->z_vst == V_DORT ? (u16)(p->z_vd + 1000) : p->z_vd;
            if (d < k) { k = d; b = i; }
        }
        v_prend(b);
    }
    v_prend(viseur != SANS ? viseur : vi);              /* lumiere et bandeau suivent celui qui vise */
    vise = viseur != SANS ? vaim : 0;
    held = (u16)(viseur != SANS && vaim >= T_VISEE);
}

/* ------------------------------------------------------------------ Nour */
static const s8 __far ANG[16] = {      /* bits haut 1, bas 2, gauche 4, droite 8 -> angle 0..63 ou -1 */
    -1, 48, 16, -1, 32, 40, 24, 32, 0, 56, 8, 0, -1, 48, 16, -1 };
static const s8 __far MVX[16] = { 0, 0, 0, 0, -16, -11, -11, -16, 16, 11, 11, 16, 0, 0, 0, 0 };
static const s8 __far MVY[16] = { 0, -16, 16, 0, 0, -11, 11, 0, 0, -11, 11, 0, 0, -16, 16, 0 };

static void nour(void)
{
    s16 v, dx, dy, n, a, k;
    u16 c0, c1;
    a = ANG[keys & 15];
    strafe = (u16)((keys & K_A) && !a_lock);
    if (!(keys & K_A)) a_lock = 0;
    moving = (u16)(a >= 0);
    colle = 0;
    if (!repit)
                                           /* 1 + le Veilleur a portee de main, le seul que bloque() teste */
    for (n = 0; n < (s16)nv; ++n) {
        const struct veil *p;
        p = n == (s16)vi ? &cur : &tab[n];
        if (iabs((s16)(hx - p->z_vx)) < 26 && iabs((s16)(hy - p->z_vy)) < 26) colle = (u16)(n + 1);
    }
    if (moving) {
        if (!strafe) {
            face = (keys & K_LEFT) ? 3 : (keys & K_RIGHT) ? 2 : (keys & K_UP) ? 1 : 0;
            k = (s16)((a - (s16)lamp_a) & 63);
            if (k) {
                if (k <= 32) lamp_a = (u16)((lamp_a + (k < 4 ? k : 4)) & 63);
                else lamp_a = (u16)((lamp_a - (64 - k < 4 ? 64 - k : 4)) & 63);
            }
        }
        v = strafe ? VIT_RECUL : VIT;
        dx = (s16)((MVX[keys & 15] * v) >> 4); dy = (s16)((MVY[keys & 15] * v) >> 4);
        if (dx) {
            n = (s16)((px16 + dx) >> 4);
            c0 = bloque(n, hy);
            if (!c0) { px16 = (s16)(px16 + dx); hx = n; }
            else if (!dy && c0 == 1) {                            /* coin : glisse vers l'ouverture */
                c0 = bloque(hx, (s16)(hy - 1)); c1 = bloque(hx, (s16)(hy + 1));
                for (k = 2; k <= 6; k += 2) {
                    if (!c0 && !bloque(n, (s16)(hy - k))) { --hy; py16 = (s16)(hy << 4); break; }
                    if (!c1 && !bloque(n, (s16)(hy + k))) { ++hy; py16 = (s16)(hy << 4); break; }
                }
            }
        }
        if (dy) {
            n = (s16)((py16 + dy) >> 4);
            c0 = bloque(hx, n);
            if (!c0) { py16 = (s16)(py16 + dy); hy = n; }
            else if (!dx && c0 == 1) {
                c0 = bloque((s16)(hx - 1), hy); c1 = bloque((s16)(hx + 1), hy);
                for (k = 2; k <= 6; k += 2) {
                    if (!c0 && !bloque((s16)(hx - k), n)) { --hx; px16 = (s16)(hx << 4); break; }
                    if (!c1 && !bloque((s16)(hx + k), n)) { ++hx; px16 = (s16)(hx << 4); break; }
                }
            }
        }
        if ((++walk & 15) == 8 && genre != 1) bruit(SFX_PAS, 0);
    } else walk = 0;
    if ((press & K_B) && genre == 0) { lamp_on ^= 1; bruit(SFX_CLIC, 2); hud_dirty = 1; }
}

static u16 pres(u16 cx, u16 cy)
{
    return (u16)((u16)(hy - (cy << 4) + 5) < 27 && (u16)(hx - (cx << 4) + 6) < 29);   /* a moins de 14 et 15 px du centre */
}

static void objets(void)
{
    u16 i;
    near_obj = 0;
    if (!fuse && !plein && pres(P_FUS_X, P_FUS_Y)) near_obj = 1;
    else if (!plein && pres(P_SUP_X, P_SUP_Y + 1)) near_obj = 2;
    else if (!allume && pres(P_INT_X, P_INT_Y + 1)) near_obj = 3;
    else if (!NAD.travail[1] && pres(P_MEM_X, P_MEM_Y)) near_obj = 4;
    if (!(press & K_A) || !near_obj) return;
    a_lock = 1;
    if (near_obj == 4) { NAD.travail[1] = 1; bruit(SFX_PRISE, 6); }   /* memoire : comptee seulement en sortant vivant */
    else if (near_obj == 1 && genre == 2) {                 /* la cellule : tout se rallume, le sas s'ouvre, ils se reveillent */
        plein = 1; porte_t = 1; allume = T_ALLUME; iris = 0; bruit(SFX_INTER, 7); state = ST_PAN; st_t = 0;
    } else if (near_obj == 1) {
        fuse = 1; hud_dirty = 1; bruit(SFX_PRISE, 5);
        for (i = 0; i < nv; ++i) {                     /* le bruit tire les dormeurs du sommeil : ils viennent voir ici */
            v_prend(i);
            if (vst == V_DORT && vd < 150) { vst = V_CHERCHE; vt = T_CHERCHE + 80; but_nour(); }
        }
    } else if (near_obj == 2) {
        if (fuse) {
            fuse = 0; plein = 1; porte_t = 1; hud_dirty = 1;
            put4(P_SUP_X, P_SUP_Y, E_SUPPORT + 4); bruit(SFX_PORTE, 6);
        } else bruit(SFX_REFUS, 3);
    } else {
        allume = T_ALLUME; iris = 0; bruit(SFX_INTER, 5);
        put4(P_INT_X, P_INT_Y, E_INTER + 4);
        if (!vu_visite) { vu_visite = 1; NAD.travail[0] |= (u8)(1 << salle); state = ST_PAN; st_t = 0; }
    }
}

/* ------------------------------------------------------------------ deroulement */
static void camera(s16 tx, s16 ty, u16 sh)
{
    s16 x, y;
    x = (s16)(tx - 80); y = (s16)(ty - 72);
    if (x < 0) x = 0;
    if (x > 96) x = 96;
    if (y < 0) y = 0;
    if (y > (s16)camy_max) y = (s16)camy_max;
    cx16 = (s16)(cx16 + (((x << 4) - cx16) >> sh)); cy16 = (s16)(cy16 + (((y << 4) - cy16) >> sh));
    cam_x = (s16)((cx16 + 8) >> 4); cam_y = (s16)((cy16 + 8) >> 4);
    if (genre == 1 && rang_vu && (u16)(cam_y >> 4) < rang_vu + 1) { --rang_vu; rangee(rang_vu); }   /* salle haute : une rangee d'avance */
}

static void fin(u16 res);
static const s8 __far REGX[4] = { 0, 0, 28, -28 };
static const s8 __far REGY[4] = { 24, -24, 0, 0 };

static void fin(u16 res)                               /* noir complet, puis le socle */
{
    u16 f;
    f = frame;
    while ((u16)(frame - f) < 2) ;
    NADIR_FIN(res);
}

static void game(void)
{
    u16 k;
    if (state == ST_PAUSE) {
        if (press & K_OPT) { state = ST_PLAY; dire(M_RIEN); press = 0; }
        else {                                         /* tout est fige : ni compte a rebours, ni dessin ; seul le message alterne */
            if (press & K_B) { R8(0x8030) = 0; R16(0x83E0) = 0; fin(RES_QUITTE); }
            if ((frame & 63) == 0) dire(msg == M_PAUSE ? M_QUITTER : M_PAUSE);
            if (hud_dirty) { hud(); hud_dirty = 0; }
            return;
        }
    } else ++st_t;
    if (flash) --flash;
    if (repit) --repit;
    switch (state) {
    case ST_OPEN:
        if (st_t > 20) { state = ST_PLAY; st_t = 0; }
        break;
    case ST_PLAY:
        if (press & K_OPT) { state = ST_PAUSE; dire(M_PAUSE); break; }
        ++temps; ++NAD.temps;
        nour();
        if (genre == 1) { fuite(); goto chaleur; }
        objets();
        if (state != ST_PLAY) break;
        if (genre == 0 && allume && --allume == 0) { put4(P_INT_X, P_INT_Y, E_INTER); bruit(SFX_CLIC, 3); }
        PROF(0);
        veilleurs();
        PROF(1);
    chaleur:
        if (held) {
            if (genre != 1 || repit <= T_REPIT - T_FROID) expo += genre == 0 && salle ? EXPO_NOIR : EXPO_PLUS;   /* fuite : 60 images pour se degager */
            if (genre != 1 && !repit && iabs((s16)(hx - vx)) + iabs((s16)(hy - vy)) < 28) expo += EXPO_PLUS;   /* colle a l'oeil : double */
            ++held_t;
            if ((held_t & 7) == 0) bruit(SFX_GRESILLE, 1);
            if (expo >= EXPO_MAX) {
                expo = EXPO_MAX / 2; --NAD.coque; ++NAD.touches; flash = T_FLASH; repit = T_REPIT; hud_dirty = 1; bruit(SFX_BRULE, 7);
                if (!NAD.coque) { state = ST_DYING; st_t = 0; }
            }
        } else {
            held_t = 0;
            if (genre == 0 && !lamp_on) expo = expo > EXPO_MOINS ? (u16)(expo - EXPO_MOINS) : 0;   /* le sombre est l'abri : deux fois plus vite */
            if (expo > EXPO_MOINS) expo -= EXPO_MOINS; else expo = 0;
        }
        NAD.expo = (u8)(expo >> 6);
        if ((temps & 63) == 0) { NAD.expo_somme += expo >> 6; ++NAD.expo_n; }
        if (porte_t && porte_t < 40) {
            ++porte_t;
            if (porte_t == 16) put4(P_POR_X, P_POR_Y, E_PORTE + 4);
            if (porte_t == 32) {                       /* le Z80 garde ce mur : seule Nour passe */
                put4(P_POR_X, P_POR_Y, E_PORTE + 8);
                col[P_POR_Y * 16 + P_POR_X] = 0; porte_ok = 1; hud_dirty = 1;
            }
        }
        if (genre != 1 && porte_ok && hy < P_POR_Y * 16 + 12) { state = ST_EXIT; st_t = 0; held = 0; vaim = 0; }
        break;
    case ST_DEMO: demo(); break;
    case ST_PAN:                                       /* visite : la porte, le fusible, retour ; A coupe */
        if (st_t < 62) camera(P_POR_X * 16 + 8, P_POR_Y * 16 + 8, 4);
        else if (st_t < 134 && genre == 0) camera(P_FUS_X * 16 + 8, P_FUS_Y * 16 + 8, 4);
        else camera(hx, hy, 3);
        if (st_t > (genre ? 100 : 164) || (st_t > 10 && (press & K_A))) { state = ST_PLAY; st_t = 0; a_lock = 1; }
        break;
    case ST_EXIT:
        if (st_t > 60) {
            if (salle + 1 >= NSALLES) {
                if (NAD.travail[1]) NAD.memoires |= MEM_STATION;
                fin(RES_GAGNE);
            }
            ++salle; start_room(); draw();             /* sous ecran noir : la fenetre est fermee */
        }
        break;
    case ST_DYING:
        held = 0; vaim = 0;
        if (st_t > 70) fin(RES_PERDU);
        break;
    }
    if (genre == 1) fuite_camera();
    else if (state == ST_PLAY || state == ST_OPEN) camera((s16)(hx + REGX[face]), (s16)(hy + REGY[face]), 4);
    if (genre == 0 || (genre == 2 && !allume)) lampe_mur();
    k = !eveil ? 0 : vst == V_REVEIL ? ((frame & 4) ? 1 : 0) : vst == V_GARDE ? 1 : (vaim || (tic_t > 3)) ? 2 : 1;
    if (k != oeil_vu) { oeil_vu = k; hud_dirty = 1; }
    if (hud_dirty && flash != T_FLASH) { hud(); hud_dirty = 0; }   /* image d'apres : la perte de coque est deja la plus chere */
    barre();
}

/* ------------------------------------------------------------------ dessin */
#include "fuite.inc"
#pragma section code f_ramc
static void spr(u16 f, s16 x, s16 y, u16 mir)
{
    const u8 __far *d;
    u16 n, a;
    u8 dx, attr;
    if (x <= -16 || x >= 160 || y <= -16 || y >= HUD_LINE) return;
    d = SPR_D + SPR_ST[f];
    n = SPR_N[f];
    while (n--) {
        if (nspr >= 64) return;
        dx = d[0]; attr = d[2];
        if (mir) { dx = (u8)(8 - dx); attr ^= 0x80; }
        a = (u16)(SHOAM + nspr * 4);
        R8(a) = d[3]; R8(a + 1) = attr; R8(a + 2) = (u8)(x + dx); R8(a + 3) = (u8)(y + HUD_H + d[1]);
        R8(SHPAL + nspr) = d[4];
        ++nspr;
        d += 5;
    }
}

#pragma section code f_code
static void draw(void)
{
    s16 nx, ny, ex, ey, dx, dy, l, d, a0, a1;
    s16 l2;
    u16 k, f, m;
    const struct veil *p;
    nspr = 0;
    win_back = (u16)(win_front ^ 1);
    nx = (s16)(hx - cam_x); ny = (s16)(hy - cam_y);
    ex = (s16)(vx - cam_x); ey = (s16)(vy - cam_y);
    dx = (s16)(nx - ex); dy = (s16)(ny - ey);
    l = iabs(dx) > iabs(dy) ? (s16)(iabs(dx) + (iabs(dy) * 3 >> 3)) : (s16)(iabs(dy) + (iabs(dx) * 3 >> 3));
    if (l < 1) l = 1;
    /* devant : bulle A, puis rayon, puis Nour, objets, Veilleur */
    if (near_obj && state == ST_PLAY && (frame & 48)) spr(near_obj != 2 || fuse ? F_BULLE : F_MANQUE, (s16)(nx + 5), (s16)(ny - 18), 0);
    if (genre != 1) for (k = 0; k < nv; ++k) {
        p = k == vi ? &cur : &tab[k];
        d = (s16)(p->z_vx - cam_x); l2 = (s16)(p->z_vy - cam_y);
        if (p->z_vst == V_REVEIL) spr(F_EXCL, (s16)(d - 4), (s16)(l2 - 18), 0);
        else if (p->z_vst == V_GARDE && !repit) {                 /* le regard : un point qui part de l'oeil */
            m = p->z_vdir;
            if (p->z_vtyp == T_SENTI && p->z_vt < T_ANNONCE && (frame & 4)) m = p->z_vsuiv;
            f = (u16)(12 + (frame >> 1 & 15));
            spr(F_DOT, (s16)(d + DXD[m] * (s16)f - 4), (s16)(l2 + DYD[m] * (s16)f - 4), 0);
        }
    }
    if (vaim) {                                        /* gouttes de lumiere : elles avancent vers Nour */
        d = (s16)((u16)l * vaim / T_VISEE);
        for (k = 0; k < 5; ++k) {
            m = (u16)(((u16)(frame << 1) + k * 24) % 120);
            if ((s16)m < d && m > 6) spr(F_DOT, (s16)(ex + (s16)(dx * (s16)m) / l - 4), (s16)(ey + (s16)(dy * (s16)m) / l - 4), 0);
        }
    } else if (vst >= V_CHASSE && !allume && genre == 0 && state == ST_PLAY && l > 18 && (frame & (l > 64 ? 16 : 8))) {
        spr(F_DOT, (s16)(nx - (s16)(dx * 11) / l - 4), (s16)(ny - (s16)(dy * 11) / l - 4), 0);   /* il est eveille, par la */
    }
    f = face == 1 ? F_N10 : face >= 2 ? F_N20 : F_N00;  /* 4 images par sens : repos, pas, pas, agir */
    k = (u16)((walk >> 3) & 3);
    if (k & 1) f += (u16)((k + 1) >> 1);
    else if (!moving && a_lock && (keys & K_A)) f += 3;
    m = (u16)(face == 3);
    if (state != ST_DYING || !(st_t & 2)) spr(f, (s16)(nx - 8), (s16)(ny - 9), m);
    if (genre == 0 && !lamp_on && !NAD.travail[1] && P_MEM_X < 16 && (frame & 32)) {   /* la memoire ne se devine que dans le noir */
        d = (s16)(P_MEM_X * 16 + 8 - hx); l2 = (s16)(P_MEM_Y * 16 + 8 - hy);
        a0 = iabs(d) > iabs(l2) ? iabs(d) : iabs(l2);
        if (a0 < 52) {
            if (a0 > 10) { d = (s16)(d * 9 / a0); l2 = (s16)(l2 * 9 / a0); }
            spr(F_LUEUR, (s16)(nx + d - 4), (s16)(ny + l2 - 4), 0);
        }
    }
    if (genre != 1 && !fuse && !plein) spr(F_FUS, (s16)(P_FUS_X * 16 - cam_x), (s16)(P_FUS_Y * 16 - cam_y - ((frame >> 4) & 1)), 0);
    if (genre != 1) for (k = 0; k < nv; ++k) {
        p = k == vi ? &cur : &tab[k];
        d = (s16)(p->z_vx - cam_x - 8); l2 = (s16)(p->z_vy - cam_y - 8);
        if (p->z_vst != V_DORT) l2 = (s16)(l2 - ((frame >> 3) & 1));
        a0 = 0; a1 = 0;                                /* l'oeil glisse du cote ou il regarde */
        if (p->z_vst == V_GARDE) {
            f = p->z_vdir;
            if (p->z_vtyp == T_SENTI && p->z_vt < T_ANNONCE && (frame & 8)) f = p->z_vsuiv;
            a0 = (s16)(DXD[f] * 2); a1 = (s16)(DYD[f] * 2);
        } else if (p->z_vst >= V_CHASSE) {
            a0 = (s16)(hx > p->z_vx + 8 ? 2 : hx < p->z_vx - 8 ? -2 : 0); a1 = (s16)(hy > p->z_vy + 8 ? 2 : hy < p->z_vy - 8 ? -2 : 0);
        }
        if (p->z_vst == V_CHASSE && viseur == k) spr(F_O_BRAQUE, (s16)(d + (a0 >> 1)), (s16)(l2 + (a1 >> 1)), 0);
        else {
            f = p->z_vst == V_DORT || repit > 8 ? F_O_FERME : p->z_vst == V_REVEIL && p->z_vt > 24 ? F_O_MI : F_O_OUVERT;
            spr(f, (s16)(d + 4 + a0), (s16)(l2 + 4 + a1), 0);
        }
        spr(p->z_vst == V_DORT ? F_CORPS : F_CORPS_E, d, l2, 0);
    } else fuite_sprites();
    for (k = nspr; k < 64; ++k) { R16(SHOAM + k * 4) = 0; R16(SHOAM + 2 + k * 4) = 0; }
    /* lumiere */
    PROF(5);
    lt_t0 = R8(0x8009);
    a0 = ext0[win_back]; a1 = ext1[win_back];
    ext0[win_back] = 0; ext1[win_back] = 0;
    out_pal = held ? 1 : 0;
    out_out = flash ? ((flash & 2) ? 0x26C : 0x014) : NOIR;
    if (genre == 1) fuite_lumiere(nx, ny);
    else if (state == ST_DEMO) {
        s16 px, py;
        px = (s16)(PANN_X * 16 + 8 - cam_x); py = (s16)(PANN_Y * 16 + 8 - cam_y);
        if (st_t < 6 || st_t >= DM_FIN - 6) ;
        else if (st_t >= DM_PANN && st_t < DM_VA) { if (demo_lit()) lt_table(px, (s16)(py - GLOW), (s16)(2 * GLOW + 1), HALO_20); }
        else if (demo_lit()) lt_beam(ex, ey, px, py, 1);
        else lt_beam(ex, ey, (s16)(P_POR_X * 16 + 8 - cam_x), (s16)(P_POR_Y * 16 + 8 - cam_y), 1);
    } else if (state == ST_EXIT) {
        if (st_t < 40) lt_table(nx, (s16)(ny - GLOW), (s16)(2 * GLOW + 1), HALO_20);
    } else if (state == ST_OPEN || state == ST_DYING) {
        k = state == ST_OPEN ? st_t : (u16)(st_t < 40 ? 20 : 0);
        if (k >= 14) lt_lampe(nx, ny);
        else if (k >= 6) lt_table(nx, (s16)(ny - GLOW), (s16)(2 * GLOW + 1), HALO_20);
    } else if (allume && !(allume < 90 && (allume & 12) == 4)) {
        if (iris < 300) iris += 6;                      /* 300 : couvre l'ecran meme si Nour est hors champ (visite) */
        if (!held) out_pal = 2;
        lt_rect((s16)(nx - (s16)iris), (s16)(ny - (s16)iris), (s16)(nx + (s16)iris), (s16)(ny + (s16)iris));
    } else if (vaim) {
        lt_beam(ex, ey, nx, ny, held);
    } else if (lamp_on) {
        lt_lampe(nx, ny);
    } else {
        lt_table(nx, (s16)(ny - GLOW_OFF), (s16)(2 * GLOW_OFF + 1), HALO_12);
    }
    lt_reste(a0, a1);
    k = R8(0x8009);                                    /* cout de la lumiere, en lignes (199 par image) */
    k = (u16)(k >= lt_t0 ? k - lt_t0 : k + 199 - lt_t0);
    if (k > light_cost) light_cost = k;
    out_cx = (u16)cam_x; out_cy = (u16)cam_y;
}
