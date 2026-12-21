/* VIRAGE - petit jeu NGPC : course de karts en "mode 7", TROIS labos de
 * labs/ reunis (deja reunis dans la maquette mode7-lod) et transformes en jeu :
 *  - mode7-floor / mode7-lod : le sol (circuit en perspective qui avance et tourne) redessine par le
 *    TLCS-900 a 30 images/s (m7.asm du labo, copie en RAM 0x5800) ; les 16 lignes lointaines en
 *    blocs 4x2 (cachees par la brume) ; double tampon, 160 tuiles copiees en VBlank ;
 *  - mode7-fog / two-dma-colours : 2 canaux micro-DMA par ligne : couleurs du sol qui se fondent
 *    dans la brume avec la distance (canal 0 -> 0x8282) et fond = degrade du ciel (canal 1 -> 0x83E0) ;
 *  - z80-music-player : la musique sur le Z80 (..\son.inc).
 * Le jeu (kart, 3 rivaux projetes en perspective, tours, classement) tient dans le ~27 % de CPU que
 * le niveau de detail laisse libre. Un pas de jeu par image de sol dessinee (30 par seconde) ; les
 * sprites de chaque image sont prepares dans l'OAM fantome de SON tampon et montres avec elle.
 * RAM fixe : 0x5800 m7.asm ; 0x5C00 / 0x5D40 OAM fantomes ; 0x6000..0x601F m7.asm ;
 * 0x6020..0x6029 vcopy ; 0x6040..0x6053 dma2.asm. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "assets.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define RAM_M7 0x5800UL
#define FLOOR_VRAM (0xA000UL + FLOOR_BASE * 16)
#define SHOAM0 0x5C00UL
#define SHOAM(b) ((b) ? 0x5D40UL : 0x5C00UL)
#define JL 16
#define NRIV 3
#define LAPS 3
#define VMAX 560
#define VHERBE 230
#define CAMD 27                     /* le kart est 27 texels devant la camera (bas de l'ecran) */

enum { ST_TITLE, ST_COUNT, ST_RACE, ST_FINISH };

extern void m7_draw(void);
extern void m7_end(void);
extern void vcopy(void);
extern void dma2_arm(void);

volatile u16 frame, need, busy, wbuf, rbuf, last_req, late, shown;
volatile u16 ready[2], made_a[2];
u8 fbuf0[NTILES * 16], fbuf1[NTILES * 16];
#define FBUF(b) ((b) ? fbuf1 : fbuf0)
u16 state, st_t, race_t, best_t, steps, m_max, m_late, m_work, m_step, m_a, l0, f1;
u16 kx, ky, ka, pidx, plap, pcp, place, finish_place, nfin, grass_t;
s16 spd, steer;
u16 cam_u, cam_v;
u16 ri[NRIV], rf[NRIV], rlap[NRIV], rsp[NRIV], rcp[NRIV];
s16 rlat[NRIV], bump_t;
u16 hud_lap, hud_place, hud_sec, last_state;   /* last_state : pas de static initialise (RAM effacee au boot) */
u16 nspr, used[2];      /* sprites poses a la derniere image de chaque tampon */
u8 *oam;
u8 *opal;

static void __interrupt vblank(void);
static void step(void);
static void sprites(u16 b);
static void text(u16 row, u16 c0, const char __far *s);
static void num(u16 row, u16 c0, u16 v, u16 digits);
static void hud(void);

/* position depuis le debut de la VBlank (le compteur frame change a la ligne 152) */
static u16 vpos(void) { u16 l; l = R8(0x8009); return (u16)(l >= 152 ? l - 152 : l + 47); }

static s16 sn(u16 a) { return (s16)SIN[a & 255]; }
static s16 cs(u16 a) { return (s16)SIN[(a + 64) & 255]; }

static void draw_floor(u8 *dst)
{
    R16(0x601C) = (u16)(32 - JL);          /* seuil LOD (pas 0x6014 : dans le long 0x6012) */
    R32(0x6018) = TEX4_ADDR;
    R16(0x6000) = cam_u; R16(0x6002) = cam_v;
    R32(0x6004) = (u32)dst;
    R32(0x6008) = TEX_ADDR;
    R32(0x600C) = ROWS_ADDR + ((u32)(ka >> 8) << 8);     /* pas de multiplication longue */
    ((void (*)(void))RAM_M7)();
}

