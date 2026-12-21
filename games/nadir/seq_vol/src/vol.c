/* VOL - sequences LES DENTS et VESPER de NADIR. Moteur en voxels issu des travaux R&D de Tixul.
 * La lumiere tue : une fois par image, un rayon part du planeur vers le soleil (plafond(), table RAYON de soleil.py,
 * la meme qui a peint l'ombre au sol). A l'ombre l'exposition descend, au soleil elle monte ; a 100, un point de coque.
 * Croix : piloter (haut monte, bas descend). B : accelerer. OPTION : pause ; B dans la pause : quitter.
 * RAM fixe : 0x4400.. rangees, 0x4900.. fly (f_ramf), 0x4E90 listes, 0x4F00 lignes, 0x4FB4.. adapt (f_rame), 0x51F0.. noyau,
 * 0x5920.. C chaud (f_ramc), 0x6500..0x6553 parametres, ..0x69FF releve des sommets ; pile sous 0x6B80. */
#include "nadir.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "data.h"
#include "musique.h"
#include "son.inc"
#include "mix.h"
#include "pcm.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SET_ADDR(s) ((s) ? 0xA000UL + SETB * 16UL : 0xA000UL + SETA * 16UL)
#ifndef CUT_AT
#define CUT_AT 385                      /* lines per image (2 frames = 398) */
#endif
#define CLEAR 20                        /* vol le plus bas au-dessus du sol devant */
#define AVANT 8                         /* le planeur est vu a 8 texels devant l'oeil, */
#define SOUS 10                         /* et 10 unites plus bas (1 texel = 4 unites) */
#define BALISE 3                        /* objet : la prochaine balise */
#define NREC (NSEG - 1)                 /* words recorded per column */
#define NOBJ 4                          /* 0..2 enemies, 3 their shot */
#define O_SIGHT 6                       /* sprites: 0..5 the plane */
#define O_SHOT 10
#define O_FLAME 12
#define O_OBJ 14
#define O_RADAR 30
#define O_PART 34
#define NPART 8
#define NSPR 34                         /* 34..63: the particles, written by the Z80 */
#define ZP(n) R8(0x7F20 + (n))          /* what the Z80 reads: pan, fast, hide, x, y, count, order, land */
#define objb ((u16 *)0x6560)            /* the trimmed pictures (4 objects x 4 tiles) */
#define FRONT 0x1800u
#define AIMX 80
#define AIMY HZ

extern void vox_draw(void);
extern void vox_end(void);
extern void vox_run(void);
extern void vox_cam(void);
extern void vox_seg(void);
extern void vox_ray(void);
extern void vox_copy(void);
extern void vox_hm(void);
extern void vox_bd(void);
extern void vox_col(void);               /* les 2 octets du nombre de colonnes */
extern void vox_mask(void);
extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);
extern void dac_arm(void);
extern u16 dac_left(void);
extern void parts_copy(void);

volatile u16 frame, ready, front, last_flip, missed, images, images_s, left_max, isr_max, tc_n, tc_line;
volatile u16 made_seg, shown_seg, far_cut, made_stop, shown_stop, rushed;   /* stop: first column cut short by the watch */
volatile u16 made_u, made_v, made_a, made_h, shown_u, shown_v, shown_a, shown_h, shown_n;
volatile u16 cost, cost_max, cost_acc, cost_n, cost_avg, vox_size, ship_x, bank;
u16 cu, cv, ang, speed;                 /* position 8.8, heading 8.8, 1/256 texel per image */
s16 cam, turn;
u16 tick, rnd;
u16 ptop[160];                          /* per tile set and column: last top (lines) ; lines | shade << 8 of its lowest patch */
s16 cam_done;
u32 ray_at, copy_at, mask_at;
/* objects: type 0 none, 1 enemy, 2 explosion, 3 shot */
u16 otype[NOBJ], ou[NOBJ], ov[NOBJ], otime[NOBJ];
s16 oh[NOBJ], oz[NOBJ], ox[NOBJ];       /* height ; distance and side, 1/8 texel */
s16 osx[NOBJ], osy[NOBJ];
u16 ovis[NOBJ];                         /* its middle can be seen */
/* Miroirs (objets 0 a 2). role : 1 simple, 2 moitie de paire, 3 porteur, 4 s'en va. etat du simple : 0 suit, 1 vise (or), 2 verrouille (eclat) */
u8 mrole[3], metat[3], mpv[3], mfait[3], omir[3], oactif[3];    /* mfait : rayons tires ou miroirs laches ; omir : image ; oactif : palette or */
s16 vu[3], vv[3], vh[3];                /* le point verrouille : la ou le planeur sera s'il ne change rien */
u16 paire_due, vague_due;               /* la vague attend que la paire de la balise precedente soit franchie */
u16 rayon; s16 rx0, ry0, rx1, ry1;      /* images de rayon a montrer, et ses deux bouts a l'ecran */
u8 boss, betat, boeil, bpv, bsalve, bpris; u16 bt, bimg;       /* LE REFLECTEUR, objets 0 a 2 cote a cote. boss : 1 attendu, 2 combat, 3 detruit ; betat : 0 replie, 1 or, 2 eclat */
u16 sortie;                             /* images de la sortie : le vaisseau file */
u16 abattus, brulures, brules_paire;                  /* pour le banc */
u16 inf[NOBJ * 8]; /* kind + 1, u, v, h, z8, sx, sy, size: for the bench */
u16 oam[NSPR * 2], opal[NSPR / 2], ship_on, pcm_prio, pcm_n;
u16 oseg[NOBJ];
u16 etape, expo, a_l_ombre, chaleur, pal_vue, pause, fin, soleil_la, dist_balise;   /* prochaine balise ; exposition x 64 ; 0..15 : lisere */
s16 marge;                              /* plafond de l'ombre - hauteur du planeur : > SEUIL_OMBRE = abri */
u16 leve;                               /* 0..8 : vol minimal releve quand l'image coute trop */
volatile u16 isr_flip, cost_draw, t_draw;                 /* lignes du noyau seul */
u16 saute;                              /* colonnes du bord droit laissees telles quelles : le dernier recours contre une image ratee */
u16 paroi, paroi_son;                   /* une paroi a moins d'une seconde : le viseur vire au corail */
u16 jcase[14];                          /* les 14 cases des jauges : 4 coque, 10 exposition */
volatile u16 made_marge, made_su, made_sv, made_sh;
u16 land_n, land_seg, land_b; volatile u16 made_land, shown_land, shown_lseg, made_lseg;
u8 order;
u16 light, world, optkey, card, ship_y, bank_up;
u16 msgid; volatile u16 msgk; u8 msg[8];
volatile u16 fade, fade_dir;            /* 0 full light .. 4 black ; 1 = darker */
volatile u16 veil;                      /* 1 black, 2 black until the next flip */
u32 hmap, rayon_adr;                    /* le relief ; la table du rayon vers le soleil (soleil.py) */
#define EV(e) ((u16)((u16)(world << 5) + (e)))      /* balise e du monde : rang dans CAPS et VAGUE */
#define PM_(n) PM[(u16)((u16)(world * 12) + (n))]      /* 0 balises, 1 tour, 2 3 lettre, 4 5 ses balises, 6 son bit, 7..9 vie du Reflecteur */
u8 petit[2];                            /* cc900 donne 2 octets a chaque u8 isole : ces deux-la partagent. cobj : lignes prises par les objets a l'image d'avant */
#define cobj petit[0]
#define bvieux petit[1]                /* duree du duo, par 8 images */
u16 t_debut;                             /* ligne ou l'image a commence */
u8 allume, pvis, bpv2, bcote, bsens; u16 rate;  /* portique : alimente, montre ; second Reflecteur : sa vie, images de releve ; images depuis un passage trop haut */
u16 safe, over, locked, shot, reload, hurt;

static void __interrupt vblank(void);
static void __interrupt line112(void);
static void color3(u16 at, u16 a, u16 b, u16 c);
static void music(void);
static void land(void);
static void num(u16 cell, u16 v, u16 digits);
static void chaines(void);

static u16 now_line(void)
{
    u16 f, l;
    do { f = frame; l = R8(0x8009); } while (l == 152 || l == 153 || f != frame);
    return (u16)(f * 199u + (l >= 152 ? l - 152 : l + 47));
}

#ifdef MESURE
volatile u16 me_faux, me_abri, me_lignes, me_fini;
#endif

#pragma section code f_ramc
static u16 ground(u16 u, u16 v)
{
    return ((const u8 __far *)hmap)[(u32)(u16)((v & 0xFF00) | (u >> 8))];
}

extern u16 rogne_m[32]; extern void rogne(u16 *o);     /* rogne.asm */
extern s16 plafond(u16 u, u16 v);                      /* ombre.asm : hauteur sous laquelle on est a l'ombre en (u, v) */

static s16 b_sx;                        /* Reflecteur : abscisse de sa case de gauche */
static u16 b_hors, nmasq; static u8 lettre;              /* nmasq : colonnes rognees par le relief a l'image d'avant */
static u16 dice(void)
{
    rnd = (u16)((rnd >> 1) ^ ((rnd & 1) ? 0xB400u : 0u));
    return rnd;
}

static s32 mul16(s16 a, s16 b) { return (s32)a * (s32)b; }   /* appel : cc900 garde la multiplication 16 x 16 */

static s16 absw(s16 v) { return v < 0 ? (s16)-v : v; }

static void copy(const void *src, u32 dst, u16 words)
{
    R32(0x6528) = (u32)src; R32(0x652C) = dst; R16(0x6530) = words;
    ((void (*)(void))copy_at)();
}

#pragma section code f_code
static void pcm(u16 id, u16 prio)
{
    if ((NAD.options & 2) || (dac_left() && prio < pcm_prio)) return;
    pcm_prio = prio; ++pcm_n;
    R32(0x6548) = PCM + ((u32)PCM_AT[id] << 1); R16(0x654C) = PCM_LEN[id];
    dac_arm();
}

static void burst(s16 x, s16 y, u16 n, u16 seg)      /* seg: the land recorded up to there may hide them */
{
    land_seg = seg; land_n = seg ? 16 : 0;
    if ((u16)x >= 160 || (u16)y >= 112) return;
    ZP(3) = (u8)x; ZP(4) = (u8)y; ZP(5) = (u8)n; ZP(6) = ++order;
}

static void pose_miroir(u16 k, u8 role, u16 u, u16 v, s16 h, u8 pv)
{
    otype[k] = 1; ou[k] = u; ov[k] = v; oh[k] = h; otime[k] = 0; ovis[k] = 0; inf[(u16)(k << 3)] = 0; oz[k] = Z8MAX;      /* pas encore vu */
    mrole[k] = role; metat[k] = 0; mpv[k] = pv; mfait[k] = 0; omir[k] = 2; oactif[k] = 0;
}

