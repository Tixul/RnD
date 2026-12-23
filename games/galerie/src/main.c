/* GALERIE (23/12/2026). Une descente en 3D dans une galerie de mine, 60 images/s,
 * sur le moteur du labo RASTER-POLYGONS (console OK le 21/12) : AUCUN pixel dessine, les deux
 * plans sont des rangees de couleur unie que la micro-DMA fait glisser a chaque ligne.
 *
 * Deux GENRES d'image, choisis par tampon :
 *   genre 0 = OBJET (titre) : le cube plein et ombre du labo ; canal 0 -> defilement 0x8032,
 *             canal 1 -> FENETRE 0x8002 (silhouette). La fenetre coupe aussi les sprites : le
 *             titre en sprites reste au-dessus du cube (lignes 4..19, cube sous la ligne 24).
 *   genre 1 = LIEU (jeu) : la galerie vue de l'interieur. Ligne = mur gauche | plafond, sol ou
 *             fond | mur droit : 2 bords, un par plan. Fenetre PLEINE = sprites libres partout.
 *             Canal 1 -> 0x8304 (plan 2, palette 0, couleurs 2-3) : la couleur du milieu A CHAQUE
 *             LIGNE (poutres, traverses qui defilent, brouillard). Murs : 8 teintes par rangee.
 * Les rochers et gemmes sont des sprites (4 tailles, 3 palettes selon la distance).
 * Le texte du bas (lignes 136..151) est dans le plan 2 (rangees 26-27), pas en sprites.
 * Musique et bruitages : pilote Z80 ultraleger commun (son.inc), la musique reste sur le Z80.
 *
 * File de TROIS tampons (labo) : le jeu avance d'une image par tampon produit.
 * v3 : la table de DEFILEMENT par ligne de la galerie (genre 1) est remplie par le Z80 dans SA RAM
 * (z80_galerie.py) et lue la par le micro-DMA canal 0 ; le TLCS ne fait plus que le decoupage en
 * sous-intervalles (10 octets chacun dans le bloc du tampon) ; couleurs (canal 1) toujours ici.
 * RAM fixe : 0x6000..0x6013 (dma.asm), 0x6020..0x605F (poly.asm, noyaux en RAM 0x6810),
 * 0x6080..0x653F (3e tampon), 0x6540..0x680F (sprites des 3 tampons), (v3 : tables des bords SXT et V8T
 * dans la RAM du Z80, 0x5F00..0x5FCF libre pour le C chaud), 0x5FD0..0x5FEF (masques des acteurs, poly.asm _tri_draw), 0x6014..0x601F + 0x6038..0x603F + 0x6060..0x6070 (parametres des noyaux). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef signed char s8;
typedef short s16;
typedef long s32;
#include "font.h"
#include "tables.h"
#include "son.h"
#include "son.inc"
#include "z80img.h"
#define FONT_BASE 448
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define BACK 0x0211            /* titre : fond hors du cube (fenetre) */
#define NSPR 48
#define SHADOW 0x6540UL
#define SHSZ 240               /* 48 x 4 octets OAM + 48 palettes */
#define NOBJ 10
#define ZSPAWN 1150
#define ACT_T0 64              /* tuiles des acteurs 3D : 64 par tampon (64..255) */
#define ACT_NT 64
#define NFRESH 2               /* acteurs recalcules par tampon au plus (v3 : le 2e SEULEMENT si le temps le permet) */
#define OPT_NEED 500           /* v3 : 2e recalcul seulement s'il reste >= OPT_NEED lignes avant l'echeance du tampon */
#define MUL16(a, b) ((s32)(s16)(a) * (s32)(s16)(b))   /* 16x16 : pas de C9H_mulls */

extern void dma_arm(void);
extern void dma_stop(void);
extern u16 dma_left0(void);
extern u16 dma_left1(void);

volatile u16 frame, fdraw, black;
volatile u16 front, have_front, made, taken, wr, missed, missed_z;
#define ST_HI ((s16)-18432)                 /* (160 + EB) << 8 = 0xB800 (EB = 24, verifie a la compilation) */
typedef char st_hi_suppose_eb_24[(EB == 24) ? 1 : -1];
s16 prm_b[3][6];                        /* banc : parametres de chaque tampon (jumeau) */
volatile u16 cost_logic, cost_draw, cost_vbl;
volatile u16 cost, cost_max, cost_acc, cost_last, cost_n, left_max;
u16 tab_kind[3], tab_flash[3], buf_kind[3], newbuf;
u8 buf0[1216], buf1[1216];             /* table de defilement + table du canal 1 */
#define BUF2 0x6080UL
u8 *bufs[3];
u16 pal[3][NSLOT];
s16 sxy[16];
#define sx sxy
#define sy (sxy + 8)
s16 cut[2 + 4 * NSLOT];
u8 ne[NSLOT], eleft[4 * NSLOT];
s16 eyt[4 * NSLOT], eyb[4 * NSLOT], ext[4 * NSLOT], esl[4 * NSLOT];
s16 fnext[NSLOT];
s16 fy0[NSLOT], fy1[NSLOT];
u16 cl[NSLOT], cr[NSLOT];
u8 used[8];
s16 drawn0[3], drawn1[3];
extern void poly_run(void);
extern void poly_end(void);
extern void xform_run(void);
extern void copyw(void);
extern void sdiv(void);
extern void muls16(void);
extern void act_draw(void), spr_blk(void);
extern u16 sb_t, sb_n, sb_rs, sb_cs, sb_p;
extern s16 sb_x, sb_y;
extern u32 ad_v, ad_n, ad_f;
extern u16 ad_nv, ad_nf;
extern s16 ad_ca, ad_sa, ad_cb, ad_sb, ad_k, ad_c8, ad_lx, ad_ly, ad_lz;
u32 xform_ram;
#define RAM_POLY 0x6810UL       /* noyaux : 0x6810..0x69CF ; pile mesuree au-dessus de 0x6B00 */
u16 poly_size;
u16 t_buf, n_opt, n_opt_skip, gal_posted, cost_gal;   /* + galerie posee tot (avant les acteurs), son cout */
          /* v3 : debut du tampon (lignes) ; 2e recalculs faits / abandonnes */
/* v3 : travaux du Z80 (z80_galerie.py : protocole et carte memoire) */
u16 zp, znsub;                          /* bloc du tampon en cours d'ecriture (RAM du Z80) */
u8 zjobw, zdone, jseq[3];               /* travaux poses ; finis (lu en VBlank) ; numero du travail de chaque tampon */

/* etat du jeu */
#define ST_TITRE 0
#define ST_JEU 1
#define ST_DEMO 2
#define ST_FIN 3
u16 kind, want_kind, state, st_t, keys, prev_keys, rng;
s16 g_vx, g_vy, g_px, g_py, g_flash;   /* lus par tunnel() */
u16 camz;
s16 px16, py16, pvx, pvy, cur_x, cur_y, tgt_x, tgt_y, curve_t, speed, spawn_acc, invul, shake;
u16 lives, gems, sp_sub;
u32 score, hiscore;
u16 dist_k, gap_k, score_k, base_k;          /* compteurs : pas de division 32 bits */
u8 o_t[NOBJ], o_m[NOBJ], o_ay[NOBJ], o_ax[NOBJ];   /* acteurs 3D : modele, 2 angles */
u8 act_n[3], act_log[3][NOBJ][5];       /* banc : acteurs dessines par tampon (modele, angles, rayon, tuile) */
u8 o_pt[NOBJ], o_pf[NOBJ], o_age[NOBJ], o_la[NOBJ], o_lx[NOBJ], o_lr[NOBJ];   /* derniere image temps reel */
u16 dob_prev;                           /* tampon du dernier draw_objs */
s16 o_x[NOBJ], o_y[NOBJ], o_z[NOBJ], o_sx[NOBJ], o_sy[NOBJ];
s16 k_x[4], k_y[4], k_t[4];            /* etincelles */
u16 hud_dirty;

extern const u8 _RamcROM_START;
extern const u8 _RamcROM_END;
extern u8 _RamcRAM_START;
extern const u8 _RamAROM_START;
extern const u8 _RamAROM_END;
extern const u8 _RamBROM_START;
extern const u8 _RamBROM_END;
extern u8 _RamARAM_START;
extern u8 _RamBRAM_START;

