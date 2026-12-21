/* CAP COUCHANT - petit jeu NGPC : course "mode 7" a 60 IMAGES/S au soleil couchant.
 * Labos reunis :
 *  - mode7-60fps (nouveau, 20/12) : le sol est dessine DIRECTEMENT dans le jeu de 160 tuiles
 *    qu'on ne voit pas (A = 352..511, B = 192..351) ; la VBlank bascule en reecrivant la carte
 *    (244 mots). m7.asm genere par tools/gen_m7.py (deroule, u:v en 32 bits, ecritures par mot,
 *    3 niveaux de detail). Une image de sol PAR IMAGE ECRAN (60/s) ;
 *  - RESOLUTION DYNAMIQUE (nouveau) : si une image finit trop tard, le niveau de detail monte
 *    (JL 20/4 -> 24/8 -> 32/8) puis redescend quand la marge revient ;
 *  - mode7-fog / two-dma-colours : 2 canaux micro-DMA par ligne : ciel du couchant (fond)
 *    et sol qui se fond dans une brume doree ;
 *  - SPRITES CHAINES en emplacements fixes (jeu 10) : le joueur (12 sprites, 2 couches) et
 *    4 rivaux (2x2 chacun) : une seule position par objet a ecrire ;
 *  - z80-music-player : la musique sur le Z80 (..\son.inc).
 * Voitures : planches dessinees pour un autre jeu de course de Tixul.
 * RAM fixe : 0x45C0 code C chaud (f_ramc) ; 0x5220 m7.asm ; 0x5A00 proj.asm ; 0x6000..0x601F + 0x602C..0x6035 m7.asm (MIP) ; 0x6020..0x6029 vcopy ; 0x6038 camera de la carte lointaine ; 0x6040..0x6053 dma2. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "assets.h"
#include "son.h"
#include "son.inc"
#include "son_rapide.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define RAM_M7 0x5220UL      /* v4 : 0x45C0..0x5204 = code C chaud (f_ramc) */
#define MAP_WORDS 244
#define NRIV 4
#define LAPS 3
#define VMAX 290
#define VHERBE 120
#define CAMD 27                     /* la voiture est 27 texels devant la camera (bas de l'ecran) */
#define OBJ_PL 0                    /* sprites 0..11 : le joueur ; 12 + 4 i : rival i */
#define OFF 200                     /* Y d'une tete cachee (les sprites chaines suivent) */

enum { ST_TITLE, ST_COUNT, ST_RACE, ST_FINISH };

extern void m7_draw(void);
extern void m7_end(void);
extern void vcopy(void);
extern void dma2_arm(void);
extern void proj(void);
extern void proj_end(void);
extern void mapflip(void);
#define RAM_PROJ 0x5A00UL

volatile u16 frame, need, busy, ready, front, shown, late, lod, lod_hold, lod_ups, lod_n[3];
volatile u16 m_t0, m_t0x, m_end, m_end_max, m_game, m_game_max, m_isr, m_isr_max, made_a, made_u, made_v, made_jl, made_jl2;
volatile u16 shown_a, shown_u, shown_v, shown_jl, shown_jl2;
u16 mapimg[2][MAP_WORDS];
u16 state, st_t, race_t, best_t, steps;
u16 kx, ky, ka, pidx, plap, pcp, place, finish_place, nfin;
s16 spd, steer, pose_f;
u16 cam_u, cam_v, cam_uf, cam_vf;
/* camera dans la CARTE LOINTAINE (monde de 512 a demi-resolution, circuit au milieu) : calculee
 * depuis la voiture (toujours dans 0..256), jamais depuis la camera (qui peut deborder) */
