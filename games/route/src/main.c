/* ROUTE - petit jeu NGPC : course pseudo-3D. Technique : z80-scroll-tables (R&D
 * labs/) : le Z80 calcule a chaque image, dans SA RAM, la table raster (defilement H et
 * V du plan 2, une valeur par ligne : virage, decalage du joueur, bandes qui defilent) PUIS joue
 * la musique ; le micro-DMA (canal 0, HBlank) la verse dans 0x8034/0x8035. Le TLCS-900 ne fait
 * que la logique du jeu, les sprites et 9 octets de parametres par image.
 * Le TLCS lit dans la table du Z80 le centre de la route aux lignes des rivaux et du decor.
 * RAM fixe : 0x5600..0x573F OAM fantome (gfx.asm), 0x6000..0x6013 copper.asm. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
#include "assets.h"
#include "z80img.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SHOAM 0x5600
#define SHPAL 0x5700

extern void copper_arm(void);
extern void oam_flush(void);

#define K_UP 0x01
#define K_DOWN 0x02
#define K_LEFT 0x04
#define K_RIGHT 0x08
#define K_A 0x10
#define K_B 0x20

enum { ST_TITLE, ST_COUNT, ST_RACE, ST_OVER, ST_WIN };
#define NRIV 5
#define SPD_MAX 1536
#define SPD_HERBE 640
#define ETAPE_LEN 9000U
#define NETAPES 4

/* circuit : (longueur en unites, courbe) ; boucle */
static const u16 __far TRK_LEN[] = { 600, 900, 500, 700, 400, 800, 600, 500, 900, 400, 700, 600, 500, 800 };
static const s16 __far TRK_CRV[] = { 0, 45, 0, -60, -22, 0, 70, 0, -40, 55, -70, 0, 30, -28 };
#define NSEG 14

volatile u16 frame, ready;
u16 state, st_t, keys, prev, press, seed, lag, worst;
u16 spd, zacc, seg, segpos, tim, etape, depasses, msg_t, msg_id, shake;
u16 dist;                       /* distance parcourue (unites, modulo 65536) */
u8 pos8;
s16 px, curv, crv_tgt, skyacc;
u16 rz[NRIV], rsp[NRIV], racc[NRIV];
s16 rlane[NRIV], rlast[NRIV];
u8 rvar[NRIV];
s16 snap_dz[NRIV], snap_lane[NRIV];
u16 snap_dist, snap_valid;
s16 p_x0, p_d0, p_curv;
u8 p_skyx;
u16 done_seen, nspr;

static void __interrupt vblank(void);
static void hud(void);
static void text(u16 row, u16 c0, const char __far *s);
static void num(u16 row, u16 c0, u16 v, u16 digits);
static void game(void);
static void draw(void);
static void reset_course(void);

static u16 rnd(void)
{
    seed = (u16)(seed * 25173U + 13849U);
    return seed;
}

void main(void)
{
    u16 i, f0;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;    /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = MAP2[i]; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < NTILES * 8; ++i) R16(0xA010 + i * 2) = TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = i < NPAL2 * 4 ? PAL2[i] : 0;
    for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = 0;
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x222; R16(0x8286) = 0x0CF;   /* police : blanc, ombre, jaune */
    for (i = 0; i < 64; ++i) R16(0x8200 + i * 2) = i < NSPAL * 4 ? SPAL[i] : 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = BG_COL;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x5A17;
    son_init(Z80_IMAGE, Z80_IMAGE_LEN);
    son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
    reset_course();
    state = ST_TITLE;
    hud();
    R8(Z_GO) = 1;
    /* Timer0 : broche HBlank, INTT0 a chaque ligne (DMA seule, niveau 0) ; reglage des labos */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    R8(0x20) = 0x83;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;          /* interruptions au DEBUT d'une VBlank */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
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
        /* etat AVANT la mise a jour = celui des parametres que le Z80 traite en ce moment */
        for (i = 0; i < NRIV; ++i) { snap_dz[i] = (s16)(rz[i] - dist); snap_lane[i] = rlane[i]; }
        snap_dist = dist; snap_valid = 1;
        game();
        if (!ready) { draw(); ready = 1; }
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
    /* parametres de l'image suivante AVANT l'horloge du Z80 (il les lit apres la musique) */
    R8(Z_X0) = (u8)p_x0; R8(Z_X0 + 1) = (u8)((u16)p_x0 >> 8);
    R8(Z_D0) = (u8)p_d0; R8(Z_D0 + 1) = (u8)((u16)p_d0 >> 8);
    R8(Z_CURV) = (u8)p_curv; R8(Z_CURV + 1) = (u8)((u16)p_curv >> 8);
    R8(Z_POS) = pos8; R8(Z_SKYX) = p_skyx;
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) { oam_flush(); ready = 0; }
    R32(0x6000) = R8(Z_READY) ? 0x7700UL : 0x7500UL;
    copper_arm();
}