#pragma section code f_ramc
u16 ebs[4 * NSLOT];
#define at(e, y) ((u16)(ebs[e] + (u16)((u16)esl[e] * (u16)(y))))

static void __interrupt vblank(void);
static void empty(u8 *buf, s16 y0, s16 y1);

static u16 now_line(void)
{
    u16 f, t;
    do { f = frame; t = R8(0x8009); } while (t == 152 || t == 153 || f != frame);
    return (u16)(f * 199u + (t >= 152 ? t - 152 : t + 47));
}
void compute(u16 f, u16 b);
void tunnel(u16 b);
static void logic(u16 b);
static void set_kind(u16 k);
static void init_buf(u16 b, u16 k);
static void hud_row(u16 row, const char __far *s);
static void copyw_(u32 src, u8 *dst, u16 n);

#pragma section code f_code

void main(void)
{
    u16 i, b, t0, t1, d;
    for (i = 0x4000; i < 0x6810; i += 2) R16(i) = 0;   /* la console ne vide pas la RAM */
    for (i = 0x6AA0; i < 0x6B80; i += 2) R16(i) = 0xA5A5;   /* banc : profondeur de pile */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    son_init(Z80_IMG, Z80_IMG_LEN);                    /* AVANT toute autre ecriture en RAM Z80 ; musique + galerie */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) {                          /* tuile 0 vide, 1..3 couleur unie */
        R16(0xA000 + i * 2) = 0;
        R16(0xA010 + i * 2) = 0x5555; R16(0xA020 + i * 2) = 0xAAAA; R16(0xA030 + i * 2) = 0xFFFF;
    }
    for (i = 0; i < sizeof(TILES); ++i) R8(0xA000 + T_TITLE * 16 + i) = TILES[i];
    for (i = 0; i < sizeof(FONT); ++i) {               /* police, fond opaque (couleur 2) */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) {
        R16(0x8202 + i * 8) = SPRPAL[i * 3]; R16(0x8204 + i * 8) = SPRPAL[i * 3 + 1];
        R16(0x8206 + i * 8) = SPRPAL[i * 3 + 2];
    }
    R16(0x8300 + 15 * 8 + 2) = 0x0DEF; R16(0x8300 + 15 * 8 + 4) = 0x0000;   /* texte du bas */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0;
    for (i = 0; i < 8; ++i) R16(0x83F0 + i * 2) = BACK;
    bufs[0] = buf0; bufs[1] = buf1; bufs[2] = (u8 *)BUF2;
    {   /* C chaud (section f_ramc) copie a son adresse en RAM (apres les variables) */
        const u8 __far *s_;
        u8 *d_;
        s_ = (const u8 __far *)&_RamcROM_START; d_ = &_RamcRAM_START;
        while (s_ < (const u8 __far *)&_RamcROM_END) *d_++ = *s_++;
        s_ = &_RamAROM_START; d_ = &_RamARAM_START;
        while (s_ < &_RamAROM_END) *d_++ = *s_++;
        s_ = &_RamBROM_START; d_ = &_RamBRAM_START;
        while (s_ < &_RamBROM_END) *d_++ = *s_++;
    }
    {   /* noyau assembleur en RAM (poly.asm) */
        const u8 __far *src;
        src = (const u8 __far *)poly_run;
        poly_size = (u16)((u32)poly_end - (u32)poly_run);
        xform_ram = RAM_POLY + ((u32)xform_run - (u32)poly_run);
        for (i = 0; i < poly_size; ++i) R8(RAM_POLY + i) = src[i];
    }
    ad_lx = LX; ad_ly = LY; ad_lz = LZ;
    for (i = 0; i < 8; ++i) {                       /* masques des acteurs (poly.asm _tri_draw) */
        R16(0x5FD0 + i * 2) = (u16)(0xFFFFu >> (i * 2));
        R16(0x5FE0 + i * 2) = (u16)(0xFFFFu << (14 - i * 2));
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    rng = 0x1234; hiscore = 0;
    state = ST_TITRE; st_t = 0; kind = 1; want_kind = 0;
    black = 1;
    /* Timer0 : broche HBlank (T0CLK 00), TREG0 = 1 -> INTT0 a chaque ligne. Timer1 : compte les
     * coincidences du Timer0 (T1CLK 00), TREG1 = 1 -> INTT1 a chaque ligne aussi. DMA seulement. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (prouve console) */
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    hud_row(ROW_HUD, "     A : DESCENDRE  ");
    hud_dirty = 1;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (want_kind != kind) set_kind(want_kind);
        /* un tampon a l'ecran, deux au plus en attente ; made/taken : un seul ecrivain chacun */
        if ((u16)(made - taken) < 2) {
            b = wr;
            if (buf_kind[b] != kind) init_buf(b, kind);
            t0 = now_line(); t_buf = t0;
            gal_posted = 0;
            logic(b);
            if (want_kind != kind) continue;           /* changement de genre : rien a montrer */
            t1 = now_line(); cost_logic = (u16)(t1 - t0);
            if (kind == 0) compute(fdraw, b); else if (!gal_posted) tunnel(b);
            t1 = now_line(); cost_draw = (u16)(t1 - t0 - cost_logic);
            d = (u16)(t1 - t0);
            cost = d;
            if (d > cost_max && frame > 8 && state != ST_TITRE) cost_max = d;
            cost_acc += d; ++cost_n;
            tab_kind[b] = kind; tab_flash[b] = (u16)g_flash;
            fdraw += 2;                                /* 30 images/s : le cube avance de 2 pas */
            wr = (u16)(b == 2 ? 0 : b + 1);
            ++made;
        }
    }
}

/* Changement de genre : ecran noir (fenetre de largeur 0, DMA arretee), cartes des plans
 * refaites, file videe. */
static void set_kind(u16 k)
{
    u16 f, i, r, c, e;
    black = 1;
    f = frame;
    while ((u16)(frame - f) < 2) R8(0x6F) = 0x4E;
    /* le Z80 finit ses travaux en cours (2 au plus) : aucun bloc reecrit pendant qu'il le lit ;
     * sondage espace (chaque acces suspend le Z80) */
    while (R8(Z_JOBR) != zjobw && (u16)(frame - f) < 60) { for (i = 0; i < 64; ++i) R8(0x6F) = 0x4E; }
    for (r = 0; r < 32; ++r) {
        if (r == ROW_HUD || r == ROW_HUD + 1) continue;
        for (c = 0; c < 32; ++c) { R16(0x9800 + (r * 32 + c) * 2) = 0; R16(0x9000 + (r * 32 + c) * 2) = 0; }
    }
    if (k == 0) {
        /* plan 2 rangee r = (a | b), a = r / NSLOT + 1, b = r % NSLOT + 1 ; rangee R2BLANK vide.
         * Emplacement k : palette (k-1)/3, couleur (k-1)%3+1. Plan 1 rangee k = (vide | k). */
        for (i = 0; i < NSLOT * NSLOT; ++i) {
            u16 a, bb, ea, eb;
            a = (u16)(i / NSLOT); bb = (u16)(i % NSLOT);
            ea = (u16)((a % 3 + 1) | ((a / 3) << 9));
            eb = (u16)((bb % 3 + 1) | ((bb / 3) << 9));
            for (c = 0; c < 32; ++c) R16(0x9800 + (i * 32 + c) * 2) = c < 16 ? ea : eb;
        }
        for (i = 1; i <= NSLOT; ++i) {
            e = (u16)(((i - 1) % 3 + 1) | (((i - 1) / 3) << 9));
            for (c = 16; c < 32; ++c) R16(0x9000 + (i * 32 + c) * 2) = e;
        }
    } else {
        /* rangee v = coupure a 64, 128 ou 192 px du plan.
         * plan 2 : mur gauche (couleur 1, palette 1) | milieu (couleur 2, palette 0 = DMA par ligne)
         * plan 1 : transparent | mur droit (couleur 1, palette 2) */
        for (r = 0; r < 3; ++r) {
            for (c = 0; c < 32; ++c) {
                if (c < (r + 1) * 8) {
                    R16(0x9800 + (r * 32 + c) * 2) = (u16)(1 | (1 << 9));
                } else {
                    R16(0x9800 + (r * 32 + c) * 2) = 2;
                    R16(0x9000 + (r * 32 + c) * 2) = (u16)(1 | (2 << 9));
                }
            }
        }
    }
    taken = made; have_front = 0; front = 0; wr = 0; made = 0; taken = 0;
    buf_kind[0] = buf_kind[1] = buf_kind[2] = 0xFF;
    drawn0[0] = drawn0[1] = drawn0[2] = 0; drawn1[0] = drawn1[1] = drawn1[2] = 0;
    kind = k;
    black = 0;
}

