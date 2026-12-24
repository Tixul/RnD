/* obj.c - SECTEURS (the game): the OBJECTS and ENEMIES.
 * DRAWING (objets(), after render() + sol(), det 1: 40 columns of 4 px x 96 lines, hidden plane): each object
 * is rotated like a vertex, projected (same computation as the walls: column16 = 320 + (xc iz 5) >> 12, line16 = 768 -
 * ((h - eye) 5 iz) >> 10), sorted far to near, then drawn column by column by objcols (objc.asm, in RAM),
 * MASKED by the events of mur.asm (0x5A40 + x 12: 3 x (iz, YT, YB), near to far; the window = the one of the
 * last event nearer than the object). Its COLOUR: the map of the hidden plane gives the touched tiles the palette
 * of its type (objrest restores them the next frame in that plane).
 * THE GAME (obj_pas(), at every step of jeu() in main.c): the player's shot (hshots, counted by hudv.asm at each shot:
 * the nearest enemy at the CENTRE of the image, if visible there), the enemies (woken when their sector is seen:
 * the dog runs and bites, the guard keeps his distance and throws balls, the mask turret floats and throws
 * balls, the ghost walks up and strikes), the balls (objects: you dodge them; a wall stops them), health and
 * ammunition (keys: main.c). The screens: ecran.c. Returns 1 at the end of the death screen (main.c reloads the level).
 * RAM (object block 0x60C0..0x65FF): 0x60C0 the objects (20 x 12: the level's N->nobj at the same ranks as opris,
 * then the balls), 0x61B0 the projected ones (16 x 12), 0x6270 the parameters of objc.asm, 0x62A0 objc.asm (f_ramo). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef short s16;
typedef long s32;
typedef signed char s8;
#include "obj.h"
#include "son_ids.h"                                /* son_secteurs.py: the SFX_* */
/* #define OBJTEST: obj_pas compares at every step the original C loop and obj_boucle (0x6A04: faults, 0x6A06: steps) */
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define NEAR 16
#define NOBJ 20
#define NPJ 16
#define O_DV 0x6270
#define O_X0 0x6272
#define O_X1 0x6274
#define O_IZ 0x6276
#define O_Y0 0x6278
#define O_Y1 0x627A
#define O_ACC 0x627C
#define O_DUL 0x6280
#define O_TEX 0x6284
#define O_TH 0x6288
#define O_V0 0x628A
#define O_TB 0x628C
#define O_MAP 0x628E
#define O_PAL 0x6290
#define O_MSK 0x6298
/* the states */
#define E_DORT 0
#define E_ACTIF 1
#define E_MORT 2                                    /* collapses (tm steps), then disappears */
#define MORTT 24

typedef struct { s16 x, y, z; u8 sec, typ, st, tm, pv, cd; } Obj;              /* 12 bytes; ball: pv, cd = vx, vy */
typedef struct { u16 iz; s16 l, w, t, h; u8 i, lv; } Pj;                         /* 12 bytes */
#define OB ((Obj *)0x60C0)
#define PJ ((Pj *)0x61B0)

extern const s16 __far SN[];
extern s16 rpx, rpy, rpa, reye, px, py, sec;
extern u8 slt[], qs[];
extern u16 nq, demo, hlife, hammo, opris, harme, hammo2;   /* hud.c: harme bit 0 = the scattergun in hand, bit 1 = picked up */
void arme_mets(u16 a);                              /* hud.c: 0 the pistol, 1 the scattergun in hand */
#define FMAX 30                                     /* the scattergun's shells, at most */
extern void objcols(void), objrest(void);
extern u16 obj_boucle(void);
u16 ou_va(u16 k, s16 x, s16 y, s16 r);
s16 sol_de(u16 k);
void bruit(u16 id, u16 prio);
void ecran_init(void); u16 ecran_pas(u16 mort);     /* ecran.c */
extern u16 ecran;
/* the engine BENCHES (modele.py has no objects): nothing is drawn if the word 0x6A00 (outside the RAM cleared at
 * boot, above the stack) equals OBJ_OFF, written by the bench before boot */
#define OBJ_OFF 0x0BE70FF0UL
u16 t_obj, t_obj_max, n_vu, hshots, lshots, nobj0, hasard, pas;
u16 ohaut, bo_i, bo_bit, bo_m;                      /* objects 0 .. ohaut - 1: beyond, everything is empty; geo.asm obj_boucle */
u32 mmask[2], vus;                                 /* per plane: the tile columns with an object palette; the sectors seen */
/* is sector s (< 32: gen.py) seen? = vus & (1UL << s), without the 32-bit shift */
#define VU(s) (((const u8 *)&vus)[(s) >> 3] & (u8)(1 << ((s) & 7)))