#define CAMF(k, t) ((u16)(((k) >> 1) + 0x4000 - ((s16)(CAMD * (t)) >> 1)))
u16 ri[NRIV], rf[NRIV], rlap[NRIV], rsp[NRIV], rcp[NRIV], rprog[NRIV], pprog;
s16 rlat[NRIV], bump_t;
u16 hud_k, hud_lap, hud_place, hud_sec, last_state;
/* objets a poser a la prochaine bascule (meme VBlank que le sol) */
u8 px_[1 + NRIV], py_[1 + NRIV], pview[1 + NRIV], shown_view[1 + NRIV];
u8 shoam[28 * 4], shoam2[28 * 4];   /* OAM fantome des 28 sprites, DOUBLE : copiee d'un bloc a la bascule */
u8 shown_view2[1 + NRIV];
u8 *so, *sv;                        /* tampon d'objets en cours d'ecriture et ses vues */
u16 cur, made_ob, g_est;
/* v4 : un niveau plus fin (16/4) pay? par le sol d'abord + le code chaud en RAM ; 32/8 ne servait plus */
static const u16 COSTL[3] = {150, 138, 125};   /* lignes d'une image de sol par niveau (labo mode7-60fps) */
static const u8 JLT[3] = {16, 20, 24};
static const u8 JL2T[3] = {4, 4, 8};

static void __interrupt vblank(void);
static void step(void);
static void place_objects(void);
static void hud(void);
static void text(u16 row, u16 c0, const char __far *s);

static u16 vpos(void) { u16 l; l = R8(0x8009); return (u16)(l >= 152 ? l - 152 : l + 47); }
#define sn(a) ((s16)SIN[(u8)(a)])                 /* macros : un appel de fonction coute cher depuis la cartouche */
#define cs(a) ((s16)SIN[(u8)((a) + 64)])

static void draw_floor(u16 set)
{
    R16(0x601C) = JLT[lod]; R16(0x601E) = JL2T[lod];
    R16(0x6000) = cam_u; R16(0x6002) = cam_v; R16(0x6038) = cam_uf; R16(0x603A) = cam_vf;
    R32(0x6004) = set ? 0xA000UL + SET_B * 16 : 0xA000UL + SET_A * 16;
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
    pidx = 0; plap = 0; pcp = 0; spd = 0; steer = 0; pose_f = 0;
    kx = PATH_X[0]; ky = PATH_Y[0]; ka = (u16)PATH_A[0] << 8;
    for (i = 0; i < NRIV; ++i) {
        ri[i] = (u16)(10 + i * 9); rf[i] = 0; rlap[i] = 0; rcp[i] = 0; rprog[i] = ri[i];
        rlat[i] = (s16)((i & 1) ? 5 : -5);
        rsp[i] = (u16)(200 + i * 14);
    }
    race_t = 0; nfin = 0; finish_place = 0; bump_t = 0;
}

/* sprites chaines : le joueur = feux 3x2 puis carrosserie 3x2 ; un rival = 2x2 */
static void init_sprites(void)
{
    u16 i, k;
    static const s8 PDX[12] = {0, 8, 8, -16, 8, 8, -16, 8, 8, -16, 8, 8};
    static const s8 PDY[12] = {0, 0, 0, 8, 0, 0, -8, 0, 0, 8, 0, 0};
    static const s8 RDX[4] = {0, 8, -8, 8};
    static const s8 RDY[4] = {0, 0, 8, 0};
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 12; ++i) {
        shoam[i * 4] = PL_T[2 * 12 + i];
        shoam[i * 4 + 1] = (u8)(PL_F[2 * 12 + i] | (i ? 0x06 : 0));
        shoam[i * 4 + 2] = (u8)PDX[i]; shoam[i * 4 + 3] = (u8)(i ? PDY[i] : OFF);
        R8(0x8C00 + i) = PL_P[2 * 12 + i];
    }
    for (k = 0; k < NRIV; ++k)
        for (i = 0; i < 4; ++i) {
            u16 s;
            s = (u16)(12 + k * 4 + i);
            shoam[s * 4] = RIV_T[k * 24 + i];
            shoam[s * 4 + 1] = (u8)(0x18 | (i ? 0x06 : 0));    /* devant le sol ; le joueur (sprites 0..11) passe devant */
            shoam[s * 4 + 2] = (u8)RDX[i]; shoam[s * 4 + 3] = (u8)(i ? RDY[i] : OFF);
            R8(0x8C00 + s) = (u8)(2 + k);
        }
    for (i = 0; i <= NRIV; ++i) { py_[i] = OFF; pview[i] = 0; shown_view[i] = 0; }
    pview[0] = 2; shown_view[0] = 2;
    for (i = 0; i < 28 * 4; ++i) { R8(0x8800 + i) = shoam[i]; shoam2[i] = shoam[i]; }
    for (i = 0; i <= NRIV; ++i) shown_view2[i] = shown_view[i];
    cur = 0; so = shoam; sv = shown_view; g_est = 40;
}

