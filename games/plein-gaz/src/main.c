/* PLEIN GAZ - course de karts NGPC : 3 tours contre 2 rivaux.
 * Construit sur le labo labs/6-audio/full-mix-racer (z80-road-rivals + pcm-mixer), qui occupe TOUTES les
 * ressources a la fois :
 *   Timer0 + Timer1 (H-blank) -> DMA canal 0 (defilement du plan 2 : table calculee par le Z80)
 *                              -> DMA canal 1 (couleur de fond : degrade du ciel + brume)
 *   Timer2 (8 kHz)             -> DMA canal 2 (DAC 0xA2/0xA3 : moteur, crissement, souffles mixes)
 *   Z80                        -> route pseudo-3D (virages, bosses, creux) + musique (..\son.inc)
 *   TLCS-900                   -> jeu + zoom des 2 rivaux (zm.asm en RAM) + mixage du son (mix.asm)
 * Ce que le jeu ajoute au labo : la course en DISTANCE (vitesse, accelerateur, frein, force centrifuge,
 * bas-cote), les rivaux places par leur ecart de distance (table ROW_OF_D -> rangee de profondeur ->
 * ligne d'ecran donnee par le Z80), voies qui changent, chocs, depassements, tours, classement, chrono.
 * Le son echantillonne suit la conduite : regime du moteur = vitesse (et pente), crissement du cote
 * exterieur d'un virage pris vite, souffle du cote du rival qu'on rattrape.
 * RAM fixe (labo) : 0x6000..0x6029 zm.asm, 0x6040..0x6053 dma2.asm, 0x6060..0x6079 mix.asm ;
 * 0x4C00..0x50FF tampons PCM, 0x5100..0x513F enregistrements, 0x5800 zm, 0x5900 mixeur, 0x5B00 onde. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
#include "font.h"
#include "assets.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define Z_UND 0x7F03
#define Z_CURVE 0x7F06
#define Z_HILL 0x7F07
#define Z_SPEED 0x7F08
#define Z_READY 0x7F09
#define Z_RUN 0x7F13
#define KART_T 64                                      /* tuiles 64..75 : le kart du joueur */
#define HUD_FIRST 12                                   /* sprites 12..31 : textes */
#define NHUD 20
#define RIVAL_FIRST 32
#define RIVAL_BASE 32                                  /* tuiles 32..63 */
#define RAM_ZM 0x5800UL
#define RAM_MIX 0x5900UL
#define RAM_WAVE 0x5B00UL
#define BUF0 0x4C00UL
#define PLAYING R16(0x6070)
#define FILLED R16(0x6072)
#define PCM_UND R16(0x6074)
#define NLAP 3
#define VMAX 768                                       /* 3,0 unites de profondeur par image */
#define KART_Y 124

extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);
extern void zm_draw(void);
extern void zm_end(void);
extern void vcopy(void);
extern void pcm_start(void);
extern void pcm_isr(void);
extern void pcm_stop(void);
extern void mix_fill(void);
extern void mix_add(void);
extern void mix_eng(void);
extern void mix_end(void);

enum { ST_TITLE, ST_COUNT, ST_RACE, ST_FINISH };

volatile u16 frame, left_max, underruns;
volatile s16 cur_c, cur_h;
volatile u32 drawn;
volatile u16 rv_placed, rv_need, rv_ready, rv_late, rv_on, zm_size;
volatile u16 rv_r[2], rv_dirty[2], rv_draws, rv_turn, rv_deferred, rv_next[2], shown_r[2], shown_vis[2], shown_line[2];
volatile s16 shown_x[2];
u8 rvbuf0[256], rvbuf1[256];
volatile u16 pcm_on, eng_step, eng_phase, skid_pos, w_pos[2], w_req[2], w_trig, mix_size, blocks_mixed;
volatile u16 rv_prev[2], mixing;
volatile u32 mix_lines;
/* la course */
volatile u16 state, st_t, keys, prev, press;
volatile u16 pdist, pspd, pacc, seg, segd, lap, place, rtime, best, offroad, shake, msg_t, finish_place;
volatile s16 px16;                                     /* ecart lateral du joueur, 1/16 de pixel */
volatile u16 rdist[2], rspd[2], rbase[2], racc[2];
volatile s16 rlane[2], rtarget[2];
volatile u16 bumps, passes, eng_target, skid_on, cheat_auto;
volatile u16 lag, worst, vb_lines;

