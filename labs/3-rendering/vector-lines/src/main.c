/* VECTEURS - wireframe vector lines drawn by the TLCS-900 at 60 images/s (R&D, 23/12/2026).
 * Wireframe 3D objects drawn as LINES by the TLCS-900 into tiles ALLOCATED ON DEMAND: a cell of
 * the 20 x 17 object area that no line touches stays on tile 0 (blank); the first pixel that falls
 * in a cell takes a tile of the hidden image's pool (A = tiles 1..215, B = 216..430). In the VBlank
 * the pools swap: the map words of the new image's cells are written and those of the old one
 * cleared, from the allocation lists (no scan). Tiles 431.. = HUD glyphs, rows 17-18.
 * Everything hot is asm copied to RAM 0x5000 (vec.asm): line kernel, 3D transform, map reset.
 * The text (counters) is drawn with the same lines: a vector font.
 * Modes, 10 s each, in a loop (A: next mode): more and more objects (segments) per image, and
 * one mode with the line kernel written in C (same pixels) for comparison.
 * cost_l[mode] = lines (of 199 per frame) from the start of an image to its end. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef signed short s16;
#include "data.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 600
#define NMODES 7
#define MAXOBJ 24
#define MAXSEG 220
#define HUDMAX 40
#define RAM_VEC 0x5000UL
#define RAM_VEC_MAX 0x1000
#define CELL 0x6100UL
#define ALISTA 0x6540UL                         /* ALIST[t] = cell of tile t (512 words) */
#define ALIST(b) (ALISTA + (u32)POOLIDX(b) * 2)
#define POOLIDX(b) ((b) ? 216 : 1)
#define POOL0(b) ((b) ? (u16)(0xA000 + 216 * 16) : (u16)(0xA000 + 1 * 16))
#define POOL1(b) ((b) ? (u16)(0xA000 + 431 * 16) : (u16)(0xA000 + 216 * 16))
#define GLYPH_TILE0 431
#define SEGS(b) ((b) ? segs1 : segs0)
#define OBJS ((u32)objs)
#define PTS 0x6080UL

extern void vec_draw(void);
extern void vec_scene(void);
extern void vec_reset(void);
extern void vec_flip(void);
extern void vec_copy(void);
extern void vec_end(void);
/* call the RAM copy (0x5800 + offset in the block), never the cartridge original */
#define RAMCALL(f) ((void (*)(void))(RAM_VEC + ((u32)f - (u32)vec_draw)))()

#define K_ASM 0
#define K_C 1
#define M_AUTO 5                                /* adds an object every second without a missed frame */
static const u8 MODE_NOBJ[NMODES] = {1, 2, 3, 4, 1, 1, 2};
static const u8 MODE_KERN[NMODES] = {K_ASM, K_ASM, K_ASM, K_ASM, K_ASM, K_ASM, K_C};
static const u8 CYCLE[5] = {M_CUBE, M_OCTA, M_SHIP, M_ICOSA, M_STAR};

volatile u16 frame, t, mode, want_mode, next_req, vec_size;
volatile u16 spins, spins_acc, spins_last;
volatile u16 need, busy, ready, front, lastf, images, images_s;
volatile u16 made_n, made_tiles, made_ovf, made_cost, made_geo;
volatile u16 shown_n, shown_tiles, shown_cost, shown_count;
volatile u16 cost_l[NMODES], cost_max[NMODES], geo_l[NMODES], ips_m[NMODES], seg_m[NMODES], tiles_m[NMODES];
volatile u16 miss[NMODES], ovf_total, isr_l, isr_max;
volatile u16 want_nobj, miss_win, auto_best, auto_seg, auto_hist[12];
volatile u16 hud_due, hud_n, hud_ips, hud_cpu;
volatile u16 segn[2], acount[2], nobj, gtile_n;
u8 objs[MAXOBJ * 40];                          /* object records read by vec_scene */
u16 gtile[64];                                  /* tile of each glyph (code - 32), 0 = none */
u8 segs0[MAXSEG * 4], segs1[MAXSEG * 4];

static void __interrupt vblank(void);
static void draw_c(void);

/* -------------------------------------------------------------- HUD: vector glyphs, drawn ONCE in tiles */
static void tile_text(u16 row, u16 col, const char __far *s)
{
    u16 c;
    while ((c = (u16)(u8)*s++) != 0) { R16(0x9000 + (row * 32 + col) * 2) = gtile[c - 32]; ++col; }
}

static void tile_num(u16 row, u16 col, u16 v, u16 digits)
{
    u16 d, lead;
    col += digits;
    for (d = 0; d < digits; ++d) {
        lead = (d > 0 && v == 0);
        R16(0x9000 + (row * 32 + (--col)) * 2) = lead ? 0 : gtile['0' + v % 10 - 32];
        v /= 10;
    }
}