/* ------------------------------------------------------------------ course */
static void reset_course(void)
{
    u16 i;
    spd = 0; zacc = 0; seg = 0; segpos = 0; dist = 0; pos8 = 0; px = 0; curv = 0; skyacc = 0;
    tim = 50 * 60; etape = 0; depasses = 0; msg_t = 0; shake = 0;
    for (i = 0; i < NRIV; ++i) {
        rz[i] = (u16)(120 + i * 260);
        rsp[i] = (u16)(700 + (rnd() & 255) + i * 40);
        rlane[i] = (s16)(((i * 7) % 3) * 128 - 128);
        rvar[i] = (u8)(1 + i % 3);
        racc[i] = 0;
        rlast[i] = (s16)rz[i];
    }
    p_x0 = 12288; p_d0 = 0; p_curv = 0; p_skyx = 0;
}

static s16 iabs(s16 v) { return v < 0 ? (s16)-v : v; }

static void avance(u16 units)
{
    u16 i;
    dist += units;
    pos8 = (u8)(pos8 + units);
    segpos += units;
    if (segpos >= TRK_LEN[seg]) { segpos -= TRK_LEN[seg]; if (++seg >= NSEG) seg = 0; }
    (void)i;
}

static void rivals(void)
{
    u16 i;
    s16 dz, before;
    for (i = 0; i < NRIV; ++i) {
        before = rlast[i];
        racc[i] += rsp[i];
        rz[i] += (u16)(racc[i] >> 8); racc[i] &= 255;
        dz = (s16)(rz[i] - dist);
        if (before >= 16 && dz < 16 && state == ST_RACE) { ++depasses; son_sfx(SFX_DEPASSE, 1); hud(); }
        if (dz < -200) {                               /* loin derriere : revient devant */
            rz[i] = (u16)(dist + 700 + (rnd() & 511));
            rlane[i] = (s16)((rnd() % 3) * 128 - 128);
            rsp[i] = (u16)(700 + (rnd() & 511));
            rvar[i] = (u8)(1 + (rnd() % 3));
            dz = (s16)(rz[i] - dist);
        }
        /* choc : la voiture est juste devant le joueur, dans sa voie */
        if (dz >= 14 && dz < 26 && iabs((s16)(rlane[i] - px)) < 110 && spd > rsp[i]) {
            spd = rsp[i] > 200 ? (u16)(rsp[i] - 200) : 0;
            rz[i] += 6;
            shake = 12;
            son_sfx(SFX_CHOC, 3);
        }
        rlast[i] = (s16)(rz[i] - dist);
    }
}

static void race(void)
{
    u16 si;
    s16 v;
    if (keys & K_A) { if (spd < SPD_MAX) spd += 6; }
    else if (spd > 3) spd -= 3; else spd = 0;
    if (keys & K_B) spd = spd > 20 ? (u16)(spd - 20) : 0;
    if (spd > SPD_MAX) spd = SPD_MAX;
    si = (u16)(spd >> 8);
    if (keys & K_LEFT) px -= (s16)(2 + si);
    if (keys & K_RIGHT) px += (s16)(2 + si);
    /* force centrifuge : le virage pousse vers l'exterieur */
    px -= (s16)(curv * (s16)si / 100);
    if (px > 420) px = 420;
    if (px < -420) px = -420;
    if (iabs(px) > 280) {                             /* dans l'herbe */
        if (spd > SPD_HERBE) spd -= 14;
        if ((frame & 7) == 0 && spd > 100) son_sfx(SFX_HERBE, 0);
        shake = 2;
    }
    zacc += spd;
    avance((u16)(zacc >> 8));
    zacc &= 255;
    rivals();
    if (tim) --tim;
    if ((tim % 60) == 59 || (frame & 15) == 0) hud();
    if ((u16)(dist - (etape + 1) * ETAPE_LEN) < 0x8000U) {    /* etape franchie */
        ++etape;
        if (etape >= NETAPES) {
            state = ST_WIN; st_t = 0; son_musique(SONG_FIN, SONG_FIN_LEN, SONG_FIN_LOOP);
        } else {
            tim += 25 * 60; msg_t = 120; msg_id = 1; son_sfx(SFX_ETAPE, 5);
        }
        hud();
    }
    if (!tim && state == ST_RACE) { state = ST_OVER; st_t = 0; son_musique(SONG_RATE, SONG_RATE_LEN, SONG_RATE_LOOP); hud(); }
    (void)v;
}