/* the level: its objects (main.c charge(): N->obj = (type, x, y, sector) x n), their palettes */
void obj_init(const s16 __far *o, u16 n, const s16 __far *sfl)
{
    u16 i, t, p;
    nobj0 = n > NOBJ ? NOBJ : n;
    for (i = 0; i < NOBJ; ++i) OB[i].typ = 0;
    ohaut = nobj0;
    for (i = 0; i < nobj0; ++i) {
        Obj *b = &OB[i]; const s16 __far *q = o + i * 4;
        t = (u16)q[0]; if (t >= NTYP) t = 0;
        b->typ = (u8)t; b->x = q[1]; b->y = q[2]; b->sec = (u8)q[3]; b->z = sfl[q[3]] + OLIFT[t];
        b->st = E_DORT; b->tm = 0; b->pv = OPV[t]; b->cd = (u8)(30 + i * 7);
    }
    for (t = 0; t < NTYP; ++t) if ((p = OPALN[t]) != 0) {   /* (0, dark and mid of the level's walls, the colour) */
        u16 a = 0x8280 + p * 8, c1 = R16(0x8282), c2 = R16(0x8284);
        R16(a) = 0; R16(a + 2) = c1; R16(a + 4) = c2; R16(a + 6) = OCOUL[t];
        R16(a + 0x80) = 0; R16(a + 0x82) = c1; R16(a + 0x84) = c2; R16(a + 0x86) = OCOUL[t];
    }
    hshots = lshots = 0;
    ecran_init();
}

static void dessine(const Pj *p)                    /* the parameters of objcols (objc.asm), then the columns */
{
    u16 ty = OB[p->i].typ, tw = OTW[ty], th = OTH[ty], tb = R16(0x5824), x0, x1, y0, y1, dv;
    const Obj *o = &OB[p->i]; u16 of = OOFF[ty];      /* the 2nd pose: walking (guard, dog, ghost), eyes lit after a shot */
    s16 a;
    if (OOFF2[ty] != of && o->st == E_ACTIF && !o->tm &&
        (ty == T_TOURELLE ? o->cd > 100 : ((u16)(pas + p->i * 5) >> (ty == T_CHIEN ? 2 : 3)) & 1)) of = OOFF2[ty];
    a = (s16)((p->l + 7) >> 4); x0 = a < 0 ? 0 : (u16)a;
    a = (s16)((p->l + p->w + 7) >> 4); x1 = a > 40 ? 40 : a < 0 ? 0 : (u16)a;
    a = (s16)((p->t + 7) >> 4); y0 = a < 0 ? 0 : (u16)a;
    a = (s16)((p->t + p->h + 7) >> 4); y1 = a > 96 ? 96 : a < 0 ? 0 : (u16)a;
    if (x0 >= x1 || y0 >= y1) return;
    { s32 q = ((s32)th << 12) / (s32)p->h; dv = q > 0xFFFF ? 0xFFFF : (u16)q; }
    R16(O_DV) = dv; R16(O_X0) = x0; R16(O_X1) = x1; R16(O_Y0) = y0; R16(O_Y1) = y1; R16(O_IZ) = p->iz;
    R32(O_DUL) = (u32)(((s32)tw << 20) / (s32)p->w);
    R32(O_ACC) = (u32)((((s32)(x0 * 16 + 8 - p->l) * tw) << 16) / (s32)p->w);
    R32(O_TEX) = (u32)(OTEX + p->lv * NTEX + of); R16(O_TH) = th;
    R16(O_V0) = (u16)(((u32)(u16)(y0 * 16 + 8 - p->t) * dv) >> 4);
    R16(O_TB) = tb; R16(O_MAP) = tb == 1 ? 0x9000 : 0x9800; R16(O_PAL) = (u16)OPALN[ty] << 9;
    objcols();
    if (OPALN[ty]) { u16 c; for (c = x0 >> 1; c <= (x1 - 1) >> 1; ++c) mmask[tb == 1 ? 0 : 1] |= 1UL << c; }
}