static void __interrupt vblank(void);
static void place_rival(u16 i);
static void mix_block(void);
static void game(void);
static void hud_clear(void);

static void timed_mix(void)
{
    u16 a, b;
    a = R8(0x8009);
    mix_block();
    b = R8(0x8009);
    mix_lines += (u32)(b >= a ? b - a : b + 199 - a);
}

static void zoom(u16 r, u8 *dst)
{
    R16(0x6000) = Z_U0[r]; R16(0x6002) = Z_DU[r]; R16(0x6004) = Z_V0[r]; R16(0x6006) = Z_DU[r];
    R16(0x6008) = Z_Y0[r];
    R32(0x600C) = (u32)dst; R32(0x6010) = TEX_ADDR;
    ((void (*)(void))RAM_ZM)();
}

/* ------------------------------------------------------------------ textes en sprites (plan 1 = montagnes) */
static void hud_put(u16 slot, u16 x, u16 y, u16 ch)
{
    u16 a;
    a = (u16)(0x8800 + (HUD_FIRST + slot) * 4);
    R8(a) = (u8)(ch + FONT_BASE - 32);
    R8(a + 2) = (u8)x; R8(a + 3) = (u8)y;
}

static void hud_text(u16 slot, u16 x, u16 y, const char __far *s)
{
    while (*s) { hud_put(slot, x, y, (u16)(u8)*s++); ++slot; x += 8; }
}

static void hud_num(u16 slot, u16 x, u16 y, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        hud_put((u16)(slot + digits), (u16)(x + digits * 8), y, (u16)('0' + v % 10));
        v = (u16)(v / 10);
    }
}

static void hud_clear(void)
{
    u16 k;
    for (k = 0; k < NHUD; ++k) R8(0x8803 + (HUD_FIRST + k) * 4) = 0xC0;
}

static void hud_time(u16 slot, u16 x, u16 y, u16 t)
{
    u16 s;
    s = (u16)(t / 60);
    hud_num(slot, x, y, (u16)(s / 60), 1);
    hud_put((u16)(slot + 1), (u16)(x + 8), y, ':');
    hud_num((u16)(slot + 2), (u16)(x + 16), y, (u16)(s % 60), 2);
    hud_put((u16)(slot + 4), (u16)(x + 32), y, '.');
    hud_num((u16)(slot + 5), (u16)(x + 40), y, (u16)((t % 60) / 6), 1);
}