/* Partie constante d'un tampon pour son genre. Lignes du texte : plan 2 rangees 26-27, plan 1
 * rangee 31 (vide). Genre 0 : fenetre pleine partout puis lignes vides. */
static void init_buf(u16 b, u16 k)
{
    u8 *buf, *p;
    u16 i;
    buf = bufs[b];
    for (i = 0; i < 152; ++i) {
        p = buf + 608 + i * 4;
        if (k == 0) { p[0] = 0; p[1] = 0; p[2] = 160; p[3] = 152; }
        else { p[0] = 0; p[1] = 0; p[2] = 0; p[3] = 0; }
    }
    for (i = HUD; i < 152; ++i) {
        p = buf + (i + DS) * 4;
        p[0] = 0; p[1] = (u8)(8 * ROW_BLANK1 + 4 - i); p[2] = 0; p[3] = (u8)(8 * ROW_HUD - HUD);
    }
    if (k == 0) {
        empty(buf, 0, HUD);
        for (i = 0; i < 4; ++i) buf[608 + i] = buf[608 + DW * 4 + i];
        drawn0[b] = 0; drawn1[b] = 0;
    }
    buf_kind[b] = k;
}

/* ------------------------------------------------------------------ texte du bas (plan 2) */
static void hud_put(u16 row, u16 col, u16 ch)
{
    R16(0x9800 + (row * 32 + col) * 2) = (u16)((FONT_BASE + ch - 32) | (15 << 9));
}

static void hud_row(u16 row, const char __far *s)
{
    u16 c;
    for (c = 0; c < 20; ++c) {
        u16 ch;
        ch = *s ? (u16)(u8)*s++ : ' ';
        hud_put(row, c, ch);
    }
}

static const u32 __far POW10[7] = {1, 10, 100, 1000, 10000, 100000, 1000000};
static void hud_num(u16 row, u16 col, u32 v, u16 n)
{
    u16 d;
    while (n--) {
        d = 0;
        while (v >= POW10[n]) { v -= POW10[n]; ++d; }
        hud_put(row, col++, (u16)('0' + (d > 9 ? 9 : d)));
    }
}

/* ------------------------------------------------------------------ sprites (ombre du tampon) */
u8 *sh;
u16 nspr, cur_b;
u8 sh_n[3];                            /* sprites ecrits dans chaque ombre */

#pragma section code f_ramc
static void spr(u16 tile, s16 x, s16 y, u16 p)
{
    u8 *o;
    if (nspr >= NSPR || x <= -8 || x >= 160 || y <= -8 || y > HUD - 8) return;
    o = sh + nspr * 4;
    o[0] = (u8)tile; o[1] = (u8)(0x18 | ((tile >> 8) & 1)); o[2] = (u8)x; o[3] = (u8)y;
    sh[192 + nspr] = (u8)p;
    ++nspr;
}

static void spr_end(void)
{
    u16 n, e;
    n = nspr; e = sh_n[cur_b];
    while (n < e) { sh[n * 4] = 0; sh[n * 4 + 1] = 0; ++n; }
    sh_n[cur_b] = (u8)nspr;
}
#pragma section code f_code

static u16 rnd(void)
{
    rng = (u16)(rng * 25173u + 13849u);
    return (u16)(rng >> 7);
}

static void title_sprites(void)
{
    static const u8 __far word[7] = {0, 1, 2, 5, 3, 4, 5};    /* G A L E R I E dans 'GALRIE' */
    u16 i, k;
    for (i = 0; i < 7; ++i)
        for (k = 0; k < 4; ++k)
            spr((u16)(T_TITLE + word[i] * 4 + k), (s16)(24 + i * 16 + (k & 1) * 8), (s16)(4 + (k >> 1) * 8), 0);
}

/* ------------------------------------------------------------------ objets de la galerie */
static s16 slot(void)
{
    s16 i;
    for (i = 0; i < NOBJ; ++i) if (!o_t[i]) return i;
    return -1;
}

static void put_obj(u8 t, s16 x, s16 y, s16 z)
{
    s16 i;
    i = slot();
    if (i < 0) return;
    o_t[i] = t; o_x[i] = x; o_y[i] = y; o_z[i] = z; o_sx[i] = 80; o_sy[i] = 68;
    o_pt[i] = 0;
    o_m[i] = (u8)(t == 2 ? 3 : rnd() % 3); o_ay[i] = (u8)rnd(); o_ax[i] = (u8)(t == 2 ? 20 : rnd());
}

static s16 rx(s16 m) { return (s16)((s16)(rnd() % (u16)(2 * (TW - m) + 1)) - (TW - m)); }
static s16 ry(s16 m) { return (s16)((s16)(rnd() % (u16)(2 * (TH - m) + 1)) - (TH - m)); }

static void spawn(void)
{
    u16 p;
    s16 x, y, i;
    p = (u16)(rnd() % 10);
    if (p < 4) put_obj(1, rx(24), ry(24), ZSPAWN);
    else if (p < 6) {                                  /* deux rochers, un passage */
        y = ry(24);
        put_obj(1, (s16)(-TW + 30 + (s16)(rnd() % 40)), y, ZSPAWN);
        put_obj(1, (s16)(TW - 30 - (s16)(rnd() % 40)), (s16)-y, ZSPAWN + 40);
    } else if (p < 8) {                                /* filon : 3 gemmes alignees */
        x = rx(30); y = ry(30);
        for (i = 0; i < 3; ++i) put_obj(2, x, y, (s16)(ZSPAWN + i * 90));
    } else if (p < 9) {                                /* rocher au centre, gemme au bord */
        put_obj(1, (s16)(rx(70)), (s16)(ry(50)), ZSPAWN);
        put_obj(2, (s16)((rnd() & 1) ? TW - 26 : -TW + 26), ry(26), ZSPAWN + 60);
    } else {                                           /* barrage de 3 rochers, un trou */
        u16 hole;
        hole = (u16)(rnd() % 3);
        y = ry(28);
        for (i = 0; i < 3; ++i) if ((u16)i != hole) put_obj(1, (s16)(-80 + i * 80), y, ZSPAWN);
        put_obj(2, (s16)(-80 + (s16)hole * 80), y, ZSPAWN);
    }
}

static void game_start(u16 demo)
{
    u16 i;
    state = demo ? ST_DEMO : ST_JEU; st_t = 0;
    lives = 3; gems = 0; score = 0; speed = 3; sp_sub = 0;
    dist_k = 0; gap_k = 0; score_k = 0; base_k = 6;
    px16 = 0; py16 = 0; pvx = 0; pvy = 0; cur_x = 0; cur_y = 0; tgt_x = 0; tgt_y = 0; curve_t = 120;
    spawn_acc = 0; invul = 60; shake = 0; g_flash = 0; camz = 0;
    for (i = 0; i < NOBJ; ++i) o_t[i] = 0;
    for (i = 0; i < 4; ++i) k_t[i] = 0;
    want_kind = 1;
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    son_sfx(SFX_DEPART, 2);
    hud_row(ROW_HUD, "SCORE 000000 VIE 3");
    hud_row(ROW_HUD + 1, demo ? "DEMO     A : JOUER" : "GEMMES 00   VIT 00");
    hud_dirty = 1;
}

static void go_title(void)
{
    state = ST_TITRE; st_t = 0; want_kind = 0;
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    hud_row(ROW_HUD, "     A : DESCENDRE  ");
    hud_row(ROW_HUD + 1, "    RECORD 000000   ");
    hud_num(ROW_HUD + 1, 11, hiscore, 6);
}