static void build_hud(void)
{
    tile_text(17, 0, MODE_KERN[mode] == K_C ? "C  " : mode == M_AUTO ? "AUT" : "ASM");
    tile_text(17, 18, "M");
    tile_num(17, 19, mode + 1, 1);
    tile_num(17, 4, nobj, 2);
    tile_text(17, 7, "OBJ");
    tile_text(17, 11, "SEG");
    tile_num(17, 15, shown_n, 3);
    tile_text(18, 0, "CPU");
    tile_num(18, 4, hud_cpu, 3);
    tile_text(18, 8, "I/S");
    tile_num(18, 12, hud_ips, 2);
    tile_text(18, 15, "T");
    tile_num(18, 16, shown_tiles, 3);
}

/* the glyphs, traced by the line kernel into tiles 431.. (one glyph per cell of row 0) */
static void make_glyphs(void)
{
    static const char __far SET[] = "0123456789ABCDEGIJLMNOPRSTUVX/:+-";
    u16 k, i, n, g, c, pass, first;
    u8 *p;
    first = 0;
    for (pass = 0; first < sizeof(SET) - 1; ++pass) {
        n = 0;
        for (k = 0; k < 20 && first + k < sizeof(SET) - 1; ++k) {
            c = (u16)(u8)SET[first + k] - 32;
            g = GLYPH_FIRST[c];
            for (i = 0; i < GLYPH_COUNT[c]; ++i, ++g) {
                p = segs0 + n * 4;
                p[0] = (u8)(k * 8 + 1 + GLYPH[g * 4]); p[1] = GLYPH[g * 4 + 1];
                p[2] = (u8)(k * 8 + 1 + GLYPH[g * 4 + 2]); p[3] = GLYPH[g * 4 + 3];
                ++n;
            }
        }
        R32(0x6000) = (u32)segs0; R16(0x6004) = (u16)(u32)(segs0 + n * 4);
        R16(0x6008) = (u16)(0xA000 + (GLYPH_TILE0 + gtile_n) * 16); R16(0x600A) = (u16)(0xA000 + 511 * 16);
        R16(0x6010) = 0;
        R8(0x6030) = 0xC0; R8(0x6031) = 0x30; R8(0x6032) = 0x0C; R8(0x6033) = 0x03;
        RAMCALL(vec_draw);
        for (i = 0; i < k; ++i) {
            c = R16(CELL + i * 2);
            gtile[(u16)(u8)SET[first + i] - 32] = c ? (u16)((c - 0xA000) >> 4) : 0;
            if (c) ++gtile_n;
            R16(CELL + i * 2) = 0;
        }
        first += k;
    }
}

/* -------------------------------------------------------------- objects */
/* object record (40 bytes), read and updated by vec_scene (motion, angles, sines, projection) */
typedef struct {
    u32 model; s16 cx, cy, sa, ca, sb, cb;
    s16 x, y, vx, vy;                               /* 1/64 pixel */
    u8 a, b, da, db;
    s16 lo, hix, hiy;
    u8 pad[6];
} Obj;
#define OB(i) ((Obj *)(objs + (i) * 40))

static void setup_obj(u16 i, u16 big)
{
    u16 id, bd;
    Obj *o;
    o = OB(i);
    id = big ? M_ICOSA_BIG : CYCLE[i % 5];
    o->model = (u32)(MODELS + MODEL_OFS[id]);
    bd = MODELS[MODEL_OFS[id] + 3];
    o->lo = (s16)(bd << 6); o->hix = (s16)((159 - bd) << 6); o->hiy = (s16)((135 - bd) << 6);   /* rows 17-18: HUD */
    o->x = (s16)((bd + (i * 37 + 11) % (160 - 2 * bd)) << 6);
    o->y = (s16)((bd + (i * 53 + 29) % (136 - 2 * bd)) << 6);
    o->vx = (s16)((((i * 29) % 96) + 32) * ((i & 1) ? 1 : -1));
    o->vy = (s16)((((i * 41) % 80) + 24) * ((i & 2) ? 1 : -1));
    o->a = (u8)(i * 40); o->b = (u8)(i * 70);
    o->da = (u8)(1 + i % 3); o->db = (u8)(2 + (i * 7) % 3);
}

static void setup_mode(u16 m)
{
    u16 i;
    nobj = MODE_NOBJ[m]; want_nobj = nobj;
    for (i = 0; i < nobj; ++i) setup_obj(i, m == 4);
}