extern const u8 _RamcROM_START;
extern const u8 _RamcROM_END;
extern u8 _RamcRAM_START;

void main(void)
{
    u16 i, r, c;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* la console ne met pas la RAM a 0 */
    {   /* code chaud : ROM -> son adresse de liaison en RAM (avant tout appel) */
        const u8 __far *s_; u8 *d_;
        s_ = (const u8 __far *)&_RamcROM_START; d_ = &_RamcRAM_START;
        while (s_ < (const u8 __far *)&_RamcROM_END) *d_++ = *s_++;
        if ((u32)d_ > RAM_M7) for (;;) ;           /* code chaud trop gros : arret net (banc) */
    }
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < NTILES_SPR * 8; ++i) R16(0xA000 + 16 + i * 2) = TILES[i];
    for (i = 0; i < NFONT * 8; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    for (i = 0; i < MAP_WORDS; ++i) { mapimg[0][i] = 0; mapimg[1][i] = 0; }
    for (r = 0; r < 8; ++r)                            /* sol : plan 1, rangees 11..18 */
        for (c = 0; c < 20; ++c) {
            mapimg[0][r * 32 + c] = (u16)(SET_A + r * 20 + c);
            mapimg[1][r * 32 + c] = (u16)(SET_B + r * 20 + c);
        }
    for (i = 0; i < 128; ++i) R16(0x9800 + (7 * 32 + i) * 2) = PAN_MAP[i];   /* panorama : plan 2, rangees 7..10 */
    R8(0x6F) = 0x4E;
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = FOG0[0]; R16(0x8284) = FOG0[1]; R16(0x8286) = BLANC_SOL;  /* plan 1 pal 0 : sol (3 = blanc creme fixe) */
    R16(0x828A) = 0xEFF; R16(0x828C) = 0x302;                        /* plan 1 pal 1 : texte (fond transparent) */
    for (i = 0; i < NPPAL * 4; ++i) R16(0x8300 + i * 2) = PAN_PAL[i];
    for (i = 0; i < 24; ++i) R16(0x8200 + i * 2) = SPAL[i];
    R16(0x83E0) = FOG1[0];
    init_sprites();
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {   /* code chaud en RAM : m7.asm est relogeable */
        const u8 __far *src;
        u16 n;
        src = (const u8 __far *)m7_draw;
        n = (u16)((u32)m7_end - (u32)m7_draw);
        for (i = 0; i < n; ++i) R8(RAM_M7 + i) = src[i];
        src = (const u8 __far *)proj;
        n = (u16)((u32)proj_end - (u32)proj);
        for (i = 0; i < n; ++i) R8(RAM_PROJ + i) = src[i];
    }
    R16(0x606C) = NPATH;
    R32(0x6070) = (u32)ri; R32(0x6074) = (u32)rlat; R32(0x6078) = (u32)PATH_X; R32(0x607C) = (u32)PATH_Y;
    R32(0x6080) = (u32)PATH_A; R32(0x6084) = (u32)SIN; R32(0x6088) = (u32)px_; R32(0x608C) = (u32)py_;
    R32(0x6090) = (u32)pview;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    son_init(Z80_PROG, Z80_LEN);
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    state = ST_TITLE; st_t = 0; best_t = 0;
    reset_race();
    cam_u = (u16)(kx - CAMD * cs(ka >> 8)); cam_v = (u16)(ky - CAMD * sn(ka >> 8));
    cam_uf = CAMF(kx, cs(ka >> 8)); cam_vf = CAMF(ky, sn(ka >> 8));
    R32(0x6018) = TEX4_ADDR; R32(0x602C) = TEX8_ADDR; R32(0x6030) = TEX4F_ADDR; R16(0x6034) = MIP_MJ;  /* constantes */
    R32(0x6008) = TEX_ADDR; R16(0x6010) = 0; R16(0x6016) = 32;
    draw_floor(0);
    R32(0x6020) = (u32)mapimg[0]; R32(0x6024) = 0x9000UL + 11 * 64; R16(0x6028) = MAP_WORDS;
    vcopy();
    front = 0;
    last_state = 99;
    need = 1;
    /* Timer0 compte la broche HBlank, Timer1 compte Timer0 ; TREG0 = TREG1 = 1 : INTT0 et INTT1 a
     * chaque ligne, niveau 0 : seul le micro-DMA les prend (labo two-dma-colours) */
    R32(0x6040) = (u32)FOG0; R32(0x6044) = (u32)FOG1;   /* sources des 2 canaux DMA (constantes) */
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
        if (need) {
            /* v4 : LE SOL D'ABORD, juste apres la VBlank (une partie s'ecrit pendant la VBlank, ou la
             * RAM video n'est pas etranglee), avec la camera du pas PRECEDENT ; puis le pas de jeu.
             * L'image est prete des la fin du sol : un jeu en retard ne fait plus rater la bascule.
             * Objets en DOUBLE TAMPON : la bascule montre ceux de la meme camera que le sol. */
            u16 f0, e, s0, g0, g1;
            need = 0; busy = 1;
            f0 = frame;
            s0 = vpos(); m_t0 = s0; if (s0 > m_t0x && state == ST_RACE) m_t0x = s0;
            /* resolution dynamique, PREDITE : il suffit que le SOL finisse avant la VBlank (marge 7) ;
             * un jeu qui deborde decale seulement le debut du sol suivant (s0), qui le voit ici */
            while (lod < 2 && s0 + COSTL[lod] > 192) { ++lod; lod_hold = 30; ++lod_ups; }
            if (state == ST_RACE) ++lod_n[lod];
            draw_floor((u16)(front ^ 1));
            made_a = ka >> 8; made_u = cam_u; made_v = cam_v; made_jl = JLT[lod]; made_jl2 = JL2T[lod]; made_ob = cur;
            e = (frame == f0) ? vpos() : (u16)(199 + vpos());
            ready = 1;
            m_end = e; if (e > m_end_max && state == ST_RACE) m_end_max = e;
            cur ^= 1; so = cur ? shoam2 : shoam; sv = cur ? shown_view2 : shown_view;
            g0 = vpos();
            step(); place_objects(); hud();
            g1 = (frame == f0) ? vpos() : (u16)(199 + vpos());
            g_est = (u16)(g1 > g0 ? g1 - g0 : 0);
            m_game = g1; if (g1 > m_game_max && state == ST_RACE) m_game_max = g1;
            /* plus fin seulement apres 30 images de marge d'affilee */
            if (lod && s0 + COSTL[lod - 1] <= 186) { if (lod_hold) --lod_hold; else { --lod; lod_hold = 30; } }
            else lod_hold = 30;
            busy = 0;
        }
    }
}

