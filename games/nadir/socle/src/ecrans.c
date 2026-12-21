/* ECRANS du socle : titre et menu, cartes, briefings, comptes rendus. Dessins, police et musiques de l'artiste (art/, copies),
 * textes dans outils/textes.py. Tout se pose ecran noir, puis la lumiere monte ; une image de travail = une VBlank. */
#include "nadir.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
#include "textes.h"
#include "titre.h"
#include "titre_sprites.h"
#include "ecrans.h"
#include "ecrans2.h"
#include "ecrans3.h"
#include "fins.h"
#include "portrait.h"
#include "son.inc"
#include "sauve.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define PLAN1 ((volatile u16 *)0x9000)
#define PLAN2 ((volatile u16 *)0x9800)
#define DEVANT 0x1800u
#define TOUCHE_A 0x10
#define TOUCHE_B 0x20

typedef struct { const u16 __far *tuiles; u16 nt; const u16 __far *pal2; u16 np2; const u16 __far *pal1; u16 np1; const u16 __far *carte2; const u16 __far *carte1; } ECRAN;
static const ECRAN __far CR = { CR_TUILES, CR_NT, CR_PAL2, CR_NP2, CR_PAL1, CR_NP1, CR_CARTE2, CR_CARTE1 };
static const ECRAN __far TITRE = { TITRE_TUILES, TITRE_NT, TITRE_PAL2, 16, TITRE_PAL1, 16, TITRE_CARTE2, TITRE_CARTE1 };
/* une mission = une ligne : briefing, carte, textes, trajet ; ajouter la suivante ici, dans main.c (PROGS) et dans textes.py */
typedef struct { ECRAN bri; ECRAN car; const u8 __far *lieu1; const u8 __far *lieu2; u16 lieu_c; const u8 __far *pages; u16 npages;
                 const u8 __far *nom; u16 nom_c; const u8 __far *route; u16 route_n; u16 pas; u16 repere; } MISSION;      /* pas : 2^pas images par point ; repere : 0 vers le haut, 32 vers la droite */
#define ECR(p) { p##_TUILES, p##_NT, p##_PAL2, p##_NP2, p##_PAL1, p##_NP1, p##_CARTE2, p##_CARTE1 }
static const MISSION __far MIS[NMISSIONS] = {
    { ECR(BR1), ECR(DENTS), T_LIEU_1A, T_LIEU_1B, BR1_LIEU_1_C, T_PAGES_1, NPAGES_1, T_CARTE_1, DENTS_TITRE_C, DENTS_ROUTE, DENTS_ROUTE_N, 3, 0 },
    { ECR(BR2), ECR(VESTA), T_LIEU_2A, T_LIEU_2B, BR2_LIEU_1_C, T_PAGES_2, NPAGES_2, T_CARTE_2, VESTA_TITRE_C, VESTA_ROUTE, VESTA_ROUTE_N, 5, 32 },
    { ECR(BR3), ECR(VERRE), T_LIEU_3A, T_LIEU_3B, BR3_LIEU_1_C, T_PAGES_3, NPAGES_3, T_CARTE_3, VERRE_TITRE_C, VERRE_ROUTE, VERRE_ROUTE_N, 4, 0 },
    { ECR(BR4), ECR(VESPER), T_LIEU_4A, T_LIEU_4B, BR4_LIEU_1_C, T_PAGES_4, NPAGES_4, T_CARTE_4, VESPER_TITRE_C, VESPER_ROUTE, VESPER_ROUTE_N, 5, 32 },
    { ECR(BR5), ECR(HELIO), T_LIEU_5A, T_LIEU_5B, BR5_LIEU_1_C, T_PAGES_5, NPAGES_5, T_CARTE_5, HELIO_TITRE_C, HELIO_ROUTE, HELIO_ROUTE_N, 5, 0 } };
static const u8 __far MEMO[5] = { MEM_DENTS, MEM_STATION, 0, MEM_VESPER, 0 };      /* 0 : pas de lettre dans cette mission */

extern volatile u16 frame;
extern u8 pad, appui;
extern void image(void);

static u16 teinte[193], vraie[193];     /* couleurs voulues ; les memes attenuees : 0 sprites, 64 plan 1, 128 plan 2, 192 fond */
static volatile u8 teinte_due, une_fois;
u16 lum, police;                        /* 0 noir .. 8 ; 1re tuile de la police (index 0 = espace) */
static u16 spr[128];
static u8 sprc[64];