/* le robot de la demo : vise la gemme la plus proche, s'ecarte des rochers proches */
static u16 robot(void)
{
    s16 i, best, tx, ty, bz, px, py;
    u16 k;
    px = (s16)(px16 >> 4); py = (s16)(py16 >> 4);
    best = -1; bz = 900;
    for (i = 0; i < NOBJ; ++i) if (o_t[i] == 2 && o_z[i] < bz && o_z[i] > 40) { bz = o_z[i]; best = i; }
    tx = best >= 0 ? o_x[best] : 0; ty = best >= 0 ? o_y[best] : 0;
    for (i = 0; i < NOBJ; ++i) {
        s16 dx, dy;
        if (o_t[i] != 1 || o_z[i] > 420 || o_z[i] < 0) continue;
        dx = (s16)(tx - o_x[i]); dy = (s16)(ty - o_y[i]);
        if (dx > -46 && dx < 46 && dy > -46 && dy < 46) {
            if (dx >= 0) tx = (s16)(o_x[i] + 50); else tx = (s16)(o_x[i] - 50);
            if (tx > PXMAX - 8 || tx < -PXMAX + 8) { tx = (s16)(o_x[i] > 0 ? o_x[i] - 50 : o_x[i] + 50); }
        }
    }
    k = 0;
    if (px < tx - 6) k |= 0x08; else if (px > tx + 6) k |= 0x04;
    if (py < ty - 6) k |= 0x02; else if (py > ty + 6) k |= 0x01;
    return k;
}

static void crash(void)
{
    son_sfx(SFX_BOUM, 5);
    g_flash = 5; shake = 24; invul = 90; speed = 2;
    if (lives) --lives;
    hud_dirty = 1;
    if (!lives) {
        state = ST_FIN; st_t = 0;
        son_musique(SONG_FIN, SONG_FIN_LEN, SONG_FIN_LOOP);
        if (score > hiscore) hiscore = score;
    }
}

static void play(u16 k)
{
    s16 i, px, py, base, target, gap;
    /* virages : le point de fuite glisse vers une cible tiree au sort */
    if (--curve_t <= 0) {
        curve_t = (s16)(200 + (rnd() % 200));
        tgt_x = (s16)(((s16)(rnd() % 5) - 2) * 16);
        tgt_y = (s16)(((s16)(rnd() % 3) - 1) * 12);
    }
    if ((st_t & 3) == 0) {
        if (cur_x < tgt_x) ++cur_x; else if (cur_x > tgt_x) --cur_x;
        if (cur_y < tgt_y) ++cur_y; else if (cur_y > tgt_y) --cur_y;
    }
    /* vitesse : de base selon la distance, A accelere, B freine */
    base = (s16)base_k;
    target = base;
    if (state == ST_FIN) target = 0;
    else { if (k & 0x10) target += 4; if (k & 0x20) target -= 3; }
    if ((st_t & 7) == 0) { if (speed < target) ++speed; else if (speed > target) --speed; }
    /* pilotage : inertie, frottement ; les virages poussent vers l'exterieur */
    if (state != ST_FIN) {
        if (k & 0x04) pvx -= 7; else if (k & 0x08) pvx += 7; else pvx -= pvx >> 3;
        if (k & 0x01) pvy -= 6; else if (k & 0x02) pvy += 6; else pvy -= pvy >> 3;
    } else { pvx -= pvx >> 3; pvy -= pvy >> 3; }
    if (pvx > 72) pvx = 72; if (pvx < -72) pvx = -72;
    if (pvy > 60) pvy = 60; if (pvy < -60) pvy = -60;
    px16 += pvx; py16 += pvy;
    px16 -= (s16)((cur_x * speed) >> 4);
    if (px16 > PXMAX * 16 || px16 < -PXMAX * 16) {
        px16 = px16 > 0 ? PXMAX * 16 : -PXMAX * 16; pvx = (s16)(-pvx / 2);
        if (state != ST_FIN) { son_sfx(SFX_FROTTE, 0); if (shake < 4) shake = 4; if (speed > 3 && (st_t & 7) == 0) --speed; }
    }
    if (py16 > PYMAX * 16 || py16 < -PYMAX * 16) {
        py16 = py16 > 0 ? PYMAX * 16 : -PYMAX * 16; pvy = (s16)(-pvy / 2);
        if (state != ST_FIN) { son_sfx(SFX_FROTTE, 0); if (shake < 4) shake = 4; }
    }
    px = (s16)(px16 >> 4); py = (s16)(py16 >> 4);
    camz = (u16)(camz + speed);
    if (state != ST_FIN) {
        score_k += speed; while (score_k >= 8) { score_k -= 8; ++score; }
        dist_k += speed; if (dist_k >= 4000) { dist_k -= 4000; if (base_k < 12) { ++base_k; son_sfx(SFX_VITESSE, 1); } }
        gap_k += speed; if (gap_k >= 200) { gap_k -= 200; ++sp_sub; }
        gap = (s16)(300 - (s16)sp_sub);
        if (gap < 150) gap = 150;
        spawn_acc += speed;
        if (spawn_acc >= gap) { spawn_acc -= gap; spawn(); }
    }
    /* objets : avancent, touchent au passage du plan de la camera */
    for (i = 0; i < NOBJ; ++i) {
        s16 dx, dy;
        if (!o_t[i]) continue;
        if (o_t[i] == 1) { o_ay[i] = (u8)(o_ay[i] + 2); o_ax[i] = (u8)(o_ax[i] + 1); }
        else o_ay[i] = (u8)(o_ay[i] + 5);
        o_z[i] -= speed;
        if (o_z[i] > 0) continue;
        dx = (s16)(o_x[i] - px); dy = (s16)(o_y[i] - py);
        if (o_t[i] == 1) {
            if (dx > -30 && dx < 30 && dy > -30 && dy < 30 && !invul && state != ST_FIN) crash();
        } else if (dx > -36 && dx < 36 && dy > -36 && dy < 36 && state != ST_FIN) {
            u16 s;
            ++gems; score += 100; hud_dirty = 1; son_sfx(SFX_GEMME, 1);
            for (s = 0; s < 4; ++s) if (!k_t[s]) { k_x[s] = o_sx[i]; k_y[s] = o_sy[i]; k_t[s] = 14; break; }
        }
        o_t[i] = 0;
    }
    if (invul) --invul;
    if (g_flash) --g_flash;
    /* la vue : point de fuite + secousse */
    g_px = px; g_py = py;
    g_vx = (s16)(80 + cur_x); g_vy = (s16)(64 + cur_y);
    if (shake) { --shake; g_vx += (shake & 2) ? 2 : -2; g_vy += (shake & 4) ? 1 : -1; }
}

#pragma section code f_code                     /* 2 appels par tampon au plus : en cartouche */
/* ACTEURS 3D (jumeau : acteurs.actor, a l'octet) : chaque rocher / gemme est un modele en
 * polygones redessine A CHAQUE IMAGE dans un carre de tuiles de sprites (8 a 32 px) : rotation
 * (2 angles), projection orthographique, faces tournees vers la camera seulement (convexe : pas
 * de recouvrement), teinte 1..3 par face selon la lumiere, triangles entiers par _tri_draw (poly.asm) :
 * tuiles en COLONNES de 4 (colonne tx = 32 rangees contigues), jumeau acteurs.tuiles_col. */
u32 a_base;

static void actor(u16 m, u16 ay, u16 ax, s16 rad, s16 fr, u16 tile)
{
    u16 v0, f0;
    a_base = 0xA000UL + (u32)(u16)(tile * 16u);
    R16(a_base) = 0;
    copyw_(a_base, (u8 *)(a_base + 2), (u16)(fr == 32 ? 16 * 8 - 1 : 11 * 8 - 1));
    R32(0x6040) = a_base;
    ad_ca = SIN[(ay + 64) & 255]; ad_sa = SIN[ay & 255]; ad_cb = SIN[(ax + 64) & 255]; ad_sb = SIN[ax & 255];
    v0 = ACT_I[m * 4]; ad_nv = ACT_I[m * 4 + 1]; f0 = ACT_I[m * 4 + 2]; ad_nf = ACT_I[m * 4 + 3];
    ad_v = (u32)(ACT_V + v0 * 3); ad_n = (u32)(ACT_N + f0 * 3); ad_f = (u32)(ACT_F + f0 * 3);
    ad_k = (s16)(rad * 4); ad_c8 = (s16)(fr * 128);
    act_draw();
}