/* ---------------------------------------------------------------- CODE CHAUD EN RAM (v4)
 * Tout ce qui suit est lie a son adresse en RAM (section f_ramc, ngpc.lcf, 0x45C0) et recopie de la
 * ROM au demarrage : lu en cartouche, chaque octet de code coute ~4 cycles (voir labs/8-cpu-memory/code-in-ram). */
#pragma section code f_ramc
static void __interrupt vblank(void)
{
    son_vblank_r();                                    /* horloge du Z80 en premier */
    R8(0x6F) = 0x4E;
    ++frame;
    dma2_arm();                                        /* sources 0x6040 / 0x6044 posees une fois au boot */                                        /* avant la ligne 198 : l'entree 0 y tombe */
    if (ready) {                                       /* bascule : la carte, puis les objets de la meme image */
        front ^= 1;
        R32(0x6020) = front ? (u32)mapimg[1] : (u32)mapimg[0];
        mapflip();
        R8(0x8034) = (u8)(made_a << 1);                /* le panorama tourne avec le cap (2 px par cran) */
        R32(0x6020) = made_ob ? (u32)shoam2 : (u32)shoam; R32(0x6024) = 0x8800UL; R16(0x6028) = 28 * 2;
        vcopy();                                       /* les objets de la meme image */
        shown_a = made_a; shown_u = made_u; shown_v = made_v; shown_jl = made_jl; shown_jl2 = made_jl2;
        ready = 0; ++shown;
        need = 1;
    } else if (busy) ++late;                           /* image en retard : l'ecran se repete */
    m_isr = vpos(); if (m_isr > m_isr_max && state == ST_RACE) m_isr_max = m_isr;
}