static u16 texel(u16 x, u16 y)              /* 0 / 1 herbe, 2 piste, 3 blanc */
{
    return (u16)(*(const u8 __far *)(TEX_ADDR + ((u32)(y >> 8) << 8) + (x >> 8)) / 5);
}

static void reset_race(void)
{
    u16 i;
    pidx = 0; plap = 0; pcp = 0; spd = 0; steer = 0;
    kx = PATH_X[0]; ky = PATH_Y[0]; ka = (u16)PATH_A[0] << 8;
    for (i = 0; i < NRIV; ++i) {
        ri[i] = (u16)(8 + i * 9); rf[i] = 0; rlap[i] = 0; rcp[i] = 0;
        rlat[i] = (s16)(i == 1 ? 0 : (i == 0 ? -6 : 6));
        rsp[i] = (u16)(420 + i * 30);
    }
    race_t = 0; nfin = 0; finish_place = 0; bump_t = 0; grass_t = 0;
}

void main(void)
{
    u16 i, r, c, f0;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 24; ++i) R16(0xA000 + 16 + i * 2) = SKY[i];             /* tuiles 1..3 */
    for (i = 0; i < NSPRT * 8; ++i) R16(0xA000 + SPR_FIRST * 16 + i * 2) = SPR_TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < NTILES * 8; ++i) R16(FLOOR_VRAM + i * 2) = 0;
    for (r = 0; r < 8; ++r)                            /* sol : plan 1, rangees 11..18 */
        for (c = 0; c < 20; ++c) R16(0x9000 + ((11 + r) * 32 + c) * 2) = (u16)(FLOOR_BASE + r * 20 + c);
    for (c = 0; c < 32; ++c) {                         /* montagnes : plan 2, rangees 9..10 */
        R16(0x9800 + (9 * 32 + c) * 2) = (u16)((c % 4) == 1 ? 1 : (c % 4) == 2 ? 2 : 0);
        R16(0x9800 + (10 * 32 + c) * 2) = 3;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = FOG0[0]; R16(0x8284) = FOG0[1]; R16(0x8286) = 0xFFF;  /* plan 1 pal 0 : sol */
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x444; R16(0x828E) = 0x521;   /* plan 1 pal 1 : texte */
    R16(0x8304) = 0x845; R16(0x8306) = 0xCBB;                        /* plan 2 pal 0 : montagnes */
    for (i = 0; i < NSPAL * 4; ++i) R16(0x8200 + i * 2) = SPAL[i];
    R16(0x83E0) = FOG1[0];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 0x280; i += 2) R16(SHOAM0 + i) = 0;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {   /* code chaud en RAM : m7.asm est relogeable */
        const u8 __far *src;
        u16 n;
        src = (const u8 __far *)m7_draw;
        n = (u16)((u32)m7_end - (u32)m7_draw);
        for (i = 0; i < n; ++i) R8(RAM_M7 + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    state = ST_TITLE; st_t = 0; best_t = 0;
    reset_race();
    last_state = 99;
    hud();
    wbuf = 0; rbuf = 0; need = 1;
    /* Timer0 compte la broche HBlank, Timer1 compte Timer0 ; TREG0 = TREG1 = 1 : INTT0 et INTT1 a
     * chaque ligne, niveau 0 : seul le micro-DMA les prend (labo two-dma-colours) */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interruptions au DEBUT d'une VBlank */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (need) {                                    /* une image : un pas de jeu + son sol */
            u16 b;
            need = 0; busy = 1;
            b = wbuf;
            f0 = frame; l0 = vpos();
            step();
            m_a = (u16)((frame - f0) * 199 + vpos() - l0);
            sprites(b);
            f1 = frame;
            m_step = (u16)((f1 - f0) * 199 + vpos() - l0);   /* jeu + sprites, en lignes */
            draw_floor(FBUF(b));
            made_a[b] = ka >> 8;
            ready[b] = 1; wbuf = (u16)(b ^ 1); busy = 0;
            m_work = (u16)((frame - f0) * 199 + vpos() - l0);   /* image entiere, en lignes (~) */
            if (m_work > m_max && state == ST_RACE) m_max = m_work;
            hud();
        }
    }
}