/* La paire, de part et d'autre de la balise, 9 texels de chaque cote ; elle attend que les deux places soient libres. */
static void paire(void)
{
    u16 k, u, v;
    s16 h, g, c, s;
    if (!paire_due || otype[0] || otype[1] || !etape) return;
    paire_due = 0;
    if (dist_balise < 30) return;                      /* trop tard pour l'annoncer */
    k = CAPS[EV(etape - 1)]; c = SIN[(u8)(k + 64)]; s = SIN[k];
    h = (s16)(oh[BALISE] + 4);
    for (k = 0; k < 2; ++k) {
        u = (u16)(ou[BALISE] + (u16)(k ? c * 9 : c * -9)); v = (u16)(ov[BALISE] + (u16)(k ? s * 9 : s * -9));
        g = (s16)(ground(u, v) + 8); if (g > h) h = g;
        pose_miroir(k, 2, u, v, h, 2);
    }
    oh[0] = h;
}

/* La memoire cachee : une lettre, objet 2, posee dans la breche tant qu'on est dans les parages. On la prend en passant dessus. */
static void memoire(void)
{
    if (otype[2] == 5) {
        if (boss || etape < PM_(4) || etape > PM_(5)) { otype[2] = 0; return; }
        if (!over && !fin && absw((s16)(ou[2] - cu)) < 1536 && absw((s16)(ov[2] - cv)) < 1536 && absw((s16)(oh[2] - cam + SOUS)) < 18) {
            otype[2] = 0; NAD.memoires |= PM_(6); lettre = 90; pcm(PCM_RELAIS, 3); burst((s16)ship_x + 12, (s16)ship_y, 16, 0);
        }
    } else if (!boss && otype[2] == 0 && etape >= PM_(4) && etape <= PM_(5) && !(NAD.memoires & PM_(6))) {
        otype[2] = 5; ou[2] = (u16)(((u16)PM_(2) << 8) + 128); ov[2] = (u16)(((u16)PM_(3) << 8) + 128); oh[2] = (s16)(ground(ou[2], ov[2]) + 14); ovis[2] = 0; inf[16] = 0;
    }
}

static void vague(void)
{
    u16 k, w, u, v;
    s16 g;
    w = vague_due;
    if (w == 0) return;
    if (boss) { vague_due = 0; return; }
    for (k = 0; k < 3; ++k) if (otype[k] == 1 && mrole[k] == 2) return;
    vague_due = 0; paire_due = 0;
    if (w == 5) { for (k = 0; k < 3; ++k) if (otype[k] == 1) { mrole[k] = 4; metat[k] = 0; oactif[k] = 0; otime[k] = 0; } return; }      /* clairiere ou col : le soleil suffit, ils s'en vont */
    if (w == 2) {                                      /* les miroirs encore la s'en vont */
        paire_due = 1;
        for (k = 0; k < 2; ++k) if (otype[k] == 1) { mrole[k] = 4; metat[k] = 0; oactif[k] = 0; otime[k] = 20; }
        return;
    }
    u = (u16)(cu + (u16)((s16)(ou[BALISE] - cu) >> 1)); v = (u16)(cv + (u16)((s16)(ov[BALISE] - cv) >> 1));
    if (w == 3) { if (otype[0] == 0) pose_miroir(0, 3, u, v, (s16)(cam + 30), 5); return; }
    for (k = 0, g = w == 4 ? 2 : 1; k < 2 && g; ++k)         /* deux miroirs a la fois, pas plus */ if (otype[k] == 0) { pose_miroir(k, 1, u, v, (s16)(cam + 30 + g * 10), 2); --g; }
}

/* La prochaine balise froide. Une sur 5 est un relais. */
static void balise(void)
{
    const u8 __far *p;
    p = ROUTE + (u16)((u16)(world << 6) + etape * 2);
    otype[BALISE] = world && !boss && etape && etape % RELAIS == 0 ? 6 : 4; allume = 0; rate = 0; ou[BALISE] = (u16)(((u16)p[0] << 8) + 128); ov[BALISE] = (u16)(((u16)p[1] << 8) + 128);
    oh[BALISE] = (s16)(ground(ou[BALISE], ov[BALISE]) + 14); oz[BALISE] = 0; dist_balise = 60;       /* la vraie distance vient a l'image suivante */
    vague_due = VAGUE[EV(etape)]; if (otype[BALISE] == 6) oh[BALISE] -= 14;      /* le portique est pose au sol */
    if (etape == BOSS && !boss) { boss = 1; bt = 0; }
}

static void coup(void)                                 /* un point de coque */
{
    if (over || fin) return;
    ++NAD.touches; hurt = 24; safe = 24;
    if (NAD.coque) --NAD.coque;
    if (NAD.coque == 0) { over = 60; pcm(PCM_PERDU, 3); } else pcm(PCM_TOUCHE, 2);
    burst((s16)ship_x + 12, (s16)ship_y + 6, NAD.coque ? 8 : 22, 0);
}

/* LE PORTIQUE de VESPER (objet BALISE, type 6). On l'alimente en passant BAS entre ses pieds : la zone est plus large que le dessin (14 texels de chaque cote).
 * Trop haut : il reste eteint, on peut revenir ; y revenir a moins de 20 texels, ou 8 s, suffit alors : jamais de boucle sans fin au soleil. Rend 1 quand c'est fait. */
#define PORT_HAUT 38                    /* oeil au plus haut, au-dessus du sol (vol au ras : 20) */
static u16 portique(s16 devant)
{
    s16 z, x;
    z = oz[BALISE]; x = absw(ox[BALISE]);
    if (rate) { ++rate; if (rate > 240 || (rate > 45 && dist_balise < 20)) allume = 1; }
    if (!allume && z >= Z8MIN && z < 180 && x < 112 && cam - oh[BALISE] <= PORT_HAUT) { allume = 1; pcm(PCM_BALISE, 2); }
    if (rate) return allume;
    if (devant >= 0 || dist_balise > 44) return 0;
    if (allume) return 1;
    rate = 1; return 0;
}

static const u8 __far MONTE[3] = { 26, 36, 48 };       /* par image, sur 6400 : 8, 6 et 4,4 s de plein soleil */
#define DESCEND 60
#define PAROI_PAS (speed > 200 ? 11 : 6)
static void regles(void)
{
    u16 u, v;
    s16 h;
    u = (u16)(cu + (u16)(SIN[ang >> 8] * AVANT)); v = (u16)(cv - (u16)(SIN[((ang >> 8) + 64) & 255] * AVANT));
    h = (s16)(cam - SOUS);
    marge = (s16)(plafond(u, v) - h);
    made_su = u; made_sv = v; made_sh = (u16)h; made_marge = (u16)marge;
    a_l_ombre = marge > SEUIL_OMBRE;
    if (!over && !fin) {
        if (a_l_ombre) expo = expo > DESCEND ? (u16)(expo - DESCEND) : 0;
        else expo += MONTE[NAD.difficulte];
        if (expo >= 6400) { expo = 3200; coup(); }
        NAD.expo = (u8)(expo >> 6);
        NAD.temps += 2;
        if ((tick & 31) == 0) { NAD.expo_somme += NAD.expo; ++NAD.expo_n; }
    }
    if (a_l_ombre || sortie) { if (chaleur) --chaleur; } else if (chaleur < 15) ++chaleur;
    if (chaleur > 9 && !over && (tick & (expo > 4800 ? 3 : 7)) == 0) burst((s16)ship_x + 2 + (dice() & 15), (s16)ship_y + 4, 1, 0);     /* il grille */
    if (chaleur > 9 && !over && !fin && !dac_left()) pcm(PCM_GRESILLE, 0);
    /* la paroi : le sol a moins d'une seconde devant (19 texels, 34 en accelerant) depasse l'oeil */
    if (tick & 1) {
    u = cu; v = cv; paroi = 0;
    for (h = 0; h < 3; ++h) {
        u = (u16)(u + (u16)(SIN[ang >> 8] * PAROI_PAS)); v = (u16)(v - (u16)(SIN[((ang >> 8) + 64) & 255] * PAROI_PAS));
        if ((s16)ground(u, v) > cam + 4) paroi = 1;
    }
    }
    if (paroi_son) --paroi_son; else if (paroi && !over && !fin) { pcm(PCM_PAROI, 2); paroi_son = 15; }
    /* la balise : passee a moins de 9 texels, ou laissee derriere a moins de 44 (le virage fait 33 texels de rayon : y revenir serait une punition) */
    u = (u16)absw((s16)(ou[BALISE] - cu)); v = (u16)absw((s16)(ov[BALISE] - cv));
    if (!sortie) dist_balise = (u16)((u > v ? u + (v >> 1) : v + (u >> 1)) >> 8);
    h = 1; if (etape) { u16 q; q = CAPS[EV(etape - 1)]; h = (s16)((mul16((s16)(ou[BALISE] - cu), SIN[q]) - mul16((s16)(ov[BALISE] - cv), SIN[(u8)(q + 64)])) >> 12); }
    if (otype[BALISE] == 6) h = portique(h);
    else h = (u < 2300 && v < 2300) || (h < 0 && dist_balise < 44);
    if (otype[BALISE] && !over && !fin && h) {
        burst(80, 80, 12, 0);
        pcm(etape % RELAIS || boss ? PCM_BALISE : PCM_RELAIS, 3);
        if (etape % RELAIS == 0 && !boss) { NAD.relais = (u8)(etape / RELAIS); card = 60; }
        if (++etape >= PM_(0)) etape = PM_(1);
        balise();
    }
    if (over && --over == 0) fin = 2;
}

static const u8 __far BRULURE[3] = { 30, 40, 50 };     /* points d'exposition d'un rayon recu */
#define OR_ET_ECLAT 48                 /* images entre l'or et le rayon, au moins */
static const u8 __far DELAI[3] = { 24, 20, 18 };       /* images entre l'eclat et le rayon */
static void brule(u16 de_la_paire)
{
    if (safe || over || fin) return;
    ++brulures; if (de_la_paire) ++brules_paire; expo += (u16)BRULURE[NAD.difficulte] << 6; chaleur = 15; hurt = 14;
    pcm(PCM_TOUCHE, 3); burst((s16)ship_x + 12, (s16)ship_y + 6, 8, 0);
}

static void verrouille(u16 k)                          /* le point ou le planeur sera s'il ne change rien */
{
    u16 t;
    t = DELAI[NAD.difficulte]; otime[k] = 0; pcm(PCM_VISE, 2);
    vu[k] = (s16)(cu + (u16)((s16)(mul16(SIN[ang >> 8], (s16)speed) >> 8) * (s16)t)); vv[k] = (s16)(cv - (u16)((s16)(mul16(SIN[(u8)((ang >> 8) + 64)], (s16)speed) >> 8) * (s16)t)); vh[k] = cam;
}

