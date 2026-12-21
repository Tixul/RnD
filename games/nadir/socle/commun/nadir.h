/* nadir.h - contrat entre le socle et les programmes de NADIR. SEUL ecrivain : le socle.
 * A inclure par tous les programmes. Le bloc persistant est AU-DESSUS de la pile (qui descend depuis 0x6B80) :
 * une pile trop profonde ne peut pas l'ecraser. Aucun programme n'efface ni n'ecrit la RAM a partir de 0x6B80,
 * sauf les champs ci-dessous, la page systeme du BIOS (0x6F82...) et ses vecteurs (0x6FB8..0x6FFF). */
#ifndef NADIR_H
#define NADIR_H

#define NADIR_PILE 0x6B80u              /* sommet de pile, pose par le socle AVANT l'entree du programme */

typedef struct {                        /* 128 octets, 0x6B80..0x6BFF ; tout est aligne naturellement */
    unsigned short magie;               /*  0 : 0x444E, pose par le socle */
    unsigned char version;              /*  2 : NADIR_VERSION */
    unsigned char prog;                 /*  3 : programme en cours (PROG_...) */
    unsigned char entree;               /*  4 : variante demandee (vol : 0 = LES DENTS, 1 = VESPER) */
    unsigned char relais;               /*  5 : 0 = debut, 1.. = dernier relais franchi : ecrit par la sequence */
    unsigned char resultat;             /*  6 : RES_... : ecrit par la sequence juste avant nadir_fin() */
    unsigned char coque;                /*  7 : 0..4 */
    unsigned char expo;                 /*  8 : 0..100 */
    unsigned char memoires;             /*  9 : bit 0 = DENTS, bit 1 = STATION, bit 2 = VESPER */
    unsigned char langue;               /* 10 : 0 = francais, 1 = anglais */
    unsigned char options;              /* 11 : bit 0 = musique coupee, bit 1 = bruitages coupes */
    unsigned long temps;                /* 12 : images jouees depuis le debut de la partie (pas en pause) */
    unsigned long expo_somme;           /* 16 : somme de expo, ajoutee une fois toutes les 64 images jouees */
    unsigned short expo_n;              /* 20 : nombre d'ajouts (moyenne = expo_somme / expo_n) */
    unsigned short continues;           /* 22 : tenu par le socle */
    unsigned long score;                /* 24 */
    unsigned short touches;             /* 28 : points de coque perdus en tout */
    unsigned short graine;              /* 30 : germe de hasard, jamais 0, change a chaque lancement */
    unsigned char difficulte;           /* 32 : 0 facile, 1 normal, 2 difficile */
    unsigned char test;                 /* 33 : 1 = ROM de test d'une sequence seule */
    unsigned char libre1[14];           /* 34 */
    unsigned char travail[64];          /* 48 : a la sequence : survit a sa reprise au relais (fusibles poses, portes) ;
                                                 mis a 0 par le socle au lancement d'une sequence NEUVE */
    unsigned char socle[16];            /* 112 : reserve au socle */
} NADIR_BLOC;

#define NADIR_VERSION 1u
#define NAD (*(volatile NADIR_BLOC *)0x6B80)

enum { PROG_STATION, PROG_VERRE, PROG_VOL, PROG_HELIOSTAT };          /* rang dans la table du socle */
enum { RES_RIEN, RES_GAGNE, RES_PERDU, RES_QUITTE };
#define MEM_DENTS 1u
#define MEM_STATION 2u
#define MEM_VESPER 4u

/* Rend la main au socle ; ne revient jamais. A appeler du programme principal, JAMAIS d'une interruption,
 * ecran deja noir. Le socle coupe lui-meme DMA, timers, Z80, puce son, et efface RAM et memoire video. */
extern void nadir_fin(void);
#define NADIR_FIN(res) do { NAD.resultat = (unsigned char)(res); nadir_fin(); } while (0)

#endif
