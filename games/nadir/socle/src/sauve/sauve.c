/* sauve.c - couche NADIR au-dessus du journal a deux banques ngpc_flash. Le pilote est INCLUS tel quel (fichier non modifie) :
 * cherche() a besoin de ses variables. Ne pas lier ngpc_flash.c en plus. */
#include "ngpc_flash.c"
#include "sauve.h"
#define R8(a) (*(volatile unsigned char *)(a))
SAUVEGARDE SAU;
static unsigned short a_ecrire;

static void neuve(void)
{
    unsigned short i;
    unsigned char *d;
    d = (unsigned char *)&SAU;
    for (i = 0; i < SAVE_SIZE; ++i) d[i] = 0;
    SAU.magie[0] = 0xCA; SAU.magie[1] = 0xFE; SAU.magie[2] = 0x20; SAU.magie[3] = 0x26;
    SAU.version = SAUVE_VERSION; SAU.ouvertes = 1; SAU.difficulte = 1;
    for (i = 0; i < SAUVE_MISSIONS; ++i) { SAU.rang[i] = SAUVE_JAMAIS; SAU.temps[i * 2] = 255; SAU.temps[i * 2 + 1] = 255; }
}

static unsigned short saine(void)
{
    unsigned short i;
    if (SAU.version != SAUVE_VERSION || !(SAU.ouvertes & 1) || SAU.memoires > 7 || SAU.fins > 3) return 0;
    if (SAU.options > 3 || SAU.langue > 1 || SAU.difficulte > 2) return 0;
    for (i = 0; i < SAUVE_MISSIONS; ++i) if (SAU.rang[i] > 4 && SAU.rang[i] != SAUVE_JAMAIS) return 0;
    return 1;
}

/* Remplace ngpc_flash_init(), qui verifie la somme de chaque enregistrement, du plus vieux au plus recent (2,4 s, banques pleines).
 * Ici : le numero le plus haut d'abord, et sa somme seulement ; mauvaise, on l'ecarte et on prend le suivant. Meme choix. */
static void cherche(void)
{
    u32 ecartes, bit, n, haut;
    u8 i, k;
    s_current = NONE; s_last_slot = NONE; s_sequence = 0UL; ecartes = 0UL; haut = 0UL;
    s_offset = HW_CART_SIZE == 3u ? 0x1FA000UL : 0UL;           /* NADIR = 2 Mio, sinon refus */
    if (!s_offset) return;
    for (;;) {
        k = NONE;
        for (i = 0u, bit = 1UL; i < (u8)(SLOTS + SLOTS); i++, bit <<= 1) {
            if ((ecartes & bit) || !slot_looks_valid(i)) continue;
            n = slot_sequence(i);
            if (k != NONE) { u32 d; d = n - haut; if (d == 0UL || d >= 0x80000000UL) continue; }
            k = i; haut = n;
        }
        if (k == NONE) return;
        if (slot_crc_ok(k)) { s_current = k; s_sequence = haut; return; }
        R8(0x6F) = 0x4E;
        ecartes |= 1UL << k;
    }
}

unsigned short sauve_lire(void)
{
    a_ecrire = 0;
    cherche();
    if (ngpc_flash_exists()) { ngpc_flash_load(&SAU); if (saine()) return 1; }
    neuve();
    return 0;
}

static void pose(unsigned char *p, unsigned short v)
{
    if (*p != (unsigned char)v) { *p = (unsigned char)v; a_ecrire = 1; }
}

unsigned short sauve_temps(unsigned short m)
{
    return (unsigned short)(SAU.temps[m * 2] | ((unsigned short)SAU.temps[m * 2 + 1] << 8));
}

unsigned short sauve_ouverte(unsigned short m) { return (unsigned short)((SAU.ouvertes >> m) & 1); }

void sauve_mission(unsigned short m, unsigned short rang, unsigned short secondes)
{
    if (m >= SAUVE_MISSIONS || rang > 4) return;
    if (rang < SAU.rang[m]) pose(&SAU.rang[m], rang);
    if (secondes < sauve_temps(m)) { pose(&SAU.temps[m * 2], (unsigned short)(secondes & 255)); pose(&SAU.temps[m * 2 + 1], (unsigned short)(secondes >> 8)); }
    if (m + 1 < SAUVE_MISSIONS) pose(&SAU.ouvertes, (unsigned short)(SAU.ouvertes | ((unsigned short)2 << m)));
}

void sauve_memoires(unsigned short bits) { pose(&SAU.memoires, (unsigned short)(bits & 7)); }
void sauve_fin(unsigned short bit) { pose(&SAU.fins, (unsigned short)(SAU.fins | (bit & 3))); }

void sauve_options(unsigned short options, unsigned short langue, unsigned short difficulte)
{
    pose(&SAU.options, (unsigned short)(options & 3)); pose(&SAU.langue, (unsigned short)(langue & 1));
    pose(&SAU.difficulte, difficulte > 2 ? 2 : difficulte);
}

/* pendant l'operation la cartouche ne repond plus ses octets : personne d'autre ne doit la lire */
static unsigned short empeche(void)
{
    if (R8(0xB9) == 0x55 || R8(0x7C) || R8(0x7D) || R8(0x7E) || R8(0x7F)) return SAUVE_OCCUPE;
    if (!ngpc_flash_ready() || ngpc_flash_cart_size() != 3) return SAUVE_REFUS;     /* NADIR = 2 Mio : blocs 32 et 33 */
    return 0;
}

unsigned short sauve_ecrire(void)
{
    unsigned short r;
    if (!a_ecrire) return SAUVE_RIEN;
    r = empeche(); if (r) return r;
    if (!ngpc_flash_save(&SAU)) { R8(0x6F) = 0x4E; if (!ngpc_flash_save(&SAU)) return SAUVE_ECHEC; }
    a_ecrire = 0;
    return SAUVE_OK;
}

unsigned short sauve_effacer(void)
{
    unsigned short r;
    r = empeche(); if (r) return r;
    r = ngpc_flash_erase();
    neuve(); a_ecrire = 0;
    return r ? SAUVE_OK : SAUVE_ECHEC;
}
