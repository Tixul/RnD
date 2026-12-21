/* INTRO NGPCRAFT (l'enclume) d'un autre jeu de Tixul, A L'IDENTIQUE : images et sons compares image par image a ceux de ce jeu. Ne pas modifier. */
#include "ngpc_types.h"
#include "studio_gen.h"
#include "fondu_tab.h"
#include "enclume.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define P1 ((volatile u16 *)0x9000)
#define PAL_HW ((volatile u16 *)0x8200)
#define NB_MOTS 192u
#define MOT_FOND 240u
#define ST_DUREE 150u
#define ST_PAL_PRESENTE 4u
#define ST_PAL_CHAUDE 7u
#define ST_SPR_PAL 4u
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_TICK 0x7F02

static volatile u16 s_vb;
static u16 s_ombre[NB_MOTS], s_fond;
static u8 s_lum, s_cible;
static u8 s_spr[16], s_nspr, s_avant, s_pad, s_appui;
static u8 z_wr;
static u16 z_t, z_pos;                     /* images depuis le debut du fondu, position dans ENCLUME */
extern const u8 _RamcROM_START;
extern const u8 _RamcROM_END;
extern u8 _RamcRAM_START;

static void z_put(u8 v) { R8(Z_RING + z_wr) = v; ++z_wr; }

static void __interrupt intro_vblank(void)
{
    u8 n;
    ++R8(Z_TICK);
    R8(0x6F) = 0x4E;
    if (z_t) {
        ++z_t;
        if (z_t > ENCLUME_DEBUT + 1 && z_t <= ENCLUME_DEBUT + 1 + ENCLUME_NB) {
            n = ENCLUME[z_pos++];
            while (n--) z_put(ENCLUME[z_pos++]);
        }
    }
    z_put(0); R8(Z_WR) = z_wr;
    ++s_vb;
}

static void son_debut(void)
{
    u16 i;
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < sizeof(Z80_LECTEUR); ++i) R8(0x7000 + i) = Z80_LECTEUR[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    z_wr = 0; z_put(0); z_put(0); R8(Z_WR) = z_wr;
    R16(0xB8) = 0x5555;
}

static void pal_poser4(u16 mot, u16 c1, u16 c2, u16 c3)
{
    u16 *o;
    volatile u16 *h;
    o = &s_ombre[mot];
    o[0] = 0; o[1] = c1; o[2] = c2; o[3] = c3;
    if (s_lum == 16u) { h = PAL_HW + mot; h[0] = 0; h[1] = c1; h[2] = c2; h[3] = c3; }
}

static u16 attenuer(u16 c, u8 k, u8 n)
{
    u16 r = 0;
    u8 s;
    for (s = 0; s < 12u; s += 4u) r |= (u16)((u16)(((s16)((c >> s) & 15u) * (s16)k) / (s16)n) << s);
    return r;
}

static void st_palettes(u8 blanc, u8 presente)
{
    u8 p;
    for (p = 0; p < 8u; p++) {
        const u16 *c = &studio_pal[(u16)p * 3u];
        if (blanc) pal_poser4((u16)(64u + ((u16)p << 2)), 0xFFFu, 0xFFFu, 0xFFFu);
        else if (p == ST_PAL_PRESENTE)
            pal_poser4((u16)(64u + ((u16)p << 2)), attenuer(c[0], presente, 20u), attenuer(c[1], presente, 20u), attenuer(c[2], presente, 20u));
        else pal_poser4((u16)(64u + ((u16)p << 2)), c[0], c[1], c[2]);
    }
    s_fond = blanc ? 0xFFFu : 0u;
    if (s_lum == 16u) PAL_HW[MOT_FOND] = s_fond;
}

static void st_lettre(u8 k, u8 chaude)
{
    u8 x, y;
    u16 i, e;
    for (y = 9u; y < 12u; y++) {
        for (x = (u8)(2u + 2u * k); x < (u8)(4u + 2u * k); x++) {
            i = (u16)((u16)y * 20u + x);
            e = studio_carte[i];
            if (e && chaude) e = (u16)((e & ~(15u << 9)) | (ST_PAL_CHAUDE << 9));
            P1[((u16)y << 5) + x] = e;
        }
    }
}

static void image(void);

static void tuiles(u16 premiere, const u16 *m, u16 nb)
{
    volatile u16 *d;
    d = (volatile u16 *)(0xA000u + (premiere << 4));
    for (nb <<= 3; nb; --nb) *d++ = *m++;
}

static void etincelle(u8 k, u16 x, u16 y, u16 t)
{
    u8 *s;
    s = s_spr + (k << 2);
    s[0] = (u8)t; s[1] = (u8)(0x18u | ((t >> 8) & 1u)); s[2] = (u8)x; s[3] = (u8)y;
    s_nspr = (u8)(k + 1);
}