/* appele en tete de chaque VBlank par main.c */
void ecrans_vblank(void)
{
    u16 k, p;
    const u16 *s;
    volatile u16 *d;
    p = mus_pos; son_vblank();
    if (une_fois && mus_on && mus_pos < p) { son_stop(); une_fois = 0; }          /* un jingle ne boucle pas */
    s = spr; d = (volatile u16 *)0x8800;
    for (k = 128; k; --k) *d++ = *s++;
    s = (const u16 *)sprc; d = (volatile u16 *)0x8C00;
    for (k = 32; k; --k) *d++ = *s++;
    if (teinte_due) {
        teinte_due = 0; s = vraie; d = (volatile u16 *)0x8200;
        for (k = 192; k; --k) *d++ = *s++;
        R16(0x83E0) = *s;
    }
}

void son_lance(u16 k)                                  /* 0 titre, 1 courrier, 2 mission accomplie, 3 fin */
{
    une_fois = 0; mus_on = 0;
    if (NAD.options & 1) return;
    if (k == 0) son_musique(SONG_TITRE, sizeof(SONG_TITRE), SONG_TITRE_LOOP);
    else if (k == 1) son_musique(SONG_BRIEFING, sizeof(SONG_BRIEFING), SONG_BRIEFING_LOOP);
    else if (k == 3) son_musique(SONG_FIN, sizeof(SONG_FIN), SONG_FIN_LOOP);
    else { son_musique(SONG_J_ACCOMPLIE, sizeof(SONG_J_ACCOMPLIE), SONG_J_ACCOMPLIE_LOOP); une_fois = 1; }
}

static void bip(u16 id, u16 pr) { if (!(NAD.options & 2)) son_sfx(id, pr); }
void son_pret(void) { son_init(Z80_LECTEUR, sizeof(Z80_LECTEUR)); }

static void lumiere(u16 k)
{
    u16 i, c;
    lum = k;
    for (i = 0; i < 193; ++i) {
        c = teinte[i];
        vraie[i] = k == 8 ? c : (u16)((((c & 0xF0Fu) * k >> 3) & 0xF0Fu) | (((c & 0xF0u) * k >> 3) & 0xF0u));
    }
    teinte_due = 1;
}

static void monte(void) { u16 k; for (k = 1; k <= 8; ++k) { lumiere(k); image(); image(); } }
static void descend(void) { u16 k; for (k = 8; k; --k) { lumiere((u16)(k - 1)); image(); } image(); }

static void tuiles(u16 n, const u16 __far *s, u16 nb)
{
    volatile u16 *d;
    d = (volatile u16 *)(0xA000u + (n << 4));
    for (nb <<= 3; nb; --nb) *d++ = *s++;
}

static void couleurs(u16 a, const u16 __far *s, u16 palettes)
{
    for (palettes <<= 2; palettes; --palettes) teinte[a++] = *s++;
}

/* ecran noir -> decor en memoire video, palettes pretes, toujours noir */
static void poser(const ECRAN __far *e, u16 avec_police)
{
    u16 k, r, c;
    volatile u16 *d;
    for (k = 0; k < 193; ++k) teinte[k] = 0;
    for (k = 0; k < 128; ++k) spr[k] = 0;
    lumiere(0); image(); image();
    for (d = PLAN1; d < (volatile u16 *)0xA000; ++d) *d = 0;
    tuiles(1, e->tuiles, e->nt); police = (u16)(e->nt + 1);
    couleurs(128, e->pal2, e->np2); couleurs(64, e->pal1, e->np1); teinte[192] = EC_FOND;
    for (r = 0; r < 19; ++r) for (c = 0; c < 20; ++c) { PLAN2[(r << 5) + c] = e->carte2[r * 20 + c]; PLAN1[(r << 5) + c] = e->carte1[r * 20 + c]; }
    if (avec_police) { tuiles(police, POLICE_TUILES, POLICE_NT); couleurs(64 + 44, TX_PALETTES, 5); }
}

/* un caractere latin-1 ; serre 1 : lignes collees, accent dans la meme case ; 2 : l'accent est deja dans le decor */
static void lettre(u16 r, u16 c, u8 q, u16 pal, u16 serre)
{
    u16 a, b;
    volatile u16 *d;
    q -= 32; a = serre ? 0 : POLICE_ACCENT[q]; b = a || (serre == 2 && POLICE_ACCENT[q]) ? POLICE_BASE[q] : POLICE_INDEX[q];
    pal = (u16)((pal + 11) << 9); d = PLAN1 + (r << 5) + c;
    *d = b ? (u16)((police + b) | pal) : 0;
    if (!serre) d[-32] = a ? (u16)((police + a) | pal) : 0;
}

static void ecrit(u16 r, u16 c, const u8 __far *s, u16 pal, u16 serre) { while (*s) lettre(r, c++, *s++, pal, serre); }

