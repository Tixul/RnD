/* COLOSSE - petit jeu NGPC : combat contre un boss, DEUX techniques de
 * ce depot sur les deux processeurs :
 *  - z80-bullets : le Z80 fait TOUTE la physique des balles du boss (26 balles 8.8, sortie
 *    d'ecran, naissance au coeur du boss selon les reglages du TLCS-900, collision avec le
 *    joueur) et ECRIT la table des sprites dans sa RAM ; le TLCS-900 la copie (ldirw) en VBlank.
 *    Le meme Z80 joue la musique (lecteur ultraleger).
 *  - sprite-rotation : le coeur-rotor du boss (32x32 = 16 sprites) est redessine A CHAQUE IMAGE,
 *    tourne et zoome (rz.asm du labo, copie en RAM 0x5800 ; texture 256x256 en ROM 0x230000).
 *  - plus : coupure raster (Timer1 a la ligne 143) pour que le HUD ne suive pas le defilement
 *    du plan 1 qui porte le boss.
 * RAM fixe : 0x5800 rz.asm ; 0x5E80..0x5FBF OAM fantome ; 0x6000..0x602B rz.asm ; 0x6030 gfx.asm. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "assets.h"
#include "z80img.h"
#include "son.h"
#include "son.inc"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define RAM_RZ 0x5800UL
#define SHOAM 0x5E80
#define SHPAL 0x5F80
#define TEX_ADDR 0x230000UL
#define S_ROTOR 48
#define S_FIRST 26
#define NSHOT 5
#define HP_MAX 160
#define HUD_PAL 15
#define BAR_PAL 14
#define ROTOR_SPAL 15
#define HUD_ROW 26          /* rangee de carte jamais visible au-dessus de la coupure (by = -56..12) */

enum { ST_TITLE, ST_ARRIVE, ST_FIGHT, ST_DOWN, ST_WIN, ST_OVER };

extern void rz_draw(void);
extern void rz_end(void);
extern void vcopy(void);
extern void oam_flush(void);

volatile u16 frame, oam_ready, rz_ready, rz_front, flash_pal, late;
volatile u8 star_y;
u16 state, st_t, t, lives, hp, hp_shown, phase, bestt, fight_t, invul, hits_seen, nspr, seed;
u16 rz_ang, rz_spd, rz_z, rz_on, z_on, z_en;
s16 bx, by, px, py;
u16 bank, spir, fire_t, win_k;
s16 shx[NSHOT], shy[NSHOT];
u16 sho[NSHOT];
u8 zp_ex, zp_ey, zp_n, zp_astep, zp_tab, zp_ang, zp_clear, zp_px, zp_py;
u16 m_used, m_max, m_late;
u8 rb0[256], rb1[256];
#define RB(b) ((b) ? rb1 : rb0)

static void __interrupt vblank(void);
static void __interrupt split_isr(void);
static void game(void);
static void draw(void);
static void rotor(void);
static void hud(void);
static void bar(void);
static void putc_(u16 row, u16 col, u16 ch);
static void text(u16 row, u16 c0, const char __far *s);
static void num(u16 row, u16 c0, u16 v, u16 digits);
static void boss_map(u16 f);
static void clear_rows(u16 r0, u16 r1);

static const s8 __far EXX[6] = { 0, -26, 24, -14, 14, 0 };
static const s8 __far EXY[6] = { 0, -6, -4, 10, 12, 4 };

static u16 rnd(void)
{
    seed = (u16)(seed * 25173U + 13849U);
    return seed;
}

static s16 sinv(u16 a) { return (s16)SIN[a & 255]; }