static void tire(u16 k)                                /* le rayon part ; il touche si l'on est encore ou il a vise */
{
    s16 u, v, h;
    if (!ovis[k] || !inf[(u16)(k << 3)]) return;       /* le relief protege */
    u = (s16)(cu - vu[k]); v = (s16)(cv - vv[k]); h = (s16)(cam - vh[k]);
    pcm(PCM_RAYON, 2); rayon = 7; rx0 = osx[k]; ry0 = osy[k]; rx1 = (s16)(ship_x + 12); ry1 = (s16)(ship_y + 8);
    if (absw(u) + absw(v) < 200 && absw(h) < 12) brule(0);
    else if (absw(h) >= 12) ry1 += h > 0 ? 26 : -26;
    else rx1 += turn > 0 ? -30 : 30;
}

#define BOSS_PV PM_(7 + NAD.difficulte)                              /* touches ; 3 au plus par ouverture, il se referme alors sans tirer */
/* LE REFLECTEUR. Replie : argent, les tirs ricochent. Deploye : or, il vise, et c'est la qu'on le blesse. Au soleil (VAGUE 5) il reste
 * replie : une seule menace a la fois. A mi-vie il tire deux fois de suite. (dx, dy) : 36 texels vers la balise. */
static void reflecteur(s16 dx, s16 dy)
{
    u16 k, vue;
    s16 h, u, v, w;
    ++bt;
    if (boss == 1) {                                   /* il attend que les miroirs soient partis */
        for (k = 0; k < 3; ++k) if (otype[k]) { if (otype[k] == 1 && mrole[k] != 4) { mrole[k] = 4; oactif[k] = 0; metat[k] = 0; otime[k] = 0; } return; }
        for (k = 0; k < 3; ++k) pose_miroir(k, 5, (u16)(cu + (u16)(dx * 3)), (u16)(cv + (u16)(dy * 3)), (s16)(cam + 24), 1);
        boss = 2; bpv = BOSS_PV; betat = 0; bpris = 0; bsalve = 0; bt = 0; bimg = 384; card = 60; bpv2 = world ? bpv : 0; bcote = 0; bvieux = 0; return;
    }
    if (boss == 3) {                                   /* une aile, l'autre, le coeur ; puis la voie est libre */
        u = (s16)(mul16(SIN[ang >> 8], (s16)speed) >> 8); v = (s16)(mul16(SIN[(u8)((ang >> 8) + 64)], (s16)speed) >> 8);
        for (k = 0; k < 3; ++k) { ou[k] += (u16)u; ov[k] -= (u16)v; }      /* il explose devant nous, pas derriere */
        if (bt == 2 || bt == 10 || bt == 18) {
            k = bt == 2 ? 0 : bt == 10 ? 2 : 1; otype[k] = 2; otime[k] = 0; pcm(PCM_BRISE, 3); burst(osx[k], osy[k], bt == 18 ? 22 : 10, 0);
        }
        if (bt == 40 && bpv2) {                        /* VESPER : l'autre reste seul, il arrive du cote oppose */
            for (k = 0; k < 3; ++k) pose_miroir(k, 5, ou[1], ov[1], (s16)(cam + 24), 1);
            boss = 2; bpv = bpv2; bpv2 = 0; bt = 0; bpris = 0; bsalve = 0; bimg = 384; bcote = 17; card = 60; return;
        }
        if (bt == 40) { otype[BALISE] = 0; fin = 1; sortie = 56; pcm(PCM_RELAIS, 3); }
        return;
    }
    vue = inf[8] && ovis[1];
    if (betat) { dx = (s16)(SIN[ang >> 8] * 36); dy = (s16)(-SIN[(u8)((ang >> 8) + 64)] * 36); }         /* ouvert, il vient en face : a nous de l'aligner */
    h = (s16)(SIN[(u8)(tick << 1)] >> (betat ? 4 : 2));
    if (world && bvieux < 225 && (tick & 7) == 0) ++bvieux;      /* apres 60 s de duo (225 x 8 images), chaque touche compte double */
    if (bcote) {                                       /* la releve : il sort d'un cote (32 a 17), l'autre entre de l'autre (16 a 0) */
        --bcote; bt = 0; k = bcote > 16 ? (u16)(32 - bcote) : bcote; w = (s16)(k * 14);
        if (bcote == 16) { if (bpv2) { k = bpv; bpv = bpv2; bpv2 = (u8)k; } bsens ^= 1; }
        if (bsens) w = (s16)-w;
        h = (s16)(h + w);
        if (bcote == 16) { ou[1] = (u16)(cu + dx - (s16)(mul16(dy, h) >> 8)); ov[1] = (u16)(cv + dy + (s16)(mul16(dx, h) >> 8)); }
    }
    u = (s16)(cu + dx - (s16)(mul16(dy, h) >> 8) - ou[1]); v = (s16)(cv + dy + (s16)(mul16(dx, h) >> 8) - ov[1]);
    k = betat == 0 && bt < 50 ? 4 : 3; u = (s16)(ou[1] + (u16)(u >> k)); v = (s16)(ov[1] + (u16)(v >> k));
    h = (s16)(cam + (betat ? 0 : 6) + (SIN[(u8)(tick * 3)] >> 5));
    w = (s16)(cam + marge - SEUIL_OMBRE); if (h > w) h = w;                /* il ne quitte pas l'ombre : le suivre ne mene jamais au soleil */
    w = (s16)(ground((u16)u, (u16)v) + 12); if (h < w) h = w;
    h = (s16)(h - oh[1]); h = (s16)(oh[1] + (h > 3 ? 3 : h < -3 ? -3 : h));
    if (shot == 1 && vue && absw((s16)(osx[1] - AIMX)) <= (oz[1] < 400 ? 24 : 14) && absw((s16)(osy[1] - AIMY)) <= 10) {
        if (betat == 0) burst(osx[1], (s16)(osy[1] + 4), 2, 0);        /* ricochet */
        else if (bpv -= bvieux == 225 && bpv > 1 ? 2 : 1, bpv == 0) { boss = 3; bt = 0; betat = 0; expo = 0; }
        else { burst(osx[1], osy[1], 6, 0); expo = expo > 128 ? (u16)(expo - 128) : 0; if (++bpris == 3) { betat = 0; bt = 0; bsalve = 0; pcm(PCM_BRISE, 2); if (bpv2) bcote = 33; } }
    }
    if (boss == 2) {
        if (VAGUE[EV(etape)] == 5 || over || (betat && !vue)) { if (betat) { betat = 0; bt = 25; } bsalve = 0; }
        else if (betat == 0) { if (bt > 60 && vue) { betat = 1; bt = 0; bpris = 0; } }
        else if (betat == 1) { if (bt >= (u16)(OR_ET_ECLAT - DELAI[NAD.difficulte])) { betat = 2; bt = 0; verrouille(1); } }
        else if (bt >= DELAI[NAD.difficulte]) {
            tire(1); bt = 0; betat = 0;
            if (++bsalve == 1 && (world ? bpv2 == 0 : (u16)bpv * 2 <= BOSS_PV)) { betat = 1; bpris = 0; } else { bsalve = 0; if (bpv2) bcote = 33; }      /* la 2e annonce est entiere elle aussi */
        }
        /* l'image : mi-ouvert au passage d'une pose a l'autre, une aile arrachee a mi-vie */
        bimg = bt < 4 && betat < 2 && !bsalve ? 2688 : (u16)((betat ? 0 : 384) + ((u16)bpv * 2 <= BOSS_PV ? 1920 : 0));
    }
    w = (s16)(ship_x + 12 - osx[1]); boeil = (u8)(w > 10 ? 5 : w < -10 ? 3 : 4);
    w = (s16)(h - cam + SOUS); if (w > 8) boeil += 3; else if (w < -6) boeil -= 3;
    for (k = 0; k < 3; ++k) { ou[k] = (u16)u; ov[k] = (u16)v; oh[k] = h; oactif[k] = (u8)(betat == 1 || (betat == 2 && (bt & 2))); }
}

/* Les Miroirs. Le simple recule devant le planeur, vise (or), verrouille (eclat) le point ou il sera s'il ne change rien, puis tire :
 * monter, descendre, accelerer ou virer franchement suffit ; se cacher derriere le relief aussi. */