static void chiffres(u16 r, u16 c, u16 v, u16 n, u16 zeros)
{
    u16 k;
    for (k = n; k; --k) { lettre(r, (u16)(c + k - 1), (u8)(v || zeros || k == n ? '0' + v % 10 : ' '), TX_VALEUR, 0); v /= 10; }
}

static void attend(u16 n) { while (n--) { image(); if (appui & (TOUCHE_A | TOUCHE_B)) return; } }

/* ---- titre et menu : rend 0 JOUER, sinon 1 + la mission choisie. Le menu tient dans les 64 sprites avec le decor anime : 2 pages.
 * MISSION ne propose que les missions ouvertes ; OPTION sur cette ligne les ouvre toutes, pour cette fois (essais), sans rien sauver. */
#define MES_RANGS 99
static void garde_options(void)                        /* le Z80 s'arrete le temps d'ecrire en flash ; la musique repart */
{
    sauve_options(NAD.options, NAD.langue, NAD.difficulte);
    mus_on = 0; sfx_on = 0; image(); *(volatile u16 *)0xB8 = 0xAAAA;
    NAD.socle[2] = (u8)sauve_ecrire();
    son_pret(); son_lance(0);
}
#define T_LET (TITRE_NT + 1)
#define T_MAR (T_LET + 8)
#define T_ETO (T_MAR + 2)
#define T_VOI (T_ETO + 2)
#define T_MEN (T_VOI + 3)
static const u8 __far APPUYEZ[13] = { 0, 1, 1, 2, 3, 4, 5, 255, 6, 2, 7, 255, 0 };
static const u8 __far *const __far NIVEAU[3] = { M_FACILE, M_NORMAL, M_DIFFICILE };
static const u8 __far *const __far NOMS[NMISSIONS] = { M_DENTS, M_VESTA, M_VERRE, M_VESPER, M_HELIO };

static u16 *mot(u16 *o, u8 *p, const u8 __far *s, u16 x, u16 y, u8 pal)     /* un mot du menu, en sprites */
{
    for (; *s != 255; ++s, x += 8) {
        if (*s > 128) { *o++ = (u16)((T_MEN - 1 + (*s & 127)) | DEVANT); *o++ = (u16)(x | ((y - 8) << 8)); sprc[(u16)(o - spr) / 2 - 1] = pal; ++s; }      /* un accent, au-dessus de la lettre qui suit */
        if (*s) { *o++ = (u16)((T_MEN - 1 + *s) | DEVANT); *o++ = (u16)(x | (y << 8)); sprc[(u16)(o - spr) / 2 - 1] = pal; }
    }
    return o;
}