/* ---------------------------------------------------------------- jeu (un pas = 1/60 s) */
static u16 near_idx(u16 from, u16 x, u16 y)
{
    u16 j, k, best;
    s16 dx, dy;
    u16 d, bd;
    best = from; bd = 0xFFFF;
    for (k = 0; k < 5; ++k) {                         /* la voiture avance de 2,3 texels au plus en 2 pas */
        j = (u16)(from + NPATH - 1 + k);
        if (j >= NPATH) j -= NPATH;
        if (j >= NPATH) j -= NPATH;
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
        pidx = (u16)(pidx + 1 >= NPATH ? pidx + 1 - NPATH : pidx + 1);
        kx = PATH_X[pidx]; ky = PATH_Y[pidx];
        ka = (u16)(ka + (s16)((s16)(((u16)PATH_A[pidx] << 8) - ka) >> 4));
        if (st_t > 40 && (keys & 0x10)) {
            reset_race(); state = ST_COUNT; st_t = 0;
            son_stop();
        }
    } else if (state == ST_COUNT) {
        if (st_t == 1 || st_t == 61 || st_t == 121) son_sfx(SFX_BIP, 2);
        if (st_t == 181) { son_sfx(SFX_GO, 3); state = ST_RACE; st_t = 0; son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP); }
    }
    if (state == ST_RACE || state == ST_FINISH) {
        u16 auto_ = (state == ST_FINISH);
        if (state == ST_RACE) ++race_t;
        if (!auto_) {
            if (keys & 0x10) spd += 5; else spd -= 2;
            if (keys & 0x20) spd -= 13;
            steer = 0;
            if (keys & 4) steer = -1;
            if (keys & 8) steer = 1;
        } else {
            s16 da;
            spd += 3;
            da = (s16)(((u16)PATH_A[(pidx + 8) % NPATH] << 8) - ka);
            steer = (s16)(da > 0x200 ? 1 : (da < -0x200 ? -1 : 0));
        }
        tx = texel(kx, ky);
        if (tx < 2) {                                  /* herbe : ralentit */
            if (spd > VHERBE) spd -= 15;
            if ((steps & 15) == 0 && spd > 40) son_sfx(SFX_HERBE, 0);
        }
        if (spd > VMAX) spd = VMAX;
        if (spd < 0) spd = 0;
        if (steer) {
            s16 turn;
            turn = (s16)(spd > 100 ? 0x200 : spd * 5);
            ka = (u16)(ka + (steer > 0 ? turn : -turn));
        }
        c = cs(ka >> 8); s = sn(ka >> 8);
        kx = (u16)(kx + (s16)(((s32)c * spd) >> 8));
        ky = (u16)(ky + (s16)(((s32)s * spd) >> 8));
        if (kx < 0x0400) kx = 0x0400; else if (kx > 0xFC00) kx = 0xFC00;   /* la voiture reste dans la carte */
        if (ky < 0x0400) ky = 0x0400; else if (ky > 0xFC00) ky = 0xFC00;
        nb = (steps & 1) ? near_idx(pidx, kx, ky) : pidx;   /* une image sur deux (fenetre -1..+3) */
        if (nb < 60 && pidx > NPATH - 60 && pcp) { ++plap; pcp = 0; if (plap < LAPS) son_sfx(SFX_TOUR, 2); }
        if (nb > NPATH / 2 - 40 && nb < NPATH / 2 + 40) pcp = 1;
        pidx = nb;
        pprog = (u16)(plap * NPATH + pidx);
#define RIVAL(i) { u16 a_, sp_, d_; s16 gap_; \
            if (!(state == ST_FINISH && rlap[i] >= LAPS && ri[i] > 60)) { \
                gap_ = (s16)(rprog[i] - pprog); sp_ = rsp[i]; \
                if (gap_ > 120) sp_ -= 30; else if (gap_ < -160) sp_ += 25; \
                a_ = (u16)(rf[i] + sp_); d_ = a_ >> 8; rf[i] = a_ & 255; ri[i] += d_; rprog[i] += d_; \
                if (ri[i] >= NPATH) { ri[i] -= NPATH; if (rcp[i]) { ++rlap[i]; rcp[i] = 0; if (rlap[i] == LAPS) ++nfin; } \
                                      else rprog[i] -= NPATH; } \
                if (ri[i] > NPATH / 2 - 40 && ri[i] < NPATH / 2 + 40) rcp[i] = 1; } }
        RIVAL(0) RIVAL(1) RIVAL(2) RIVAL(3)            /* deroule : indices constants, pas de calcul d'adresse */
        if ((steps & 3) == 0) {                        /* classement : 15 fois par seconde suffit */
            place = (u16)(1 + (rprog[0] > pprog) + (rprog[1] > pprog) + (rprog[2] > pprog) + (rprog[3] > pprog));
        }
        if (state == ST_RACE && plap >= LAPS) {
            state = ST_FINISH; st_t = 0; finish_place = (u16)(nfin + 1);
            if (finish_place == 1 && (!best_t || race_t < best_t)) best_t = race_t;
            son_musique(SONG_ARRIVEE, SONG_ARRIVEE_LEN, SONG_ARRIVEE_LOOP);
        }
        if (state == ST_FINISH && st_t > 300 && (keys & 0x10)) {
            state = ST_TITLE; st_t = 0; spd = 0;
            son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        }
    }
    /* pose du joueur : suit le volant, un cran toutes les 4 images */
    if ((steps & 3) == 0) {
        if (pose_f < steer * 2) ++pose_f;
        else if (pose_f > steer * 2) --pose_f;
    }
    cam_u = (u16)(kx - CAMD * cs(ka >> 8));
    cam_v = (u16)(ky - CAMD * sn(ka >> 8));
    cam_uf = CAMF(kx, cs(ka >> 8)); cam_vf = CAMF(ky, sn(ka >> 8));
}