/* after render() + sol() (det 1): all the visible objects in the hidden plane */
void objets(void)
{
    s16 c = SN[(rpa + 256) & 1023], s = SN[rpa & 1023];
    u16 i, j, n = 0;
    u8 ord[NPJ];
    u16 l0 = R8(0x8009), tb = R16(0x5824), b = tb == 1 ? 0 : 1, mp = b ? 0x9800 : 0x9000;
    if (mmask[b]) {                                  /* the map of the hidden plane: the palettes of its previous frame, cleared */
        R32(O_MSK) = mmask[b]; R16(O_MAP) = mp; R16(O_TB) = tb; objrest(); mmask[b] = 0;
    }
    vus = 0;
    for (j = 0; j < nq; ++j) ((u8 *)&vus)[qs[j] >> 3] |= (u8)(1 << (qs[j] & 7));    /* the sectors seen */
    for (i = 0; i < ohaut && n < NPJ; ++i) {
        Obj *o = &OB[i]; Pj *p; s16 dx, dy, z, xc, S, hw, t, bo, hh; u16 iz, ty = o->typ, lv;
        if (!ty || (i < 16 && (opris & (1 << i)))) continue;
        if (!VU(o->sec)) continue;                /* its sector is not seen */
        dx = o->x - rpx; dy = o->y - rpy;
        z = (s16)(((s32)dx * c + (s32)dy * s) >> 14);
        if (z < NEAR) continue;
        xc = (s16)(((s32)dx * s - (s32)dy * c) >> 14);
        iz = (u16)((s32)262144 / (s32)z);
        S = (s16)(320 + (((s32)xc * (s16)iz * 5) >> 12));
        hw = (s16)(((s32)OWW[ty] * (s16)iz * 5) >> 13);
        if (hw <= 0 || S + hw < 0 || S - hw > 640) continue;
        hh = OWH[ty]; if (o->st == E_MORT) hh = (s16)((u16)hh * o->tm / MORTT);   /* it collapses */
        t = (s16)(768 - (((s32)(o->z + hh - reye) * 5 * (s16)iz) >> 10));
        bo = (s16)(768 - (((s32)(o->z - reye) * 5 * (s16)iz) >> 10));
        if (bo - t < 16 || bo < 0 || t > 1536) continue;
        lv = (iz > 1365 ? 0 : iz > 682 ? 1 : iz > 409 ? 2 : 3) + slt[o->sec]; if (lv > 3) lv = 3;
        if (ty == T_BOULE || (o->st == E_ACTIF && o->tm)) lv = 0;   /* the ball glows; hit: a flash */
        p = &PJ[n]; p->iz = iz; p->l = S - hw; p->w = 2 * hw; p->t = t; p->h = bo - t; p->i = (u8)i; p->lv = (u8)lv;
        for (j = n; j > 0 && PJ[ord[j - 1]].iz > iz; --j) ord[j] = ord[j - 1];   /* far (small iz) to near */
        ord[j] = (u8)n; ++n;
    }
    n_vu = n;
    if (R32(0x6A00) != OBJ_OFF) for (i = 0; i < n; ++i) dessine(&PJ[ord[i]]);
    { u16 l1 = R8(0x8009); t_obj = l1 >= l0 ? l1 - l0 : l1 + 199 - l0; if (t_obj > t_obj_max) t_obj_max = t_obj; }
}

/* ------------------------------------------------------------------------------------------------------ the game */
static u16 dist(s16 dx, s16 dy)                     /* approximate: max + min / 2 */
{
    u16 a = (u16)(dx < 0 ? -dx : dx), b = (u16)(dy < 0 ? -dy : dy);
    return a > b ? a + (b >> 1) : b + (a >> 1);
}
/* dx v / d rounded towards 0 (|dx| <= d: |result| <= v). (s32)dx * v / d (v, d: u16) was compiled by cc900 as an
 * UNSIGNED division (div): wrong as soon as dx < 0 (enemies went neither left nor up, nor did the balls) */
static s16 part(s16 dx, u16 v, u16 d)
{
    u16 q = (u16)((u16)(dx < 0 ? -dx : dx) * v) / d;   /* |dx| v < 65536: |dx| <= d < 13107 (the levels), v <= 5 */
    return dx < 0 ? -(s16)q : (s16)q;
}
static u16 alea(void) { hasard = (u16)(hasard * 25173 + 13849); return hasard >> 8; }