u16 titre(void)
{
    u16 t, k, e, u, a, b, menu, n, x, y, choix, ouvertes;
    u16 *o;
    const u16 __far *q;
    poser(&TITRE, 0);
    tuiles(T_LET, TITRE_LETTRES, 8); tuiles(T_MAR, TITRE_MARTINET, 2); tuiles(T_ETO, TITRE_ETOILE, 2); tuiles(T_VOI, TITRE_VOILE, 3);
    for (k = 0; k < MENU_NT; ++k) tuiles((u16)(T_MEN + k), POLICE_OMBRE + ((u16)MENU_CAR[k] << 3), 1);
    couleurs(0, TITRE_PAL_TEXTE, 1); couleurs(4, TITRE_PAL_MARTINET, 1); couleurs(8, TITRE_PAL_ETOILE_VIVE, 1); couleurs(12, TITRE_PAL_ETOILE_FAIBLE, 1);
    couleurs(16, TITRE_PAL_VOILE, 1); couleurs(20, TX_PALETTES + TX_VALEUR * 4, 1); couleurs(24, TX_PALETTES + TX_TEXTE * 4, 1);
    e = 0; menu = NAD.socle[3]; NAD.socle[3] = 0; n = (u16)(menu ? 2 : 0); ouvertes = SAU.ouvertes; for (choix = NMISSIONS - 1; choix && !((ouvertes >> choix) & 1); --choix) ;
    son_lance(0);
    for (t = 0;; ++t) {
        if (t < 16) lumiere((u16)((t >> 1) + 1));
        image();
        if (t && t % 360 == 0 && e < TITRE_ETATS - 1) {                        /* l'or descend */
            q = TITRE_OR + TITRE_OR_DEBUT[e] * 3;
            for (k = TITRE_OR_DEBUT[e]; k < TITRE_OR_DEBUT[e + 1]; ++k) { a = *q++; a = (u16)(((a >> 8) << 5) + (a & 255)); PLAN2[a] = *q++; PLAN1[a] = *q++; }
            ++e;
        }
        o = spr;
        x = (u16)(73 + (s16)((SINUS[(u8)((u32)t * 55u >> 8)] * 9 + 64) >> 7)); y = (u16)(106 + (s16)((SINUS[(u8)((u32)t * 149u >> 8)] * 2 + 64) >> 7));
        *o++ = T_MAR | DEVANT; *o++ = (u16)(x | (y << 8)); *o++ = (T_MAR + 1) | DEVANT; *o++ = (u16)((x + 8) | (y << 8)); sprc[0] = 1; sprc[1] = 1;
        for (k = 0; k < 15; ++k) {
            u = (u16)((t + k * 47) % 240 < 24);
            *o++ = (u16)((T_ETO + u) | DEVANT); *o++ = (u16)(((TITRE_ETOILES_XY[k * 2] - 3) & 255) | ((TITRE_ETOILES_XY[k * 2 + 1] - 3) << 8)); sprc[2 + k] = (u8)(u || k % 3 == 0 ? 2 : 3);
        }
        for (k = 0; k < 3; ++k) {
            q = TITRE_VOILES + k * 4; a = q[1]; b = (u16)((q[2] - a) * 2); u = (u16)((t / q[3] + k * 17) % b); if (u > b - u) u = (u16)(b - u);
            for (x = 0; x < 3; ++x) { *o++ = (u16)(menu ? 0 : (T_VOI + x) | DEVANT); *o++ = (u16)((a + u + x * 8) | (q[0] << 8)); sprc[17 + k * 3 + x] = 4; }
        }
        if (menu == 0) {
            if ((t & 63) < 44) for (k = 0; k < 13; ++k) if (APPUYEZ[k] != 255) { *o++ = (u16)((T_LET + APPUYEZ[k]) | DEVANT); *o++ = (u16)((28 + k * 8) | (137 << 8)); sprc[(u16)(o - spr) / 2 - 1] = 0; }
            if (appui & (TOUCHE_A | 0x40)) { menu = 1; n = 0; bip(1, 1); }
        } else {
            if (menu == 1) {
                o = mot(o, sprc, M_JOUER, 20, 116, (u8)(n == 0 ? 5 : 6));
                o = mot(o, sprc, M_MISSION, 20, 126, (u8)(n == 1 ? 5 : 6)); o = mot(o, sprc, NOMS[choix], 84, 126, (u8)(n == 1 ? 5 : 6));
                o = mot(o, sprc, M_RANGS, 20, 136, (u8)(n == 2 ? 5 : 6)); y = 3;
                o = mot(o, sprc, M_OPTIONS, 84, 136, (u8)(n == 3 ? 5 : 6));
            } else {
                y = 2;
                o = mot(o, sprc, M_NIVEAU, 20, 116, (u8)(n == 0 ? 5 : 6)); o = mot(o, sprc, NIVEAU[NAD.difficulte > 2 ? 1 : NAD.difficulte], 84, 116, (u8)(n == 0 ? 5 : 6));
                o = mot(o, sprc, M_MUSIQUE, 20, 126, (u8)(n == 1 ? 5 : 6)); o = mot(o, sprc, NAD.options & 1 ? M_NON : M_OUI, 100, 126, (u8)(n == 1 ? 5 : 6));
                o = mot(o, sprc, M_SONS, 20, 136, (u8)(n == 2 ? 5 : 6)); o = mot(o, sprc, NAD.options & 2 ? M_NON : M_OUI, 100, 136, (u8)(n == 2 ? 5 : 6));
            }
            x = (u16)(menu == 1 && n == 3 ? 74 : 10);
            *o++ = (T_MEN + MENU_NT - 1) | DEVANT; *o++ = (u16)((x + ((t & 31) < 16 ? 0 : 1)) | ((116 + (menu == 1 && n == 3 ? 2 : n) * 10) << 8)); sprc[(u16)(o - spr) / 2 - 1] = 5;
            if ((appui & 1) && n) { --n; bip(0, 0); }
            if ((appui & 2) && n < y) { ++n; bip(0, 0); }
            if (menu == 1) {
                if (appui & TOUCHE_B) menu = 0;
                if (n == 2 && (appui & 8)) { n = 3; bip(0, 0); } else if (n == 3 && (appui & 4)) { n = 2; bip(0, 0); }
                if (n == 1 && (appui & 0x40)) { ouvertes = 0xFF; bip(1, 1); }
                if (n == 1 && (appui & 12)) {
                    do choix = (u16)(appui & 8 ? (choix + 1 >= NMISSIONS ? 0 : choix + 1) : (choix ? choix - 1 : NMISSIONS - 1)); while (!((ouvertes >> choix) & 1));
                    bip(0, 0);
                }
                if (appui & TOUCHE_A) {
                    bip(1, 1);
                    if (n == 3) { menu = 2; n = 0; }
                    else {
                        if (lum < 8) lumiere(8); image(); descend();
                        NAD.socle[8] = (u8)(n == 1 && !sauve_ouverte(choix));       /* mission ouverte par OPTION : cette suite de missions ne sauvera rien */
                        if (n < 2) return (u16)(n ? choix + 1 : 0);
                        NAD.socle[3] = 1; return MES_RANGS;             /* main.c montre l'album, puis revient ici, menu ouvert */
                    }
                }
            } else {
                if (appui & (TOUCHE_A | 12)) {
                    if (n == 0) NAD.difficulte = (u8)(appui & 4 ? (NAD.difficulte ? NAD.difficulte - 1 : 2) : (NAD.difficulte >= 2 ? 0 : NAD.difficulte + 1));
                    else if (n == 1) { NAD.options ^= 1; if (NAD.options & 1) son_stop(); else son_lance(0); }
                    else NAD.options ^= 2;
                    bip(0, 0);
                }
                if (appui & TOUCHE_B) { menu = 1; n = 3; garde_options(); }
            }
        }
        while (o < spr + 128) { *o++ = 0; *o++ = 0; }
    }
}