/* ---------------------------------------------------------------- objets : projection des rivaux */
static void place_objects(void)
{
    s16 c, s;
    c = cs(ka >> 8); s = sn(ka >> 8);
    if (state == ST_TITLE) { px_[0] = 0; py_[0] = OFF; }
    else { px_[0] = (u8)(68 + (bump_t & 2)); py_[0] = 132; pview[0] = (u8)(pose_f + 2); }
    /* les 4 rivaux : proj.asm en RAM (rejet, repere de la camera, 1 division, taille, choc) */
    R16(0x6060) = cam_u; R16(0x6062) = cam_v; R16(0x6064) = (u16)c; R16(0x6066) = (u16)s;
    R16(0x6068) = pidx; R16(0x606A) = (u16)(state != ST_TITLE);
    ((void (*)(void))RAM_PROJ)();
    if (state == ST_RACE && !bump_t && (R8(0x60A8) | R8(0x60A9) | R8(0x60AA) | R8(0x60AB))) {
        son_sfx(SFX_CHOC, 3); bump_t = 30; spd = (s16)(spd >> 1);
    }
    if (bump_t) --bump_t;
    /* vers l'OAM fantome : tetes (indices constants), tuiles seulement si la vue change */
    so[2] = px_[0]; so[3] = py_[0];
    so[12 * 4 + 2] = px_[1]; so[12 * 4 + 3] = py_[1];
    so[16 * 4 + 2] = px_[2]; so[16 * 4 + 3] = py_[2];
    so[20 * 4 + 2] = px_[3]; so[20 * 4 + 3] = py_[3];
    so[24 * 4 + 2] = px_[4]; so[24 * 4 + 3] = py_[4];
    if (pview[0] != sv[0]) {
        u16 i;
        const u8 __far *t;
        const u8 __far *f;
        sv[0] = pview[0];
        t = PL_T + pview[0] * 12; f = PL_F + pview[0] * 12;
        for (i = 0; i < 12; ++i) { so[i * 4] = t[i]; so[i * 4 + 1] = (u8)(f[i] | (i ? 0x06 : 0)); }
    }
#define VUE(k) if (pview[k] != sv[k]) { const u8 __far *t_; u8 *o_; \
        sv[k] = pview[k]; t_ = RIV_T + ((k) - 1) * 24 + pview[k] * 4; o_ = so + (12 + ((k) - 1) * 4) * 4; \
        o_[0] = t_[0]; o_[4] = t_[1]; o_[8] = t_[2]; o_[12] = t_[3]; }
    VUE(1) VUE(2) VUE(3) VUE(4)
}