void intro(void)
{
    u8 t, x, y, k, presente = 0, etinc = 0xFFu;
    const u8 *a;
    u8 *d;
    a = &_RamcROM_START; d = &_RamcRAM_START;
    while (a < &_RamcROM_END) *d++ = *a++;
    s_lum = 0; s_cible = 0;                    /* RAM et memoire video a 0 : le socle vient de tout effacer */
    son_debut();
    tuiles(STUDIO_BASE, studio_tuiles, STUDIO_NB);
    tuiles(STUDIO_SPR_BASE, studio_etinc, 12u);
    for (y = 0; y < 19u; y++) for (x = 0; x < 20u; x++) P1[((u16)y << 5) + x] = studio_carte[(u16)y * 20u + x];
    pal_poser4(ST_SPR_PAL << 2, studio_etinc_pal[0], studio_etinc_pal[1], studio_etinc_pal[2]);
    st_palettes(0, 0);
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    R32(0x6FCC) = (u32)intro_vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    __asm(" db 0x06, 0x00");
    image();
    s_cible = 16; z_t = 1;
    for (t = 0; t < ST_DUREE; t++) {
        image();
        if (s_appui & 0x50u) break;            /* A ou OPTION */
        if (t == 36u || t == 66u) { st_palettes(1, presente); etinc = 0; }
        else if (t == 37u || t == 67u) st_palettes(0, presente);
        if (etinc < 12u) {
            u16 b = (u16)(STUDIO_SPR_BASE + ((u16)(etinc >> 2) << 2));
            etincelle(0, 75, 24, b); etincelle(1, 83, 24, (u16)(b + 1u));
            etincelle(2, 75, 32, (u16)(b + 2u)); etincelle(3, 83, 32, (u16)(b + 3u));
            etinc++;
        }
        if (t >= 66u && t < 66u + 4u * 8u + 7u) {
            for (k = 0; k < 8u; k++) {
                if (t == (u8)(66u + 4u * k)) st_lettre(k, 1);
                else if (t == (u8)(66u + 4u * k + 7u)) st_lettre(k, 0);
            }
        }
        if (t >= 90u && t <= 110u) {
            const u16 *c = &studio_pal[ST_PAL_PRESENTE * 3u];
            presente = (u8)(t - 90u);
            pal_poser4((u16)(64u + (ST_PAL_PRESENTE << 2)), attenuer(c[0], presente, 20u), attenuer(c[1], presente, 20u), attenuer(c[2], presente, 20u));
        }
        if (t % 6u == 0u) {
            const u16 *c = &studio_pal[9];
            pal_poser4(64u + 12u, c[0], c[1], ((t / 6u) & 1u) ? 0x8DFu : c[2]);
        }
        if (t == 126u) s_cible = 0;
    }
    s_cible = 0;
    while (s_lum) image();
    __asm(" db 0x06, 0x07");
    R16(0xB8) = 0xAAAA;
}

#pragma section code f_ramc
static void fondu_maj(void)
{
    const u8 *gr;
    const u8 *bl;
    u8 k;
    u16 c;
    const u16 *o;
    volatile u16 *h;
    if (s_lum == s_cible) return;
    if (s_lum < s_cible) s_lum++;
    else s_lum--;
    gr = fondu_gr[s_lum];
    bl = fondu_b[s_lum];
    o = s_ombre;
    h = PAL_HW;
    k = NB_MOTS / 4u;
    do {
        o++; h++;
        c = *o++; *h++ = (u16)(((u16)bl[((const u8 *)o)[-1] & 15u] << 8) | gr[(u8)c]);
        c = *o++; *h++ = (u16)(((u16)bl[((const u8 *)o)[-1] & 15u] << 8) | gr[(u8)c]);
        c = *o++; *h++ = (u16)(((u16)bl[((const u8 *)o)[-1] & 15u] << 8) | gr[(u8)c]);
    } while (--k);
    c = s_fond;
    PAL_HW[MOT_FOND] = (u16)(((u16)bl[(u8)(c >> 8) & 15u] << 8) | gr[(u8)c]);
}
#pragma section code f_code

static void image(void)
{
    u16 v;
    u8 i;
    if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
    v = s_vb; while (s_vb == v) ;
    for (i = 0; i < (u8)(s_nspr << 2); ++i) R8(0x8800 + i) = s_spr[i];
    for (i = 0; i < s_nspr; ++i) R8(0x8C00 + i) = ST_SPR_PAL;
    for (i = s_nspr; i < s_avant; ++i) R8(0x8801 + (i << 2)) = 0;
    s_avant = s_nspr; s_nspr = 0;
    fondu_maj();
    i = R8(0x6F82); s_appui = (u8)(i & ~s_pad); s_pad = i;
}