void main(void)
{
    u16 i, c;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    son_init(Z80_IMAGE, Z80_IMAGE_LEN);                /* le programme du labo : route + lecteur */
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 24; ++i) R16(0xA000 + 16 + i * 2) = MOUNT_TILES[i];
    for (i = 0; i < 96; ++i) R16(0xA000 + KART_T * 16 + i * 2) = KART[i];
    for (i = 0; i < sizeof(FONT); ++i) {               /* police, fond noir opaque */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    R8(0x6F) = 0x4E;
    for (i = 0; i < ROAD_TILES * 8; ++i) R16(0xA000 + ROAD_BASE * 16 + i * 2) = ROAD_TILE_DATA[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = ROAD_MAP[i];
    for (c = 0; c < 32; ++c) {
        R16(0x9000 + (4 * 32 + c) * 2) = (u16)((c % 4) == 1 ? 1 : (c % 4) == 2 ? 2 : 0);
        R16(0x9000 + (5 * 32 + c) * 2) = 3;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0x8300 + i * 2) = ROAD_PAL[i];
    for (i = 0; i < 4; ++i) R16(0x8280 + i * 2) = MOUNT_PAL[i];
    for (i = 0; i < 4; ++i) R16(0x8200 + i * 2) = KART_PAL[i];   /* sprites 0 : kart du joueur */
    R16(0x820A) = 0xFFF; R16(0x820C) = 0x000; R16(0x820E) = 0x0FF; /* sprites 1 : textes */
    for (i = 0; i < 8; ++i) R16(0x8210 + i * 2) = RIVAL_PAL[i];   /* sprites 2-3 : rivaux */
    R16(0x83E0) = BACKDROP[0];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    /* kart 32x24 : 12 sprites CHAINES (X/Y du suivant = decalage du precedent) ; seule la tete bouge */
    for (i = 0; i < 12; ++i) {
        R8(0x8800 + i * 4) = (u8)(KART_T + i);
        R8(0x8801 + i * 4) = (u8)(i ? 0x1E : 0x18);
        R8(0x8802 + i * 4) = (u8)(i == 0 ? 64 : (i & 3) ? 8 : 232);
        R8(0x8803 + i * 4) = (u8)(i == 0 ? KART_Y : (i & 3) ? 0 : 8);
    }
    for (i = HUD_FIRST; i < HUD_FIRST + NHUD; ++i) { R8(0x8801 + i * 4) = 0x18; R8(0x8C00 + i) = 1; }
    for (i = 0; i < 32; ++i) {                         /* rivaux : sprites 32..63, caches */
        R8(0x8800 + (RIVAL_FIRST + i) * 4) = (u8)(RIVAL_BASE + i);
        R8(0x8801 + (RIVAL_FIRST + i) * 4) = 0x18;
        R8(0x8803 + (RIVAL_FIRST + i) * 4) = 0xC0;
        R8(0x8C00 + RIVAL_FIRST + i) = (u8)(2 + (i >> 4));
    }
    {
        const u8 __far *src;
        src = (const u8 __far *)zm_draw;
        zm_size = (u16)((u32)zm_end - (u32)zm_draw);
        for (i = 0; i < zm_size; ++i) R8(RAM_ZM + i) = src[i];
        src = (const u8 __far *)mix_fill;
        mix_size = (u16)((u32)mix_end - (u32)mix_fill);
        for (i = 0; i < mix_size; ++i) R8(RAM_MIX + i) = src[i];
        for (i = 0; i < 256; ++i) R8(RAM_WAVE + i) = (u8)(ENG_WAVE[i] + 0x80);
        if (zm_size > 0x100 || mix_size > 0x200) for (;;) R8(0x6F) = 0x4E;
    }
    R16(0xA2) = 0x8080;
    w_pos[0] = w_pos[1] = 0xFFFF; rv_prev[0] = rv_prev[1] = 255;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    rv_r[0] = rv_r[1] = 0xFFFE;
    drawn = (u32)0x7500;
    best = 0xFFFF;
    state = ST_TITLE; st_t = 0;
    /* Timer0 compte la broche H-blank, Timer1 compte Timer0 (TREG0 = TREG1 = 1) : INTT0 et INTT1 a
     * chaque ligne, niveau 0 (seules les DMA les prennent). Timer2 : 8 kHz (phiT1 48 kHz / 6). */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = PCM_TREG;
    R8(0x20) = 0x87;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FF8 = (u32)pcm_isr;            /* INTTC2 : fin d'un bloc PCM */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (pcm_on && (u16)(FILLED - PLAYING) < 2) {  /* son URGENT (< 1 bloc d'avance) d'abord */
            mixing = 1; timed_mix(); mixing = 0;
            continue;
        }
        if (rv_need) {                                 /* les rivaux de l'image SUIVANTE */
            u16 k, drawn_one;
            rv_need = 0;
            rv_ready = 0;
            drawn_one = 0;
            rv_turn ^= 1;
            for (k = 0; k < 2; ++k) {
                i = (u16)(k ^ rv_turn);
                if (rv_next[i] == rv_r[i]) continue;
                if (rv_next[i] == 255) { rv_r[i] = 255; continue; }
                if (drawn_one) { ++rv_deferred; continue; }
                {
                    u16 tgt;
                    tgt = rv_next[i];                  /* cible FIGEE avant le zoom (bug du labo) */
                    zoom(tgt, i ? rvbuf1 : rvbuf0);
                    rv_dirty[i] = 1; ++rv_draws; rv_r[i] = tgt; drawn_one = 1;
                }
            }
            rv_ready = 1;
            continue;
        }
        if (pcm_on && (u16)(FILLED - PLAYING) < 3) {
            mixing = 1; timed_mix(); mixing = 0;
            continue;
        }
    }
}