#pragma section code f_code                   /* fin du code chaud : le HUD reste en cartouche */
/* ---------------------------------------------------------------- HUD (plan 1, rangees du ciel) */
static void putc_(u16 row, u16 col, u16 ch)
{
    R16(0x9000 + (row * 32 + col) * 2) = (u16)(FONT_MAP[(ch - 32) & 63] | (1 << 9));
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

static void time_at(u16 row, u16 col, u16 t60)
{
    u16 sec;
    sec = t60 / 60;
    num(row, col, sec / 60, 1); putc_(row, (u16)(col + 1), ':'); num(row, (u16)(col + 2), sec % 60, 2);
    putc_(row, (u16)(col + 4), '.'); num(row, (u16)(col + 5), (u16)((t60 % 60) / 6), 1);
}

/* une seule petite chose par image : la VBlank et l'image restent courtes */
static void hud(void)
{
    if (state != last_state) {
        hud_k = 0; last_state = state; hud_lap = 99; hud_place = 99; hud_sec = 0xFFFF;
    }
    if (hud_k < 6) {                                   /* entree dans un etat : on efface puis on ecrit */
        if (hud_k == 0) { clear_row(0); clear_row(1); }
        if (hud_k == 1) { clear_row(3); clear_row(4); }
        if (hud_k == 2) { clear_row(2); clear_row(5); }
        if (hud_k == 3) {
            if (state == ST_TITLE) text(2, 4, "CAP COUCHANT");
            if (state == ST_FINISH) text(3, 6, "ARRIVEE");
        }
        if (hud_k == 4) {
            if (state == ST_TITLE) text(4, 5, "A : DEPART");
            if (state == ST_FINISH) { text(4, 4, "PLACE "); num(4, 10, finish_place, 1); putc_(4, 11, '/'); num(4, 12, NRIV + 1, 1); }
        }
        if (hud_k == 5) {
            if (state == ST_TITLE && best_t) { text(5, 3, "RECORD "); time_at(5, 10, best_t); }
            if (state == ST_FINISH) { text(5, 4, "TEMPS "); time_at(5, 10, race_t); }
        }
        ++hud_k;
        return;
    }
    if (state == ST_COUNT) {
        if (st_t == 1) text(4, 9, "3");
        if (st_t == 61) text(4, 9, "2");
        if (st_t == 121) text(4, 9, "1");
    }
    if (state == ST_RACE) {
        if (st_t == 1) text(4, 8, "GO !");
        else if (st_t == 80) clear_row(4);
        else if (plap != hud_lap) { hud_lap = plap; text(0, 0, "TOUR"); num(0, 5, plap + 1 > LAPS ? LAPS : plap + 1, 1); putc_(0, 6, '/'); num(0, 7, LAPS, 1); }
        else if (place != hud_place) { hud_place = place; text(1, 0, "POS"); num(1, 5, place, 1); putc_(1, 6, '/'); num(1, 7, NRIV + 1, 1); }
        else if (race_t / 6 != hud_sec) { hud_sec = race_t / 6; time_at(0, 13, race_t); }
    }
}