static void __interrupt vblank(void)
{
    son_vblank();                                      /* horloge du Z80 en premier */
    R8(0x6F) = 0x4E;
    ++frame;
    R32(0x6040) = (u32)FOG0; R32(0x6044) = (u32)FOG1;
    dma2_arm();                                        /* avant la ligne 198 : l'entree 0 y tombe */
    if (ready[rbuf]) {                                 /* le sol (2560 octets) puis l'OAM de la meme image */
        R32(0x6020) = (u32)FBUF(rbuf); R32(0x6024) = FLOOR_VRAM; R16(0x6028) = NTILES * 8;
        vcopy();
        R32(0x6020) = SHOAM(rbuf); R32(0x6024) = 0x8800UL; R16(0x6028) = 128;
        vcopy();
        R32(0x6020) = SHOAM(rbuf) + 256; R32(0x6024) = 0x8C00UL; R16(0x6028) = 32;
        vcopy();
        R8(0x8034) = (u8)made_a[rbuf];                 /* les montagnes suivent le cap */
        ready[rbuf] = 0; rbuf ^= 1; ++shown;
    } else if ((u16)(frame - last_req) > 2 && state == ST_RACE) ++late;
    if (!busy && !need && !ready[wbuf] && (u16)(frame - last_req) >= 2) { need = 1; last_req = frame; }
}

/* ---------------------------------------------------------------- jeu (un pas = 1/30 s) */
static u16 near_idx(u16 from, u16 x, u16 y)
{
    u16 j, k, best;
    s16 dx, dy;
    u16 d, bd;
    best = from; bd = 0xFFFF;
    for (k = 0; k < 9; ++k) {                         /* le kart avance de 2,2 texels au plus par pas */
        j = (u16)(from + NPATH - 2 + k);
        if (j >= NPATH) j -= NPATH;
        if (j >= NPATH) j -= NPATH;                    /* from + 6 peut aussi depasser */
        dx = (s16)((s16)(x - PATH_X[j]) >> 8); dy = (s16)((s16)(y - PATH_Y[j]) >> 8);
        d = (u16)(dx * dx + dy * dy);
        if (d < bd) { bd = d; best = j; }
    }
    return best;
}

static u16 progress(u16 lap, u16 idx) { return (u16)(lap * NPATH + idx); }