/* ------------------------------------------------------------------ la course (en VBlank) */
static void start_race(void)
{
    pdist = 0; pspd = 0; pacc = 0; seg = 0; segd = 0; lap = 0; px16 = 0; rtime = 0; offroad = 0; shake = 0;
    cur_c = 0; cur_h = 0; bumps = 0; passes = 0;
    rdist[0] = 22; rdist[1] = 44;
    rbase[0] = 736; rbase[1] = 752;
    rspd[0] = 0; rspd[1] = 0; racc[0] = 0; racc[1] = 0;
    rlane[0] = -16; rlane[1] = 16; rtarget[0] = -16; rtarget[1] = 16;
    place = 3;
    state = ST_COUNT; st_t = 0;
    hud_clear();
    son_stop();
}

static void race_step(void)
{
    u16 k, mv, top;
    s16 d, rx, a;
    /* joueur : accelerateur A, frein B, croix gauche / droite */
    top = offroad ? 300 : VMAX;
    if ((keys & 0x10) && pspd < top) pspd = (u16)(pspd + 3);
    else if (pspd > 2) pspd = (u16)(pspd - 2);
    if (keys & 0x20) pspd = pspd > 12 ? (u16)(pspd - 12) : 0;
    if (pspd > top) pspd = (u16)(pspd - 8);
    if (pspd > 32) {
        if (keys & 0x04) px16 -= 34;
        if (keys & 0x08) px16 += 34;
    }
    px16 = (s16)(px16 - ((cur_c * (s16)(pspd >> 2)) >> 5));   /* force centrifuge : vers l'exterieur */
    if (px16 < -1600) px16 = -1600;
    if (px16 > 1600) px16 = 1600;
    offroad = (px16 < -1056 || px16 > 1056);
    pacc = (u16)(pacc + pspd);
    mv = (u16)(pacc >> 8); pacc &= 255;
    R8(Z_SPEED) = (u8)mv;
    pdist = (u16)(pdist + mv);
    segd = (u16)(segd + mv);
    while (segd >= SEG_LEN[seg]) {
        segd = (u16)(segd - SEG_LEN[seg]);
        if (++seg >= NSEG) {
            seg = 0;
            if (state == ST_RACE) {
                ++lap;
                if (lap >= NLAP) {
                    state = ST_FINISH; st_t = 0; finish_place = place;
                    if (rtime < best) best = rtime;
                    if (place == 1) son_musique(SONG_PODIUM, SONG_PODIUM_LEN, SONG_PODIUM_LOOP);
                    else son_musique(SONG_DEFAITE, SONG_DEFAITE_LEN, SONG_DEFAITE_LOOP);
                    hud_clear();
                } else { son_sfx(SFX_TOUR, 2); msg_t = 90; }
            }
        }
    }
    /* rivaux : vitesse de base, moins vite dans les virages serres, un peu plus si on les distance */
    for (k = 0; k < 2; ++k) {
        top = rbase[k];
        a = cur_c < 0 ? -cur_c : cur_c;
        if (a >= 3) top = (u16)(top - 40);
        d = (s16)(rdist[k] - pdist);
        if (d < -250) top = (u16)(top + 40);
        if (d > 400) top = (u16)(top - 64);
        if (state != ST_COUNT && state != ST_TITLE) {
            if (rspd[k] < top) rspd[k] = (u16)(rspd[k] + 3); else rspd[k] = (u16)(rspd[k] - 2);
        }
        racc[k] = (u16)(racc[k] + rspd[k]);
        rdist[k] = (u16)(rdist[k] + (racc[k] >> 8)); racc[k] &= 255;
        /* voie : le rival 1 bloque la voie du joueur quand il est juste derriere ; le 0 change toutes les 7 s */
        if (k == 1 && d > 0 && d < 40) rtarget[k] = (s16)((px16 > 0) ? 16 : -16);
        if (k == 0 && (frame % 420) == 0) rtarget[k] = (s16)-rtarget[k];
        if ((frame & 3) == 0 && rlane[k] != rtarget[k]) rlane[k] = (s16)(rlane[k] + (rlane[k] < rtarget[k] ? 1 : -1));
        /* choc : rival juste devant, voies qui se chevauchent */
        rx = (s16)((rlane[k] * 37) >> 4);              /* x du rival au bas de l'ecran / centre */
        if (d >= 1 && d <= 8 && pspd > rspd[k]) {
            a = (s16)((px16 >> 4) - rx);
            if (a > -28 && a < 28) {
                pspd = rspd[k] > 120 ? (u16)(rspd[k] - 120) : 0;
                px16 = (s16)(px16 + (a >= 0 ? 160 : -160));
                ++bumps; shake = 12;
                son_sfx(SFX_CHOC, 3);
            }
        }
    }
    /* place et depassements */
    k = (u16)(1 + (rdist[0] > pdist) + (rdist[1] > pdist));
    if (state == ST_RACE && k < place) { ++passes; son_sfx(SFX_DEPASSE, 1); }
    place = k;
}