/* ---- carte de la mission m : le Martinet suit la route. Rend 1 si B (passer aussi le briefing) */
u16 carte(u16 m)
{
    u16 t, k, n, x, y, f;
    const u8 __far *q;
    poser(&MIS[m].car, 1);
    ecrit(DENTS_TITRE_R, MIS[m].nom_c, MIS[m].nom, TX_TITRE, (u16)(m == 4 ? 2 : 1));
    k = (u16)(police + POLICE_NT); tuiles(k, REPERE_TUILES + MIS[m].repere, 4); couleurs(0, REPERE_PAL, 1); for (x = 0; x < 4; ++x) sprc[x] = 0;      /* vu de dessus, ou tourne vers la droite */
    q = MIS[m].route; n = MIS[m].route_n; f = MIS[m].pas;
    son_lance(1);
    for (t = 0;; ++t) {
        x = (u16)(t >> f); if (x >= n - 1) { x = (u16)(n - 1); if (t > (u16)((n - 1) << f) + 40) t = 0; }
        y = (u16)(x < n - 1 ? t & ((1u << f) - 1) : 0);
        spr[1] = (u16)((u16)(q[x * 2] + (s16)((s16)(y ? (s16)q[x * 2 + 2] - (s16)q[x * 2] : 0) * (s16)y) / (s16)(1 << f)) - 8);
        spr[1] = (u16)((spr[1] & 255) | ((u16)(q[x * 2 + 1] + (s16)((s16)(y ? (s16)q[x * 2 + 3] - (s16)q[x * 2 + 1] : 0) * (s16)y) / (s16)(1 << f) - 8) << 8));
        spr[3] = (u16)((spr[1] & 0xFF00u) | ((spr[1] + 8) & 255)); spr[5] = (u16)(spr[1] + 0x800u); spr[7] = (u16)(spr[3] + 0x800u);
        for (x = 0; x < 4; ++x) spr[x << 1] = (u16)((k + x) | DEVANT);
        if ((t & 63) < 44) ecrit(DENTS_INVITE_R, DENTS_INVITE_C, T_PARTIR, TX_VALEUR, 1);
        else for (x = 0; x < DENTS_INVITE_N; ++x) lettre(DENTS_INVITE_R, (u16)(DENTS_INVITE_C + x), 32, 0, 1);
        if (lum < 8 && (frame & 1)) lumiere((u16)(lum + 1));
        image();
        if (lum == 8 && (appui & (TOUCHE_A | TOUCHE_B))) { x = appui & TOUCHE_B; bip(1, 1); descend(); return x; }
    }
}

/* ---- briefing : Nour parle. A avance, B passe tout */
static void nour(const u16 __far *a, const u16 __far *b)
{
    u16 r, c, v;
    for (r = 2; r < 10; ++r) for (c = 1; c < 9; ++c) {
        v = *a++; PLAN2[(r << 5) + c] = v ? (u16)(v + police + POLICE_NT - 1 + (12u << 9)) : 0;
        v = *b++; PLAN1[(r << 5) + c] = v ? (u16)(v + police + POLICE_NT - 1 + (7u << 9)) : 0;
    }
}

