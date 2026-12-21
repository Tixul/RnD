/* son.inc - code C commun (a inclure APRES le son_<jeu>.h genere).
 * Pilote Z80 ultraleger, 109 octets, issu des travaux R&D de Tixul :
 * le Z80 rejoue un flux d'ecritures PSG ; le TLCS-900 lui pousse UNE image par VBlank
 * (musique sur les voix 0-1, puis bruitage voix 2 + bruit, puis 0x00 = fin d'image).
 * Adresses Z80 vues du 900 : anneau 0x7E00, WR 0x7F00, RD 0x7F01, TICK 0x7F02.
 * son_vblank() se place EN TETE de la VBlank (l'horloge du Z80 d'abord). */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02

u8 z_wr, z_tick;
u16 mus_pos, mus_len, mus_loop, mus_on, mus_mute, sfx_pos, sfx_on, sfx_prio;
const u8 __far *mus_data;

static void z_put(u8 v)
{
    *(volatile u8 *)(Z_RING + z_wr) = v;
    ++z_wr;
}

/* img/len : programme Z80 (Z80_PROG/Z80_LEN = lecteur seul, ou un programme lecteur + coprocesseur). */
#pragma section code f_code
static void son_init(const u8 __far *img, u16 len)
{
    u16 i;
    *(volatile u16 *)0xB8 = 0xAAAA;                 /* Z80 en reset */
    for (i = 0; i < 0x1000; ++i) *(volatile u8 *)(0x7000 + i) = 0;
    for (i = 0; i < len; ++i) *(volatile u8 *)(0x7000 + i) = img[i];
    *(volatile u8 *)0xB8 = 0x55;                    /* puce son en marche */
    for (i = 0; i < 4; ++i) { *(volatile u8 *)0xA0 = (u8)(0x9F + i * 32); *(volatile u8 *)0xA1 = (u8)(0x9F + i * 32); }
    z_wr = 0;
    z_put(0); z_put(0);                             /* 2 images vides d'avance */
    *(volatile u8 *)Z_WR = z_wr;
    mus_on = 0; sfx_on = 0;
    *(volatile u16 *)0xB8 = 0x5555;                 /* Z80 en marche */
}

static void son_musique(const u8 __far *d, u16 len, u16 loop)
{
    mus_data = d; mus_len = len; mus_loop = loop; mus_pos = 0; mus_on = 1;
}

static void son_stop(void)
{
    mus_on = 0; mus_mute = 1;
}

/* prio : un bruitage ne coupe pas un bruitage plus important en cours */
#pragma section code f_ramc
static void son_sfx(u16 id, u16 prio)
{
    if (sfx_on && prio < sfx_prio) return;
    sfx_pos = SFX_ST[id]; sfx_on = 1; sfx_prio = prio;
}

#if 0       /* HELIOSTAT : remplace par son_vblank_r */
static void son_vblank(void)
{
    u8 n;
    *(volatile u8 *)Z_TICK = ++z_tick;              /* horloge du Z80 EN PREMIER */
    if ((u8)(*(volatile u8 *)Z_RD - z_wr - 1) < 160) return;   /* anneau assez plein */
    if (mus_on) {
        n = mus_data[mus_pos];
        ++mus_pos;
        while (n--) z_put(mus_data[mus_pos++]);
        if (mus_pos >= mus_len) mus_pos = mus_loop;
    } else if (mus_mute) {
        mus_mute = 0;
        z_put(0x44); z_put(0x9F); z_put(0xBF); z_put(0x9F); z_put(0xBF);
        z_put(0x04); z_put(0x9F); z_put(0xBF); z_put(0x9F); z_put(0xBF);
    }
    if (sfx_on) {
        n = SFX_DATA[sfx_pos];
        if (n == 255) {
            sfx_on = 0;
            z_put(0x42); z_put(0xDF); z_put(0xFF); z_put(0x02); z_put(0xDF); z_put(0xFF);
        } else {
            ++sfx_pos;
            while (n--) z_put(SFX_DATA[sfx_pos++]);
        }
    }
    z_put(0);
    *(volatile u8 *)Z_WR = z_wr;
}
#endif