void main(void)
{
    u16 i, f0;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* la console ne met pas la RAM a 0 */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = STAR_MAP[i]; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < NPLT * 8; ++i) R16(0xA010 + i * 2) = PL_TILES[i];
    for (i = 0; i < NSPRT * 8; ++i) R16(0xA000 + SPR_BASE * 16 + i * 2) = SPR_TILES[i];
    for (i = 0; i < 512; ++i) R16(0xA000 + FONT_BASE * 16 + i * 2) = FONT[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 64; ++i) R16(0x8280 + i * 2) = i < NBPAL * 4 ? BOSS_PAL[i] : 0;
    R16(0x82FA) = 0xFFF; R16(0x82FC) = 0x444; R16(0x82FE) = 0x200;   /* police (palette 15) */
    R16(0x82F2) = 0x22E; R16(0x82F4) = 0xBA9; R16(0x82F6) = 0x111;   /* jauge (palette 14) */
    for (i = 0; i < 32; ++i) R16(0x8300 + i * 2) = 0;
    R16(0x8302) = 0x533; R16(0x8304) = 0xA88; R16(0x8306) = 0xFFF;   /* etoiles */
    R16(0x830A) = 0x833; R16(0x830C) = 0xB97; R16(0x830E) = 0xCFF;
    R16(0x83E0) = 0x100;
    for (i = 0; i < 64; ++i) R16(0x8200 + i * 2) = i < NSPAL * 4 ? SPAL[i] : 0;
    for (i = 0; i < 4; ++i) R16(0x8200 + ROTOR_SPAL * 8 + i * 2) = ROTOR_PAL[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 64; ++i) { R16(SHOAM + i * 4) = 0; R16(SHOAM + 2 + i * 4) = 0; R8(SHPAL + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {   /* code chaud en RAM : rz.asm est relogeable */
        const u8 __far *src;
        u16 n;
        src = (const u8 __far *)rz_draw;
        n = (u16)((u32)rz_end - (u32)rz_draw);
        for (i = 0; i < n; ++i) R8(RAM_RZ + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    seed = 0x5A17;
    son_init(Z80_IMAGE, Z80_IMAGE_LEN);                /* AVANT toute ecriture en RAM Z80 */
    for (i = 0; i < NB; ++i) {                          /* octets tuile / attribut des balles */
        u16 tl;
        tl = SPR_BASE + ORB_TILE;
        R8(Z_BUF0 + i * 4) = (u8)tl; R8(Z_BUF0 + i * 4 + 1) = (u8)(0x18 | (tl >> 8));
        R8(Z_BUF1 + i * 4) = (u8)tl; R8(Z_BUF1 + i * 4 + 1) = (u8)(0x18 | (tl >> 8));
    }
    R8(Z_PER) = 1; R8(Z_TABH) = 0x05; R8(Z_ENABLE) = 0;
    R32(0x6030) = SHOAM;
    state = ST_TITLE; st_t = 0; bestt = 0;
    son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
    rz_z = 420; rz_spd = 0x100; rz_on = 1;
    bx = 40; by = 10;
    boss_map(0);
    hud();
    /* Timer0 = broche HBlank, Timer1 compte Timer0 : 1 interruption a la ligne 143 (coupure HUD) */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 145;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FD8 = (u32)split_isr;          /* INTT1 */
    R8(0x8000) = 0xC0;
    R8(0x20) = 0x81;                                   /* prescaler + Timer0 */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interruptions au DEBUT d'une VBlank */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x73) = 0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        f0 = frame;
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        game();
        draw();
        oam_ready = 1;
        if (rz_on && !rz_ready) { rotor(); rz_ready = 1; }
        i = R8(0x8009);                                /* ligne courante : charge de l'image */
        if (frame != f0) { ++m_late; i = 199; }
        m_used = i;
        if (i > m_max && state == ST_FIGHT) m_max = i;
        while (frame == f0) ;
    }
}

static void __interrupt split_isr(void)
{
    R8(0x8032) = 0; R8(0x8033) = (u8)(HUD_ROW * 8 - 144); /* HUD : rangee HUD_ROW a la ligne 144 */
}

static void __interrupt vblank(void)
{
    /* reglages du Z80 AVANT son top d'image : il les lit pendant son pas de physique */
    R8(Z_EX) = zp_ex; R8(Z_EY) = zp_ey; R8(Z_PX) = zp_px; R8(Z_PY) = zp_py;
    if (zp_n) {
        R8(Z_ASTEP) = zp_astep; R8(Z_TABH) = zp_tab; R8(Z_AIMANG) = zp_ang; R8(Z_AIMREQ) = 1;
    }
    R8(Z_NSPAWN) = zp_n; zp_n = 0;
    if (zp_clear) { R8(Z_CLEAR) = 1; zp_clear = 0; }
    R8(Z_ENABLE) = (u8)z_en;
    son_vblank();
    R8(0x6F) = 0x4E;
    ++frame;
    R8(0x20) = 0x81;                                   /* Timer1 arrete (et remis a 0) */
    R8(0x8032) = (u8)(-bx); R8(0x8033) = (u8)(-by);
    R8(0x8035) = star_y;
    R8(0x23) = 145;
    R8(0x73) = 0x50;                                   /* INTT1 niveau 5 (constante) */
    R8(0x20) = 0x83;                                   /* Timer1 repart */
    if (oam_ready) {
        R32(0x6030) = z_on ? (R8(Z_READY) ? (u32)Z_BUF1 : (u32)Z_BUF0) : (u32)SHOAM;
        oam_flush(); oam_ready = 0;
    }
    if (rz_ready) {
        rz_front ^= 1; rz_ready = 0;                   /* l'image finie devient la face visible */
        R32(0x6020) = (u32)RB(rz_front); R32(0x6024) = 0xA000UL + ROTOR_BASE * 16; R16(0x6028) = 128;
        vcopy();
    }
    if (flash_pal) {
        --flash_pal;
        R16(0x8200 + ROTOR_SPAL * 8 + 2) = flash_pal ? 0xFFF : ROTOR_PAL[1];
        R16(0x8200 + ROTOR_SPAL * 8 + 4) = flash_pal ? 0xFFF : ROTOR_PAL[2];
    }
    if ((frame & 1) == 0) star_y = (u8)(star_y - 1);
}

/* ---------------------------------------------------------------- rotor (sprite-rotation) */
static void rotor(void)
{
    s16 c, s;
    u16 cu, cv;
    c = (s16)(((s32)sinv((u16)((rz_ang >> 8) + 64)) * (s32)rz_z) >> 8);
    s = (s16)(((s32)sinv((u16)(rz_ang >> 8)) * (s32)rz_z) >> 8);
    cu = (u16)(128 * 256 + 128 - 16 * c + 16 * s);
    cv = (u16)(128 * 256 + 128 - 16 * s - 16 * c);
    R16(0x6000) = cu; R16(0x6002) = cv; R16(0x6004) = (u16)c; R16(0x6006) = (u16)s;
    R16(0x6008) = (u16)(-s); R16(0x600A) = (u16)c;
    R32(0x600C) = (u32)RB(rz_front ^ 1);
    R32(0x6010) = TEX_ADDR;
    ((void (*)(void))RAM_RZ)();
}

/* angle (0..63, 64 par tour, y vers le bas) du point (x0, y0) vers (x1, y1) : arc-tangente par
 * octant = UNE division + une table de 17 valeurs. (Les versions "64 produits scalaires", en 32
 * puis en 16 bits, coutaient chacune une image entiere : image ratee a chaque tir vise.) */
static const u8 __far ATN[17] = { 0,1,1,2,2,3,4,4,5,5,6,6,7,7,7,8,8 };
static u16 aim(s16 x0, s16 y0, s16 x1, s16 y1)
{
    s16 dx, dy;
    u16 ax, ay, k;
    dx = (s16)(x1 - x0); dy = (s16)(y1 - y0);
    ax = (u16)(dx < 0 ? -dx : dx); ay = (u16)(dy < 0 ? -dy : dy);
    if (!ax && !ay) return 16;
    if (ax >= ay) k = ATN[ay * 16U / ax];
    else k = (u16)(16 - ATN[ax * 16U / ay]);
    if (dx >= 0) return dy >= 0 ? k : (u16)((64 - k) & 63);
    return dy >= 0 ? (u16)(32 - k) : (u16)(32 + k);
}

static void spawn(u16 n, u16 ang, u16 astep, u16 tab)
{
    zp_n = (u8)n; zp_ang = (u8)(ang & 63); zp_astep = (u8)astep; zp_tab = (u8)(0x04 + tab);
}

/* ---------------------------------------------------------------- jeu */
static void start_fight(void)
{
    u16 i;
    lives = 3; hp = HP_MAX; phase = 1; fight_t = 0; invul = 90; spir = 0; fire_t = 0;
    px = 80; py = 128; bank = 0;
    for (i = 0; i < NSHOT; ++i) sho[i] = 0;
    for (i = 0; i < NB; ++i) R8(SHPAL + i) = P_ORB;
    hits_seen = R8(Z_HITS);
    clear_rows(9, 16);
    hud();
}

static void game(void)
{
    u16 keys, i, r;
    s16 cx, cy;
    keys = R8(0x6F82);
    ++st_t; ++t;
    cx = (s16)(bx + CORE_X); cy = (s16)(by + CORE_Y);
    if (state == ST_TITLE) {
        bx = 40; by = 10; rz_ang += 0x180; rz_z = 420; z_on = 0; z_en = 0;
        if ((st_t & 63) == 1) text(12, 4, "A : COMBATTRE");
        if ((st_t & 63) == 40) clear_rows(12, 13);
        if (st_t > 30 && (keys & 0x10)) {
            state = ST_ARRIVE; st_t = 0;
            clear_rows(9, 16);
            son_musique(SONG_JEU, SONG_JEU_LEN, SONG_JEU_LOOP);
            start_fight();
            by = -56;
        }
        return;
    }
    if (state == ST_ARRIVE) {                          /* le boss descend, le rotor surgit du fond */
        by = (s16)(-56 + (s16)(st_t * 64 / 90));
        rz_z = (u16)(4096 - st_t * 41);
        rz_ang += 0x800;
        if (st_t >= 90) {
            state = ST_FIGHT; st_t = 0; rz_z = 420; z_on = 1; z_en = 1; zp_clear = 1;
            /* sprites 0..25 = les balles du Z80 : pendant l'arrivee le vaisseau y a laisse ses palettes */
            for (i = 0; i < NB; ++i) R8(SHPAL + i) = P_ORB;
        }
    }
    /* joueur */
    if (state == ST_ARRIVE || state == ST_FIGHT || state == ST_WIN) {
        u16 sp;
        sp = (keys & 0x20) ? 1 : 2;                    /* B : deplacement fin */
        if (keys & 4) { px -= sp; if (bank < 6) ++bank; }
        else if (keys & 8) { px += sp; if (bank < 6) ++bank; }
        else if (bank) --bank;
        if (keys & 1) py -= sp;
        if (keys & 2) py += sp;
        if (px < 10) px = 10;
        if (px > 150) px = 150;
        if (py < 40) py = 40;
        if (py > 134) py = 134;
        if (fire_t) --fire_t;
        if ((keys & 0x10) && !fire_t && state != ST_WIN) {
            for (i = 0; i < NSHOT; ++i) if (!sho[i]) break;
            if (i < NSHOT) { sho[i] = 1; shx[i] = (s16)(px - 4); shy[i] = (s16)(py - 14); fire_t = 5; son_sfx(SFX_TIR, 0); }
        }
    }
    for (i = 0; i < NSHOT; ++i) {
        if (!sho[i]) continue;
        shy[i] -= 7;
        if (shy[i] < -8) { sho[i] = 0; continue; }
        if (state == ST_FIGHT) {
            s16 dx, dy;
            r = (u16)(3840 / rz_z) + 2;
            dx = (s16)(shx[i] + 4 - cx); dy = (s16)(shy[i] + 4 - cy);
            if (dx < 0) dx = (s16)-dx;
            if (dy < 0) dy = (s16)-dy;
            if ((u16)dx < r && (u16)dy < r) {
                sho[i] = 0; flash_pal = 3;
                if (hp) --hp;
                son_sfx(SFX_TOUCHE, 1);
            } else if (shx[i] + 4 >= bx + 18 && shx[i] + 4 < bx + 62 && shy[i] < by + 30 && shy[i] > by) {
                sho[i] = 0;                            /* la carapace arrete le tir */
            }
        }
    }
    zp_px = (u8)(px - 4); zp_py = (u8)(py - 4);
    zp_ex = (u8)(cx - 4); zp_ey = (u8)(cy - 4);
    if (state == ST_FIGHT) {
        ++fight_t;
        bx = (s16)(40 + ((sinv((u16)(fight_t >> 1)) * 34) >> 8));
        by = (s16)(8 + ((sinv((u16)(fight_t + 64)) * 4) >> 8));
        if (invul) { --invul; z_en = invul ? 1 : 2; }
        /* phases */
        if (phase == 1 && hp <= 100) { phase = 2; zp_clear = 1; son_sfx(SFX_PHASE, 3); bar(); }
        if (phase == 2 && hp <= 50) { phase = 3; zp_clear = 1; son_sfx(SFX_PHASE, 3); bar(); }
        if (phase == 1) {
            rz_ang += 0x200; rz_z = 420;
            if (t % 90 == 45) spawn(5, aim(cx, cy, px, py) - 4, 2, 2);
            else if (t % 9 == 0) { spawn(2, spir, 32, 1); spir += 3; }
        } else if (phase == 2) {
            rz_ang += 0x400; rz_z = (u16)(390 + ((sinv((u16)(t * 4)) * 30) >> 8));
            if (t % 44 == 0) { spawn(8, spir, 8, 0); spir += 4; }
            else if (t % 22 == 11) spawn(1, aim(cx, cy, px, py), 0, 3);
        } else {
            rz_ang -= 0x700; if (rz_z > 300) rz_z -= 2;
            if (t % 40 == 20) spawn(3, aim(cx, cy, px, py) - 2, 2, 3);
            else if (t % 4 == 0) { spawn(1, (u16)(rz_ang >> 10), 0, 2); }
        }
        /* touche ? le Z80 compte */
        r = R8(Z_HITS);
        if ((u8)(r - hits_seen) != 0) {
            hits_seen = r;
            if (!invul) {
                son_sfx(SFX_AIE, 4); zp_clear = 1;
                if (lives) --lives;
                num(HUD_ROW, 1, lives, 1);
                state = ST_DOWN; st_t = 0; z_en = 1;
            }
        }
        if (!hp) {
            state = ST_WIN; st_t = 0; z_en = 0; z_on = 0; win_k = 0;
            for (i = 0; i < NB; ++i) { R16(SHOAM + i * 4) = 0; R16(SHOAM + 2 + i * 4) = 0; }
            son_stop(); son_sfx(SFX_BOUM, 5);
            if (!bestt || fight_t / 60 < bestt) bestt = fight_t / 60;
        }
        if ((fight_t & 15) == 0 && hp != hp_shown) bar();
    } else if (state == ST_DOWN) {                      /* le vaisseau explose, puis repart */
        if (st_t == 50) {
            if (!lives) {
                state = ST_OVER; st_t = 0; z_en = 0; z_on = 0;
                son_musique(SONG_MORT, SONG_MORT_LEN, SONG_MORT_LOOP);
                text(11, 5, "PERDU");
            } else { state = ST_FIGHT; st_t = 0; invul = 120; px = 80; py = 128; }
        }
    } else if (state == ST_WIN) {                       /* explosions en chaine, le rotor s'eteint */
        rz_ang += (u16)(0x800 + st_t * 16);
        if (rz_z < 3000) rz_z += 16;
        if (st_t % 28 == 1 && win_k < 6) { ++win_k; son_sfx(SFX_BOUM, 5); }
        if (st_t == 180) {
            rz_on = 0;
            for (i = 0; i < BW * BH; ++i) R16(0x9000 + ((i / BW) * 32 + i % BW) * 2) = 0;
            son_musique(SONG_VICTOIRE, SONG_VICTOIRE_LEN, SONG_VICTOIRE_LOOP);
        }
        if (st_t == 200) {
            bx = 0; by = 0;
            text(10, 5, "VICTOIRE !");
            text(12, 3, "TEMPS     S"); num(12, 10, fight_t / 60, 3);
            text(13, 3, "RECORD    S"); num(13, 10, bestt, 3);
        }
        if (st_t > 300 && (keys & 0x10)) { state = ST_OVER; st_t = 100; }
    }
    if (state == ST_OVER && st_t > 90 && (keys & 0x10)) {
        clear_rows(9, 16);
        state = ST_TITLE; st_t = 0; rz_on = 1; rz_z = 420; bx = 40; by = 10;
        boss_map(0);
        son_musique(SONG_TITRE, SONG_TITRE_LEN, SONG_TITRE_LOOP);
        hud();
    }
    /* pinces : 3 images */
    if (state != ST_WIN || st_t < 180) {
        r = (t >> 3) % 6;
        if ((t & 7) == 0) boss_map(r < 3 ? r : 5 - r);
    }
}

/* ---------------------------------------------------------------- dessin */
static void spr(u16 img, s16 x, s16 y, u16 mirror, u16 w8)
{
    const u8 __far *d;
    u8 *o;
    u8 *pl;
    u16 n;
    u8 bx_, by_, fl, w;
    n = SPR_N[img];
    if (nspr + n > S_ROTOR) n = (u16)(S_ROTOR - nspr);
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
    s16 cx, cy;
    u8 *o;
    nspr = z_on ? S_FIRST : 0;
    cx = (s16)(bx + CORE_X); cy = (s16)(by + CORE_Y);
    if (state == ST_WIN && st_t < 200) {               /* explosions sur la carapace */
        u16 k, f;
        k = (u16)((st_t - 1) / 28);
        f = (u16)(((st_t - 1) % 28) >> 2);
        if (k < 6 && f < 7) spr((u16)(I_EXP + f), (s16)(cx - 16 + EXX[k]), (s16)(cy - 16 + EXY[k]), 0, 0);
    }
    if (state == ST_DOWN) {
        if (st_t < 28) spr((u16)(I_EXP + (st_t >> 2)), (s16)(px - 16), (s16)(py - 16), 0, 0);
    } else if (state != ST_TITLE && state != ST_OVER && !(invul && (t & 4))) {
        b = bank >> 1; if (b > 2) b = 2;
        spr((u16)(I_SHIP + b * 3 + (t >> 2) % 3), (s16)(px - 12), (s16)(py - 12), 0, 16);
    }
    for (i = 0; i < NSHOT; ++i) if (sho[i]) spr(I_SHOT, shx[i], shy[i], 0, 0);
    o = (u8 *)(SHOAM + nspr * 4);
    for (i = nspr; i < S_ROTOR; ++i) { o[0] = 0; o[1] = 0; o += 4; }
    o = (u8 *)(SHOAM + S_ROTOR * 4);
    for (i = 0; i < 16; ++i) {
        u16 tl;
        tl = rz_on ? ROTOR_BASE + i : 0;
        o[0] = (u8)tl; o[1] = (u8)(rz_on ? (0x18 | (tl >> 8)) : 0);
        o[2] = (u8)(cx - 16 + (s16)((i & 3) * 8)); o[3] = (u8)(cy - 16 + (s16)((i >> 2) * 8));
        R8(SHPAL + S_ROTOR + i) = ROTOR_SPAL;
        o += 4;
    }
}

/* ---------------------------------------------------------------- plan 1 : boss, textes, HUD */
static void boss_map(u16 f)
{
    u16 x, y;
    const u16 __far *m;
    m = BOSS_MAP + f * (BW * BH);
    for (y = 0; y < BH; ++y)
        for (x = 0; x < BW; ++x) R16(0x9000 + (y * 32 + x) * 2) = m[y * BW + x];
}

static void clear_rows(u16 r0, u16 r1)
{
    u16 i;
    for (i = r0 * 32; i < r1 * 32; ++i) R16(0x9000 + i * 2) = 0;
}

static void putc_(u16 row, u16 col, u16 ch)
{
    /* hors HUD, le texte suit le defilement du boss : colonne corrigee de bx (multiple de 8) */
    if (row != HUD_ROW) col = (u16)((col - (u16)(bx >> 3)) & 31);
    R16(0x9000 + (row * 32 + col) * 2) = (u16)((ch == ' ' ? FONT_BASE : ch + FONT_BASE - 32) | (HUD_PAL << 9));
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

static void bar(void)
{
    u16 i, px_, k;
    hp_shown = hp;
    px_ = (u16)(hp * 96U / HP_MAX);     /* 16 bits : pas de division longue (pas de lib) */
    for (i = 0; i < 12; ++i) {
        k = px_ > 8 ? 8 : px_;
        px_ -= k;
        R16(0x9000 + (HUD_ROW * 32 + 4 + i) * 2) = (u16)((T_BAR + k) | (BAR_PAL << 9));
    }
    text(HUD_ROW, 17, phase == 1 ? "P1" : (phase == 2 ? "P2" : "P3"));
}

static void hud(void)
{
    u16 i;
    for (i = 0; i < 20; ++i) putc_(HUD_ROW, i, ' ');
    if (state == ST_TITLE) {
        text(HUD_ROW, 2, "COLOSSE");
        if (bestt) { text(HUD_ROW, 11, "REC"); num(HUD_ROW, 15, bestt, 3); }
        return;
    }
    putc_(HUD_ROW, 0, 'V'); num(HUD_ROW, 1, lives, 1);
    bar();
}