void briefing(u16 m)
{
    u16 p, l, c, t, vite, np;
    const u8 __far *s;
    poser(&MIS[m].bri, 1);
    tuiles((u16)(police + POLICE_NT), NOUR_TUILES, NOUR_NT); couleurs(128 + 48, NOUR_PAL2, 4); couleurs(64 + 28, NOUR_PAL1, 4);
    nour(NOUR_NEUTRE2, NOUR_NEUTRE1);
    ecrit(BR1_LIEU_1_R, MIS[m].lieu_c, MIS[m].lieu1, TX_TITRE, 1); ecrit(BR1_LIEU_2_R, MIS[m].lieu_c, MIS[m].lieu2, TX_VALEUR, (u16)(m == 4 ? 0 : 1));
    monte();
    s = MIS[m].pages; np = MIS[m].npages;
    for (p = 0; p < np; ++p) {
        for (l = 0; l < 4; ++l) for (c = 0; c < 16; ++c) lettre((u16)(11 + l * 2), (u16)(2 + c), 32, 0, 0);
        lettre(17, 18, 32, 0, 1);
        attend(8); vite = 0; t = 0;
        for (l = 0; l < 4; ++l, ++s) for (c = 0; c < 16; ++c, ++s) {
            lettre((u16)(11 + l * 2), (u16)(2 + c), *s, TX_TEXTE, 0);
            if (vite || *s == ' ') continue;
            for (np = np; ; ) {                        /* 2 images par lettre ; la bouche change toutes les 5 images */
                image(); ++t;
                if (t % 5 == 0) { if ((t / 5) & 1) nour(NOUR_PARLE2, NOUR_PARLE1); else nour(NOUR_NEUTRE2, NOUR_NEUTRE1); }
                if (appui & TOUCHE_B) goto fini;
                if (appui & TOUCHE_A) vite = 1;
                if (vite || !(t & 1)) break;
            }
        }
        nour(NOUR_NEUTRE2, NOUR_NEUTRE1);              /* elle se tait des que le texte s'arrete */
        for (t = 0;; ++t) {
            lettre(17, 18, (u8)((t & 31) < 20 ? '>' : ' '), TX_VALEUR, 1);
            image();
            c = (u16)(t % 210); if (c == 120) nour(NOUR_CLIN2, NOUR_CLIN1); else if (c == 127) nour(NOUR_NEUTRE2, NOUR_NEUTRE1);
            if (appui & TOUCHE_B) goto fini;
            if (appui & TOUCHE_A) { bip(0, 0); break; }
        }
        nour(NOUR_NEUTRE2, NOUR_NEUTRE1);
    }
fini:
    descend();
}

/* ---- la fin : l'arche decolle, puis Nour reste (A) ou part (B : les trois memoires). A acheve le texte, puis passe */
static const ECRAN __far FINS[3] = { { FIN_TUILES, FIN_NT, FIN_PAL2, FIN_NP2, FIN_PAL1, FIN_NP1, FIN_CARTE2, FIN_CARTE1 },
                                     { FINAB_TUILES, FINAB_NT, FINAB_PAL2, FINAB_NP2, FINAB_PAL1, FINAB_NP1, FINA_CARTE2, FINA_CARTE1 },
                                     { FINAB_TUILES, FINAB_NT, FINAB_PAL2, FINAB_NP2, FINAB_PAL1, FINAB_NP1, FINB_CARTE2, FINB_CARTE1 } };
static void page_fin(u16 k)
{
    u16 l, c, r, vite;
    const u8 __far *s;
    poser(&FINS[k], 1); monte();
    s = k == 0 ? T_FIN : k == 1 ? T_FINA : T_FINB; r = k ? FINA_LIGNE_1_R : FIN_LIGNE_1_R; vite = 0;
    for (l = 0; l < 60; ++l) image();                  /* d'abord l'image, seule */
    for (l = 0; l < 4; ++l, ++s) for (c = 0; c < 16; ++c, ++s) {
        if (*s == ' ') continue;
        lettre((u16)(r + l * 2), (u16)(2 + c), *s, TX_TEXTE, 0);
        if (!vite) { image(); if (appui & TOUCHE_A) vite = 1; } if (!vite) { image(); if (appui & TOUCHE_A) vite = 1; } if (!vite) image();
    }
    do image(); while (!(appui & TOUCHE_A));
    descend();
}

void fin(void)
{
    son_lance(3); page_fin(0);
    page_fin((u16)((NAD.memoires & (MEM_DENTS | MEM_STATION | MEM_VESPER)) == (MEM_DENTS | MEM_STATION | MEM_VESPER) ? 2 : 1));
}