static void hud_race(void)
{
    u16 l;
    switch (frame & 3) {                               /* une partie par image : VBlank courte */
    case 0:
        l = (u16)(lap + 1); if (l > NLAP) l = NLAP;
        hud_text(0, 2, 2, "TOUR");
        hud_num(4, 34, 2, l, 1); hud_put(5, 42, 2, '/'); hud_num(6, 50, 2, NLAP, 1);
        break;
    case 1: hud_put(7, 134, 2, 'P'); hud_num(8, 142, 2, place, 1); break;
    case 2: hud_time(9, 2, 12, rtime); break;          /* 6 caracteres : 9..14 */
    default: hud_num(15, 126, 12, (u16)((pspd * 5) >> 4), 3); break;   /* 240 au maximum */
    }
}

static void game(void)
{
    ++st_t;
    keys = R8(0x6F82);
    press = (u16)(keys & ~prev);
    prev = keys;
    switch (state) {
    case ST_TITLE:
        R8(Z_SPEED) = 0;
        if (st_t == 2) {
            hud_clear();
            hud_text(0, 44, 40, "PLEIN GAZ");
            hud_text(9, 40, 96, "A : PARTIR");
        }
        if (st_t > 30 && (press & 0x10)) start_race();
        break;
    case ST_COUNT:
        keys = 0;                                      /* pas de faux depart */
        race_step();
        if (st_t == 1 || st_t == 61 || st_t == 121) {
            hud_put(19, 76, 60, (u16)('3' - (st_t - 1) / 60));
            son_sfx(SFX_BIP, 2);
        }
        if (st_t == 181) {
            state = ST_RACE; st_t = 0;
            hud_put(19, 0, 0xC0, ' ');
            hud_text(16, 64, 60, "GO!");
            son_sfx(SFX_GO, 3);
            son_musique(SONG_COURSE, SONG_COURSE_LEN, SONG_COURSE_LOOP);
            rspd[0] = 0; rspd[1] = 0;
        }
        break;
    case ST_RACE:
        ++rtime;
        if (st_t == 60) hud_clear();
        race_step();
        if (state == ST_RACE && st_t > 60) hud_race();
        break;
    case ST_FINISH:
        if (pspd > 4) pspd = (u16)(pspd - 4); else pspd = 0;
        keys = 0;
        race_step();
        if (st_t == 2) {
            hud_put(0, 60, 48, (u16)('0' + finish_place));
            hud_text(1, 68, 48, finish_place == 1 ? "ER !" : "E");
            hud_time(5, 52, 64, rtime);
            hud_text(11, 44, 100, "A : TITRE");
        }
        if (st_t > 120 && (press & 0x10)) {
            state = ST_TITLE; st_t = 0;
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
        break;
    }
    if (shake) --shake;
    /* le kart : une seule position (les 11 autres sprites sont chaines) */
    R8(0x8802) = (u8)(64 + (px16 >> 4));
    R8(0x8803) = (u8)(KART_Y + ((offroad || shake) ? (frame & 1) : 0));
    /* virages et pentes du troncon du joueur, vers leur cible (comme le labo) */
    if ((frame & 3) == 0 && cur_c != SEG_CURVE[seg]) cur_c += (cur_c < SEG_CURVE[seg]) ? 1 : -1;
    if ((frame & 1) == 0 && cur_h != SEG_HILL[seg]) cur_h += (cur_h < SEG_HILL[seg]) ? 1 : -1;
    eng_target = (state == ST_TITLE) ? ENG_IDLE
               : (u16)(ENG_IDLE + (((pspd >> 3) * 9) >> 1) - 6 * cur_h);
    skid_on = (u16)((state == ST_RACE && pspd > 560 && (cur_c >= SKID_MIN || cur_c <= -SKID_MIN)) ? (cur_c > 0 ? 2 : 1) : 0);
    if (state == ST_RACE && offroad && pspd > 200) skid_on = 3;
}

static void __interrupt vblank(void)
{
    u16 l0, l1, k, a;
    R8(0x6F) = 0x4E;
    a = R8(0x8009);
    ++frame;
    l0 = dma2_left0(); l1 = dma2_left1();
    if (frame > 2 && l0 > left_max) left_max = l0;
    if (frame > 2 && l1 > left_max) left_max = l1;
    /* d'abord ce qui a une HEURE : parametres + horloge du Z80, DMA avant la ligne 198, rivaux ;
     * les valeurs viennent du jeu calcule a l'image precedente. Le jeu ensuite. */
    drawn = (u32)(R8(Z_READY) ? 0x7700 : 0x7500);
    R8(0x8032) = R8(drawn + 0x133);                    /* les montagnes tournent avec la route */
    R8(Z_CURVE) = (u8)cur_c; R8(Z_HILL) = (u8)cur_h; R8(Z_RUN) = 1;
    son_vblank();                                      /* horloge du Z80 APRES ses parametres */
    R32(0x6040) = drawn; R32(0x6044) = (u32)BACKDROP;
    dma2_arm();
    if (!pcm_on && !mixing && frame >= 2) {
        eng_step = ENG_IDLE; eng_phase = 0;
        PLAYING = 0; FILLED = 0; PCM_UND = 0;
        mix_block(); mix_block(); mix_block();
        pcm_start();
        pcm_on = 1;
    }
    /* rivaux (apres l'horloge du Z80 et la musique) : tuiles dessinees pendant l'image d'avant */
    if (rv_on && rv_ready) {
        if (rv_dirty[0]) {
            R32(0x6020) = (u32)rvbuf0; R32(0x6024) = 0xA000UL + RIVAL_BASE * 16; R16(0x6028) = 128;
            vcopy(); rv_dirty[0] = 0;
        }
        if (rv_dirty[1]) {
            R32(0x6020) = (u32)rvbuf1; R32(0x6024) = 0xA000UL + (RIVAL_BASE + 16) * 16; R16(0x6028) = 128;
            vcopy(); rv_dirty[1] = 0;
        }
        place_rival(0); place_rival(1);
        rv_placed = frame;
        rv_ready = 0;
    } else if (rv_on && frame > 4 && rv_need) ++rv_late;
    game();
    rv_on = (u16)(state != ST_TITLE);
    if (rv_on) {
        s16 d;
        for (k = 0; k < 2; ++k) {
            d = (s16)(rdist[k] - pdist);
            rv_next[k] = (d >= 0 && d < 64) ? ROW_OF_D[d] : 255;
            /* on rattrape un rival : souffle de SON cote */
            if (rv_next[k] != 255 && rv_next[k] >= WHOOSH_ROW && (rv_prev[k] == 255 || rv_prev[k] < WHOOSH_ROW)) {
                w_req[k] = 1; ++w_trig;
            }
            rv_prev[k] = rv_next[k];
        }
        rv_need = 1;
    } else {
        for (l0 = 0; l0 < 32; ++l0) R8(0x8803 + (RIVAL_FIRST + l0) * 4) = 0xC0;
        shown_vis[0] = shown_vis[1] = 0; rv_ready = 0;
        rv_prev[0] = rv_prev[1] = 255;
    }
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    l1 = R8(0x8009);
    l1 = (u16)(l1 >= a ? l1 - a : l1 + 199 - a);
    vb_lines = l1;
    if (l1 > worst) worst = l1;
}

/* Rival i (rangee rv_r[i]) sur la table 'drawn' : ligne de sa rangee (ROWLINE du Z80), visible si
 * cette ligne montre bien sa rangee (sinon cache derriere une crete) ; x = centre de la route a
 * cette ligne + voie (rlane -16..16) x demi-voie. */
static void place_rival(u16 i)
{
    u16 r, line, v, h, t, vis;
    s16 x, y, half;
    r = rv_r[i];
    vis = 0; line = 0; x = 0;
    if (r != 255 && r < 104) {
        line = R8(drawn + 0x134 + 103 - r);
        if (line <= 151) {
            v = R8(drawn + line * 2 + 1);
            if (((v + line) & 0x7F) == r) vis = 1;
        }
    }
    shown_r[i] = r; shown_vis[i] = vis; shown_line[i] = line;
    if (vis) {
        h = R8(drawn + line * 2);
        half = (s16)((r + 8) * 37 / 111);
        x = (s16)(128 - (s16)h);
        if (x < -48) x += 256;
        x = (s16)(x + ((half * rlane[i]) >> 4));
        shown_x[i] = x;
        y = (s16)(line - 31);
        for (t = 0; t < 16; ++t) {
            R8(0x8802 + (RIVAL_FIRST + i * 16 + t) * 4) = (u8)(x - 16 + (t & 3) * 8);
            R8(0x8803 + (RIVAL_FIRST + i * 16 + t) * 4) = (u8)(y + (t >> 2) * 8);
        }
    } else {
        for (t = 0; t < 16; ++t) R8(0x8803 + (RIVAL_FIRST + i * 16 + t) * 4) = 0xC0;
    }
}

static void call_mix(u32 entry)
{
    ((void (*)(void))(RAM_MIX + (entry - (u32)mix_fill)))();
}

/* Bloc FILLED : moteur (le regime glisse vers la cible fixee par la conduite), crissement (cote
 * exterieur du virage), souffles (un par rival). Mixeur du labo (mix.asm) inchange. */
static void mix_block(void)
{
    u16 k, v, n, p, tgt;
    s16 d;
    u8 *rec;
    u32 dst;
    k = FILLED;
    dst = BUF0 + (u32)(u16)((k & 3) * 0x140);
    rec = (u8 *)(REC_BASE + (u16)((k & 3) * 16));
    tgt = eng_target;
    d = (s16)(tgt - eng_step);
    if (d > ENG_GLIDE) d = ENG_GLIDE;
    if (d < -ENG_GLIDE) d = -ENG_GLIDE;
    eng_step = (u16)(eng_step + d);
    *(u16 *)(rec + 0) = eng_step; *(u16 *)(rec + 2) = eng_phase;
    rec[4] = (u8)cur_c; rec[5] = (u8)cur_h; rec[6] = (u8)state;
    R32(0x6064) = dst; R16(0x6068) = BLOCK;
    R16(0x606C) = eng_phase; R16(0x606E) = eng_step;
    call_mix((u32)mix_eng);
    eng_phase = R16(0x606C);
    p = skid_on;                                       /* 1 = droite, 2 = gauche, 3 = les deux (bas-cote) */
    rec[7] = (u8)p; *(u16 *)(rec + 8) = skid_pos;
    if (p) {
        n = (u16)(SKID_LEN - skid_pos);
        if (n > BLOCK) n = BLOCK;
        R32(0x6060) = (u32)(SKID_DATA + skid_pos); R32(0x6064) = dst; R16(0x6068) = n; R8(0x606A) = (u8)p;
        call_mix((u32)mix_add);
        if (n < BLOCK) {
            R32(0x6060) = (u32)SKID_DATA; R32(0x6064) = dst + n * 2; R16(0x6068) = (u16)(BLOCK - n);
            call_mix((u32)mix_add);
        }
        skid_pos = (u16)((skid_pos + BLOCK) & (SKID_LEN - 1));
    }
    for (v = 0; v < 2; ++v) {
        if (w_req[v]) { w_req[v] = 0; w_pos[v] = 0; }
        p = w_pos[v];
        *(u16 *)(rec + 10 + v * 2) = p;
        if (p == 0xFFFF) continue;
        n = (u16)(WHOOSH_LEN - p);
        if (n > BLOCK) n = BLOCK;
        R32(0x6060) = (u32)(WHOOSH_DATA + p); R32(0x6064) = dst; R16(0x6068) = n;
        R8(0x606A) = (u8)(rlane[v] < 0 ? 2 : 1);
        call_mix((u32)mix_add);
        p = (u16)(p + n);
        w_pos[v] = p >= WHOOSH_LEN ? 0xFFFF : p;
    }
    *(u16 *)(rec + 14) = k;
    ++blocks_mixed;
    FILLED = (u16)(k + 1);
}