static void step(void)
{
    u16 keys, i, tx, nb;
    s16 c, s;
    keys = R8(0x6F82);
    ++st_t; ++steps;
    if (state == ST_TITLE) {                           /* demonstration : la camera suit le trajet */
        pidx = (u16)(pidx + 2 >= NPATH ? pidx + 2 - NPATH : pidx + 2);
        kx = PATH_X[pidx]; ky = PATH_Y[pidx];
        ka = (u16)(ka + (s16)((s16)(((u16)PATH_A[pidx] << 8) - ka) >> 3));
        if (st_t > 20 && (keys & 0x10)) {
            reset_race(); state = ST_COUNT; st_t = 0;
            son_stop();
        }
    } else if (state == ST_COUNT) {
        if (st_t == 1 || st_t == 31 || st_t == 61) son_sfx(SFX_BIP, 2);
        if (st_t == 91) { son_sfx(SFX_GO, 3); state = ST_RACE; st_t = 0; son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
    }
    if (state == ST_RACE || state == ST_FINISH) {
        u16 auto_ = (state == ST_FINISH);
        if (state == ST_RACE) ++race_t;
        /* commandes (apres l'arrivee : pilote automatique vers le trajet) */
        if (!auto_) {
            if (keys & 0x10) spd += 10; else spd -= 4;
            if (keys & 0x20) spd -= 26;
            steer = 0;
            if (keys & 4) steer = -1;
            if (keys & 8) steer = 1;
        } else {
            s16 da;
            spd += 6;
            da = (s16)(((u16)PATH_A[(pidx + 6) % NPATH] << 8) - ka);
            steer = (s16)(da > 0x200 ? 1 : (da < -0x200 ? -1 : 0));
        }
        tx = texel(kx, ky);
        if (tx < 2) {                                  /* herbe : ralentit */
            if (spd > VHERBE) spd -= 30;
            if ((steps & 7) == 0 && spd > 80) son_sfx(SFX_HERBE, 0);
        }
        if (spd > VMAX) spd = VMAX;
        if (spd < 0) spd = 0;
        if (steer) {
            s16 turn;
            turn = (s16)(spd > 200 ? 0x400 : spd * 5);
            ka = (u16)(ka + (steer > 0 ? turn : -turn));
        }
        c = cs(ka >> 8); s = sn(ka >> 8);
        kx = (u16)(kx + (s16)(((s32)c * spd) >> 8));
        ky = (u16)(ky + (s16)(((s32)s * spd) >> 8));
        /* avance du joueur sur le trajet, tours */
        nb = near_idx(pidx, kx, ky);
        if (nb < 60 && pidx > NPATH - 60 && pcp) { ++plap; pcp = 0; if (plap < LAPS) son_sfx(SFX_TOUR, 2); }
        if (nb > NPATH / 2 - 40 && nb < NPATH / 2 + 40) pcp = 1;
        pidx = nb;
        /* rivaux : avancent sur le trajet ; elastique leger selon l'ecart au joueur */
        for (i = 0; i < NRIV; ++i) {
            u16 a, sp;
            s16 gap;
            if (state == ST_FINISH && rlap[i] >= LAPS && ri[i] > 60) continue;
            gap = (s16)(progress(rlap[i], ri[i]) - progress(plap, pidx));
            sp = rsp[i];
            if (gap > 120) sp -= 60;
            else if (gap < -160) sp += 50;
            a = (u16)(rf[i] + sp);
            ri[i] += a >> 8; rf[i] = a & 255;
            if (ri[i] >= NPATH) { ri[i] -= NPATH; if (rcp[i]) { ++rlap[i]; rcp[i] = 0; if (rlap[i] == LAPS) ++nfin; } }
            if (ri[i] > NPATH / 2 - 40 && ri[i] < NPATH / 2 + 40) rcp[i] = 1;
        }
        /* classement */
        place = 1;
        for (i = 0; i < NRIV; ++i) if (progress(rlap[i], ri[i]) > progress(plap, pidx)) ++place;
        if (state == ST_RACE && plap >= LAPS) {
            state = ST_FINISH; st_t = 0; finish_place = (u16)(nfin + 1);
            if (finish_place == 1 && (!best_t || race_t < best_t)) best_t = race_t;
            son_musique(SONG_ARRIVEE, SONG_ARRIVEE_LEN, SONG_ARRIVEE_LOOP);
        }
        if (state == ST_FINISH && st_t > 150 && (keys & 0x10)) {
            state = ST_TITLE; st_t = 0; spd = 0;
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
    }
    cam_u = (u16)(kx - CAMD * cs(ka >> 8));
    cam_v = (u16)(ky - CAMD * sn(ka >> 8));
}

/* ---------------------------------------------------------------- sprites (OAM fantome du tampon b) */
static void put(u16 img, s16 x, s16 y)
{
    const u8 __far *d;
    u16 n;
    n = SPR_N[img];
    if (nspr + n > 64) n = (u16)(64 - nspr);
    d = SPR_D + SPR_ST[img] * 5;
    nspr += n;
    while (n--) {
        oam[0] = d[3]; oam[1] = d[2]; oam[2] = (u8)(x + (s8)d[0]); oam[3] = (u8)(y + (s8)d[1]);
        *opal++ = d[4]; oam += 4; d += 5;
    }
}

static void sprites(u16 b)
{
    u16 i, j, ord[NRIV];
    s16 zz[NRIV], xs[NRIV], ys[NRIV];
    u16 sz[NRIV];
    s16 c, s;
    oam = (u8 *)SHOAM(b); opal = (u8 *)(SHOAM(b) + 256); nspr = 0;
    c = cs(ka >> 8); s = sn(ka >> 8);
    if (state != ST_TITLE) put(0, (s16)(80 + steer * 2), 151);    /* le joueur, devant tout */
    for (i = 0; i < NRIV; ++i) {
        s16 dx, dy, z16, l16, nx, ny, inv;
        u16 p;
        p = ri[i];
        nx = (s16)-sn(PATH_A[p]); ny = cs(PATH_A[p]);
        /* position relative a la camera, en 1/16 de texel */
        dx = (s16)((s16)((u16)(PATH_X[p] + rlat[i] * nx) - cam_u) >> 4);
        dy = (s16)((s16)((u16)(PATH_Y[p] + rlat[i] * ny) - cam_v) >> 4);
        z16 = (s16)(((s32)dx * c + (s32)dy * s) >> 8);
        l16 = (s16)(((s32)dy * c - (s32)dx * s) >> 8);
        zz[i] = z16; sz[i] = 9;
        if (z16 > 20 * 16 && z16 < 150 * 16) {
            inv = (s16)(30720U / (u16)z16);            /* = 1920 / z : decalage de la ligne de sol */
            ys[i] = (s16)(80 + inv);
            {   /* x = l x 80 / z = l16 x inv / 384 : deux produits 16 x 16 (pas de multiplication longue en lib) */
                s16 q;
                q = (s16)(((s32)l16 * inv) >> 6);
                xs[i] = (s16)(80 + q / 6);                 /* q = l16 x inv / 64 ; / 6 -> / 384 */
            }
            sz[i] = (u16)(z16 < 36 * 16 ? 1 : (z16 < 64 * 16 ? 2 : 3));
            /* choc avec le joueur (le kart est a z = 27) */
            if (state == ST_RACE && z16 < (CAMD + 5) * 16 && z16 > (CAMD - 4) * 16 && l16 < 7 * 16 && l16 > -7 * 16) {
                if (!bump_t) { son_sfx(SFX_CHOC, 3); bump_t = 20; spd = (s16)(spd >> 1); }
            }
        }
        ord[i] = i;
    }
    if (bump_t) --bump_t;
    for (i = 0; i < NRIV; ++i)                         /* du plus proche au plus lointain */
        for (j = (u16)(i + 1); j < NRIV; ++j)
            if (zz[ord[j]] < zz[ord[i]]) { u16 t_; t_ = ord[i]; ord[i] = ord[j]; ord[j] = t_; }
    for (i = 0; i < NRIV; ++i) {
        j = ord[i];
        if (sz[j] < 4 && xs[j] > -16 && xs[j] < 176) put((u16)((j + 1) * 4 + sz[j]), xs[j], ys[j]);
    }
    for (i = nspr; i < used[b]; ++i) { oam[0] = 0; oam[1] = 0; oam += 4; }   /* seulement ce qui reste */
    used[b] = nspr;
}

/* ---------------------------------------------------------------- HUD (plan 1, rangees du ciel) */
static void putc_(u16 row, u16 col, u16 ch)
{
    R16(0x9000 + (row * 32 + col) * 2) = (u16)((ch == ' ' ? FONT_BASE : ch + FONT_BASE - 32) | (1 << 9));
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

static void clear_row(u16 row)
{
    u16 i;
    for (i = 0; i < 20; ++i) R16(0x9000 + (row * 32 + i) * 2) = 0;
}

static void time_at(u16 row, u16 col, u16 t30)
{
    u16 sec;
    sec = t30 / 30;
    num(row, col, sec / 60, 1); putc_(row, (u16)(col + 1), ':'); num(row, (u16)(col + 2), sec % 60, 2);
    putc_(row, (u16)(col + 4), '.'); num(row, (u16)(col + 5), (u16)((t30 % 30) / 3), 1);
}

static void hud(void)
{
    if (state != last_state) {
        clear_row(0); clear_row(1); clear_row(4); clear_row(5); clear_row(6);
        last_state = state; hud_lap = 99; hud_place = 99; hud_sec = 0xFFFF;
        if (state == ST_TITLE) {
            text(1, 7, "VIRAGE");
            text(5, 4, "A : DEPART");
            if (best_t) { text(6, 3, "RECORD "); time_at(6, 10, best_t); }
        }
        if (state == ST_FINISH) {
            text(4, 6, "ARRIVEE");
            text(5, 3, "PLACE "); num(5, 9, finish_place, 1); putc_(5, 10, '/'); num(5, 11, NRIV + 1, 1);
            text(6, 3, "TEMPS "); time_at(6, 9, race_t);
        }
    }
    if (state == ST_COUNT) {
        if (st_t == 1) text(5, 9, "3");
        if (st_t == 31) text(5, 9, "2");
        if (st_t == 61) text(5, 9, "1");
    }
    if (state == ST_RACE) {
        if (st_t == 1) text(5, 8, "GO !");
        if (st_t == 40) clear_row(5);
        if (plap != hud_lap) { hud_lap = plap; text(0, 0, "TOUR"); num(0, 5, plap + 1 > LAPS ? LAPS : plap + 1, 1); putc_(0, 6, '/'); num(0, 7, LAPS, 1); }
        if (place != hud_place) { hud_place = place; text(1, 0, "POS"); num(1, 5, place, 1); putc_(1, 6, '/'); num(1, 7, NRIV + 1, 1); }
        if (race_t / 3 != hud_sec) { hud_sec = race_t / 3; time_at(0, 13, race_t); }
    }
}