/* sprites des objets : du plus proche (devant) au plus loin */
#pragma section code f_ramB
static void draw_objs(void)
{
    s16 order[NOBJ], jx[NOBJ], jy[NOBJ], n, i, j, k, jopt;
    u8 jr[NOBJ], jf[NOBJ], npt[NOBJ];
    u16 pool, used, nrt, ay, ax, ok;
    ok = (u16)(dob_prev == (cur_b == 0 ? 2 : cur_b - 1));     /* images du tampon precedent valides */
    n = 0;
    for (i = 0; i < NOBJ; ++i) {
        if (!o_t[i] || o_z[i] < 16 || o_z[i] > 1279) continue;
        for (j = n; j > 0 && o_z[order[j - 1]] > o_z[i]; --j) order[j] = order[j - 1];
        order[j] = i; ++n;
    }
    for (i = 0; i < 4; ++i) {
        s16 t;
        if (!k_t[i]) continue;
        t = (s16)(14 - k_t[i]);
        spr(T_SPARK, (s16)(k_x[i] - 4 - t * 2), (s16)(k_y[i] - 4 - t), 7);
        spr(T_SPARK, (s16)(k_x[i] - 4 + t * 2), (s16)(k_y[i] - 4 - t), 7);
        spr(T_SPARK, (s16)(k_x[i] - 4), (s16)(k_y[i] - 4 - t * 2), 7);
        --k_t[i];
    }
    /* 1er passage : position, rayon (3 acteurs en temps reel au plus, les suivants reduits a
     * PRE_RMAX), tuiles (objet sans place : jr = 0) */
    used = 0; nrt = 0;
    for (j = 0; j < n; ++j) {
        s16 z, r12, rad, nt;
        u16 nu;
        i = order[j];
        z = o_z[i];
        r12 = R12[z];
        jx[j] = (s16)(g_vx + (s16)(MUL16(o_x[i] - g_px, r12) >> 12));
        jy[j] = (s16)(g_vy + (s16)(MUL16(o_y[i] - g_py, r12) >> 12));
        o_sx[i] = jx[j]; o_sy[i] = jy[j];
        rad = o_t[i] == 1 ? (s16)((((u16)r12 >> 4) * 5) >> 6) : (s16)((u16)r12 >> 8);   /* rayon 20 ou 16 */
        if (rad > 15) rad = 15;
        if (rad < 1) rad = 1;
        if (rad > PRE_RMAX && nrt >= 3) rad = PRE_RMAX;
        nt = (s16)(rad < 4 ? 1 : rad < 8 ? 2 : rad < 12 ? 3 : 4);
        nu = (u16)(nt == 4 ? 16 : nt == 3 ? 11 : nt * nt);     /* temps reel : colonnes de 4 tuiles */
        jf[j] = 0;
        if (used + nu > ACT_NT) { jr[j] = 0; continue; }
        jr[j] = (u8)rad; used += nu;
        if (rad > PRE_RMAX) {
            ++nrt;
            /* priorite au recalcul : pas d'image au tampon precedent (ou d'une autre taille) = 255,
             * sinon son age en tampons + 2 */
            jf[j] = (u8)(!ok || !o_pt[i] || o_pf[i] != (u8)nt ? 255 : o_age[i] + 2);   /* >= 2 : 1 = choisi */
        }
    }
    /* RECALCUL : d'office les acteurs sans image utilisable (255) ; puis, jusqu'a NFRESH, les plus
     * anciens (a egalite le plus proche) ; les autres gardent l'image du tampon precedent, copiee */
    k = 0;
    for (j = 0; j < n; ++j)
        if (jf[j] == 255) { jf[j] = 1; ++k; }      /* 1 = recalcule */
    jopt = -1;
    for (; k < NFRESH; ++k) {
        s16 best;
        best = -1;
        for (j = 0; j < n; ++j)
            if (jf[j] >= 2 && (best < 0 || jf[j] > jf[best])) best = j;
        if (best < 0) break;
        jf[best] = 1;
        if (k) jopt = best;                     /* au-dela du 1er : facultatif (temps) */
    }
    pool = (u16)(ACT_T0 + cur_b * ACT_NT); used = 0; act_n[cur_b] = 0;
    for (i = 0; i < NOBJ; ++i) npt[i] = 0;
    for (j = 0; j < n; ++j) {
        s16 z, x, y, rad, fr, nt, p;
        u16 nu, t0;
        u8 lrad;
        i = order[j];
        rad = jr[j];
        if (!rad) continue;
        z = o_z[i]; x = jx[j]; y = jy[j];
        fr = (s16)(rad < 4 ? 8 : rad < 8 ? 16 : rad < 12 ? 24 : 32);
        nt = (s16)(fr >> 3);
        nu = (u16)(nt == 4 ? 16 : nt == 3 ? 11 : nt * nt);
        t0 = (u16)(pool + used);
        p = (s16)(z > 700 ? 1 : z > 350 ? 2 : 3);
        if (o_t[i] == 2) p += 3;
        if (o_t[i] == 1 && invul && (invul & 4) && state != ST_FIN) p = 1;
        ay = o_ay[i]; ax = o_ax[i]; lrad = (u8)rad;
        if (rad <= PRE_RMAX) {
            /* loin : image PRE-CALCULEE par le meme moteur (acteurs.prerendu), copiee */
            u16 nb_;
            ay = (u16)(ay & 0xF0); ax = (u16)(((ax & 0xE0) + 16) & 255);
            nb_ = (u16)(rad < 4 ? 16 : 64);
            copyw_(PRE_ADDR + PRE_OFS[rad] + (u32)(u16)((u16)((((u16)o_m[i] * 16u + (ay >> 4)) * 8u + (ax >> 5)) * nb_)),
                   (u8 *)(0xA000UL + (u32)(u16)(t0 * 16u)), (u16)(nb_ >> 1));
        } else {
            if (j == jopt) {
                /* 2e recalcul : seulement s'il reste du temps. Echeance = prochaine VBlank paire (prise
                 * d'un tampon), + 2 images si un tampon fini attend deja (il sera pris avant celui-ci) */
                u16 dl, now;
                dl = (u16)(((frame | 1) + 1) * 199u);
                now = now_line();
                if ((u16)(made - taken) >= 1) dl += 398;
                if ((s16)(dl - now) < OPT_NEED) { jf[j] = 2; ++n_opt_skip; } else ++n_opt;
            }
            if (jf[j] == 1) {
                actor(o_m[i], ay, ax, rad, fr, t0);
                o_la[i] = (u8)ay; o_lx[i] = (u8)ax; o_lr[i] = (u8)rad; o_age[i] = 0;
            } else {
                copyw_(0xA000UL + (u32)(u16)((u16)o_pt[i] * 16u), (u8 *)(0xA000UL + (u32)(u16)(t0 * 16u)), (u16)(nu * 8u));
                ay = o_la[i]; ax = o_lx[i]; lrad = o_lr[i];
                if (o_age[i] < 250) ++o_age[i];
            }
            npt[i] = (u8)t0; o_pf[i] = (u8)nt;
        }
        {
            u8 *lg;
            lg = (u8 *)act_log + (u16)((u16)cur_b * (u16)(NOBJ * 5) + (u16)act_n[cur_b] * 5u);   /* pas [cur_b][n] : C9H_mullu */
            lg[0] = o_m[i]; lg[1] = (u8)ay; lg[2] = (u8)ax; lg[3] = lrad; lg[4] = (u8)t0;
            ++act_n[cur_b];
        }
        sb_t = t0; sb_x = (s16)(x - (fr >> 1)); sb_y = (s16)(y - (fr >> 1)); sb_n = (u16)nt; sb_p = (u16)p;
        if (nt >= 3) { sb_rs = 1; sb_cs = 4; } else { sb_rs = (u16)nt; sb_cs = 1; }   /* temps reel : colonnes */
        spr_blk();
        used += nu;
    }
    for (i = 0; i < NOBJ; ++i) o_pt[i] = npt[i];
    dob_prev = cur_b;
}
#pragma section code f_code

static void hud_game(void)
{
    if ((st_t & 7) == 0 || hud_dirty) {
        hud_num(ROW_HUD, 6, score, 6);
        if (state != ST_DEMO) hud_num(ROW_HUD + 1, 16, (u32)speed, 2);
    }
    if (hud_dirty) {
        hud_dirty = 0;
        hud_num(ROW_HUD, 17, (u32)lives, 1);
        if (state != ST_DEMO) hud_num(ROW_HUD + 1, 7, (u32)gems, 2);
    }
}