static void miroirs(void)
{
    u16 k, t, n;
    s16 dx, dy, u, v, h, w;
    rayon = rayon ? rayon - 1 : 0;
    vague(); paire(); memoire(); if (lettre) --lettre;
    t = dist_balise < 12 ? 768 : (u16)(9216u / dist_balise);                      /* 36 texels vers la balise */
    dx = (s16)(mul16((s16)(ou[BALISE] - cu), (s16)t) >> 8); dy = (s16)(mul16((s16)(ov[BALISE] - cv), (s16)t) >> 8);
    if (boss) { reflecteur(dx, dy); if (boss > 1) return; }
    for (k = 0; k < 3; ++k) {
        if (otype[k] != 1) continue;
        n = ++otime[k];
        if (shot == 1 && inf[(u16)(k << 3)] && ovis[k]) {                         /* le tir part au centre du viseur */
            w = (s16)(6 + (inf[(u16)((k << 3) + 7)] >> 1));
            if (absw((s16)(osx[k] - AIMX)) <= w && absw((s16)(osy[k] - AIMY)) <= w) {
                if (--mpv[k] == 0) { otype[k] = 2; otime[k] = 0; ++abattus; expo = expo > 960 ? (u16)(expo - 960) : 0; pcm(PCM_BRISE, 2);      /* -15 d'exposition */
                    burst(osx[k], osy[k], 10, 0); continue; }
                burst(osx[k], osy[k], 4, 0);
            }
        }
        if (mrole[k] == 2) {                                                      /* la paire : immobile */
            n = (u16)(tick & 127); w = otype[k ^ 1] == 1 && mrole[k ^ 1] == 2;
            oactif[k] = (u8)(w && n >= 40); omir[k] = (u8)(w && n >= 80 ? 3 : w ? 0 : 1);
            if (k == 0 && w) {
                if (n == 88 && inf[0] && inf[8]) pcm(PCM_RAYON, 1);
                if (n >= 88 && inf[0] && inf[8] && ovis[0] && ovis[1]) { rayon = 1; rx0 = osx[0]; ry0 = osy[0]; rx1 = osx[1]; ry1 = osy[1]; }
            }
            if (oz[k] < Z8MIN && n) {                                             /* on passe entre les deux, ou ailleurs */
                if (w && n >= 88 && absw((s16)(ox[0] + ox[1])) < 120 && absw(oz[k ^ 1]) < 130 && absw((s16)(oh[0] - cam + SOUS)) < 12) brule(1);
                if (w) otype[k ^ 1] = 0;
                otype[k] = 0;
            }
            continue;
        }
        /* il se tient entre nous et la balise, et ondule en travers */
        h = (s16)(SIN[(u8)((tick << 1) + (k << 6))] >> 2); if (mrole[k] == 3) h = (s16)(h >> 1);
        u = (s16)(cu + dx - (s16)(mul16(dy, h) >> 8) - ou[k]); v = (s16)(cv + dy + (s16)(mul16(dx, h) >> 8) - ov[k]);
        ou[k] += (u16)(u >> 3); ov[k] += (u16)(v >> 3);
        h = (s16)(cam + (SIN[(u8)(tick * 3 + (k << 5))] >> 5)); w = (s16)(ground(ou[k], ov[k]) + 10); if (h < w) h = w;
        if (mrole[k] == 4) { oh[k] += 4; if (n > 40) otype[k] = 0; continue; }
        h = (s16)(h - oh[k]); oh[k] += h > 3 ? 3 : h < -3 ? -3 : h;
        if (mrole[k] == 3) {                                                      /* le porteur tourne sur lui-meme et lache deux miroirs */
            omir[k] = (u8)((n >> 3) & 3); if (omir[k] == 3) omir[k] = 1;
            if (n >= 70 && mfait[k] < 2) {
                w = otype[1] == 0;
                if (w) { pose_miroir((u16)w, 1, ou[k], ov[k], oh[k], 2); ++mfait[k]; otime[k] = 0; }
            } else if (n > 220) { mrole[k] = 4; otime[k] = 0; }
            continue;
        }
        if (metat[k] == 0) {
            omir[k] = (u8)(n < 20 ? 2 : 1); oactif[k] = 0;
            for (t = 0; t < 3; ++t) if (otype[t] == 1 && mrole[t] == 1 && metat[t]) break;                /* un seul vise a la fois */
            if (n > 40 && t == 3 && inf[(u16)(k << 3)] && ovis[k] && !over && !fin) { metat[k] = 1; otime[k] = 0; }
        } else if (metat[k] == 1) {
            omir[k] = 0; oactif[k] = 1;
            if (!ovis[k] || !inf[(u16)(k << 3)]) { metat[k] = 0; otime[k] = 10; }   /* cache par le relief */
            else if (n >= (u16)(OR_ET_ECLAT - DELAI[NAD.difficulte])) {
                metat[k] = 2; verrouille(k);
            }
        } else {
            omir[k] = 3;
            if (n >= DELAI[NAD.difficulte]) {
                metat[k] = 0; otime[k] = 0; if (++mfait[k] >= 3) { mrole[k] = 4; }
                tire(k);
            }
        }
    }
}

static void commandes(u8 keys)                         /* l'inclinaison dessinee, les minuteries, le tir */
{
    bank = turn > 150 ? 4 : turn > 50 ? 3 : turn < -150 ? 0 : turn < -50 ? 1 : 2;   /* l'aile interieure en bas */
    if (keys & 2) bank += 5; else if (keys & 1) bank += 10;                             /* pique, cabre */
    if (safe) --safe;
    if (hurt) --hurt;
    if (reload) --reload;
    if (shot && ++shot > 5) shot = 0;
    if ((keys & 0x10) && !reload && !over) {
        reload = 7; shot = 1; pcm(PCM_TIR, 1);
    }
}

#pragma section code f_ramf
static void fly(u8 keys)
{
    s16 want, s, c, g, k;
    u16 u, v;
    ++tick; dice();
    s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255];
    speed = 160; if (over) keys = 0; if (sortie) keys = 0x21;
    want = (keys & 4) ? -200 : (keys & 8) ? 200 : 0;
    if (keys & 0x20) speed = 288;
    if (turn < want) turn += 14; else if (turn > want) turn -= 14;
    if (turn < want + 14 && turn > want - 14) turn = want;
    ang = (u16)(ang + turn);
    cu = (u16)(cu + (u16)((s16)((s32)s * (s32)(s16)speed >> 8)));
    cv = (u16)(cv - (u16)((s16)((s32)c * (s32)(s16)speed >> 8)));
    /* never under the ground: the highest of 4 points ahead + a margin */
    g = 0; u = cu; v = cv;
    for (k = 0; k < 4; ++k) {
        u16 h;
        h = ground(u, v); if ((s16)h > g) g = (s16)h;
        u = (u16)(u + (u16)(s * 6)); v = (u16)(v - (u16)(c * 6));
    }
    if (far_cut == NSEG - 2 && made_stop <= 28) { if (leve < 8) ++leve; }     /* noyau au plancher contre une paroi : monter un peu */
    else if (leve && (tick & 7) == 0) --leve;
    g += CLEAR + (s16)leve;
    if (keys & 2) { if (cam > g) cam -= 2; }
    else if (keys & 1) { cam += 2; }
    if (cam < g) cam += (s16)(g - cam > 6 ? 3 : 1);
    if (cam > 149) cam = 149;
    if (cam < (s16)ground(cu, cv) + 4) cam = (s16)(ground(cu, cv) + 4);
    ZP(0) = (u8)(0 - ((turn + (turn >> 1)) >> 3)); ZP(1) = (u8)(speed > 200); ZP(2) = (u8)(fade > 1);
    ship_x = (u16)(68 + (turn >> 5)); ship_y = (u16)(94 + (SIN[(tick * 5) & 255] >> 7) + (keys & 1 ? -2 : keys & 2 ? 2 : 0));
    if (sortie) { if (sortie > 1) --sortie; g = (s16)(56 - sortie); g = (s16)((u16)(g * g) >> 4); ship_y = g < 108 ? (u16)(ship_y - g) & 255 : 200; }     /* il file droit devant, et sort par le haut */
    commandes(keys);
}

#pragma section code f_rame
/* The view distance: 4 segments, 76 texels, nearly always (a quiet picture) ; 3 or 2 when the load is too high.
 * far_cut = segments dropped. Before a segment the kernel tests the byte b2..b5 minus (cam - 128): the highest summit,
 * or cam - 128 itself = 0 after the subtraction = 'nothing can show': the ray stops. */
#define COL_LIGNES 8                    /* lignes que coute une colonne */
#ifndef LIGNE_FIN
#define LIGNE_FIN 77                    /* ligne d'ecran apres laquelle le noyau ne commence plus de colonne */
#endif
#ifndef BOSS_FIN
#define BOSS_FIN 11                      /* le Reflecteur : ses trois cases coutent moins que trois miroirs */
#endif
#ifndef WORTH
#define WORTH 30                        /* lignes que coute un segment, au moins */
#endif
#ifndef PRIX_MAX
#define PRIX_MAX 42
#endif
#ifndef TENIR
#define TENIR 5
#endif
static void adapt(void)
{
    static u16 before, was, was_cost, price, hold, pas;     /* price = lines saved by the last segment dropped ; pas : images avant de rallonger encore */
    u16 want, k, est, brut;
    const u16 __far *p;
    u8 stop;
    brut = (u16)(cost + saute * COL_LIGNES);           /* ce que l'image entiere aurait coute */
    est = brut > before ? (u16)(brut + brut - before) : brut;   /* a rising load keeps rising */
    before = brut;
    if (land_n) est += 6;
    if (made_stop < 40) est += (u16)((40 - made_stop) << 1);     /* le noyau a deja du couper des colonnes : la charge vraie est plus haute */
    if (cam < cam_done) est += 18;                     /* diving: the ground comes nearer, it costs more */
    want = far_cut;
    if (want > was) {                                  /* a segment was dropped: what did it cost? */
        k = was_cost > cost ? (u16)(was_cost - cost) : 0;
        if (k > PRIX_MAX) k = PRIX_MAX;
        price = k > price ? k : (u16)((price + k) >> 1);     /* parois proches : un segment vaut jusqu'a 65 lignes */
        hold = TENIR;                                     /* no way back for half a second */
    }
    was = want; was_cost = cost; if (pas) --pas;
    if (price < WORTH) price = WORTH;
    if (hold) --hold;
    if (est > CUT_AT) { if (want < NSEG - 2) ++want; if (cost > CUT_AT + 8 && want < NSEG - 2) ++want; }
    else if (want && (!hold || (want == NSEG - 2 && hold < TENIR - 4)) && !pas && est + price < CUT_AT) { --want; pas = 4; }       /* back only if it fits: no flicker */
    far_cut = want; stop = (u8)(cam - 128);
    p = (const u16 __far *)vox_seg;
    for (k = 2; k < NSEG; ++k) R8(KER + p[k - 2]) = (u8)(k >= NSEG - want ? stop : WPAR[(u16)(light * 12 + 7)]);
    R16(0x655C) = (u16)((u16)KER + p[want < NSEG - 3 ? NSEG - 3 - want : 0]);          /* where the watch cuts: the last segment drawn, never the 2nd */
}

#pragma section code f_ramd
static void draw(u16 set)
{
    if (cam != cam_done) {                             /* patch `sub b,cam - 128` in the 32 samples */
        const u16 __far *p; u8 v;
        p = (const u16 __far *)vox_cam; v = (u8)(cam - 128);
        while (*p) { R8(KER + *p) = v; ++p; }
        cam_done = cam;
    }
    R16(0x6500) = cu; R16(0x6502) = cv; R8(0x6524) = (u8)(cam - 128);
    R8(0x6525) = (u8)CLOCK0; R8(0x6526) = (u8)(last_flip + 1); R8(0x6527) = 0;     /* the kernel's watch (v_pair) */
    R8(0x650E) = (u8)(last_flip + 1); R8(0x655F) = 0;       /* passe cette ligne, il s'arrete */
    R32(0x6504) = SET_ADDR(set);
    R32(0x6508) = PROJ + 96 + ((u32)(ang & 0xFF00));
    R16(0x650C) = set ? (u16)(u32)(ptop + 80) : (u16)(u32)ptop;
    ((void (*)(void))KER)();
    saute = R8(0x655F); made_stop = R8(0x6527) ? (u16)(40 - R8(0x6527)) : 40; if (made_stop < 40) ++rushed;
}

static void land(void)
{
    u16 k;
    const u16 *p;
    u8 *q;
    land_b ^= 1; q = (u8 *)(u32)(0x7800u + (land_b << 6));
    p = (const u16 *)(u32)(REC - 2 * land_seg);
    for (k = 40; k; --k) { *q++ = (u8)(TOPL + VIEW_H - R8(*p + LINE)); p -= NREC; }
    made_land = (u16)(land_b + 1);
}

