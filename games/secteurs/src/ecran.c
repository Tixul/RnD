/* ecran.c - SECTEURS (the game): the SCREENS overlaid on the view: the TITLE (during the demo), DEATH
 * (the player frozen 100 steps, then the level restarts), the END (main.c: gagne + 1 at the exit of the last level). The text:
 * 8 x 8 sprites (letters from font.h, in a dark box). No sprite tile is free any more: during a screen,
 * the 16 letters take the place of the WEAPON tiles (T_HUD = 491..), the weapon and the HUD icons are hidden and
 * shooting is blocked (otherwise its flame would show letters); on leaving, hud_tuiles() (hud.c) restores the weapon tiles.
 * Called by obj_pas() (obj.c) at every game step. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define SPR(s) (0x8800 + (s) * 4)
#define T_DIG 481                                   /* main.c: the digits */
#define T_LET 491                                   /* hud.h T_HUD: the letters during a screen */
#define S_ARME 8                                    /* hud.c: the weapon = sprites 8 .. 23 (the flame 24, 25: hidden) */
#define N_ARME 16
#define S_COEUR 26                                  /* hud.c SHUD: the heart, then 3 digits, the bullet icon (30) */
#define S_BALLE 30
#define S_TXT 33                                    /* the text: sprites 33 .. 55 */
#define N_TXT 23
#define E_JEU 0
#define E_TITRE 1
#define E_MORT 2
#define E_FIN 3

extern u16 demo, gagne, hauto, hb;
extern s16 px, py, pa;
void hud_tuiles(void);
static const char __far LET[] = "ABCEFIJLMNOPRSTUV";
u16 ecran, etempo, lgagne, lettres;
static s16 mx, my, ma;

static void arme(u16 vue)                           /* the weapon and the HUD icons: shown (1) or hidden (0) */
{
    u16 i, s;
    for (i = 0; i <= N_ARME + 6; ++i) {
        s = i < N_ARME ? S_ARME + i : i == N_ARME ? S_COEUR : i == N_ARME + 1 ? S_BALLE : 0;
        if (!s) continue;
        R16(SPR(s)) = vue ? R16(SPR(s)) | 0x1800 : R16(SPR(s)) & ~0x1800;
    }
}

static void mode_lettres(u16 on)                    /* the weapon tiles <-> the letters */
{
    u16 i, j, k;
    if (on == lettres) return;
    lettres = on;
    if (on) {
        arme(0);
        for (i = 0; LET[i]; ++i) {
            for (k = 0; k < NFONT && ORDER[k] != (u8)LET[i]; ++k) ;
            for (j = 0; j < 8; ++j) R16(0xA000 + (T_LET + i) * 16 + j * 2) = ((const u16 __far *)FONT)[k * 8 + j];
        }
    } else {
        for (i = 0; i < N_TXT; ++i) R16(SPR(S_TXT + i)) = 0;
        hud_tuiles(); arme(1);
    }
}

static u16 ntxt;
static void texte(const char __far *s, u16 y, u8 pal)   /* one centred line */
{
    u16 n = 0, x, i;
    while (s[n]) ++n;
    x = (160 - n * 8) / 2;
    for (i = 0; i < n && ntxt < N_TXT; ++i, x += 8) {
        u16 c = (u8)s[i], t = 0, k;
        if (c == ' ') continue;
        if (c >= '0' && c <= '9') t = T_DIG + c - '0';
        else for (k = 0; LET[k]; ++k) if ((u8)LET[k] == c) { t = T_LET + k; break; }
        if (!t) continue;
        R16(SPR(S_TXT + ntxt)) = t | 0x1800; R8(SPR(S_TXT + ntxt) + 2) = (u8)x; R8(SPR(S_TXT + ntxt) + 3) = (u8)y;
        R8(0x8C00 + S_TXT + ntxt) = pal; ++ntxt;
    }
}
static void txt_efface(void) { u16 i; for (i = 0; i < N_TXT; ++i) R16(SPR(S_TXT + i)) = 0; ntxt = 0; }

static const char __far TX_TITRE[] = "SECTEURS", TX_APPUIE[] = "APPUIE SUR A", TX_MORT[] = "TU ES MORT";
static const char __far TX_BRAVO[] = "BRAVO", TX_FINI[] = "TU AS FINI LE JEU";
static void affiche(u16 e)                          /* screen e: its text (once) */
{
    ecran = e; mode_lettres(e != E_JEU); txt_efface();
    if (e == E_TITRE) { texte(TX_TITRE, 44, 0); texte(TX_APPUIE, 104, 0); }
    else if (e == E_MORT) { texte(TX_MORT, 70, 6); }
    else if (e == E_FIN) { texte(TX_BRAVO, 52, 6); texte(TX_FINI, 76, 0); }
}

static u16 einit;
void ecran_init(void)                               /* once (obj_init, at the 1st level) */
{
    if (einit) return;
    einit = 1;
    R16(0x8230) = 0; R16(0x8232) = 0x22F; R16(0x8234) = 0x102; R16(0x8236) = 0x00F;   /* sprite palette 6: red */
    ecran = E_JEU; lettres = 0; lgagne = gagne;
}

/* at every step (obj_pas): 1 = the player is dead and his screen is over (main.c reloads the level) */
u16 ecran_pas(u16 mort)
{
    if (ecran == E_MORT) {                              /* frozen: no step, no shot */
        px = mx; py = my; pa = ma; hb = 1;
        if (--etempo) return 0;
        affiche(E_JEU); return 1;
    }
    if (mort) { mx = px; my = py; ma = pa; etempo = 100; affiche(E_MORT); return 0; }
    if (gagne != lgagne) { lgagne = gagne; etempo = 300; affiche(E_FIN); }
    if (ecran == E_FIN) { hb = 1; if (!--etempo) affiche(demo ? E_TITRE : E_JEU); return 0; }
    if (demo && ecran != E_TITRE) affiche(E_TITRE);
    else if (!demo && ecran == E_TITRE) affiche(E_JEU);
    if (ecran == E_TITRE) {
        u16 i, vis = (etempo++ & 48) != 48;              /* APPUIE SUR A blinks */
        hauto = 0; hb = 1;
        for (i = 8; i < ntxt; ++i) R16(SPR(S_TXT + i)) = vis ? R16(SPR(S_TXT + i)) | 0x1800 : R16(SPR(S_TXT + i)) & ~0x1800;
    }
    return 0;
}