/* v3 : la galerie (decoupage -> travail du Z80, couleurs) ne depend que de la camera, fixee par
 * play() : elle est faite AVANT les acteurs, et le Z80 remplit la table de defilement pendant que le
 * TLCS dessine les acteurs (posee apres eux, le Z80 finissait parfois apres l'echeance) */
static void gal_early(u16 b)
{
    u16 t;
    if (kind != 1) return;
    t = now_line();
    tunnel(b);
    cost_gal = (u16)(now_line() - t);
    gal_posted = 1;
}

/* une image de jeu ; b = tampon produit (ses sprites) */
static void logic(u16 b)
{
    u16 k, press;
    k = R8(0x6F82);
    press = (u16)(k & ~prev_keys);
    prev_keys = k;
    sh = (u8 *)(SHADOW + b * SHSZ);
    nspr = 0; cur_b = b;
    ++st_t;
    switch (state) {
    case ST_TITRE:
        /* (sprites ecrits une fois par tampon) */
        if (want_kind != 0) want_kind = 0;
        if (st_t == 2) { hud_row(ROW_HUD + 1, "    RECORD 000000   "); hud_num(ROW_HUD + 1, 11, hiscore, 6); }
        if (st_t <= 6) { title_sprites(); spr_end(); }   /* puis les ombres restent */
        if (press & 0x10) game_start(0);
        else if (st_t > 300) game_start(1);           /* 10 s (30 tampons/s) */
        break;
    case ST_DEMO:
        if (press & 0x10) { game_start(0); break; }    /* A : jouer (comme l'annonce le bandeau) */
        if (press & 0x60) { go_title(); break; }
        play(robot()); play(robot());                  /* 30 images/s : 2 pas de jeu par image */
        gal_early(b);
        draw_objs();
        hud_game();
        if (st_t > 900) go_title();
        break;
    case ST_JEU:
        play(k); play(k);
        gal_early(b);
        draw_objs();
        hud_game();
        break;
    default:                                           /* ST_FIN : la galerie ralentit */
        if (st_t == 1) { hud_row(ROW_HUD, " FIN DE LA DESCENTE "); hud_row(ROW_HUD + 1, "SCORE 000000 A:TITRE"); hud_num(ROW_HUD + 1, 6, score, 6); }
        play(0); play(0);
        gal_early(b);
        draw_objs();
        if ((press & 0x10) && st_t > 30) go_title();
        if (st_t > 450) go_title();
        break;
    }
    if (state != ST_TITRE) spr_end();
}

#pragma section code f_code
/* (le cube du titre tourne depuis la cartouche : la RAM sert aux acteurs 3D du jeu) */
static void empty(u8 *buf, s16 y0, s16 y1)
{
    if (y0 >= y1) return;
    R16(0x6028) = 0; R16(0x602A) = 0; R16(0x602C) = 0; R16(0x602E) = (u16)(160u << 8);
    R16(0x6030) = 0; R16(0x6032) = 0; R16(0x6034) = 0; R16(0x6036) = 0;
    R8(0x6026) = (u8)(4 - y0); R8(0x6027) = (u8)(8 * R2BLANK + 4 - y0);
    R32(0x6020) = (u32)(buf + (u16)((y0 + DS) * 4));
    R8(0x6024) = (u8)(4 - y1);
    ((void (*)(void))RAM_POLY)();
}

/* (labo) bords gauche et droit de la face s a partir de la ligne ya. Fonction a part EXPRES :
 * ecrit dans la boucle, cc900 -O3 se trompait d'ordre des faces. */
static void next_edges(u16 s, s16 ya)
{
    u16 e, end, l, r;
    l = r = 0xFFFF;
    e = (u16)(s * 4); end = (u16)(e + ne[s]);
    for (; e < end; ++e) {
        if (eyt[e] > ya || eyb[e] <= ya) continue;
        if (eleft[e]) { if (l == 0xFFFF) l = e; } else { if (r == 0xFFFF) r = e; }
    }
    cl[s] = l; cr[s] = r; fnext[s] = ya;
    if (l != 0xFFFF && r != 0xFFFF) fnext[s] = eyb[l] < eyb[r] ? eyb[l] : eyb[r];
}

/* GENRE 0 : le cube du labo (jumeau : convert.cube_bounds pour les lignes). */
void compute(u16 f, u16 b)
{
    u8 *buf;
    u16 a, pb, i, j, k, nvis, cx, cy, ncut, ci;
    s16 z, nx, ny, nz, kk, lvl, ca, sa, cb, sb;
    a = (u16)(f & 255);
    pb = (u16)((f + (f >> 1)) & 255);
    cx = PATHX[f & 255]; cy = PATHY[f & 255];
    ca = SIN[(a + 64) & 255]; sa = SIN[a]; cb = SIN[(pb + 64) & 255]; sb = SIN[pb];
    R32(0x6040) = (u32)CUBE_V; R32(0x6054) = (u32)sxy; R32(0x6058) = (u32)RECIP;
    R16(0x6044) = (u16)ca; R16(0x6046) = (u16)sa; R16(0x6048) = (u16)cb; R16(0x604A) = (u16)sb;
    R16(0x604C) = cx; R16(0x604E) = cy; R16(0x605E) = DCAM; R16(0x6050) = 8;
    ((void (*)(void))xform_ram)();
    z = (s16)(cb * LIZ - sb * LIY) >> 8;
    nx = (s16)(ca * LIX + sa * z) >> 8;
    ny = (s16)(cb * LIY + sb * LIZ) >> 8;
    nz = (s16)(ca * z - sa * LIX) >> 8;
    nvis = 0;
    for (i = 0; i < 8; ++i) used[i] = 0;
    for (j = 0; j < 6; ++j) {
        const u8 __far *fi;
        s32 area;
        fi = CUBE_F + j * 4;
        {
            u16 p0, p1, p2, p3;
            p0 = fi[0]; p1 = fi[1]; p2 = fi[2]; p3 = fi[3];
            area = (s32)(s16)(sx[p2] - sx[p0]) * (s32)(s16)(sy[p3] - sy[p1])
                 - (s32)(s16)(sx[p3] - sx[p1]) * (s32)(s16)(sy[p2] - sy[p0]);
        }
        if (area > -128 || nvis == NSLOT) continue;
        kk = (s16)(-(CUBE_N[j * 3] * nx + CUBE_N[j * 3 + 1] * ny + CUBE_N[j * 3 + 2] * nz)) >> 8;
        lvl = (s16)(6 + (((kk > 0 ? kk : 0) * 10) >> 4));
        {
            u16 c0, c1, c2;
            c0 = (u16)((CUBE_C[j * 3] * lvl) >> 4); if (c0 > 15) c0 = 15;
            c1 = (u16)((CUBE_C[j * 3 + 1] * lvl) >> 4); if (c1 > 15) c1 = 15;
            c2 = (u16)((CUBE_C[j * 3 + 2] * lvl) >> 4); if (c2 > 15) c2 = 15;
            pal[b][nvis] = (u16)(c0 | (c1 << 4) | (c2 << 8));
        }
        ne[nvis] = 0; fy0[nvis] = 32767; fy1[nvis] = -32767; fnext[nvis] = -32767;
        for (k = 0; k < 4; ++k) {
            u16 p, q, e;
            p = fi[k]; q = fi[(k + 1) & 3];
            used[p] = 1;
            if (sy[p] < fy0[nvis]) fy0[nvis] = sy[p];
            if (sy[p] > fy1[nvis]) fy1[nvis] = sy[p];
            if (sy[p] == sy[q]) continue;
            e = (u16)(nvis * 4 + ne[nvis]);
            eleft[e] = (u8)(sy[p] < sy[q]);
            if (!eleft[e]) { u16 tmp; tmp = p; p = q; q = tmp; }
            eyt[e] = sy[p]; eyb[e] = sy[q]; ext[e] = sx[p];
            esl[e] = (s16)(((s32)(s16)(sx[q] - sx[p]) * (s32)INV[(u16)(sy[q] - sy[p])]) >> 7);
            ebs[e] = (u16)(((u16)ext[e] << 8) + (u16)(esl[e] >> 1) - (u16)esl[e] * (u16)eyt[e]);
            ++ne[nvis];
        }
        ++nvis;
    }
    for (k = nvis; k < NSLOT; ++k) pal[b][k] = 0;
    ncut = 0;
    for (i = 0; i < 8; ++i) {
        s16 v;
        if (!used[i]) continue;
        v = sy[i];
        for (j = ncut; j > 0 && cut[j - 1] > v; --j) { }
        if (j > 0 && cut[j - 1] == v) continue;
        for (k = ncut; k > j; --k) cut[k] = cut[k - 1];
        cut[j] = v; ++ncut;
    }
    buf = bufs[b];
    empty(buf, drawn0[b], cut[0] < drawn1[b] ? cut[0] : drawn1[b]);
    empty(buf, cut[ncut - 1] > drawn0[b] ? cut[ncut - 1] : drawn0[b], drawn1[b]);
    drawn0[b] = cut[0]; drawn1[b] = cut[ncut - 1];
    for (ci = 0; ci + 1 < ncut; ++ci) {
        s16 ya, yb, ym;
        u16 n, s, la[NSLOT], ra[NSLOT], sl[NSLOT];
        u16 key[NSLOT];
        ya = cut[ci]; yb = cut[ci + 1];
        ym = (s16)((ya + yb - 1) >> 1);
        n = 0;
        for (s = 0; s < nvis; ++s) {
            u16 l, r, h;
            if (fy0[s] > ya || fy1[s] <= ya) continue;
            if (fnext[s] <= ya) next_edges(s, ya);
            l = cl[s]; r = cr[s];
            if (l == 0xFFFF || r == 0xFFFF) continue;
            {
                u16 kv;
                kv = (u16)((at(l, ym) >> 1) + (at(r, ym) >> 1));
                for (h = n; h > 0 && key[h - 1] > kv; --h) {
                    key[h] = key[h - 1]; la[h] = la[h - 1]; ra[h] = ra[h - 1]; sl[h] = sl[h - 1];
                }
                key[h] = kv; la[h] = l; ra[h] = r; sl[h] = (u16)(s + 1);
            }
            ++n;
        }
        if (n > 3) { la[3] = la[n - 1]; ra[3] = ra[n - 1]; sl[3] = sl[n - 1]; n = 4; }
        if (n == 0) { empty(buf, ya, yb); continue; }
        {
            u16 lr, e1, e2, c1, r1, r2;
            lr = ra[n - 1];
            e1 = n >= 2 ? ra[0] : lr;
            e2 = n >= 3 ? ra[1] : lr;
            R16(0x6028) = at(la[0], ya); R16(0x6030) = (u16)esl[la[0]];
            R16(0x602A) = at(e1, ya); R16(0x6032) = (u16)esl[e1];
            R16(0x602C) = at(e2, ya); R16(0x6034) = (u16)esl[e2];
            R16(0x602E) = at(lr, ya); R16(0x6036) = (u16)esl[lr];
            c1 = n >= 2 ? sl[1] : sl[0];
            r2 = (u16)((sl[0] - 1) * NSLOT + (c1 - 1));
            r1 = n >= 3 ? sl[2] : 0;
            R8(0x6026) = (u8)(8 * r1 + 4 - ya); R8(0x6027) = (u8)(8 * r2 + 4 - ya);
        }
        R32(0x6020) = (u32)(buf + (u16)((ya + DS) * 4));
        R8(0x6024) = (u8)(R8(0x6026) - (yb - ya));
        ((void (*)(void))RAM_POLY)();
    }
    for (k = 0; k < 4; ++k) buf[608 + k] = buf[608 + DW * 4 + k];
}