static void music(void)
{
    u8 n, w;
    const u8 __far *s;
    R8(Z_TICK) = ++z_tick;                             /* the Z80's clock FIRST */
    w = z_wr;
    if ((u8)(R8(Z_RD) - w - 1) < 160) return;
    s = mus_data + mus_pos; n = *s++;
    mus_pos += n; ++mus_pos; if (NAD.options & 1) n = 0;
    for (; n; --n) { R8(Z_RING + w) = *s++; ++w; }
    if (mus_pos >= mus_len) mus_pos = mus_loop;
    R8(Z_RING + w) = 0; ++w;
    z_wr = w; R8(Z_WR) = w;
}

#pragma section code f_ramc
#pragma section code f_ramf
/* Les trois cases du Reflecteur d'un coup : meme distance, meme hauteur, une seule recherche. Une colonne libre coute une comparaison. */
static void cases(s16 y0, const u16 *last)
{
    u16 k, r, seg;
    s16 x0, x, col, lim, t;
    u16 img, o, o2, n, vu_;
    u16 *q;
    r = KOF[(u16)oz[0] >> 3]; k = SEGK[NSEG - far_cut]; if (r > k) r = k;
    for (seg = NSEG - 1; seg && SEGK[seg] > r; --seg) { }
    img = bimg; if (oz[0] > 400) img += 192;      /* la grande image, puis la petite, dans les memes cases */
    t = (s16)(TOPL + VIEW_H - y0); x0 = (s16)(b_sx - 8); o = (u16)(u32)objb;
    nmasq = 0;
    for (k = 0; k < 3; ++k, x0 += 16, o += 64, img += 64) {
        oz[k] = oz[0]; ox[k] = ox[0]; osx[k] = (s16)(x0 + 8); osy[k] = (s16)(y0 + 8);
        if (x0 > 160 || x0 < -16) continue;
        /* d'abord les hauteurs : une case toute cachee ou toute libre ne coute presque rien */
        x = (s16)(0 - (x0 & 3)); vu_ = 0; n = 0; r = 1;
        for (col = (s16)((x0 + x) >> 2); x < 16; x += 4, ++col) {
            if ((u16)col >= 40) continue;
            lim = (s16)(t - (s16)last[(u16)(col << 1)]);
            if (lim < 16) {
                o2 = seg ? R16(REC - 2 * ((u16)(col * NREC) + seg)) : ROWS;
                lim = (s16)(t - (s16)R8(o2 + LINE));
                if (lim < 16) {
                    if (lim < 0) lim = 0;
                    n = 1; q = rogne_m + (u16)(lim << 1); q[0] &= KEEPL[(u16)(x + 3)]; q[1] &= KEEPR[(u16)(x + 3)]; ++nmasq;
                    if (lim < 9 && col == (s16)((x0 + 8) >> 2)) r = 0;            /* la colonne du milieu : le coeur est cache */
                }
            }
            if (lim > 1) vu_ = 1;
        }
        if (!vu_) { if (n) rogne((u16 *)(u32)o); continue; }       /* rogne() rend aussi la table propre */
        copy((const void *)(BOSSF + (k == 1 && oz[0] <= 400 && bimg != 2688 ? (u16)((betat ? 768 : 1344) + ((u16)boeil << 6)) : img)), (u32)o, 32);
        oseg[k] = seg; ovis[k] = r; inf[(u16)(k << 3)] = 10;
        if (n) rogne((u16 *)(u32)o);
    }
}

#pragma section code f_ramc
#ifndef FINIR
#define FINIR 305                       /* lignes depuis le debut de l'image : au-dela, on ne raffine plus la decoupe des objets */
#endif
/* 1re colonne et 1re ligne que l'image d'un objet peut toucher, par taille (la lettre reste large au loin) ; meme marge de l'autre cote */
static const s16 __far CADRE[13] = { 4, 4, 4, 4, 4, 3, 3, 2, 2, 1, 1, 0, 0 };
static void show(u16 k, const u16 *last)
{
    u32 image;
    s16 s, c, ru, rv, z, x, sx, sy, x0, y0, col, lim, first, past;
    u16 kind, size, n, i, r, iv, seg, more, refl, rog;
    u16 *o, *p, *m;
    u32 rays;
    p = inf + (u16)(k << 3);
    if (boss != 2 || k == 0 || k == BALISE) { p[0] = 0; ovis[k] = 0; }
    if (boss == 2 && k == 0) { inf[8] = 0; inf[16] = 0; ovis[1] = 0; ovis[2] = 0; }
    refl = boss > 1 && k < 3;
    if (boss == 2 && (k == 1 || k == 2)) return;       /* faits avec la case de gauche */
    if (otype[k] == 0 && !(refl && k == 0)) return;
    if (refl && k) {                                   /* le Reflecteur : la case de gauche a deja tout projete */
        z = oz[0]; oz[k] = z; ox[k] = ox[0]; sy = osy[0];
        if (b_hors) return;
        sx = (s16)(b_sx + (s16)(k * 16)); goto place;
    }
    b_hors = 1;
    s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255];
    ru = (s16)(ou[k] - cu); rv = (s16)(ov[k] - cv);
    z = (s16)(((s32)ru * (s32)s - (s32)rv * (s32)c) >> 13);
    x = (s16)(((s32)ru * (s32)c + (s32)rv * (s32)s) >> 13);
    oz[k] = z; ox[k] = x;
    if (z < Z8MIN || z > Z8MAX) return;
    iv = INV[(u16)z];
    sx = (s16)(((s32)x * (s32)(s16)iv) >> 10);
    if (sx > 90 || sx < -90) { osx[k] = sx > 0 ? 170 : -10; return; }
    sx += 80; if (refl) { sx -= 16; b_sx = sx; }       /* trois cases cote a cote */
    sy = (s16)(oh[k] - cam);
    sy = (s16)(mul16(sy, (s16)iv) >> 9);
    osx[k] = sx;
    if (sy > 60 || sy < -50) return;
    sy = (s16)(TOPL + VIEW_H - HOR - sy);
    b_hors = 0;
    if (boss == 2 && refl) { cases((s16)(sy - 8), last); return; }
place:
    osx[k] = sx; osy[k] = sy; if (sx > 168 || sx < -8 || otype[k] == 0) return;
    size = SIZE_OF[(u16)z >> 3];
    if (refl && otype[k] == 1) {
        size = 12; i = z > 400;                 /* la grande image, puis la petite, dans les memes cases */
        image = BOSSF + (u16)(1920 + ((u16)(i * 3 + k) << 6));
    } else {
        if (otype[k] == 1) kind = omir[k];
        else if (otype[k] == 2) kind = otime[k] < 6 ? 6 : 7;
        else kind = otype[k] == 5 ? 9 : 8;             /* la memoire, la balise */
        image = FRAMES + (u32)(u16)((u16)(kind * 13 + size) << 6);
    }
    o = objb + (u16)(k << 5);
    copy((const void *)image, (u32)o, 32);
    n = KOF[(u16)z >> 3]; r = SEGK[NSEG - far_cut]; if (n > r) n = r;
    for (seg = NSEG - 1; seg && SEGK[seg] > n; --seg) { }
    oseg[k] = seg;
    more = seg && !refl && (u16)(now_line() - t_debut) < FINIR ? (u16)(n - SEGK[seg]) : 0;      /* en retard : le sommet releve suffit. Sans cette borne, un objet a demi cache relancait un rayon par colonne et l'image etait ratee */
              /* samples left after the recorded top (the boss: that top will do) */
    rays = PROJ + 96 + (u32)(u16)(ang & 0xFF00);
    R16(0x651C) = SEGZ[seg]; R16(0x651E) = SEGS_[seg]; R8(0x6524) = (u8)(cam - 128);
    x0 = sx - 8; y0 = sy - 8; ovis[k] = 1;
    /* the picture only fills a centred square of size + 4 pixels: nothing to trim outside it */
    rog = 0; first = CADRE[size]; past = (s16)(16 - first);
    for (col = (s16)(x0 + first) >> 2; col <= (s16)((x0 + past - 1) >> 2); ++col) {
        if (col < 0 || col >= 40) continue;
        /* the finished column does not even reach the object: nothing to trim (most of the time) */
        lim = (s16)(TOPL + VIEW_H - (s16)last[col * 2] - y0);
        if (lim >= past) continue;
        i = (u16)(col * NREC);
        r = seg ? R16(REC - 2 * (i + seg)) : ROWS;
        lim = (s16)(TOPL + VIEW_H - (s16)R8(r + LINE) - y0);
        if (more && lim > first && col < (s16)made_stop) {                     /* (already hidden: no need to walk further) */
            R32(0x6518) = rays + (u32)(u16)(col * 4); R16(0x6520) = r;
            R8(0x6522) = SEGK[seg]; R8(0x6523) = (u8)more;
            ((void (*)(void))ray_at)();
            r = R16(0x6520);
        }
        lim = (s16)(TOPL + VIEW_H - (s16)R8(r + LINE) - y0);
        if (col == (s16)(sx >> 2) && lim < 9) ovis[k] = 0;
        if (lim >= past) continue;
        if (lim < first) lim = first;
        {
            i = (u16)(col * 4 - x0 + 3); m = rogne_m + (u16)(lim << 1); m[0] &= KEEPL[i]; m[1] &= KEEPR[i]; rog = 1;
        }
    }
    if (rog) rogne(o);
    p[0] = (u16)((refl ? 9 : kind) + 1); p[1] = ou[k]; p[2] = ov[k]; p[3] = (u16)oh[k];
    p[4] = (u16)z; p[5] = (u16)sx; p[6] = (u16)sy; p[7] = size;
}

static const u8 __far RAYON_SPR[5] = { O_FLAME + 1, O_RADAR + 1, O_RADAR + 2, O_SHOT, O_SHOT + 1 };
static void radar(u16 *o, u16 k)
{
    s16 x, y;
    o[0] = 0;
    if (k == NOBJ) return;
    x = ox[k] >> 6; y = oz[k] >> 6;
    while (absw(x) + absw(y) > 17 || absw(x) > 13 || absw(y) > 13) { x -= x >> 2; y -= y >> 2; }
    o[0] = DOT_BASE | FRONT; o[1] = (u16)((143 + x) | ((135 - y) << 8));
}

