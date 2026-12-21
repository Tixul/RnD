/* ECLAT - petit jeu NGPC : shoot vertical, TROIS techniques de ce depot :
 *  - palette-bands-vertical : le decor (plan 2) a 8 palettes PAR RANGEE de tuiles, rechargees par
 *    l'interruption Timer1 toutes les 8 lignes, en suivant le defilement vertical fin (TREG1 =
 *    11 - f a chaque VBlank). bands.asm repris tel quel. Le decor boucle sur 256 lignes : les
 *    palettes des rangees 0..19 sont doublees en RAM apres la rangee 31 (52 rangees).
 *  - pcm-mixer : bruitages echantillonnes (8 kHz) mixes par le TLCS-900 (4 voix) et joues par
 *    micro-DMA (canal 0, Timer2) sur le DAC ; le canal 0 est LIBRE car les bandes n'en ont pas
 *    besoin. mix.asm repris tel quel ; mixage dans la boucle principale, 3 blocs d'avance.
 *  - z80-music-player : la musique sur le Z80 (..\son.inc).
 * RAM fixe : 0x4C00..0x50FF tampons PCM ; 0x5100..0x5DFF palettes des bandes (52 x 64 octets) ;
 * 0x5E00 mixeur (copie) ; 0x5E80..0x5FBF OAM fantome ; 0x6010, 0x6020..0x603B, 0x6050..0x6065. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
#include "sprites.h"
#include "decor.h"
#include "pcm.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define PAL_RAM 0x5100UL
#define RAM_MIX 0x5E00UL
#define SHOAM 0x5E80
#define SHPAL 0x5F80
#define BUF0 0x4C00UL
#define PLAYING R16(0x6060)
#define FILLED R16(0x6062)
#define UNDERRUNS R16(0x6064)

extern void band_isr(void);
extern void vb_rows(void);
extern void pcm_start(void);
extern void pcm_isr(void);
extern void mix_fill(void);
extern void mix_add(void);
extern void mix_end(void);
extern void oam_flush(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20

enum { ST_TITLE, ST_PLAY, ST_OVER };
#define MAXS 5          /* tirs du joueur */
#define MAXE 4          /* drones */
#define MAXB 6          /* balles ennemies */
#define MAXI 2          /* impacts */
#define T_SINE 0
#define T_DIAG 1
#define T_HOVER 2

static const s16 __far SINUS[32] = { 0, 6, 12, 17, 22, 26, 29, 31, 32, 31, 29, 26, 22, 17, 12, 6,
                                     0, -6, -12, -17, -22, -26, -29, -31, -32, -31, -29, -26, -22, -17, -12, -6 };

volatile u16 frame, ready;
volatile u8 scroll;
u16 t_a, t_b, t_c, t_d, m_game, m_draw, m_mix;
u16 state, st_t, keys, prev, press, seed, lag, worst, nspr, mix_size;
u16 touche_, score, best, lives, inv, fire_t, wave_t, wave_n, kills, deaths, shots_fired;
s16 px, py, bank;
s16 sx[MAXS], sy[MAXS];
u8 son_[MAXS];
s16 ex[MAXE], ey[MAXE], evx[MAXE], evy[MAXE], ebase[MAXE];
u16 eon[MAXE], etype[MAXE], ehp[MAXE], et[MAXE], ewait[MAXE], eflash[MAXE];
s16 bx[MAXB], by[MAXB], bvx[MAXB], bvy[MAXB];
u16 bon[MAXB];
s16 ix[MAXI], iy[MAXI];
u16 it[MAXI];
u32 v_ptr[4];
u16 v_rem[4], v_pan[4], boum_v;

static void __interrupt vblank(void);
static void game(void);
static void draw(void);
static void hud(void);
static void hud_score(void);
static void num(u16 row, u16 c0, u16 v, u16 digits);
static void text(u16 row, u16 c0, const char __far *s);
static void mix_block(void);

static u16 rnd(void)
{
    seed = (u16)(seed * 25173U + 13849U);
    return seed;
}

