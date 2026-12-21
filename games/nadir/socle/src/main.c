/* SOCLE de NADIR : enchaine les programmes de la cartouche. main() est relance a CHAQUE retour d'un
 * programme, RAM a 0 ; ce qui doit survivre est dans le bloc persistant NAD.
 * Cartouche : intro, titre, carte, briefing, sequence, compte rendu (ecrans.c). Reglage ecrit par outils/monter.py : 255 = cartouche, sinon ROM de test. */
#include "nadir.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
extern const u8 __far reglage[];
extern const u32 __far table[];
extern void lancer(void);
extern void intro(void);

volatile u16 frame;
u8 pad, avant, appui;

static void __interrupt vblank(void) { R8(0x6F) = 0x4E; ++frame; }

void image(void)
{
    u16 f;
    if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
    f = frame; while (frame == f) ;
    avant = pad; pad = R8(0x6F82); appui = (u8)(pad & ~avant);
}

static void texte(u16 x, u16 y, const char __far *s)
{
    volatile u16 *d;
    d = (volatile u16 *)(0x9000 + (y * 32 + x) * 2);
    while (*s) *d++ = (u8)*s++;
}

static void nombre(u16 x, u16 y, u16 v, u16 n)
{
    volatile u16 *d;
    d = (volatile u16 *)(0x9000 + (y * 32 + x + n) * 2);
    while (n--) { *--d = (u16)('0' + v % 10); v /= 10; }
}

/* police du BIOS, interruptions au debut d'une VBlank */
static void ecran(void)
{
    volatile u16 *d;
    if (reglage[0] == 255) { R32(0x6FCC) = (u32)vblank; goto pret; }             /* reprise : ecran noir, pas de police */
    for (d = (volatile u16 *)0x9000; d < (volatile u16 *)0xA000; ++d) *d = 0;   /* restes de l'intro */
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    __asm("ldb ra3, 3"); __asm("ldb rw3, 5"); __asm("swi 1");
    R16(0x8282) = 0xFC8; R16(0x8284) = 0xFC8; R16(0x8286) = 0xFC8;
    R16(0x83E0) = 0x200;
    R32(0x6FCC) = (u32)vblank;
pret:
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
}

/* neuve = 1 : sequence neuve (relais donne, coque pleine) ; 0 : reprise au dernier relais */
static void partir(u16 prog, u16 entree, u16 relais, u16 neuve)
{
    u16 i;
    if (table[prog] == 0) return;
    for (i = 0; i < 45; ++i) { image(); if (!pad) break; }            /* aucune touche tenue a l'entree ; mais pas plus de 0,75 s de noir */
    NAD.magie = 0x444E; NAD.version = NADIR_VERSION;
    NAD.graine = (u16)(NAD.graine * 25173u + frame + 13849u); if (NAD.graine == 0) NAD.graine = 1;
    if (neuve) {
        NAD.prog = (u8)prog; NAD.entree = (u8)entree; NAD.relais = (u8)relais;
        for (i = 0; i < 64; ++i) NAD.travail[i] = 0;
    }
    NAD.coque = 4; NAD.expo = 0; NAD.resultat = RES_RIEN;
    R32(0x6BF4) = table[prog];
    lancer();
}

static void test(void)                                 /* ROM de test d'une sequence seule */
{
    u16 r;
    ecran();
    NAD.test = 1;
    if (NAD.socle[0] == 0) { NAD.difficulte = 1; NAD.graine = 0x1D2B; partir(reglage[0], reglage[1], reglage[2], 1); }
    if (NAD.resultat == RES_PERDU) { ++NAD.continues; partir(NAD.prog, 0, 0, 0); }
    texte(2, 1, "NADIR ROM DE TEST");
    texte(2, 4, NAD.resultat == RES_GAGNE ? "GAGNE" : NAD.resultat == RES_QUITTE ? "QUITTE" : "RESULTAT ?");
    texte(2, 6, "COQUE"); nombre(12, 6, NAD.coque, 1);
    texte(2, 7, "EXPO"); nombre(12, 7, NAD.expo, 3);
    texte(2, 8, "MEMOIRES"); nombre(12, 8, NAD.memoires, 1);
    texte(2, 9, "CONTINUES"); nombre(12, 9, NAD.continues, 3);
    texte(2, 10, "TOUCHES"); nombre(12, 10, NAD.touches, 3);
    texte(2, 11, "SECONDES"); nombre(12, 11, (u16)(NAD.temps / 60), 4);
    r = NAD.relais;
    texte(2, 14, "RELAIS"); texte(2, 16, "A LANCER  HAUT BAS");
    for (;;) {
        nombre(12, 14, r, 1);
        image();
        if ((appui & 1) && r < 9) ++r;
        if ((appui & 2) && r) --r;
        if (appui & 0x10) partir(NAD.prog, NAD.entree, r, 1);
    }
}