static void sprites(void)
{
    u16 k, i, a;
    u16 *o, *c;
    const u16 *p;
    s16 x, y;
    a = (over && over < 40) || (safe & 2) ? 0 : (u16)(SHIP_BASE | FRONT);
    o = oam;                                           /* the plane: 3 x 2, chained */
    if (a != ship_on) {
        ship_on = a; o[0] = a; if (a) a |= 0x600u;
        for (k = 1; k < 6; ++k) { o += 2; *o = a ? (u16)(a + k) : 0; }
        o = oam;
    }
    o[1] = (u16)(ship_x | (ship_y << 8));
    o[O_FLAME * 2] = ship_on && speed > 200 && (tick & 1) ? (u16)(SHOT_BASE | FRONT) : 0;
    o[O_FLAME * 2 + 1] = (u16)((ship_x + 8) | ((ship_y + 4) << 8));
    o += O_SHOT * 2;                                   /* two shots, from the wings to the sight */
    if (shot) {
        opal[O_SHOT / 2] = 0x0606u;                    /* froid : le tir est a nous (le rayon emprunte ces sprites) */
        x = (s16)ship_x; i = (u16)((100 - shot * 7) << 8);
        o[0] = SHOT_BASE | FRONT; o[1] = (u16)((x + ((76 - x) * (s16)shot) / 6) | i);
        o[2] = SHOT_BASE | FRONT; o[3] = (u16)((x + 16 + ((60 - x) * (s16)shot) / 6) | i);
    } else { o[0] = 0; o[2] = 0; }
    locked = 0;
    o = oam + O_OBJ * 2; c = opal + O_OBJ / 2; p = inf; a = DYN_BASE | FRONT;
    if (pvis) { o += NOBJ * 8; } else
    for (k = 0; k < NOBJ; ++k) {                       /* the objects: 2 x 2, chained */
        if (*p == 0) { o[0] = 0; o[2] = 0; o[4] = 0; o[6] = 0; }
        else {
            x = (s16)(osx[k] - 8); y = (s16)(osy[k] - 8);
            i = a; o[0] = i; o[1] = (u16)((x & 255) | (y << 8));
            i |= 0x600u; o[2] = ++i; o[4] = ++i; o[6] = ++i;   /* H.ch and V.ch */
            i = otype[k] == 1 ? (oactif[k] ? 0x0505u : 0x0101u) : otype[k] >= 4 ? 0x0606u : 0x0101u;            /* argent, or ; balise froide ; eclats argentes */
            c[0] = i; c[1] = i;
        }
        o += 8; c += 2; p += 8; a += 4;
    }
    /* radar : la balise, ramenee au bord du disque (elle montre le cap), et deux miroirs */
    radar(o, otype[BALISE] && (tick & 4) ? BALISE : NOBJ); radar(o + 2, otype[0] == 1 ? 0 : NOBJ); radar(o + 4, otype[1] == 1 ? 1 : NOBJ);
    ((u8 *)opal)[O_RADAR + 1] = 5; ((u8 *)opal)[O_RADAR + 2] = 5; oam[(O_FLAME + 1) * 2] = 0;
    if (rayon) {                                       /* le rayon : des eclats qui courent d'un bout a l'autre */
        s16 dx, dy, ax, ay;
        dx = (s16)((rx1 - rx0) / 5); dy = (s16)((ry1 - ry0) / 5); i = (u16)((tick * 3) & 7);      /* un pas entre deux eclats ; une seule division par axe */
        ax = (s16)(rx0 - 4 + ((s16)(dx * (s16)i) >> 3)); ay = (s16)(ry0 - 4 + ((s16)(dy * (s16)i) >> 3));
        for (k = 0; k < 5; ++k, ax += dx, ay += dy) {
            i = RAYON_SPR[k]; if (i == O_SHOT && shot) break;
            x = ax; y = ay;
            if (y < 8 || y > 112 || x < 0 || x > 152) continue;
            o = oam + (i << 1); o[0] = SHOT_BASE | FRONT; o[1] = (u16)(x | (y << 8)); ((u8 *)opal)[i] = 5;
        }
    }
    if (sortie) for (k = 0; k < 4; ++k) oam[(O_SIGHT + k) << 1] = 0;
    if (fade > 1) { for (k = 0; k < NSPR; ++k) if ((k < O_SIGHT || k >= O_SHOT) && k < O_RADAR) oam[k << 1] = 0; ship_on = 0xFFFF; }   /* the dark */
}

#pragma section code f_code
/* Le portique : une liste de sprites de 8 x 8, aux places des quatre objets (les autres sont partis : VAGUE 5 le precede). Une case cachee par le relief n'est pas montree. */
static void montre_portique(void)
{
    s16 s, c, ru, rv, z, x, sx, sy, lim, a, b;
    u16 k, t, n, iv, seg, r, pal;
    u16 *o; u8 *p;
    const u8 __far *l; const u16 __far *q;
    if (otype[BALISE] != 6 || otype[0] || otype[1] || otype[2]) { if (pvis) { pvis = 0; inf[0] = 0; inf[8] = 0; chaines(); } if (otype[BALISE] != 6) return; }
    inf[BALISE * 8] = 0; ovis[BALISE] = 0;
    s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255]; ru = (s16)(ou[BALISE] - cu); rv = (s16)(ov[BALISE] - cv);
    z = (s16)((mul16(ru, s) - mul16(rv, c)) >> 13); x = (s16)((mul16(ru, c) + mul16(rv, s)) >> 13); oz[BALISE] = z; ox[BALISE] = x;
    if (otype[0] || otype[1] || otype[2]) return;
    o = oam + O_OBJ * 2; p = (u8 *)opal + O_OBJ; n = 0;
    if (!pvis) { pvis = 1; }
    if (z >= Z8MIN && z <= Z8MAX) {
        iv = INV[(u16)z]; sx = (s16)(mul16(x, (s16)iv) >> 10);
        if (sx < 110 && sx > -110) {
            sx += 80; sy = (s16)(TOPL + VIEW_H - HOR - (s16)(mul16((s16)(oh[BALISE] - cam), (s16)iv) >> 9));      /* le pied */
            t = z < 205 ? 4 : z < 290 ? 3 : z < 430 ? 2 : z < 760 ? 1 : 0; q = PORT + (t << 2); b = t == 4 ? 48 : (s16)((t + 1) << 3);
            copy(PORT_TUILES + q[0], (u32)objb, (u16)(q[1] << 3)); inf[0] = 100; inf[8] = 100;      /* la VBlank copie ces deux objets */
            sx -= (s16)(b >> 1); sy -= b; l = PORT_LISTE + q[3];
            r = KOF[(u16)z >> 3]; k = SEGK[NSEG - far_cut]; if (r > k) r = k;
            for (seg = NSEG - 1; seg && SEGK[seg] > r; --seg) { }
            for (k = q[2]; k; --k, l += 4) {
                a = (s16)(sx + l[0]); b = (s16)(sy + l[1]);
                if (a < -7 || a > 159 || b < 8 || b > 119) continue;
                lim = (s16)((a + 4) >> 2);
                if (lim >= 0 && lim < 40) { r = seg ? R16(REC - 2 * ((u16)((u16)lim * NREC) + seg)) : ROWS; if (TOPL + VIEW_H - (s16)R8(r + LINE) < b + 4) continue; }
                pal = allume || (l[1] == 0 && tick % 20 >= 15) ? 6 : 7;
                *o++ = (u16)((DYN_BASE + l[2]) | FRONT | (l[3] ? 0x8000u : 0u)); *o++ = (u16)((a & 255) | (b << 8)); *p++ = (u8)pal; ++n;
            }
        }
    }
    for (; n < 16; ++n) { *o++ = 0; *o++ = 0; }
}

static void sprites_init(void)
{
    u16 k;
    u16 *o;
    ship_on = 0xFFFF; oam[3] = 8; oam[5] = 8; oam[7] = 0x08F0u; oam[9] = 8; oam[11] = 8;      /* the plane: 3 columns, 2 rows */
    chaines();
    for (k = 0; k < 4; ++k)
    {
        o = oam + (u16)((O_SIGHT + k) << 1); o[0] = (u16)(CROSS_BASE | FRONT | ((k & 1) ? 0x8000u : 0u) | ((k & 2) ? 0x4000u : 0u));
        o[1] = (u16)((AIMX - 8 + (k & 1) * 8) | ((AIMY - 8 + (k >> 1) * 8) << 8));
    }
    o = oam + (O_RADAR + 3) * 2; o[0] = DOT_BASE | FRONT; o[1] = 143 | (135u << 8);
    opal[O_SHOT / 2] = 0x0606u;
    ((u8 *)opal)[O_FLAME] = 6;
    opal[O_RADAR / 2] = 0x0404u; opal[O_SIGHT / 2] = 0x0202u; opal[O_SIGHT / 2 + 1] = 0x0202u; opal[O_RADAR / 2 + 1] = 0x0203u;
    for (k = O_PART; k < 64; ++k) R8(0x8C00 + k) = (u8)(k < O_PART + NPART ? 4 : 3);      /* dust, fire */
}

/* Les 8 lettres du bandeau : le texte est choisi ici, deux lettres par image dessinees par la VBlank. */
static void message(void)
{
    u16 id, k;
    const char __far *t;
    for (k = 0; k < 3; ++k) if (otype[k] == 1 && mrole[k] == 1 && metat[k]) break;
    id = pause ? 1 : over ? 2 : hurt ? 3 : fin == 1 ? 4 : lettre ? 7 : pvis && !allume && (rate || (dist_balise < 50 && cam - oh[BALISE] > PORT_HAUT)) ? 8 : boss == 2 && card ? 6 : card ? (u16)(16 + NAD.relais) : k < 3 || betat ? 5 : 0;
    if (id == msgid) return;
    msgid = id; msgk = 8;
    /* [ = U accent circonflexe, ] = E accent aigu */
    t = id == 1 ? "PAUSE" : id == 2 ? "PERDU" : id == 3 ? "BR[LE !" : id == 4 ? "PASS] !" : id == 5 ? "VIS] !" : id == 7 ? "M]MOIRE" : id == 6 ? "ALERTE !" : id == 8 ? "PLUS BAS" : id > 16 ? "RELAIS" : "";
    for (k = 0; k < 8; ++k) { if (*t) msg[k] = CIDX[(u16)(u8)*t++ - 32]; else msg[k] = 0; }
    if (id > 16) msg[7] = (u8)(id - 16 + 1);
    msgk = 0;
}

/* La ligne d'ecran apres laquelle le noyau ne commence plus de colonne : d'autant plus tot que les objets vont couter. */
static void guet(void)
{
    u16 k;
    k = LIGNE_FIN;
    if (boss == 2) { k -= (u16)(BOSS_FIN + (nmasq >> 1)); if (inf[BALISE * 8] && oz[BALISE] < 450) k -= 7; }
    else { if (otype[0]) k -= 5; if (otype[1]) k -= 5; if (otype[2]) k -= 5; if (otype[0] && otype[1]) k -= (u16)(mrole[0] == 2 ? 11 : 5); if (boss) k -= 4; }
    if (world) k -= 4;                                 /* VESPER : rue transparente, portiques, duo */
    if (cobj > 42) { u16 e; e = (u16)(cobj - 42); if (e > 24) e = 24; k -= e; }     /* les objets de l'image d'avant ont coute cher : le noyau rend d'avance ce qu'ils prendront */
    R8(0x655E) = (u8)k;
}