static u16 lines_now(u16 *f)
{
    u16 f0, l;
    f0 = frame; l = R8(0x8009);
    if (frame != f0) { f0 = frame; l = R8(0x8009); }
    if (l >= 152 && l < 154) {                          /* VBlank begun, its ++frame maybe not yet */
        while (frame == f0 && R8(0x8009) < 154) ;
        f0 = frame; l = R8(0x8009);
    }
    *f = f0;
    return (u16)(l >= 152 ? l - 152 : l + 47);          /* lines since the VBlank start (frame++) */
}

/* -------------------------------------------------------------- one image into buffer b */
static void make_image(void)
{
    u16 b, f0, l0, f1, l1, f2, l2, step, n, m;
    b = (u16)(front ^ 1); m = mode;
    l0 = lines_now(&f0);
    step = (u16)(f0 - lastf); lastf = f0;
    if (step > 4) step = 4;
    if (step == 0) step = 1;
    R32(0x605C) = (u32)SIN; R8(0x6066) = (u8)step;
    R32(0x6040) = OBJS; R16(0x6044) = nobj;
    R32(0x6048) = (u32)SEGS(b);
    R32(0x604C) = (u32)RECIP; R32(0x6050) = PTS;
    RAMCALL(vec_scene);
    n = (u16)((R32(0x6048) - (u32)SEGS(b)) >> 2);
    l1 = lines_now(&f1);
    /* draw */
    R32(0x6000) = (u32)SEGS(b); R16(0x6004) = (u16)R32(0x6048);
    R16(0x6008) = POOL0(b); R16(0x600A) = POOL1(b);
    R16(0x6010) = 0;
    R8(0x6030) = 0xC0; R8(0x6031) = 0x30; R8(0x6032) = 0x0C; R8(0x6033) = 0x03;
    if (MODE_KERN[m] == K_C) draw_c(); else RAMCALL(vec_draw);
    acount[b] = (u16)((u16)(R16(0x6008) - POOL0(b)) >> 4);
    R32(0x600C) = ALIST(b); R16(0x6056) = acount[b]; R16(0x601C) = 0;   /* CELL empty again */
    RAMCALL(vec_reset);
    segn[b] = n;
    l2 = lines_now(&f2);
    made_n = n; made_tiles = acount[b]; made_ovf = R16(0x6010);
    made_geo = (u16)((f1 - f0) * 199 + l1 - l0);
    made_cost = (u16)((f2 - f0) * 199 + l2 - l0);
    if (t > 8) {
        cost_l[m] = made_cost; if (made_cost > cost_max[m]) cost_max[m] = made_cost;
        geo_l[m] = made_geo; seg_m[m] = n; tiles_m[m] = made_tiles;
    }
    ovf_total += made_ovf;
}

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6A00; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* Z80 stopped (silence) */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    R8(0x6F) = 0x4E;
    for (i = 0; i < 4096; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = 0x0F4;                               /* plane 1 pal 0: green, cyan, white */
    R16(0x8284) = 0xFD2;
    R16(0x8286) = 0xFFF;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x100;                               /* background: very dark blue */
    for (i = 0; i < 16; ++i) R8(0x6030 + i) = (u8)(((i >> 2) << 6) >> ((i & 3) * 2));
    {   /* hot RAM: vec.asm is position-independent */
        const u8 __far *src;
        src = (const u8 __far *)vec_draw;
        vec_size = (u16)((u32)vec_end - (u32)vec_draw);
        if (vec_size > RAM_VEC_MAX) for (;;) R8(0x6F) = 0x4E;   /* would overwrite the lists */
        for (i = 0; i < vec_size; ++i) R8(RAM_VEC + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0;
    make_glyphs();
    setup_mode(0);
    build_hud();
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        previous = keys;
        if (need) {
            need = 0; busy = 1;
            if (want_mode != mode) {
                mode = want_mode;
                setup_mode(mode);
                hud_due = 1;
            }
            if (mode == M_AUTO && want_nobj != nobj) {
                if (want_nobj > nobj) setup_obj(nobj, 0);
                nobj = want_nobj; hud_due = 1;
            }
            if (hud_due) { hud_due = 0; build_hud(); }
            make_image();
            ready = 1; busy = 0;
            continue;
        }
        {
            u16 f0;
            f0 = frame;
            while (frame == f0 && !need) ++spins;      /* free CPU, counted */
        }
    }
}

/* -------------------------------------------------------------- the same lines, in C */
static u16 c_next, c_end;


static u16 c_tile(u16 cell)
{
    u16 a, k, *e;
    e = (u16 *)(CELL + cell * 2);
    a = *e;
    if (!a) {
        if (c_next >= c_end) { R16(0x6010) = (u16)(R16(0x6010) + 1); return 0xBFF0; }
        a = c_next; c_next += 16;
        *e = a;
        R16(ALISTA + ((a - 0xA000) >> 3)) = (u16)(u32)e;
        for (k = 0; k < 16; k += 2) R16(a + k) = 0;
    }
    return a;
}

static void c_plot(u16 x, u16 y, u16 c)
{
    u16 a;
    a = (u16)(c_tile((u16)((y >> 3) * 32 + (x >> 3))) + (y & 7) * 2 + ((x & 4) ? 0 : 1));
    R8(a) = (u8)(R8(a) | (u8)((c << 6) >> ((x & 3) * 2)));
}

static void draw_c(void)
{
    u16 n, c, k, x0, y0, x1, y1, dx, dy, x, y, tmp;
    s16 err, sx, sy;
    const u8 *p;
    c_next = R16(0x6008); c_end = R16(0x600A);
    p = (const u8 *)R32(0x6000); n = (u16)((R16(0x6004) - (u16)R32(0x6000)) >> 2);
    c = 3;
    while (n--) {
        x0 = p[0]; y0 = p[1]; x1 = p[2]; y1 = p[3]; p += 4;
        if (x0 == 0xFF) { c = y0; continue; }
        dx = x1 > x0 ? x1 - x0 : x0 - x1;
        dy = y1 > y0 ? y1 - y0 : y0 - y1;
        if (dx >= dy) {
            if (x0 > x1) { tmp = x0; x0 = x1; x1 = tmp; tmp = y0; y0 = y1; y1 = tmp; }
            sy = y1 >= y0 ? 1 : -1;
            err = (s16)(dx >> 1); x = x0; y = y0;
            c_plot(x, y, c);
            for (k = 0; k < dx; ++k) {
                ++x; err -= (s16)dy;
                if (err < 0) { err += (s16)dx; y = (u16)(y + sy); }
                c_plot(x, y, c);
            }
        } else {
            if (y0 > y1) { tmp = x0; x0 = x1; x1 = tmp; tmp = y0; y0 = y1; y1 = tmp; }
            sx = x1 >= x0 ? 1 : -1;
            err = (s16)(dy >> 1); x = x0; y = y0;
            c_plot(x, y, c);
            for (k = 0; k < dy; ++k) {
                ++y; err -= (s16)dx;
                if (err < 0) { err += (s16)dy; x = (u16)(x + sx); }
                c_plot(x, y, c);
            }
        }
    }
    R16(0x6008) = c_next;
}

/* -------------------------------------------------------------- VBlank */
static void __interrupt vblank(void)
{
    u16 l;
    R8(0x6F) = 0x4E;
    ++frame;
    if (ready) {                                       /* flip: 380 map words */
        R32(0x6020) = ALIST(front); R16(0x6024) = acount[front];
        R32(0x6028) = ALIST(front ^ 1); R16(0x602C) = acount[front ^ 1]; R16(0x602E) = POOLIDX(front ^ 1);
        RAMCALL(vec_flip);
        front ^= 1;
        shown_n = made_n; shown_tiles = made_tiles; shown_cost = made_cost; ++shown_count;
        ready = 0; ++images;
    } else if (t > 8) { ++miss[mode]; ++miss_win; }    /* no image ready: a repeated frame */
    if (mode == M_AUTO && t > 0 && t % 60 == 0) {      /* AUTO: one object more after a clean second */
        if (miss_win == 0 && nobj < MAXOBJ) {
            if (nobj > auto_best) { auto_best = nobj; auto_seg = shown_n; }
            want_nobj = (u16)(nobj + 1);
        } else if (miss_win > 0 && nobj > 1) want_nobj = (u16)(nobj - 1);
        if (t / 60 <= 12) auto_hist[t / 60 - 1] = nobj;
        miss_win = 0;
    }
    if (t == 0) miss_win = 0;
    if (!busy && !need && !ready) need = 1;            /* hidden buffer free: next image now */
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if (t % 60 == 0) { images_s = images; images = 0; if (t > 64) ips_m[mode] = images_s; }
    if ((frame & 7) == 0) {
        hud_ips = images_s; hud_cpu = shown_cost < 655 ? (u16)((u16)(shown_cost * 100) / 199)          /* no u16 overflow */
                : shown_cost < 1310 ? (u16)((u16)((shown_cost >> 1) * 100) / 99) : 999;
        hud_due = 1;
    }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    l = R8(0x8009); l = (u16)(l >= 152 ? l - 152 : l + 47);
    isr_l = l; if (l > isr_max && frame > 8) isr_max = l;
}