static void game(void)
{
    s16 t;
    ++st_t;
    if (msg_t) { if (--msg_t == 0) hud(); }
    if (shake) --shake;
    switch (state) {
    case ST_TITLE:
        if ((st_t & 31) == 0) hud();
        if (press & K_A) { reset_course(); state = ST_COUNT; st_t = 0; hud(); son_stop(); }
        break;
    case ST_COUNT:
        if (st_t == 1 || st_t == 61 || st_t == 121) { son_sfx(SFX_BIP, 1); hud(); }
        if (st_t == 181) { state = ST_RACE; st_t = 0; son_sfx(SFX_GO, 2); msg_t = 60; msg_id = 0; hud();
                           son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        rivals();
        break;
    case ST_RACE:
        race();
        break;
    case ST_OVER:
    case ST_WIN:
        if (spd > 8) spd -= 8; else spd = 0;
        zacc += spd; avance((u16)(zacc >> 8)); zacc &= 255;
        rivals();
        if ((st_t & 31) == 0) hud();
        if (st_t > 90 && (press & K_A)) { state = ST_TITLE; st_t = 0; reset_course(); hud(); son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
        break;
    }
    /* courbe : vers la cible du troncon, en douceur */
    crv_tgt = TRK_CRV[seg];
    if ((frame & 1) == 0) { if (curv < crv_tgt) ++curv; else if (curv > crv_tgt) --curv; }
    /* parametres du Z80 : x0 = centre + decalage du joueur (demi-largeur 76 px en bas),
     * d0 = pente de ce decalage (la route retrecit vers l'horizon), courbe, phase des bandes */
    p_x0 = (s16)(12288 + px * 76);
    t = (s16)(px * 21);
    p_d0 = (s16)-(t / 2);                             /* -px * 0,66 px/ligne, en 1/16 */
    p_curv = curv;
    skyacc -= (s16)(curv * (s16)(spd >> 8));
    p_skyx = (u8)((u16)skyacc >> 8);
}

/* ------------------------------------------------------------------ dessin */
static void spr(u16 img, s16 x, s16 y)
{
    const u8 __far *d;
    u16 n, a;
    s16 sx, sy;
    d = SPR_D + SPR_ST[img] * 5;
    n = SPR_N[img];
    while (n--) {
        if (nspr >= 64) return;
        sx = (s16)(x + d[0]); sy = (s16)(y + d[1]);
        if (sx > -8 && sx < 160 && sy > -8 && sy < 152) {
            a = (u16)(SHOAM + nspr * 4);
            R8(a) = d[3]; R8(a + 1) = d[2]; R8(a + 2) = (u8)sx; R8(a + 3) = (u8)sy;
            R8(SHPAL + nspr) = d[4];
            ++nspr;
        }
        d += 5;
    }
}

static u16 table_base(void)
{
    return R8(Z_READY) ? 0x7700 : 0x7500;
}

/* centre de la route a la ligne y, lu dans la table que le Z80 vient de calculer */
static s16 centre(u16 tb, u16 y)
{
    return (s16)(u8)(128 - R8(tb + y * 2));
}

static void draw(void)
{
    u16 i, j, n, tb, y, t, k;
    s16 dz, x, c, hw;
    u16 ord[NRIV + 4];
    s16 odz[NRIV + 4];
    u16 kind[NRIV + 4];
    s16 ox[NRIV + 4];
    u16 w;
    nspr = 0;
    /* la table de cette image : attendre que le Z80 l'ait publiee (sans lire sa RAM en boucle) */
    for (w = 0; w < 40; ++w) {
        u16 d;
        for (d = 0; d < 60; ++d) ;
        if (R8(Z_DONE) != (u8)done_seen) break;
    }
    done_seen = R8(Z_DONE);
    tb = table_base();
    /* joueur */
    spr(0, (s16)(64 + (shake & 2 ? 1 : 0)), (s16)(124 - ((frame & 4) && spd > 900 ? 1 : 0)));
    /* rivaux + decor, tries du plus proche au plus loin */
    n = 0;
    for (i = 0; i < NRIV; ++i) {
        dz = snap_dz[i];
        if (dz >= 20 && dz < 255) { ord[n] = n; odz[n] = dz; kind[n] = i; ++n; }
    }
    for (j = 1; j <= 3; ++j) {                          /* objets tous les 128 unites */
        k = (u16)((snap_dist >> 7) + j);
        dz = (s16)((k << 7) - snap_dist);
        if (dz >= 20 && dz < 255) { ord[n] = n; odz[n] = dz; kind[n] = (u16)(100 + k); ++n; }
    }
    for (i = 1; i < n; ++i) {                           /* tri par insertion (n <= 8) */
        t = ord[i]; j = i;
        while (j && odz[ord[j - 1]] > odz[t]) { ord[j] = ord[j - 1]; --j; }
        ord[j] = t;
    }
    for (i = 0; i < n; ++i) {
        t = ord[i];
        y = LINE_OF[odz[t]];
        if (y < HORIZON + 4 || y > 151) continue;
        c = centre(tb, y);
        hw = HWID[y];
        if (kind[t] < 100) {
            k = kind[t];
            x = (s16)(c + (snap_lane[k] < 0 ? -(hw >> 1) : snap_lane[k] > 0 ? (hw >> 1) : 0));
            if (y >= 126) spr((u16)(rvar[k] * 4), (s16)(x - 16), (s16)(y - 24));
            else if (y >= 100) spr((u16)(rvar[k] * 4 + 1), (s16)(x - 12), (s16)(y - 16));
            else if (y >= 72) spr((u16)(rvar[k] * 4 + 2), (s16)(x - 8), (s16)(y - 12));
            else spr((u16)(rvar[k] * 4 + 3), (s16)(x - 4), (s16)(y - 8));
        } else {
            k = kind[t];
            j = (u16)((k % 5) == 0 ? (TRK_CRV[(seg + 1) % NSEG] >= 0 ? 1 : 2) : 0);   /* panneau ou sapin */
            x = (s16)(hw + (hw >> 1) + 6);
            x = (k & 1) ? (s16)(c + x) : (s16)(c - x);
            if (y >= 112) spr((u16)(16 + j * 3), (s16)(x - 8), (s16)(y - 32));
            else if (y >= 76) spr((u16)(16 + j * 3 + 1), (s16)(x - 4), (s16)(y - 16));
            else spr((u16)(16 + j * 3 + 2), (s16)(x - 4), (s16)(y - 8));
        }
    }
    (void)ox;
    for (i = nspr; i < 64; ++i) R16(SHOAM + i * 4) = 0;
}

/* ------------------------------------------------------------------ HUD (plan 1) */
static void putc_(u16 row, u16 c0, u16 ch)
{
    R16(0x9000 + (row * 32 + c0) * 2) = ch == ' ' ? 0 : (u16)(FONT_BASE + ch - 32);
}

static void text(u16 row, u16 c0, const char __far *s)
{
    u16 c;
    while (*s) { c = (u16)(u8)*s++; putc_(row, c0, c); ++c0; }
}

static void num(u16 row, u16 c0, u16 v, u16 digits)
{
    u16 i, first;
    first = 1;
    for (i = digits; i > 0; --i) {
        putc_(row, (u16)(c0 + i - 1), (first || v) ? (u16)('0' + v % 10) : (u16)' ');
        v /= 10; first = 0;
    }
}

static void clear_row(u16 r)
{
    u16 c;
    for (c = 0; c < 20; ++c) R16(0x9000 + (r * 32 + c) * 2) = 0;
}

static void hud(void)
{
    clear_row(0); clear_row(1); clear_row(8); clear_row(9);
    if (state == ST_TITLE) {
        text(8, 7, "ROUTE");
        if (st_t & 32) text(9, 4, "APPUIE SUR A");
        text(0, 1, "A:GAZ B:FREIN");
        return;
    }
    text(0, 0, "TEMPS"); num(0, 6, (u16)(tim / 60), 2);
    num(0, 12, (u16)(spd / 5), 3); text(0, 16, "KM/H");
    text(1, 0, "ETAPE"); num(1, 6, (u16)(etape < NETAPES ? etape + 1 : NETAPES), 1); text(1, 7, "/4");
    text(1, 10, "DEPASSE"); num(1, 18, depasses, 2);
    if (state == ST_COUNT) {
        num(8, 9, (u16)(3 - st_t / 60), 1);
    } else if (state == ST_RACE && msg_t) {
        if (msg_id == 0) text(8, 8, "GO !");
        else { text(8, 5, "ETAPE !"); text(9, 5, "+25 SEC"); }
    } else if (state == ST_OVER) {
        text(8, 4, "TEMPS ECOULE");
        if (st_t > 90) text(9, 3, "A : RECOMMENCER");
    } else if (state == ST_WIN) {
        text(8, 5, "ARRIVEE !");
        if (st_t > 90) text(9, 3, "A : RECOMMENCER");
    }
}