#ifdef PROFIL
#define pf ((volatile u16 *)0x6A10)     /* entre le releve et la pile */
#define PF(n) pf[n] = now_line()
#else
#define PF(n)
#endif
#ifndef TARD
#define TARD 312                        /* lignes : au-dela, la balise garde son dessin de l'image d'avant (elle passe la derniere) */
#endif
static void image(u8 keys, u16 set)
{
    u16 k, d;
    PF(0); t_debut = now_line();
    fly(keys); PF(7);
    regles(); PF(1); miroirs(); PF(2);
    for (k = 0; k < 3; ++k) if (otype[k] == 2 && ++otime[k] >= 14) otype[k] = 0;
    adapt(); guet();
    t_draw = now_line(); draw(set); t_draw = (u16)(now_line() - t_draw);
    if (land_n && cost < 370) { --land_n; land(); } else made_land = 0;
    made_lseg = land_seg;
    PF(3); d = now_line();
    if (world) montre_portique();
    if (!pvis) for (k = 0; k < NOBJ; ++k) if (otype[k] != 6 && !(k && (k == BALISE || boss < 2) && otype[k] && inf[(u16)(k << 3)] && (u16)(now_line() - t_debut) > TARD)) show(k, set ? ptop + 80 : ptop);
    PF(4); d = (u16)(now_line() - d); cobj = d > 90 ? 90 : (u8)d;
    sprites(); PF(5);
    if (tick & 1) message();
    made_u = cu; made_v = cv; made_a = ang; made_h = (u16)cam; made_seg = (u16)(NSEG - far_cut);
    PF(6);
}

static void chaines(void)                              /* les objets de 16 x 16 : (+8,0) (-8,+8) (+8,0) */
{
    u16 k; u16 *o;
    for (k = 0; k < NOBJ; ++k) { o = oam + (u16)((O_OBJ + k * 4) << 1); o[3] = 8; o[5] = 0x08F8u; o[7] = 8; }
}

static void color3(u16 at, u16 a, u16 b, u16 c)
{
    R16(at + 2) = a; R16(at + 4) = b; R16(at + 6) = c;
}

/* L'etoile n'existe que dans UNE direction ; le plan 2 se repete 3 fois par tour : ses cases sont mises ou retirees hors de vue. */
static void etoile(u16 oui)
{
    u16 r, c, k;
    const u8 __far *f;
    if (oui == soleil_la) return;
    soleil_la = oui; f = FARMAP + (u16)((world << 9) + (oui ? 0 : 256) + 13);
    for (r = 0; r < 6; ++r) for (c = 0; c < 6; ++c) {
        k = f[r * 32 + c];
        R16(0x9800 + (r * 32 + 13 + c) * 2) = k ? (u16)((FAR_BASE - 1 + (k & 63)) | (oui ? 0xC00u : 0x400u) | (k & 128 ? 0x8000u : 0u) | (k & 64 ? 0x4000u : 0u)) : 0;
    }
}

/* Jauges du haut (plan 1). La rangee vue en haut avec un jeu d'images est vue AUSSI 128 lignes plus bas avec l'autre :
 * a chaque changement d'image, jauge_pose() ecrit la rangee du haut et vide l'autre. */
static void jauge(void)
{
    static u16 vue;
    u16 c, k, q, a, b;
    const u16 __far *f; volatile u16 *d;
    k = expo > 4800 && (frame & 16);                   /* au-dessus de 75 : les deux palettes s'echangent */
    a = k ? 0x600u : 0x400u; b = k ? 0x400u : 0x600u;
    for (c = 0; c < 4; ++c) jcase[c] = (u16)((c < NAD.coque ? COQUE_BASE : PERDUE_BASE) | 0x400u);
    k = (u16)(expo / 100); if (k > 64) k = 64;         /* 0..64 crans */
    q = k >> 3;
    jcase[4] = (u16)(SOLEIL_BASE | a); jcase[13] = (u16)(FINB_BASE | b);
    for (c = 0; c < 8; ++c) jcase[5 + c] = (u16)((c < q ? PLEIN_BASE : c == q ? PART_BASE : VIDE_BASE) | (c < 6 ? a : b));
    if (vue == k + 1) return;
    vue = (u16)(k + 1);
    f = (const u16 __far *)CASES + (u16)((k & 7) << 3); d = (volatile u16 *)(0xA000 + PART_BASE * 16);      /* la case entamee */
    for (c = 0; c < 8; ++c) d[c] = f[c];
}

static void jauge_pose(void)
{
    volatile u16 *a, *b;
    const u16 *p;
    u16 c;
    a = (volatile u16 *)(front ? 0x9000 + 12 * 64 : 0x9000 + 28 * 64); b = (volatile u16 *)(front ? 0x9000 + 28 * 64 : 0x9000 + 12 * 64);
    p = jcase;
    for (c = 4; c; --c) { *a++ = *p++; *b++ = 0; }
    a += 6; b += 6;
    for (c = 10; c; --c) { *a++ = *p++; *b++ = 0; }
}


/* Le monde, sa carte dans le noyau, et le depart au relais demande. Ecran noir. */
static void monde(void)
{
    u16 w, i, k;
    const u16 __far *p;
    const u8 __far *f;
    u16 l;
    l = NAD.entree; light = l; world = w = l; rayon_adr = (u32)(RAYON + (u16)(l * (NRAYON * 3)));
    color3(0x8220, 0x431, 0xD92, WHUD[(u16)(l * 3 + 2)]); color3(0x8238, PAL_PORTIQUE[1], PAL_PORTIQUE[2], PAL_PORTIQUE[3]);
    hmap = WORLD0 + (u32)w * 0x30000UL;
    p = (const u16 __far *)vox_hm;
    for (i = 0; i < 2; ++i) R8(KER + p[i]) = (u8)(hmap >> 16);
    p = (const u16 __far *)vox_bd;
    for (i = 0; i < 3; ++i) R8(KER + p[i]) = (u8)WPAR[(u16)(l * 12 + 11)];         /* how far apart two columns still share an edge */
    f = FARTILES + (u16)(w * FAR_LEN);
    for (i = 0; i < FAR_LEN; ++i) R8(0xA000 + FAR_BASE * 16 + i) = f[i];
    f = FARMAP + (u16)((w << 9) + 256); soleil_la = 0;
    for (i = 0; i < 256; ++i) { k = f[i]; R16(0x9800 + i * 2) = k ? (u16)((FAR_BASE - 1 + (k & 63)) | 0x400u | (k & 128 ? 0x8000u : 0u) | (k & 64 ? 0x4000u : 0u)) : 0; }
    color3(0x8208, PAL_VEILLE[1], PAL_VEILLE[2], PAL_VEILLE[3]); color3(0x8228, PAL_ACTIF[1], PAL_ACTIF[2], PAL_ACTIF[3]); color3(0x8230, PAL_BALISE[1], PAL_BALISE[2], PAL_BALISE[3]);
    etape = (u16)(NAD.relais * RELAIS); if (etape >= (u16)(PM_(0) - 1)) etape = 0;
    i = (u16)((u16)(world << 6) + etape * 2); cu = (u16)(((u16)ROUTE[i] << 8) + 128); cv = (u16)(((u16)ROUTE[i + 1] << 8) + 128); ang = (u16)((u16)CAPS[EV(etape)] << 8);
    cam = (s16)(ground(cu, cv) + 24); turn = 0; far_cut = 1;
    ++etape; balise();
}

extern const u8 __far RamcRom[];
extern const u8 __far RamcSize[];
extern const u8 __far RameRom[];
extern const u8 __far RameSize[];
extern const u8 __far RamfRom[];
extern const u8 __far RamfSize[];
extern const u8 __far RamdRom[];
extern const u8 __far RamdSize[];