/* does column x (0..39) let the projected object p be seen (its lines t .. t + h, in 16ths)? the events of the frame */
static u16 voit(u16 x, const Pj *p)
{
    const u8 *ev = (const u8 *)(0x5A40 + x * 12);
    u16 k, top = 0, bot = 96;
    s16 y0 = (s16)((p->t + 7) >> 4), y1 = (s16)((p->t + p->h + 7) >> 4);
    for (k = 0; k < 3; ++k) {
        if (*(const u16 *)(ev + k * 4) <= p->iz) break;
        top = ev[k * 4 + 2]; bot = ev[k * 4 + 3];
    }
    return (s16)top < y1 && y0 < (s16)bot;
}

static void touche(Obj *o, u16 d)                   /* an enemy loses d hit points */
{
    if (o->pv > d) { o->pv -= (u8)d; o->st = E_ACTIF; o->tm = 6; bruit(SFX_TOUCHE, 2); }   /* the flash, motionless for an instant */
    else { o->pv = 0; o->st = E_MORT; o->tm = MORTT; bruit(SFX_MORT, 3); }
}
/* the shot: the pistol = the nearest enemy at the centre (columns 19, 20), 1 point; the scattergun = ALL the
 * enemies seen in the centre cone (columns 15 .. 24), 2 points each (1 far away) */
static void tir(void)
{
    u16 i, best = 255, biz = 0;
    if (harme & 1) {
        bruit(SFX_FUSIL, 1);
        for (i = 0; i < n_vu; ++i) {
            const Pj *p = &PJ[i]; Obj *o = &OB[p->i]; u16 c;
            if (!OPV[o->typ] || o->st == E_MORT) continue;
            if (p->l > 400 || p->l + p->w <= 240) continue;
            c = (u16)((p->l + (p->w >> 1)) >> 4); if (c < 15) c = 15; else if (c > 24) c = 24;
            if (!voit(c, p)) continue;
            touche(o, p->iz < 400 ? 1 : 2);
        }
        return;
    }
    for (i = 0; i < n_vu; ++i) {
        const Pj *p = &PJ[i]; Obj *o = &OB[p->i];
        if (!OPV[o->typ] || o->st == E_MORT) continue;
        if (p->l > 320 || p->l + p->w <= 320 || p->iz <= biz) continue;
        if (!voit(19, p) && !voit(20, p)) continue;
        best = p->i; biz = p->iz;
    }
    bruit(SFX_TIR, 1);
    if (best != 255) touche(&OB[best], 1);
}

static void lance(const Obj *e, u16 v)              /* a ball from e towards the player, at speed v */
{
    u16 i, d; s16 dx = px - e->x, dy = py - e->y;
    for (i = nobj0; i < NOBJ && OB[i].typ; ++i) ;
    if (i == NOBJ) return;
    if (i >= ohaut) ohaut = i + 1;
    d = dist(dx, dy); if (!d) return;
    {   Obj *b = &OB[i];
        b->typ = T_BOULE; b->x = e->x; b->y = e->y; b->sec = e->sec; b->z = e->z + (OWH[e->typ] >> 1) - 7;
        b->pv = (u8)(s8)part(dx, v, d); b->cd = (u8)(s8)part(dy, v, d); b->tm = 150; b->st = E_ACTIF; }
    bruit(SFX_BOULE, 1);
}

static u16 blesse(u16 d)                            /* the player loses d; 1 = dead */
{
    if (demo) return 0;
    if (hlife > d) { hlife -= d; return 0; }
    hlife = 0; return 1;
}