/* ---- les credits : papier a en-tete, une page a la fois ; A avance, B passe tout */
static const ECRAN __far PAPIER = ECR(CREDITS);
void credits(void)
{
    u16 p, l, t;
    const u8 __far *q;
    for (p = 0; p < NCREDITS; ++p) {
        poser(&PAPIER, 1);
        q = T_CREDITS + p * (6 * 17); ecrit(CREDITS_TITRE_R, CREDITS_TITRE_C, q, TX_TITRE, 0);
        for (l = 0; l < 5; ++l) { q += 17; ecrit((u16)(CREDITS_LIGNE_1_R + l * 2), CREDITS_LIGNE_1_C, q, (u16)(p == 0 && (l == 1 || l == 4) ? TX_VALEUR : TX_TEXTE), 0); }
        monte();
        for (t = 0; !(appui & (TOUCHE_A | TOUCHE_B)); ++t) { if (p < NCREDITS - 1) lettre(17, 18, (u8)((t & 31) < 20 ? '>' : ' '), TX_VALEUR, 1); image(); }
        l = appui & TOUCHE_B; bip(0, 0); descend();
        if (l) return;
    }
}

/* ---- mes rangs : un timbre par mission finie, le meilleur rang et le meilleur temps de la sauvegarde. B rend au titre */
static const ECRAN __far ALBUM = { RANGS_TUILES, RANGS_NT, RANGS_PAL2, RANGS_NP2, RANGS_PAL1, RANGS_NP1, RANGS_VIDE_CARTE2, RANGS_VIDE_CARTE1 };
static const u8 __far LETTRES[5] = { 'S', 'A', 'B', 'C', 'D' };
void rangs(void)
{
    u16 m, r, c, x, y, s;
    poser(&ALBUM, 1);
    ecrit(RANGS_TITRE_R, RANGS_TITRE_C, T_RANGS, TX_TITRE, 1); ecrit(RANGS_INVITE_R, RANGS_INVITE_C, T_RETOUR, TX_VALEUR, 1);
    for (m = 0; m < NMISSIONS; ++m) {
        if (SAU.rang[m] > 4) continue;
        x = RANGS_BLOC[m * 2]; y = RANGS_BLOC[m * 2 + 1]; s = sauve_temps(m);
        for (r = y; r < y + 6; ++r) for (c = x; c < x + 6; ++c) { PLAN2[(r << 5) + c] = RANGS_CARTE2[r * 20 + c]; PLAN1[(r << 5) + c] = RANGS_CARTE1[r * 20 + c]; }
        r = (u16)(m < 3 ? RANGS_RANG_1_R : RANGS_RANG_4_R); c = (u16)(m < 3 ? RANGS_RANG_1_C + m * 6 : RANGS_RANG_4_C + (m - 3) * 6);
        lettre(r, c, LETTRES[SAU.rang[m]], TX_TITRE, 1);
        r += 2; c -= 4;
        for (y = 0; y < 5; ++y) lettre(r, (u16)(c + y), (u8)(y == 2 ? ':' : '0' + (y == 0 ? s / 600 : y == 1 ? s / 60 % 10 : y == 3 ? s % 60 / 10 : s % 10)), TX_VALEUR, 1);      /* serre : le timbre est juste au-dessus */
    }
    monte();
    do image(); while (!(appui & TOUCHE_B));
    bip(1, 1); descend();
}

/* ---- compte rendu de la mission m. Le rang : 100, moins les coques perdues, les reprises, l'exposition moyenne et le retard */
static const u16 __far TEMPS_VISE[5] = { 160, 300, 165, 130, 150 };   /* LA table des temps de reference, en secondes : Dents, Vesta, verre, Vesper, Heliostat */
static const u8 __far SEUILS[4] = { 95, 80, 60, 40 };  /* S A B C, sinon D */
u16 rang(u16 m)
{
    s16 p;
    u16 k, e, s;
    s = (u16)(NAD.temps / 60); e = NAD.expo_n ? (u16)(NAD.expo_somme / NAD.expo_n) : 0;
    k = (u16)(NAD.touches * 8 + NAD.continues * 6); p = (s16)(100 - (k > 90 ? 90 : k));
    if (e > 25) p -= (s16)((e - 25) >> 1);
    if (s > TEMPS_VISE[m]) { k = (u16)((s - TEMPS_VISE[m]) >> 3); p -= (s16)(k > 20 ? 20 : k); }
    for (k = 0; k < 4 && p < (s16)SEUILS[k]; ++k) ;
    return k;
}