static s16 iabs(s16 v) { return v < 0 ? (s16)-v : v; }

void main(void)
{
    u16 i, f0;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xA2) = 0x8080;                                /* DAC au milieu = silence */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < DECOR_NT * 8; ++i) { R16(0xA010 + i * 2) = DECOR_TILES[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
    for (i = 0; i < NSPRT * 8; ++i) R16(0xA000 + SPR_BASE * 16 + i * 2) = SPR_TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < 32; ++i) {
        u16 c;
        for (c = 0; c < 20; ++c) R16(0x9800 + (i * 32 + c) * 2) = DECOR_MAP[i * 20 + c];
    }
    for (i = 0; i < 52 * 32; ++i) R16(PAL_RAM + i * 2) = DECOR_PAL[i % (32 * 32)];   /* rangees 32..51 = 0..19 */
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = DECOR_PAL[i];
    R16(0x83E0) = DECOR_BG;
    for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = 0;
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x000; R16(0x8286) = 0x420;   /* police : blanc, ombre, fond */
    for (i = 0; i < 64; ++i) R16(0x8200 + i * 2) = i < NSPAL * 4 ? SPAL[i] : 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {   /* le mixeur (code relogeable) en RAM */
        const u8 __far *src;
        src = (const u8 __far *)mix_fill;
        mix_size = (u16)((u32)mix_end - (u32)mix_fill);
        for (i = 0; i < mix_size; ++i) R8(RAM_MIX + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x2D41;
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    state = ST_TITLE; best = 0;
    hud();
    /* Timer0 = broche HBlank (DMA aucune ici), Timer1 compte Timer0 (bandes) ; Timer2 = 8 kHz (PCM) */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 8;
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = PCM_TREG;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FD8 = (u32)band_isr;           /* INTT1 */
    *(volatile u32 *)0x6FF0 = (u32)pcm_isr;            /* INTTC0 */
    PLAYING = 0; FILLED = 0; UNDERRUNS = 0;
    mix_block(); mix_block(); mix_block();
    R8(0x8000) = 0xC0;
    R8(0x20) = 0x85;                                   /* prescaler + Timer0 + Timer2 */
    pcm_start();
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interruptions au DEBUT d'une VBlank */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R32(0x6020) = PAL_RAM + 128; R32(0x6024) = 0x8300; /* jamais de copie sauvage avant la VBlank */
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        f0 = frame;
        while (frame == f0) ;
        keys = R8(0x6F82);
        press = (u16)(keys & ~prev);
        prev = keys;
        rnd();
        t_a = R8(0x8009);
        game();
        t_b = R8(0x8009);
        if (!ready) { draw(); ready = 1; }
        t_c = R8(0x8009);
        /* un bloc par image suffit (0,83 bloc par image en moyenne) ; un 2e seulement en urgence */
        if ((u16)(FILLED - PLAYING) < 3) mix_block();
        if ((u16)(FILLED - PLAYING) < 2) mix_block();
        t_d = R8(0x8009);
        { u16 d; d = (u16)(t_b >= t_a ? t_b - t_a : t_b + 199 - t_a); if (d > m_game) m_game = d; }
        { u16 d; d = (u16)(t_c >= t_b ? t_c - t_b : t_c + 199 - t_b); if (d > m_draw) m_draw = d; }
        { u16 d; d = (u16)(t_d >= t_c ? t_d - t_c : t_d + 199 - t_c); if (d > m_mix) m_mix = d; }
        if ((u16)(frame - f0) > 1) ++lag;
        if (frame == (u16)(f0 + 1)) {
            u16 l;
            l = R8(0x8009);
            l = (u16)(l >= 152 ? l - 152 : l + 47);
            if (l > worst) worst = l;
        }
    }
}

static void __interrupt vblank(void)
{
    u16 r0, f, s;
    u32 src;
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    R8(0x20) = 0x85;                                   /* Timer1 arrete (et remis a 0) */
    s = scroll;
    R8(0x8035) = (u8)s;
    r0 = (u16)(s >> 3); f = (u16)(s & 7);
    src = PAL_RAM + r0 * 64;
    R32(0x6030) = src;
    R32(0x6034) = r0 & 1 ? 0x8340 : 0x8300;
    R32(0x6038) = r0 & 1 ? 0x8300 : 0x8340;
    vb_rows();                                         /* rangees r0, r0 + 1 */
    R32(0x6020) = src + 128;                           /* r0 + 2 ... */
    R32(0x6024) = r0 & 1 ? 0x8340 : 0x8300;            /* ... dans la moitie de r0 */
    R8(0x23) = (u8)(11 - f);                           /* 1re interruption : ligne 9 - f */
    R8(0x6029) = (u8)((9 - f) & 7);
    R8(0x73) = 0x50;                                   /* INTT1 niveau 5, drapeaux remis (constante) */
    R8(0x20) = 0x87;                                   /* Timer1 repart */
    if (ready) { oam_flush(); ready = 0; }
    if (state != ST_OVER || st_t < 60) scroll = (u8)(scroll - 1);   /* on avance : le decor descend */
}

/* ------------------------------------------------------------------ PCM */
static void call_ram(u32 entry)
{
    ((void (*)(void))(RAM_MIX + (entry - (u32)mix_fill)))();
}

static void mix_block(void)
{
    u16 v, n;
    u32 dst;
    dst = BUF0 + (u32)(u16)((FILLED & 3) * 0x140);
    R32(0x6054) = dst; R16(0x6058) = BLOCK;
    call_ram((u32)mix_fill);
    for (v = 0; v < 4; ++v) {
        if (!v_rem[v]) continue;
        n = v_rem[v] > BLOCK ? BLOCK : v_rem[v];
        R32(0x6050) = v_ptr[v]; R32(0x6054) = dst; R16(0x6058) = n; R8(0x605A) = (u8)v_pan[v];
        call_ram((u32)mix_add);
        v_ptr[v] += n; v_rem[v] = (u16)(v_rem[v] - n);
    }
    FILLED = (u16)(FILLED + 1);                        /* seulement maintenant l'ISR peut le jouer */
}

static void pcm(u16 snd, u16 v, u16 pan)
{
    v_ptr[v] = (u32)(PCM_DATA + PCM_OFS[snd]); v_rem[v] = PCM_LEN[snd]; v_pan[v] = pan;
}

static u16 pan_of(s16 x)
{
    return x < 50 ? 1 : x > 110 ? 2 : 3;               /* cote 0xA2 / 0xA3 / les deux */
}

/* ------------------------------------------------------------------ jeu */
static void reset_game(void)
{
    u16 i;
    px = 80; py = 128; bank = 0; inv = 120; fire_t = 0; touche_ = 0;
    score = 0; lives = 3; wave_t = 60; wave_n = 0; kills = 0; deaths = 0;
    for (i = 0; i < MAXS; ++i) son_[i] = 0;
    for (i = 0; i < MAXE; ++i) eon[i] = 0;
    for (i = 0; i < MAXB; ++i) bon[i] = 0;
    for (i = 0; i < MAXI; ++i) it[i] = 0;
}

static void impact(s16 x, s16 y)
{
    u16 i, k;
    k = 0;
    for (i = 0; i < MAXI; ++i) if (it[i] < it[k]) k = i;
    ix[k] = x; iy[k] = y; it[k] = 20;
}

static void tire(s16 x, s16 y, u16 vitesse)
{
    u16 i;
    s16 dx, dy, m;
    for (i = 0; i < MAXB; ++i) {
        if (bon[i]) continue;
        dx = (s16)(px - x); dy = (s16)(py - y);
        m = (s16)(iabs(dx) + iabs(dy));
        if (m < 8) m = 8;
        bvx[i] = (s16)((s32)dx * (s16)vitesse / m);
        bvy[i] = (s16)((s32)dy * (s16)vitesse / m);
        bx[i] = (s16)(x << 4); by[i] = (s16)(y << 4); bon[i] = 1;
        return;
    }
}

static void vague(void)
{
    u16 i, k, n;
    s16 x0;
    k = (u16)(wave_n % 4);
    n = (u16)(k == 3 ? 2 : 4);
    x0 = (s16)(24 + (rnd() % 96));
    for (i = 0; i < n && i < MAXE; ++i) {
        eon[i] = 1; ehp[i] = (u16)(2 + wave_n / 6); et[i] = 0; eflash[i] = 0;
        ewait[i] = (u16)(i * (k == 0 ? 22 : 16));
        if (k == 0) { etype[i] = T_SINE; ebase[i] = x0; ex[i] = (s16)(x0 << 4); ey[i] = -16 << 4; evy[i] = 16; evx[i] = 0; }
        else if (k == 1) { etype[i] = T_DIAG; ex[i] = -16 << 4; ey[i] = 8 << 4; evx[i] = 22; evy[i] = 14; }
        else if (k == 2) { etype[i] = T_DIAG; ex[i] = 176 << 4; ey[i] = 8 << 4; evx[i] = -22; evy[i] = 14; }
        else { etype[i] = T_HOVER; ex[i] = (s16)((40 + i * 80) << 4); ey[i] = -16 << 4; evx[i] = 0; evy[i] = 20; }
    }
    ++wave_n;
    wave_t = (u16)(wave_n < 12 ? 300 - wave_n * 12 : 156);
    if (wave_n > 1) pcm(PCM_VAGUE, 1, 3);
    num(0, 18, wave_n, 2);
}

static void ennemis(void)
{
    u16 i, j, chance;
    s16 x, y;
    chance = (u16)(3 + wave_n);
    if (chance > 18) chance = 18;
    for (i = 0; i < MAXE; ++i) {
        if (!eon[i]) continue;
        if (ewait[i]) { --ewait[i]; continue; }
        ++et[i];
        if (eflash[i]) --eflash[i];
        if (etype[i] == T_SINE) {
            ey[i] += evy[i];
            ex[i] = (s16)((ebase[i] + SINUS[(et[i] >> 2) & 31]) << 4);
        } else if (etype[i] == T_DIAG) {
            ex[i] += evx[i]; ey[i] += evy[i];
        } else {
            if (et[i] < 70) ey[i] += evy[i] - (s16)(et[i] / 4);
            else if (et[i] > 200) ey[i] += 24;
            if (et[i] == 80 || et[i] == 120 || et[i] == 160) tire((s16)(ex[i] >> 4), (s16)(ey[i] >> 4), 28);
        }
        x = (s16)(ex[i] >> 4); y = (s16)(ey[i] >> 4);
        if (y > 168 || x < -24 || x > 184) { eon[i] = 0; continue; }
        if (etype[i] != T_HOVER && y > 4 && y < 100 && (rnd() & 1023) < chance) tire(x, y, 22);
        /* tirs du joueur */
        for (j = 0; j < MAXS; ++j) {
            if (!son_[j]) continue;
            if (iabs((s16)(sx[j] - x)) < 10 && iabs((s16)(sy[j] - y)) < 12) {
                son_[j] = 0;
                if (ehp[i] > 1) { --ehp[i]; eflash[i] = 8; pcm(PCM_TOUCHE, 1, pan_of(x)); }
                else {
                    eon[i] = 0; impact(x, y); ++kills; score += 10;
                    pcm(PCM_BOUM, (u16)(2 + boum_v), pan_of(x)); boum_v ^= 1;
                    hud_score();
                }
                break;
            }
        }
        if (!eon[i]) continue;
        /* choc avec le joueur */
        if (!inv && state == ST_PLAY && iabs((s16)(x - px)) < 11 && iabs((s16)(y - py)) < 11) {
            eon[i] = 0; impact(x, y);
            touche_ = 1;                               /* traite dans play() */
        }
    }
}

static void balles(void)
{
    u16 i;
    s16 x, y;
    for (i = 0; i < MAXB; ++i) {
        if (!bon[i]) continue;
        bx[i] += bvx[i]; by[i] += bvy[i];
        x = (s16)(bx[i] >> 4); y = (s16)(by[i] >> 4);
        if (x < -8 || x > 164 || y < -8 || y > 156) { bon[i] = 0; continue; }
        if (!inv && state == ST_PLAY && iabs((s16)(x - px)) < 4 && iabs((s16)(y - py)) < 5) { bon[i] = 0; touche_ = 1; }
    }
}

static void play(void)
{
    u16 i, sp;
    sp = (u16)((keys & K_B) ? 1 : 2);                  /* B : deplacement fin */
    if (keys & K_LEFT) { px -= (s16)sp; if (bank > -8) --bank; }
    else if (keys & K_RIGHT) { px += (s16)sp; if (bank < 8) ++bank; }
    else if (bank) bank += bank > 0 ? -1 : 1;
    if (keys & K_UP) py -= (s16)sp;
    if (keys & K_DOWN) py += (s16)sp;
    if (px < 10) px = 10;
    if (px > 150) px = 150;
    if (py < 20) py = 20;
    if (py > 140) py = 140;
    if (fire_t) --fire_t;
    if ((keys & K_A) && !fire_t) {
        for (i = 0; i < MAXS; ++i) if (!son_[i]) { son_[i] = 1; sx[i] = px; sy[i] = (s16)(py - 14); break; }
        fire_t = 7; ++shots_fired;
        son_sfx(SFX_TIR, 0);
    }
    for (i = 0; i < MAXS; ++i) if (son_[i]) { sy[i] -= 5; if (sy[i] < -16) son_[i] = 0; }
    if (touche_) {                                     /* touche ce tour-ci */
        touche_ = 0;
        impact(px, py); pcm(PCM_MORT, 3, 3); ++deaths;
        for (i = 0; i < MAXB; ++i) bon[i] = 0;
        if (--lives == 0) {
            state = ST_OVER; st_t = 0; inv = 0;
            if (score > best) best = score;
            son_musique(SONG_FIN, SONG_FIN_LEN, SONG_FIN_LOOP);
            hud();
        } else { inv = 150; px = 80; py = 128; num(0, 15, lives, 1); }   /* seul le chiffre change */
    } else if (inv) --inv;
    if (wave_t) --wave_t;
    else vague();
}

static void game(void)
{
    u16 i;
    ++st_t;
    for (i = 0; i < MAXI; ++i) if (it[i]) --it[i];
    switch (state) {
    case ST_TITLE:
        if ((st_t & 31) == 0) hud();
        if (press & K_A) { reset_game(); state = ST_PLAY; st_t = 0; hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        break;
    case ST_PLAY:
        play();
        ennemis();
        balles();
        break;
    case ST_OVER:
        ennemis(); balles();
        if (st_t == 100) hud();
        if (st_t > 100 && (press & K_A)) { state = ST_TITLE; st_t = 0; hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        break;
    }
}

/* ------------------------------------------------------------------ dessin */
/* Pose une image de sprites dans l'OAM fantome. Pas de test de bord : les positions bouclent
 * sur 8 bits dans le K2GE (x = -4 -> 252 : la case deborde bien a gauche), et les objets sont
 * retires avant d'atteindre la zone qui reapparaitrait. */
static void spr(u16 img, s16 x, s16 y, u16 mirror, u16 w8)
{
    const u8 __far *d;
    u8 *o;
    u8 *pl;
    u16 n;
    u8 bx_, by_, fl, w;
    n = SPR_N[img];
    if (nspr + n > 64) n = (u16)(64 - nspr);
    d = SPR_D + SPR_ST[img] * 5;
    o = (u8 *)(SHOAM + nspr * 4);
    pl = (u8 *)(SHPAL + nspr);
    nspr += n;
    bx_ = (u8)x; by_ = (u8)y; fl = (u8)(mirror ? 0x80 : 0); w = (u8)w8;
    if (fl) {
        while (n--) {
            o[0] = d[3]; o[1] = (u8)(d[2] ^ 0x80); o[2] = (u8)(bx_ + (u8)(w - d[0])); o[3] = (u8)(by_ + d[1]);
            *pl++ = d[4]; o += 4; d += 5;
        }
    } else {
        while (n--) {
            o[0] = d[3]; o[1] = d[2]; o[2] = (u8)(bx_ + d[0]); o[3] = (u8)(by_ + d[1]);
            *pl++ = d[4]; o += 4; d += 5;
        }
    }
}

static void draw(void)
{
    u16 i, b;
    nspr = 0;
    for (i = 0; i < MAXB; ++i) if (bon[i]) spr(I_ORB, (s16)((bx[i] >> 4) - 4), (s16)((by[i] >> 4) - 4), 0, 0);
    if (state == ST_PLAY && !(inv && (inv & 4))) {
        b = (u16)(iabs(bank) >> 2);                    /* 0, 1, 2 : droit, virage 1, virage 2 */
        if (b > 2) b = 2;
        spr((u16)(I_SHIP + b * 3 + (frame >> 2) % 3), (s16)(px - 12), (s16)(py - 12), bank < 0, 16);
    }
    for (i = 0; i < MAXE; ++i) {
        if (!eon[i] || ewait[i]) continue;
        spr((u16)(I_DRONE + (eflash[i] ? 4 + ((frame >> 1) & 1) : (frame >> 3) & 3)),
            (s16)((ex[i] >> 4) - 8), (s16)((ey[i] >> 4) - 8), 0, 8);
    }
    for (i = 0; i < MAXS; ++i) if (son_[i]) spr((u16)(I_TIR + ((frame >> 2) & 1)), (s16)(sx[i] - 4), (s16)(sy[i] - 8), 0, 0);
    for (i = 0; i < MAXI; ++i) if (it[i]) spr((u16)(I_IMP + (20 - it[i]) / 4), (s16)(ix[i] - 8), (s16)(iy[i] - 8), 0, 8);
    for (i = nspr; i < 64; ++i) R16(SHOAM + i * 4) = 0;
}

/* ------------------------------------------------------------------ HUD (plan 1) */
static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9000 + (row * 32 + c0) * 2) = ch ? (u16)(FONT_BASE + ch - 32) : 0;
}

static void text(u16 row, u16 c0, const char __far *s)
{
    while (*s) { putc_(row, c0, (u16)(u8)*s++); ++c0; }
}

static void num(u16 row, u16 c0, u16 v, u16 digits)
{
    u16 i;
    for (i = digits; i > 0; --i) { putc_(row, (u16)(c0 + i - 1), (u16)('0' + v % 10)); v /= 10; }
}

static void clear_row(u16 r)
{
    u16 c;
    for (c = 0; c < 20; ++c) putc_(r, c, 0);
}

static void hud_score(void)
{
    num(0, 1, score, 5);
}

static void hud(void)
{
    u16 c;
    clear_row(8); clear_row(10); clear_row(12);
    for (c = 0; c < 20; ++c) putc_(0, c, ' ');
    if (state == ST_TITLE) {
        text(0, 1, "RECORD"); num(0, 8, best, 5); putc_(0, 13, '0');
        text(8, 7, " ECLAT ");
        if (st_t & 32) text(10, 3, " APPUIE SUR A ");
        text(12, 2, " A:TIR  B:PRECIS ");
        return;
    }
    num(0, 1, score, 5); putc_(0, 6, '0');
    text(0, 10, "VIES"); num(0, 15, lives, 1);
    text(0, 17, "V"); num(0, 18, wave_n, 2);
    if (state == ST_OVER) {
        text(8, 5, " PERDU ! ");
        if (st_t >= 100) text(10, 2, " A : RECOMMENCER ");
    }
}