/* the objects of one step, one per type (small functions: the compiler keeps their variables in registers) */
u16 boule(Obj *o)                            /* the ball: straight ahead; a wall (or time) puts it out */
{
    s16 nx = o->x + (s8)o->pv, ny = o->y + (s8)o->cd; u16 k = ou_va(o->sec, nx, ny, 4);
    if (k == 255 || !--o->tm) { o->typ = 0; return 0; }
    o->x = nx; o->y = ny; o->sec = (u8)k;
    if (dist(px - nx, py - ny) < 20) { o->typ = 0; if (!demo) bruit(SFX_AIE, 3); return blesse(8); }
    return 0;
}
static u16 ajoute(u16 *a, u16 n, u16 m)            /* n more ammunition in *a (m at most); 0 = already full */
{
    if (*a >= m) return 0;
    *a = *a + n > m ? m : *a + n; return 1;
}
void ramasse(Obj *o, u16 ty, u16 bit)        /* health, ammunition, the scattergun, its shells (keys: main.c) */
{
    u16 *bal = (harme & 1) ? &hammo2 : &hammo, *car = (harme & 1) ? &hammo : &hammo2;   /* the pistol's ones, the scattergun's */
    if (demo || !bit || dist(px - o->x, py - o->y) >= 32) return;
    if (ty == T_SOIN) { if (hlife >= 100) return; hlife = hlife + 25 > 100 ? 100 : hlife + 25; }
    else if (ty == T_FUSIL) { harme |= 2; ajoute(car, 10, FMAX); arme_mets(1); }      /* the scattergun: in hand at once */
    else if (ty == T_CARTOUCHES) { if (!ajoute(car, 6, FMAX)) return; }
    else if (!ajoute(bal, 12, 50)) return;
    opris |= bit; bruit(SFX_PRENDS, 2);
}
static u16 marche(Obj *o, u16 ty, u16 d)            /* the dog, the guard, the ghost */
{
    s16 dx = px - o->x, dy = py - o->y;
    u16 v = ty == T_CHIEN ? 4 : ty == T_GARDE ? 2 : 1, garde = ty == T_GARDE ? 110 : 36;
    if (d > garde) {                                /* towards the player (a side step if a wall is in the way) */
        s16 mx = part(dx, v, d), my = part(dy, v, d); u16 k = ou_va(o->sec, o->x + mx, o->y + my, 20);
        if (k == 255) { k = ou_va(o->sec, o->x + mx, o->y, 20); if (k != 255) my = 0;
            else { k = ou_va(o->sec, o->x, o->y + my, 20); mx = 0; } }
        if (k != 255) { o->x += mx; o->y += my; o->sec = (u8)k; o->z = sol_de(k) + OLIFT[ty]; }
    }
    if (o->cd) return 0;
    if (ty == T_GARDE) { if (VU(o->sec) && d < 600) { lance(o, 5); o->cd = (u8)(80 + (alea() & 63)); } return 0; }
    if (d < 44) { if (!demo) bruit(SFX_AIE, 3); o->cd = ty == T_CHIEN ? 40 : 60; return blesse(ty == T_CHIEN ? 6 : 10); }
    return 0;
}
u16 ennemi(Obj *o, u16 ty, u16 i, u16 bit)
{
    u16 d;
    if (ty == T_FUSIL || ty == T_CARTOUCHES) { ramasse(o, ty, bit); return 0; }   /* (geo.asm: 8, 9, 10 go elsewhere) */
    if (!OPV[ty]) return 0;                         /* a key (main.c), a type without life */
    if (o->st == E_MORT) { if (!--o->tm) { o->typ = 0; opris |= bit; } return 0; }
    if (ty == T_TOURELLE) o->z = sol_de(o->sec) + OLIFT[ty] + (s16)((SN[(pas * 8 + i * 97) & 1023] * 6) >> 14);   /* floats */
    if (o->st == E_DORT) { if (VU(o->sec)) o->st = E_ACTIF; else return 0; }
    if (o->tm) { --o->tm; return 0; }               /* hit: motionless for an instant */
    if (o->cd) --o->cd;
    d = dist(px - o->x, py - o->y);
    if (ty != T_TOURELLE) return marche(o, ty, d);
    if (!o->cd && VU(o->sec) && d < 700) { lance(o, 4); o->cd = (u8)(110 + (alea() & 31)); }   /* in place */
    return 0;
}

