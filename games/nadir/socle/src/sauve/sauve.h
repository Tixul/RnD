/* sauve.h - la sauvegarde de NADIR (blocs flash 32 et 33).
 * Compiler avec -DNGP_ENABLE_FLASH_SAVE=1 -DSAVE_SIZE=512 -DNGP_FAR=__far et lier sauve.c et ngpc_flash_asm.asm (sauve.c inclut ngpc_flash.c). */
#ifndef SAUVE_H
#define SAUVE_H
#define SAUVE_VERSION 1u
#define SAUVE_MISSIONS 8u               /* places prevues ; le jeu en a 5 */
#define SAUVE_JAMAIS 255u               /* rang : mission jamais finie */
#define SAUVE_FIN_A 1u
#define SAUVE_FIN_B 2u
typedef struct {
    unsigned char magie[4];             /*  0 */
    unsigned char version;              /*  4 */
    unsigned char ouvertes;             /*  5 : un bit par mission */
    unsigned char memoires;             /*  6 : MEM_DENTS, MEM_STATION, MEM_VESPER */
    unsigned char fins;                 /*  7 */
    unsigned char options;              /*  8 : comme NAD.options */
    unsigned char langue;               /*  9 */
    unsigned char difficulte;           /* 10 */
    unsigned char libre;                /* 11 */
    unsigned char rang[8];              /* 12 : 0 = S, 1 = A, 2 = B, 3 = C, 4 = D, 255 = jamais finie */
    unsigned char temps[16];            /* 20 : secondes, poids faible d'abord ; lire par sauve_temps() */
    unsigned char reserve[468];         /* 36 : a 0 */
    unsigned char journal[8];           /* 504 : au pilote */
} SAUVEGARDE;
extern SAUVEGARDE SAU;                  /* copie en RAM : lire librement, changer par les fonctions ci-dessous */

enum { SAUVE_RIEN,                      /* rien n'avait change : rien d'ecrit */
       SAUVE_OK,                        /* ecrit et relu identique */
       SAUVE_ECHEC,                     /* deux essais rates : l'ancienne sauvegarde reste, reessayer plus tard */
       SAUVE_REFUS,                     /* taille de cartouche inconnue ou autre que 2 Mio */
       SAUVE_OCCUPE };                  /* Z80 en marche ou DMA arme : corriger l'appelant */

/* Lit la derniere sauvegarde valable, sinon valeurs neuves. N'ecrit jamais en flash. A appeler a chaque retour dans le
 * socle (la RAM y est remise a 0). Rend 1 si une sauvegarde a ete trouvee. */
extern unsigned short sauve_lire(void);
/* Mission m finie : garde le meilleur rang et le meilleur temps (chacun de son cote), ouvre la mission suivante. */
extern void sauve_mission(unsigned short m, unsigned short rang, unsigned short secondes);
extern void sauve_memoires(unsigned short bits);        /* remplace les trois bits */
extern void sauve_fin(unsigned short bit);              /* ajoute SAUVE_FIN_A ou SAUVE_FIN_B */
extern void sauve_options(unsigned short options, unsigned short langue, unsigned short difficulte);
extern unsigned short sauve_temps(unsigned short m);    /* secondes ; 0xFFFF = jamais finie */
extern unsigned short sauve_ouverte(unsigned short m);
/* Ecrit SI quelque chose a change. Programme principal seulement, ecran fixe, Z80 arrete, aucun DMA arme. Coupe les
 * interruptions jusqu'a 80 ms environ, et les laisse AUTORISEES en sortie : le vecteur VBlank doit deja etre pose. */
extern unsigned short sauve_ecrire(void);
/* Efface les deux banques (ecran "effacer la sauvegarde" seulement). Memes conditions. */
extern unsigned short sauve_effacer(void);
#endif