/* le timbre de la mission, oblitere, a la place de celui du decor */
static void timbre(u16 m, u16 t)
{
    u16 r, c, v;
    const u16 __far *a; const u16 __far *b;
    tuiles(t, CRT_TUILES, CRT_NT); couleurs(128 + CR_NP2 * 4, CRT_PAL2, CRT_NP2); couleurs(64 + CR_NP1 * 4, CRT_PAL1, CRT_NP1);
    a = CRT_CARTE2 + m * (CRT_L * CRT_H); b = CRT_CARTE1 + m * (CRT_L * CRT_H);
    for (r = CRT_R; r < CRT_R + CRT_H; ++r) for (c = CRT_C; c < CRT_C + CRT_L; ++c) {
        v = *a++; PLAN2[(r << 5) + c] = v ? (u16)(v + t - 1 + ((u16)CR_NP2 << 9)) : 0;
        v = *b++; PLAN1[(r << 5) + c] = v ? (u16)(v + t - 1 + ((u16)CR_NP1 << 9)) : 0;
    }
}

void compte_rendu(u16 m)
{
    u16 k, r, c, s, e;
    poser(&CR, 1);
    r = (u16)(police + POLICE_NT); tuiles(r, RANG_TUILES + rang(m) * 72, 9); tuiles((u16)(r + 9), COQUE_TUILES, 2);
    timbre(m, (u16)(r + 11));
    ecrit(CR_TITRE_R, CR_TITRE_C, T_CR, TX_TITRE, 0); ecrit(CR_RESULTAT_R, CR_RESULTAT_C, T_ACCOMPLIE, TX_VALEUR, 0);
    ecrit(CR_L_COQUE_R, CR_L_COQUE_C, T_COQUE, TX_TEXTE, 0); ecrit(CR_L_TEMPS_R, CR_L_TEMPS_C, T_TEMPS, TX_TEXTE, 0); ecrit(CR_L_MEMOIRES_R, CR_L_MEMOIRES_C, T_MEMOIRE, TX_TEXTE, 0);
    ecrit(CR_L_CONTINUES_R, CR_L_CONTINUES_C, T_CONTINUES, TX_TEXTE, 0); ecrit(CR_L_EXPOSITION_R, CR_L_EXPOSITION_C, T_EXPOSITION, TX_TEXTE, 0); ecrit(CR_L_COQUES_PERDUES_R, CR_L_COQUES_PERDUES_C, T_PERDUES, TX_TEXTE, 0);
    son_lance(2); monte();
    s = (u16)(NAD.temps / 60); if (s > 5999) s = 5999; e = NAD.expo_n ? (u16)(NAD.expo_somme / NAD.expo_n) : 0;
    attend(12);
    for (k = 0; k < 4; ++k) PLAN1[(CR_COQUE_R << 5) + CR_COQUE_C + k] = (u16)((r + (k < NAD.coque ? 9 : 10)) | ((u16)(11 + TX_COQUE) << 9));
    attend(12); chiffres(CR_TEMPS_R, CR_TEMPS_C, (u16)(s / 60), 2, 1); lettre(CR_TEMPS_R, CR_TEMPS_C + 2, ':', TX_VALEUR, 0); chiffres(CR_TEMPS_R, CR_TEMPS_C + 3, (u16)(s % 60), 2, 1);
    attend(12);
    if (MEMO[m] == 0) ecrit(CR_MEMOIRES_R, CR_MEMOIRES_C, T_SANS, TX_VALEUR, 0);
    else { lettre(CR_MEMOIRES_R, CR_MEMOIRES_C, (u8)(NAD.memoires & MEMO[m] ? '1' : '0'), TX_VALEUR, 0); lettre(CR_MEMOIRES_R, CR_MEMOIRES_C + 1, '/', TX_VALEUR, 0); lettre(CR_MEMOIRES_R, CR_MEMOIRES_C + 2, '1', TX_VALEUR, 0); }
    attend(12); chiffres(CR_CONTINUES_R, CR_CONTINUES_C, NAD.continues > 9 ? 9 : NAD.continues, 1, 1);
    attend(12); chiffres(CR_EXPOSITION_R, CR_EXPOSITION_C, e, 3, 0); lettre(CR_EXPOSITION_R, CR_EXPOSITION_C + 3, '%', TX_VALEUR, 0);
    attend(12); chiffres(CR_COQUES_PERDUES_R, CR_COQUES_PERDUES_C, NAD.touches > 9 ? 9 : NAD.touches, 1, 1);
    attend(24);
    for (k = 0; k < 3; ++k) for (c = 0; c < 3; ++c) PLAN1[((9 + k) << 5) + 15 + c] = (u16)((r + k * 3 + c) | ((u16)(11 + TX_TITRE) << 9));
    do image(); while (!(appui & TOUCHE_A));
    bip(1, 1); descend();
}