/* ---- LA CARTOUCHE. NAD.socle[1] = mission (0 LES DENTS, 1 STATION VESTA, 2 LA MER DE VERRE, 3 VESPER, 4 L'HELIOSTAT) */
#include "sauve.h"
extern void ecrans_vblank(void);
extern void son_pret(void);
extern u16 titre(void);
extern u16 carte(u16 m);
extern void briefing(u16 m);
extern void compte_rendu(u16 m);
extern void fin(void);
extern void credits(void);
extern void rangs(void);
extern u16 rang(u16 m);
#define DERNIERE 4                                     /* derniere mission */
static const u8 __far PROGS[DERNIERE + 1] = { PROG_VOL, PROG_STATION, PROG_VERRE, PROG_VOL, PROG_HELIOSTAT };
static const u8 __far ENTREES[DERNIERE + 1] = { 0, 0, 0, 1, 0 };       /* le vol sert deux fois : LES DENTS, VESPER */
#define TROIS (MEM_DENTS | MEM_STATION | MEM_VESPER)

static void __interrupt vblank2(void) { ecrans_vblank(); R8(0x6F) = 0x4E; ++frame; }

static void mission(u16 m)
{
    NAD.socle[1] = (u8)m; NAD.temps = 0; NAD.expo_somme = 0; NAD.expo_n = 0; NAD.continues = 0; NAD.touches = 0;      /* le compte rendu est celui de la mission */
    if (carte(m) == 0) briefing(m);
    partir(PROGS[m], ENTREES[m], 0, 1);
}

static void cartouche(void)
{
    volatile u16 *d;
    u16 r, m;
    if (NAD.socle[0] == 0) {
        intro();
        NAD.difficulte = 1; NAD.graine = 0x1D2B;
        for (r = 0x8200; r < 0x83E2; r += 2) R16(r) = 0;                       /* restes de l'intro */
        for (d = (volatile u16 *)0x8800; d < (volatile u16 *)0x8900; ++d) *d = 0;
    }
    if (NAD.socle[0] && NAD.resultat == RES_PERDU) { ++NAD.continues; ecran(); partir(NAD.prog, NAD.entree, NAD.relais, 0); }      /* reprise au relais, sans rien montrer */
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F); R32(0x6FCC) = (u32)vblank2;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    sauve_lire();                                      /* la flash fait foi : relue a chaque retour (la RAM a ete effacee) */
    if (NAD.socle[0] == 0) { NAD.options = SAU.options; NAD.langue = SAU.langue; NAD.difficulte = SAU.difficulte; NAD.memoires = SAU.memoires; }
    m = NAD.socle[1];
    if (NAD.socle[0] && NAD.resultat == RES_GAGNE && !NAD.socle[8]) {   /* ecran noir, Z80 arrete : c'est le moment d'ecrire */
        r = (u16)(NAD.temps / 60 > 5999 ? 5999 : NAD.temps / 60);
        sauve_mission(m, rang(m), r); sauve_memoires((u16)(SAU.memoires | NAD.memoires)); sauve_options(NAD.options, NAD.langue, NAD.difficulte);
        if (m == DERNIERE) sauve_fin((NAD.memoires & TROIS) == TROIS ? SAUVE_FIN_B : SAUVE_FIN_A);
        NAD.socle[2] = (u8)sauve_ecrire();             /* pour les bancs */
    }
    son_pret();
    if (NAD.socle[0] && NAD.resultat == RES_GAGNE) {
        compte_rendu(m);
        if (m < DERNIERE) mission((u16)(m + 1));
        fin(); credits();
    }
    while ((r = titre()) == 99) rangs();
    /* 0 JOUER, sinon 1 + la mission choisie ; 99 : l'album des rangs */
    NAD.memoires = r ? SAU.memoires : 0;               /* nouvelle partie : les lettres sont a retrouver ; celles de la sauvegarde y restent */
    mission(r ? (u16)(r - 1) : 0);
}

void main(void)
{
    if (reglage[0] != 255) test();
    cartouche();
}