/* GENRE 1 : la galerie vue de l'interieur (jumeau : convert.tunnel, a l'octet). Trois ZONES
 * (plafond, bande du fond, sol) ; les lignes de chaque zone par le noyau _tun_run (poly.asm, RAM).
 * Les 4 aretes de la galerie passent par le point de fuite (vx, vy) : x = vx + (y - vy) * X / Y,
 * X, Y = position laterale de l'arete vue de la camera. Au-dessus du fond : plafond entre les
 * deux aretes du haut ; dans la bande du fond : le rectangle noir ; dessous : le sol.
 * Par ligne : defilement des deux plans (rangee = teinte des murs + coupure 64/128/192) et la
 * couleur du milieu (profondeur z = F*|Y|/|y - vy| -> bande de 64 unites + brouillard). */
#pragma section code f_ramB
/* (C chaud de la galerie en RAM ; la boucle par ligne est le noyau _gal_run) */
static s32 m16(s16 a, s16 b)
{
    R16(0x6038) = (u16)a; R16(0x603A) = (u16)b;
    muls16();
    return (s32)R32(0x603C);
}

/* v3 : un sous-intervalle = 10 octets dans le bloc du tampon, RAM du Z80 (octet par octet : les
 * ecritures de mots vers la RAM du Z80 ne sont pas validees console). Le Z80 ajoute la pente AVANT
 * chaque ligne : on lui donne le bord moins une pente. */
static void gal_sub(s16 y0, s16 y1, s16 eL, s16 eR, s16 sL, s16 sR)
{
    u16 p;
    if (znsub >= Z_MAXSUB) return;
    p = zp;
    eL = (s16)(eL - sL); eR = (s16)(eR - sR);
    R8(p) = (u8)sL; R8(p + 1) = (u8)((u16)sL >> 8); R8(p + 2) = (u8)sR; R8(p + 3) = (u8)((u16)sR >> 8);
    R8(p + 4) = (u8)eL; R8(p + 5) = (u8)((u16)eL >> 8); R8(p + 6) = (u8)eR; R8(p + 7) = (u8)((u16)eR >> 8);
    R8(p + 8) = (u8)y0; R8(p + 9) = (u8)(y1 - y0);
    zp = (u16)(p + 10); ++znsub;
}

/* Une ZONE [ya, yb) : bords 8.8 e8[i] a la ligne ya, pentes sl[i]. Coupee EXACTEMENT a la premiere
 * ligne ou un bord passe de l'autre cote de -12 (e < -12*256) ou de 172 (e >= 173*256) : chaque
 * sous-intervalle est alors entier d'un seul cote, classe a son milieu (constant 0 ou 160, ou
 * vivant : indice de table 12..196). Une coupure arrondie vers zero (ancienne version) laissait
 * une ligne vivante a 184 : hors table (banc, 22 positions sur 173 250). */
static void gal_zone(s16 ya, s16 yb, s32 eA, s32 eB, s16 sA, s16 sB)
{
    s16 cuts[6], n, i, j, k, len, h, sl[2], st[2], ss[2];
    s32 e8[2], num, lim;
    if (ya >= yb) return;
    len = (s16)(yb - ya);
    e8[0] = eA; e8[1] = eB; sl[0] = sA; sl[1] = sB;
    n = 0;
    cuts[n++] = 0;
    for (i = 0; i < 2; ++i) {
        if (!sl[i]) continue;
        for (j = 0; j < 2; ++j) {
            /* PAS (s32)(j ? EHI : ELO) << 8 : cc900 charge -12 dans un octet et l'etend SANS signe
             * (244) ; constantes 32 bits ecrites en entier, elles ne tiennent pas dans un octet */
            num = (j ? (s32)(EHI + 1) * 256L : (s32)ELO * 256L) - e8[i];
            if (num == 0 || (num > 0) != (sl[i] > 0)) continue;
            k = sl[i] > 0 ? sl[i] : (s16)-sl[i];
            lim = MUL16(len, k);
            if (num < 0) num = -num;
            if (num >= lim) continue;
            /* bord croissant : 1re ligne y avec e8 + y*sl >= seuil = plafond(num/k) ;
             * decroissant : 1re ligne avec e8 + y*sl < seuil = plancher(num/k) + 1 */
            if (sl[i] > 0) num += k - 1;
            R32(0x6038) = (u32)num; R16(0x603C) = (u16)k;
            sdiv();
            {
                s16 q;
                q = (s16)R16(0x603E);
                if (sl[i] < 0) ++q;
                if (q <= 0 || q >= len) continue;
                k = q;
            }
            for (h = n; h > 1 && cuts[h - 1] > k; --h) cuts[h] = cuts[h - 1];
            if (cuts[h - 1] == k) { for (; h < n; ++h) cuts[h] = cuts[h + 1]; continue; }
            cuts[h] = k; ++n;
        }
    }
    cuts[n++] = len;
    for (h = 0; h + 1 < n; ++h) {
        s16 y0, y1, ym, v;
        y0 = cuts[h]; y1 = cuts[h + 1];
        ym = (s16)((y0 + y1 - 1) >> 1);
        for (i = 0; i < 2; ++i) {
            k = sl[i];
            v = (s16)((e8[i] + MUL16(ym, k)) >> 8);
            if (v < ELO) { st[i] = (s16)(EB << 8); ss[i] = 0; }
            else if (v > EHI) { st[i] = ST_HI; ss[i] = 0; }
            /* ST_HI = (160 + EB) << 8 en s16 : ecrit en expression ((s16)((160 + EB) << 8), meme via u16
             * ou - 65536L), cc900 la plie dans un OCTET et en fait 0 ; valeur litterale */
            else { st[i] = (s16)(e8[i] + m16(y0, k) + (EB << 8));   /* MUL16 ici : C9H_mulls */ ss[i] = k; }
        }
        gal_sub((s16)(ya + y0), (s16)(ya + y1), st[0], st[1], ss[0], ss[1]);
    }
}