#ifdef OBJTEST
/* the test (test build only): the original C loop (the twin), compared at every step with obj_boucle */
static u16 boucle_c(void)
{
    u16 i, mort = 0;
    for (i = 0; i < NOBJ; ++i) {
        Obj *o = &OB[i]; u16 ty = o->typ, d; s16 dx, dy;
        if (!ty || (i < 16 && (opris & (1 << i)))) continue;
        dx = px - o->x; dy = py - o->y;
        if (ty == T_BOULE) {                            /* the ball: straight ahead; a wall (or time) puts it out */
            s16 nx = o->x + (s8)o->pv, ny = o->y + (s8)o->cd; u16 k = ou_va(o->sec, nx, ny, 4);
            if (k == 255 || !--o->tm) { o->typ = 0; continue; }
            o->x = nx; o->y = ny; o->sec = (u8)k;
            if (dist(px - nx, py - ny) < 20) { o->typ = 0; if (!demo) bruit(SFX_AIE, 3); mort |= blesse(8); }
            continue;
        }
        if (ty == T_SOIN || ty == T_MUNITIONS) {        /* the pickup (keys: main.c) */
            if (!demo && i < 16 && dist(dx, dy) < 32) {
                if (ty == T_SOIN) { if (hlife >= 100) continue; hlife = hlife + 25 > 100 ? 100 : hlife + 25; }
                else { if (hammo >= 50) continue; hammo = hammo + 12 > 50 ? 50 : hammo + 12; }
                opris |= 1 << i; bruit(SFX_PRENDS, 2);
            }
            continue;
        }
        if (!OPV[ty]) continue;
        if (o->st == E_MORT) { if (!--o->tm) { o->typ = 0; if (i < 16) opris |= 1 << i; } continue; }
        if (ty == T_TOURELLE) o->z = sol_de(o->sec) + OLIFT[ty] + (s16)((SN[(pas * 8 + i * 97) & 1023] * 6) >> 14);   /* floats */
        if (o->st == E_DORT) { if (vus & (1UL << o->sec)) o->st = E_ACTIF; else continue; }
        if (o->tm) { --o->tm; continue; }               /* hit: motionless for an instant */
        if (o->cd) --o->cd;
        d = dist(dx, dy);
        if (ty == T_TOURELLE) {                         /* in place; shoots when it sees */
            if (!o->cd && (vus & (1UL << o->sec)) && d < 700) { lance(o, 4); o->cd = (u8)(110 + (alea() & 31)); }
            continue;
        }
        {   u16 v = ty == T_CHIEN ? 4 : ty == T_GARDE ? 2 : 1, garde = ty == T_GARDE ? 110 : 36;
            if (d > garde) {                            /* towards the player (a side step if a wall is in the way) */
                s16 mx = (s16)((s32)dx * v / d), my = (s16)((s32)dy * v / d); u16 k = ou_va(o->sec, o->x + mx, o->y + my, 20);
                if (k == 255) { k = ou_va(o->sec, o->x + mx, o->y, 20); if (k != 255) my = 0;
                    else { k = ou_va(o->sec, o->x, o->y + my, 20); mx = 0; } }
                if (k != 255) { o->x += mx; o->y += my; o->sec = (u8)k; o->z = sol_de(k) + OLIFT[ty]; }
            }
            if (o->cd) continue;
            if (ty == T_GARDE) { if ((vus & (1UL << o->sec)) && d < 600) { lance(o, 5); o->cd = (u8)(80 + (alea() & 63)); } }
            else if (d < 44) { if (!demo) bruit(SFX_AIE, 3); mort |= blesse(ty == T_CHIEN ? 6 : 10); o->cd = ty == T_CHIEN ? 40 : 60; }
        }
    }
    return mort;
}
static u16 hache(void)                              /* the state the loop changes */
{
    u16 h = 0, i; const u8 *q = (const u8 *)OB;
    for (i = 0; i < NOBJ * 12; ++i) h = (u16)(h * 31 + q[i]);
    return (u16)(h * 31 + hasard) ^ (u16)(hlife * 7 + hammo * 11 + opris * 13 + ohaut * 17);
}
static u16 compare(void)
{
    u16 i, h1, m1, m2, s1 = hasard, s2 = hlife, s3 = hammo, s4 = opris, s5 = ohaut; u8 *q = (u8 *)OB, *sv = (u8 *)0x6A10;
    for (i = 0; i < NOBJ * 12; ++i) sv[i] = q[i];
    m1 = boucle_c(); h1 = hache();
    for (i = 0; i < NOBJ * 12; ++i) q[i] = sv[i];
    hasard = s1; hlife = s2; hammo = s3; opris = s4; ohaut = s5;
    m2 = obj_boucle();
    if (m1 != m2 || h1 != hache()) ++R16(0x6A04);
    ++R16(0x6A06); R16(0x6A0A) = 0x7E57;
    return m2;
}
#endif
/* one game step (main.c jeu(), at every step): 1 = the player is dead */
u16 obj_pas(void)
{
    u16 mort;
    if (ecran == 2) {                                  /* the death screen: the world frozen; done: the level restarts */
        if (!ecran_pas(0)) return 0;
        arme_mets(0); hlife = 100; hammo = 50; return 1;   /* the level restarts: the pistol in hand (the scattergun stays) */
    }
    ++pas;
    while (lshots != hshots) { ++lshots; tir(); }
#ifdef OBJTEST
    mort = compare();
#else
    mort = obj_boucle();                               /* geo.asm: objects 0 .. ohaut - 1, each with its function */
#endif
    while (ohaut && !OB[ohaut - 1].typ) --ohaut;
    ecran_pas(mort);                                   /* title, end; death: its screen starts */
    return 0;
}