void main(void)
{
    u16 i, r, c, t0, d, k;
    /* le socle a mis la RAM et la memoire video a 0, palettes noires */
    for (i = 0; i < (u16)(u32)RamfSize; ++i) R8(0x4900 + i) = RamfRom[i];
    for (i = 0; i < (u16)(u32)RamcSize; ++i) R8(0x5920 + i) = RamcRom[i];      /* the code that runs in RAM */
    for (i = 0; i < (u16)(u32)RameSize; ++i) R8(0x4FB4 + i) = RameRom[i];
    for (i = 0; i < (u16)(u32)RamdSize; ++i) R8(0x6660 + i) = RamdRom[i];
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    son_init(Z80_MIX, sizeof(Z80_MIX)); R8(0x7F2C) = 0x2B; R8(0x7F2D) = 0x1D;
    R16(0xA2) = 0x8080;                                /* both converters at rest */
    { const u16 __far *p; p = AIRS + (NAD.entree ? 3 : 0); son_musique((const u8 __far *)(MUSIQUE + p[0]), p[1], p[2]); }
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(GLYPH); ++i) R8(0xA000 + FONT_BASE * 16 + i) = GLYPH[i];
    for (i = 0; i < 96; ++i) R8(0xA000 + SHIP_BASE * 16 + i) = SHIP[192 + i];
    for (i = 0; i < sizeof(MISC); ++i) R8(0xA000 + CROSS_BASE * 16 + i) = MISC[i];
    for (r = 0; r < 11; ++r)                           /* set 0 at rows 0..10, set 1 at 16..26 */
        for (c = 0; c < 20; ++c) {
            R16(0x9000 + (r * 32 + c) * 2) = (u16)(SETA + c * 11 + r);
            R16(0x9000 + ((r + 16) * 32 + c) * 2) = (u16)(SETB + c * 11 + r);
        }
    color3(0x8210, 0x666, 0xBBB, 0xFFF);               /* sight, own dot */
    color3(0x8218, 0x02B, 0x0AF, 0x5FF);               /* fire */
    for (i = 0; i < 4; ++i) { k = i < 2 ? i : i + 1; color3((u16)(0x8300 + k * 8), TABLEAU_PAL[i * 4 + 1], TB_TOLE, TABLEAU_PAL[i * 4 + 3]); }   /* plan 2 : tableau de bord */
    color3(0x8328, 0xCEF, TB_TOLE, 0xCEF);             /* le message */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (r = 0; r < 4; ++r) for (c = 0; c < 20; ++c) {  /* les cases de l'artiste : 0xFF = espace, 0x80.. = chiffres */
        k = TABLEAU[r * 20 + c]; d = (u16)(k & 255);
        R16(0x9800 + ((15 + r) * 32 + c) * 2) = (u16)((k & 0xFF00u) | (d >= 0x80 ? FONT_BASE : TB_BASE + d));
    }
    for (c = 0; c < 8; ++c) R16(0x9800 + (17 * 32 + 1 + c) * 2) = (u16)((MSG_BASE + c) | 0xA00u);
    color3(0x8290, PAL_FROIDE[1], PAL_FROIDE[2], PAL_FROIDE[3]); color3(0x8298, PAL_CHAUDE[1], PAL_CHAUDE[2], PAL_CHAUDE[3]);   /* plan 1 : bandeau */
    jauge(); jauge_pose();
    msgk = 0; bank_up = 2;                             /* message vide : 8 cases de tole */
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 0; R8(0x8005) = 0;     /* fenetre fermee : rien ne se voit avant la 1re image */
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = (u8)(0 - 32); R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {
        const u8 __far *src;
        src = (const u8 __far *)vox_draw;
        vox_size = (u16)((u32)vox_end - (u32)vox_draw);
        for (i = 0; i < vox_size; ++i) R8(KER + i) = src[i];
        ray_at = KER + ((u32)vox_ray - (u32)vox_draw); copy_at = KER + ((u32)vox_copy - (u32)vox_draw);
        mask_at = KER + ((u32)vox_mask - (u32)vox_draw);
        src = (const u8 __far *)ROWS_ROM;
        for (i = 0; i < (VIEW_H + 1) * STR; ++i) R8(ROWS + i) = src[i];
        for (i = 0; i < 160; ++i) ptop[i] = 0;
        for (i = 0; i <= VIEW_H; ++i) R16(0x4F00 + i * 2) = (u16)((u16)KER + (u16)((u32)vox_run - (u32)vox_draw) - i * 3);   /* where each line's store is */
        cam_done = -1;
    }
    rnd = NAD.graine; fade = 4; veil = 2; safe = 30;
    sprites_init(); monde();
    image(0, 0);
    copy(objb, 0xA000UL + DYN_BASE * 16UL, NOBJ * 32);
    shown_u = cu; shown_v = cv; shown_a = ang; shown_h = (u16)cam; shown_seg = made_seg; shown_stop = made_stop;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    /* Timer0: HBlank pin, TREG0 = 1 ; Timer1: Timer0's matches, TREG1 = 1. Level 0: DMA only. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = 6;      /* Timer2: 48 kHz / 6 = the DAC's clock */
    R8(0x20) = 0x87;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FF4 = (u32)line112;            /* INTTC1: end of DMA channel 1 */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x79) = 0x50;                                   /* INTTC1 level 5 */
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
#ifdef MESURE
    {
        extern volatile u16 me_faux, me_abri, me_lignes, me_fini;
        u16 u, v, h, o;
        for (v = 0; v < 256; ++v) for (u = 0; u < 256; ++u) {      /* au ras du sol : le calcul contre la teinte peinte */
            h = ground((u16)(u << 8), (u16)(v << 8));
            o = (s16)(plafond((u16)(u << 8), (u16)(v << 8)) - h) > SEUIL_OMBRE;
            if (o) ++me_abri;
            if (o != (((const u8 __far *)hmap)[0x10000UL + (u32)(u16)((v << 8) | u)] == OCTET_OMBRE)) ++me_faux;
        }
        h = 0; u = frame; while (frame == u) ;
        for (u = 0; u < 512; ++u) { v = now_line(); plafond((u16)(u * 771u), (u16)(u * 337u)); h = (u16)(h + now_line() - v); }
        me_lignes = h; h = 0;
        for (u = 0; u < 512; ++u) { v = now_line(); h = (u16)(h + now_line() - v); }
        me_lignes -= h; me_fini = 1;
        for (;;) ;
    }
#endif
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (ready) continue;
        if (fin && !fade_dir && sortie < 2) fade_dir = 1;
        if (fin && fade == 4) {
            i = frame; while ((u16)(frame - i) < 2) ;
            __asm(" db 0x06, 0x07"); R8(0x8004) = 0; R8(0x8005) = 0;
            NADIR_FIN(fin == 1 ? RES_GAGNE : fin == 2 ? RES_PERDU : RES_QUITTE);
        }
        t0 = R8(0x6F82) & 0x40; k = t0 && !optkey; optkey = t0;
        if (k && !over && !fin) { pause ^= 1; message(); }
        if (pause) {
            i = frame; while (frame == i) ;
            if ((R8(0x6F82) & 0x20) && !optkey) { pause = 0; fin = 3; }
            continue;
        }
        if (card) --card;
        t0 = now_line();
        image(R8(0x6F82), (u16)(front ^ 1));
        d = (u16)(now_line() - t0);
        cost = d; cost_draw = t_draw; if (d > cost_max && frame > 8) cost_max = d;
        if (veil) veil = 2;
        cost_acc += d; ++cost_n;
        ready = 1;
    }
}

static void __interrupt line112(void)                  /* plane 2: from the sky to the panel */
{
    u8 l;
    l = R8(0x8009);
    if (l < 100 || l >= 152) return;                   /* the dummy transfer of dma2_arm, in VBlank */
    R8(0x8034) = 0; tc_line = l; ++tc_n;
}

static void __interrupt vblank(void)
{
    u16 k;
    R8(0x6F) = 0x4E;
    ++frame;
    music();                                           /* the Z80's clock first */
    if (!pause) parts_copy();                          /* en pause, les poussieres se figent */
    if (frame > 2) {
        k = dma2_left0(); if (k > left_max) left_max = k;
        k = dma2_left1(); if (k > left_max) left_max = k;
    }
    k = (u16)((frame >> 3) & 7); k = (u16)(k * 152);
    if (fade_dir) { if (fade < 4 && (frame & (fin == 1 ? 15 : 3)) == 0) ++fade; }
    else if (fade && (frame & 3) == 0) --fade;
    if (fade == 4) { R32(0x6540) = (u32)NOIR; R32(0x6544) = (u32)NOIR; }
    else if (fade) { u16 q; q = (u16)(light * 6 + (fin == 1 ? 3 : 0) + fade - 1);          /* sortie : on s'enfonce dans la nuit froide */ R32(0x6540) = (u32)(FTER + q * 304u); R32(0x6544) = (u32)(FSKY + q * 152u); }
    else { R32(0x6540) = (u32)(TERDMA + light * 304u); R32(0x6544) = (u32)(SKYDMA + light * 1216u + k); }
    dma2_arm();
    if ((u16)(frame - last_flip) >= 2) {               /* locked: one image every 2 frames */
        if (ready) {
            front ^= 1;
            R8(0x8033) = (u8)(front ? 96 : 0 - 32);    /* the flip: one byte */
            jauge_pose();
            copy(oam, 0x8800UL, NSPR * 2); copy(opal, 0x8C00UL, NSPR / 2);
            for (k = 0; k < NOBJ; ++k) if (inf[(u16)(k << 3)]) copy(objb + (u16)(k << 5), 0xA000UL + DYN_BASE * 16UL + (u16)(k << 6), 32);
            shown_u = made_u; shown_v = made_v; shown_a = made_a; shown_h = made_h; shown_seg = made_seg; shown_stop = made_stop; shown_lseg = made_lseg; shown_land = made_land; ZP(7) = (u8)made_land; ++shown_n;
            last_flip = frame; ready = 0; ++images;
            if (veil == 2) { R8(0x8004) = 160; R8(0x8005) = 152; veil = 0; fade_dir = 0; } /* and the light comes back */
        } else if (frame > 8 && !veil && !pause && !(fin && fade == 4)) ++missed;     /* une image ratee qui SE VOIT */
    }
    R8(0x8034) = (u8)((shown_a >> 8) * 3 + 48 - CAP_SOLEIL * 3);             /* sky and far range turn with us */
    if (frame % 60 == 0) { images_s = images; images = 0; }
    {
        const u16 __far *p;
                  
        p = FPAL + (u16)(light * 40 + (fin == 1 ? 20 : 0) + fade * 4); R16(0x8286) = p[0];
        color3(0x8310, p[1], p[2], p[3]);
    }
    if (frame & 1) {                                   /* la tole rougit quand on perd un point ; le viseur vire au corail devant une paroi */
        u16 q; const u16 __far *p;
        q = hurt & 4 ? TB_TOLE_ALERTE : TB_TOLE;
        R16(0x8304) = q; R16(0x830C) = q; R16(0x831C) = q; R16(0x8324) = q; R16(0x832C) = q;
        if (msgk >= 8) q = 0xCEF;                      /* un mot incomplet reste couleur de tole */
        R16(0x832A) = q; R16(0x832E) = q;
        if (paroi) color3(0x8210, 0x24A, 0x46F, 0x46F); else color3(0x8210, 0x666, 0xBBB, 0xFFF);
        p = ETOILE_PAL + (u16)(light * 20 + fade * 4); color3(0x8330, p[frame & 64 ? 3 : 0], p[1], p[2]);        /* la couronne bat */
    }
    k = (u16)(((u16)shown_a >> 8) * 3u + 768u - CAP_SOLEIL * 3u) % 768u;
    if (last_flip == frame) ;                          /* celle-ci est deja pleine, et l'image suivante attend derriere */
    else if (bank != bank_up) {                        /* pas copy() : le programme principal s'en sert peut-etre */
        const u16 __far *p; volatile u16 *q;
        bank_up = bank; p = (const u16 __far *)(SHIP + bank_up * 96); q = (volatile u16 *)(0xA000 + SHIP_BASE * 16);
        for (k = 48; k; --k) *q++ = *p++;
    }
    else if (shown_n && (k < 128 || k > 640) != soleil_la) etoile(k < 128 || k > 640);
    else if (msgk < 8) {                                    /* not copy(): the main program may be using it */
        const u16 __far *p; volatile u16 *q;
        if (msgk == 0) { k = R16(0x832C); R16(0x832A) = k; R16(0x832E) = k; }
        do {                                           /* two letters */
            p = (const u16 __far *)(LETTRE + ((u16)msg[msgk] << 4)); q = (volatile u16 *)(0xA000 + (MSG_BASE + msgk) * 16);
            for (k = 0; k < 8; ++k) q[k] = p[k];
            ++msgk;
        } while (msgk & 1);
    }
    k = (u16)(frame & 15);
    if (last_flip == frame) ;                          /* la VBlank du changement d'image est deja pleine */
    else if (k < 2) num(17 * 32 + 12, dist_balise, 3);
    else if ((k & 14) == 6 && cost_n >= 16) { cost_avg = (u16)(cost_acc / cost_n); cost_acc = 0; cost_n = 0; }
    else if ((k & 6) == 2) jauge();
    else if ((k & 6) == 4) { const u16 __far *p; p = PLANEUR + (chaleur >> 2) * 4; color3(0x8200, p[1], p[2], p[3]); }
    k = R8(0x8009); k = (u16)(k >= 152 ? k - 152 : k + 47); if (frame > 8) { if (k > isr_max) isr_max = k; if (last_flip == frame && k > isr_flip) isr_flip = k; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9800 + (--cell) * 2) = (u16)((FONT_BASE + 1 + v % 10) | 0x800u); v /= 10; }
}