#pragma section code f_code
static void copyw_(u32 src, u8 *dst, u16 n)
{
    if (!n) return;
    R32(0x6014) = src; R32(0x6018) = (u32)dst; R16(0x601C) = n;
    copyw();
}

static u16 qy(s16 a)
{
    a = (s16)((a - 20 + 2) >> 2);
    return (u16)(a < 0 ? 0 : a > NQ - 1 ? NQ - 1 : a);
}

/* GENRE 1 : la galerie (jumeau : convert.tunnel, a l'octet). Bords : 3 zones (plafond, bande du
 * fond, sol), noyau _gal_run. Couleur du milieu par ligne : copiee du bloc en ROM (COLT_ADDR :
 * |Y| quantifie x phase des bandes x dy), plafond a l'envers, fond, sol. */
void tunnel(u16 b)
{
    u8 *buf, *pal;
    s16 vx, vy, XL, XR, YT, YB, sTL, sTR, sBL, sBR, fxl, fxr, yA, yB;
    s32 base;
    u16 ph;
    s16 qb;
    vx = g_vx; vy = g_vy;
    XL = (s16)(-TW - g_px); XR = (s16)(TW - g_px); YT = (s16)(-TH - g_py); YB = (s16)(TH - g_py);
    sTL = (s16)-(s16)(MUL16(XL, INV[-YT]) >> 7);
    sTR = (s16)-(s16)(MUL16(XR, INV[-YT]) >> 7);
    sBL = (s16)(MUL16(XL, INV[YB]) >> 7);
    sBR = (s16)(MUL16(XR, INV[YB]) >> 7);
    fxl = (s16)(vx + ((s16)(XL * FZ) >> 8)); fxr = (s16)(vx + ((s16)(XR * FZ) >> 8));
    yA = (s16)(vy + ((s16)(YT * FZ) >> 8)); yB = (s16)(vy + ((s16)(YB * FZ) >> 8));
    if (yA < 0) yA = 0; if (yA > HUD) yA = HUD;
    if (yB < yA) yB = yA; if (yB > HUD) yB = HUD;
    base = ((s32)vx << 8) + 128;
    buf = bufs[b];
    prm_b[b][0] = vx; prm_b[b][1] = vy; prm_b[b][2] = g_px; prm_b[b][3] = g_py;
    prm_b[b][4] = (s16)camz; prm_b[b][5] = g_flash;
    zp = (u16)(Z_SLOT0 + (u16)b * (u16)Z_SLOTSZ + 2); znsub = 0;
    gal_zone(0, yA, base - MUL16(vy, sTL), base - MUL16(vy, sTR), sTL, sTR);
    gal_zone(yA, yB, (s32)fxl << 8, (s32)fxr << 8, 0, 0);
    gal_zone(yB, HUD, base + MUL16(yB - vy, sBL), base + MUL16(yB - vy, sBR), sBL, sBR);
    R8(Z_SLOT0 + (u16)b * (u16)Z_SLOTSZ + 1) = (u8)znsub;
    R8(Z_JOBQ + (zjobw & 3)) = (u8)b;              /* travail pose : le numero du tampon, */
    ++zjobw; jseq[b] = zjobw;
    R8(Z_JOBW) = zjobw;                            /* puis le compteur EN DERNIER : le Z80 part */
    pal = buf + 608;
    if (g_flash) copyw_(COLT_ADDR + 2UL * WHITEW, pal + 2 * DW, HUD);
    else {
        ph = (u16)((camz >> 3) & (NPH - 1));
        qb = (s16)(qy((s16)-YT) * NPH + ph);
        if (yA > 0)
            copyw_(COLT_ADDR + (u32)m16(qb, 2 * BLK) + 2UL * NDY + (u16)(2 * (136 - vy)),
                   pal + 2 * DW, (u16)yA);
        copyw_(COLT_ADDR + 2UL * FARW, pal + 2 * (yA + DW), (u16)(yB - yA));
        qb = (s16)(qy(YB) * NPH + ph);
        if (yB < HUD)
            copyw_(COLT_ADDR + (u32)m16(qb, 2 * BLK) + (u16)(2 * (yB - vy)),
                   pal + 2 * (yB + DW), (u16)(HUD - yB));
    }
    pal[0] = pal[2]; pal[1] = pal[3];
}

#pragma section code f_code

static void __interrupt vblank(void)
{
    u16 k, nb, q;
    u16 tv;
    tv = R8(0x8009);
    zdone = R8(Z_JOBR);                                /* travaux finis du Z80 : lu EN PREMIER, une fois */
    R8(0x6F) = 0x4E;
    son_vblank();
    ++frame;
    if (black) {
        dma_stop();
        R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 0; R8(0x8005) = 152;
        for (k = 0; k < 8; ++k) R16(0x83F0 + k * 2) = 0;
        have_front = 0;
        return;
    }
    if (frame > 4 && have_front && dma_left0() > left_max) left_max = dma_left0();
    nb = 0;
    if (!(frame & 1)) {                                /* CADENCE FIXE 30 images/s : un tampon toutes les 2 */
        if (made != taken) {
            /* galerie : le tampon n'est montre que si le Z80 a fini SA table de defilement */
            q = have_front ? (u16)(front == 2 ? 0 : front + 1) : front;
            if (tab_kind[q] == 0 || (u8)(zdone - jseq[q]) < 128) { front = q; have_front = 1; ++taken; nb = 1; }
            else if (have_front) { ++missed; ++missed_z; }   /* tampon fini par le TLCS, pas encore par le Z80 */
        } else if (have_front) ++missed;
    }
    if (have_front) {
        k = tab_kind[front];
        if (k == 0) R32(0x6000) = (u32)bufs[front];
        else R32(0x6000) = (u32)(u16)(Z_BUF0 + (u16)front * (u16)Z_BUFSZ);   /* RAM du Z80 */
        R32(0x6004) = (u32)(bufs[front] + 608);
        if (k == 0) {
            R32(0x6008) = 0x8002; R8(0x600C) = 0x0A;
            for (k = 0; k < 8; ++k) R16(0x83F0 + k * 2) = BACK;
            for (k = 0; k < NSLOT; ++k) {
                u16 o;
                o = (u16)((k / 3) * 8 + (k % 3 + 1) * 2);
                R16(0x8280 + o) = pal[front][k];
                R16(0x8300 + o) = pal[front][k];
            }
        } else {
            R32(0x6008) = 0x8304; R8(0x600C) = 0x09;          /* un mot par ligne : couleur 2 */
            R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
            R16(0x8300 + 8 + 2) = tab_flash[front] ? 0xFFF : WALLL;
            R16(0x8280 + 16 + 2) = tab_flash[front] ? 0xFFF : WALLR;
        }
        if (nb) {
            const u32 *s;
            u32 *d;
            s = (const u32 *)(SHADOW + front * SHSZ);
            d = (u32 *)0x8800;
            for (k = 0; k < NSPR; ++k) d[k] = s[k];
            s = (const u32 *)(SHADOW + front * SHSZ + 192);
            d = (u32 *)0x8C00;
            for (k = 0; k < NSPR / 4; ++k) d[k] = s[k];
        }
        dma_arm();
    }
    if ((frame & 31) == 0 && cost_n) {
        cost_last = (u16)(cost_acc / cost_n); cost_acc = 0; cost_n = 0;
    }
    cost_vbl = (u16)(R8(0x8009) - tv);
}
