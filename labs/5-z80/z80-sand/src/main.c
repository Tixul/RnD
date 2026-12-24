/* z80-sand. Falling sand: 64 x 40 cells of 2 x 2 px (the field, 128 x 80 px, a box
 * with a funnel and 3 pegs). Two modes, each plays the same script of P_TOTAL passes (spouts, digs,
 * two flips of the box), then the other mode starts from the same scene:
 *   0 Z80   the simulation runs on the Z80 in its own RAM (it also plays the music)
 *   1 TLCS  the SAME simulation in C on the TLCS-900 (main loop), the Z80 only plays the music
 * In both modes the TLCS-900 copies the changed chunks (8 cells = 2 tile row words, x 2 lines)
 * to the tiles in the VBlank that follows a pass, then gives the inputs of the next pass: at most
 * one pass per frame, fewer if a pass lasts longer than a frame (then the sand slows down).
 * Pad: cross = cursor, A = pour at the cursor, B = dig at the cursor, OPTION = flip the box (the
 * script waits while you play). Text on SCR1 rows 12-17. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef signed short s16;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FEED_MAX 64
#define NMODES 2
/* Z80 shared variables, as the TLCS-900 sees them (Z80 address + 0x7000) */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_ENABLE 0x7F06
#define Z_LATE 0x7F0C
#define Z_DONE 0x7F10
#define Z_RACK 0x7F11
#define Z_PASSL 0x7F12
#define Z_GRAINS 0x7F14
#define Z_MOVED 0x7F16
#define Z_IN 0x7F20
#define MAP2 0x9800
#define TILEA(t) (0xA000 + (u16)(t) * 16)
extern void take_chg(void), render_asm(void);   /* src/render.asm, copied to RAM_RENDER, run there */
#define RAMCALL(f) ((void (*)(void))(RAM_RENDER + ((u32)f - (u32)take_chg)))()
u8 chg_shadow[GH];
volatile u8 copying;
extern const u8 __far render_asm_end[];
#define RAM_RENDER 0x5800
volatile u32 r_grid, r_chg;

volatile u16 frame, mode, state, spins, spins_acc, spins_last, underruns, pos;
volatile u16 passes_mode, passes_sec, pass_mark, script_p, grains, moved, moved_max;
volatile u16 mode_frames, mode_f0, render_max, render_n;
volatile u32 render_lines_m[NMODES], render_chunks_m[NMODES], render_n_m[NMODES], nchunks;
volatile u16 free_cpu[NMODES], frames_m[NMODES], pps_m[NMODES], moved_max_m[NMODES];
volatile u16 manual, cx, cy, keys_prev, dig_wait, rend_pass, total_passes;
volatile u8 engine, rack, c_done, wr, flip_req;
u8 c_in[8];
/* the TLCS-900 copy of the simulation (mode TLCS) */
u8 g[GW * GH];
u8 actc[GH], actn[GH], chg[GH];
u8 c_log[8][8];
volatile u16 c_pass, c_grains, c_moved;
volatile u32 c_lines;                    /* raster lines spent in c_step (VBlanks included) */
volatile u16 c_nsteps;

#define ST_RUN 0
#define ST_SWITCH 1                      /* the active engine is idle (pass done, not acked) */
#define ST_BUSY 2                        /* the main loop resets the scene */

static void __interrupt vblank(void);
static void feed(u16 max);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void c_step(const u8 *in);
static void full_render(void);
static void start_mode(void);

void main(void)
{
    u16 i, f0, fa, la, fb, lb;
    for (i = 0x4000; i < 0x5800; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + tables + scene, prefill the ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(MAP2 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 8; ++i) R16(TILEA(SPRITE_TILE0) + i * 2) = CURSOR_T[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 160; ++i)                          /* field: tiles FIELD_TILE0.. in rows of 16 */
        R16(MAP2 + (((i >> 4) + 1) * 32 + (i & 15) + 2) * 2) = (u16)(FIELD_TILE0 + i);
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8302) = 0xA87; R16(0x8304) = 0x4BE; R16(0x8306) = 0x26D;  /* plane 2: wall, sand A, sand B */
    R16(0x8282) = 0xFFF; R16(0x8284) = 0x000;                        /* plane 1 pal 0: text */
    R16(0x8202) = 0xFFF; R16(0x8204) = 0x333;                        /* sprite pal 0: cursor */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x311;                                             /* empty cells: night blue */
    R16(0x8800) = (u16)(SPRITE_TILE0 | (0x18 << 8));
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    for (i = 0; i < (u16)((u32)render_asm_end - (u32)take_chg); ++i)
        R8(RAM_RENDER + i) = ((const u8 __far *)take_chg)[i];
    mode = 0; cx = 32; cy = 20;
    full_render();
    start_mode();
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (state == ST_SWITCH) {                      /* the other mode, from the same scene */
            state = ST_BUSY;
            mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1);
            full_render();
            start_mode();
            continue;
        }
        if (state == ST_RUN && engine == 1 && c_done == rack) {
            /* time = frame (counted at the top of the VBlank IRQ, line 152) and lines since
               line 152 ; at lines 152-153 the IRQ may not have counted the frame yet: read again */
            do { do { fa = frame; la = R8(0x8009); } while (fa != frame); } while ((u16)(la - 152) < 2);
            c_step(c_in);
            do { do { fb = frame; lb = R8(0x8009); } while (fb != frame); } while ((u16)(lb - 152) < 2);
            la = (la >= 152) ? la - 152 : la + 46;
            lb = (lb >= 152) ? lb - 152 : lb + 46;
            c_lines += (u32)((u16)(fb - fa) * 198) + lb - la;
            ++c_nsteps;
            ++c_done;
            continue;
        }
        f0 = frame;
        while (frame == f0 && state != ST_SWITCH && !(engine == 1 && c_done == rack && state == ST_RUN)) ++spins;
    }
}

/* ---------------- the simulation in C (same bytes as sable.py and the Z80) ---------------- */
static void c_step(const u8 *in)
{
    u16 y, x, c, xd, k;
    u8 m, dn, cyb, up, v, rf, t, *row, *below;
    u8 *lg;
    lg = c_log[c_pass & 7];
    lg[0] = (u8)c_pass;
    for (k = 0; k < 7; ++k) lg[k + 1] = in[k];
    if (in[6]) {                                       /* flip */
        for (y = 1; y < GH / 2; ++y) {
            row = g + y * GW; below = g + (GH - 1 - y) * GW;
            for (x = 0; x < GW; ++x) { t = row[x]; row[x] = below[x]; below[x] = t; }
        }
        for (y = 1; y < GH - 1; ++y) actc[y] = 0xFF;
        for (y = 0; y < GH; ++y) chg[y] = 0xFF;
    }
    for (k = 0; k < 3; ++k) {
        x = in[k];
        if (x && !g[GW + x]) {
            v = (u8)(in[3] * 5);
            g[GW + x] = (x & 1) ? v : (u8)(v << 4);
            ++c_grains;
            actc[1] |= BITT[x]; chg[1] |= BITT[x];
        }
    }
    if (in[4]) {
        u16 dx, dy, yy;
        dx = in[4]; dy = in[5];
        for (yy = dy - 2; yy < dy + 2; ++yy)
            for (x = dx - 2; x < dx + 2; ++x)
                if (g[yy * GW + x] & 0xAA) { g[yy * GW + x] = 0; --c_grains; }
        for (yy = dy - 3; yy < dy + 2; ++yy) actc[yy] = 0xFF;
        for (yy = dy - 2; yy < dy + 2; ++yy) chg[yy] = 0xFF;
    }
    c_moved = 0;
    for (y = GH - 2; y >= 1; --y) {
        m = actc[y];
        if (!m) continue;
        rf = (u8)((c_pass + y) & 1);
        dn = 0; cyb = 0; up = 0;
        row = g + y * GW; below = row + GW;
        for (c = 0; c < 8; ++c) {
            if (!(m & (u8)(1 << c))) continue;
            for (x = c * 8; x < c * 8 + 8; ++x) {
                v = row[x];
                if (!(v & 0xAA)) continue;
                if (!below[x]) {
                    below[x] = v; row[x] = 0; xd = x;
                } else if (rf) {
                    if (!below[x + 1] && !row[x + 1]) { xd = x + 1; }
                    else if (!below[x - 1] && !row[x - 1]) { xd = x - 1; }
                    else continue;
                    below[xd] = (u8)((u8)(v << 4) | (u8)(v >> 4)); row[x] = 0;
                } else {
                    if (!below[x - 1] && !row[x - 1]) { xd = x - 1; }
                    else if (!below[x + 1] && !row[x + 1]) { xd = x + 1; }
                    else continue;
                    below[xd] = (u8)((u8)(v << 4) | (u8)(v >> 4)); row[x] = 0;
                }
                ++c_moved;
                dn |= BITT[xd]; cyb |= BITT[x]; up |= MSK3[x];
            }
        }
        actn[y + 1] |= dn; chg[y + 1] |= dn; chg[y] |= cyb; actn[y - 1] |= up;
    }
    for (y = 0; y < GH; ++y) { actc[y] = actn[y]; actn[y] = 0; }
    ++c_pass;
}

/* copy the changed chunks of a grid to the tiles: chunk (y, c) = tile row words of tiles
   2c, 2c+1 of tile row y / 4, lines (y & 3) * 2 and + 1 */

static void render(volatile u8 *grid, volatile u8 *cg)
{
    r_grid = (u32)grid; r_chg = (u32)cg;
    RAMCALL(render_asm);
}

static void full_render(void)
{
    u16 y, c, a;
    const u8 __far *p;
    u16 w0, w1;
    for (y = 0; y < GH; ++y) {
        p = INIT + y * GW;
        a = (u16)(TILEA(FIELD_TILE0 + (y >> 2) * 16) + (y & 3) * 4);
        for (c = 0; c < 8; ++c, p += 8, a += 32) {
            w0 = (u16)((u16)(u8)(p[0] | p[1]) << 8) | (u8)(p[2] | p[3]);
            w1 = (u16)((u16)(u8)(p[4] | p[5]) << 8) | (u8)(p[6] | p[7]);
            R16(a) = w0; R16(a + 2) = w0; R16(a + 16) = w1; R16(a + 18) = w1;
        }
    }
}

/* the inputs of the next pass: the script, or the pad */
static void next_inputs(u8 *in)
{
    u16 k;
    const u8 __far *s;
    for (k = 0; k < 7; ++k) in[k] = 0;
    if (manual) {
        u8 keys;
        keys = R8(0x6F82);
        in[3] = (u8)(((total_passes / 90) & 1) ? 3 : 2);
        if (keys & 0x10) in[0] = (u8)cx;
        if ((keys & 0x20) && !dig_wait) {
            in[4] = (u8)(cx < 3 ? 3 : cx > 60 ? 60 : cx);
            in[5] = (u8)(cy < 4 ? 4 : cy > 37 ? 37 : cy);
            dig_wait = 6;
        }
        if (flip_req) { in[6] = 1; flip_req = 0; }
        return;
    }
    s = SCRIPT + script_p * 7;
    for (k = 0; k < 7; ++k) in[k] = s[k];
    ++script_p;
}

/* Called with the engine of the new mode idle: the scene again, the first inputs, go. */
static void start_mode(void)
{
    u16 i;
    u8 in[8];
    engine = (u8)mode;
    script_p = 0; passes_mode = 0; moved_max = 0; manual = 0;
    pass_mark = 0; mode_f0 = frame;
    next_inputs(in);
    if (engine == 0) {
        for (i = 0; i < GW * GH; ++i) R8(Z_GRID + i) = INIT[i];
        for (i = 0; i < GH; ++i) { R8(Z_ACTC + i) = Z80_IMAGE[Z_ACTC - 0x7000 + i]; R8(Z_ACTN + i) = 0; R8(Z_CHG + i) = 0; }
        R16(Z_PASSL) = 0; R16(Z_GRAINS) = 0; R16(Z_MOVED) = 0;
        for (i = 0; i < 7; ++i) R8(Z_IN + i) = in[i];
        rack = R8(Z_DONE);
        R8(Z_ENABLE) = 1;
        R8(Z_RACK) = rack;
    } else {
        R8(Z_ENABLE) = 0;
        R8(Z_RACK) = R8(Z_DONE);                       /* the Z80 stays idle (music only) */
        for (i = 0; i < GW * GH; ++i) g[i] = INIT[i];
        for (i = 0; i < GH; ++i) { actc[i] = Z80_IMAGE[Z_ACTC - 0x7000 + i]; actn[i] = 0; chg[i] = 0; }
        c_pass = 0; c_grains = 0; c_moved = 0;
        for (i = 0; i < 7; ++i) c_in[i] = in[i];
        c_done = 0; rack = 0;
    }
    rend_pass = 0;
    show_text();
    state = ST_RUN;
}

static void pad(void)
{
    u8 keys;
    keys = R8(0x6F82);
    if (keys & 0x7F) manual = 300;                     /* 5 s after the last key: the script again */
    else if (manual) --manual;
    if (keys & 0x40 && !(keys_prev & 0x40)) flip_req = 1;
    if ((frame & 1) == 0) {
        if ((keys & 4) && cx > 1) --cx;
        if ((keys & 8) && cx < 62) ++cx;
        if ((keys & 1) && cy > 1) --cy;
        if ((keys & 2) && cy < 38) ++cy;
    }
    if (dig_wait) --dig_wait;
    keys_prev = keys;
    if (manual) R16(0x8802) = (u16)((u8)(16 + cx * 2 - 3) | ((u16)(u8)(8 + cy * 2 - 6) << 8));
    else {
        u16 sx;
        sx = SCRIPT[(script_p ? script_p - 1 : 0) * 7];
        R16(0x8802) = sx ? (u16)((u8)(16 + sx * 2 - 3) | ((u16)(u8)(8 + 2 - 6) << 8)) : (u16)(200 << 8);
    }
}

static void __interrupt vblank(void)
{
    u8 d;
    u16 l0, l1, k;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                            /* the Z80: one music frame, first */
    if (state == ST_RUN) {
        d = engine == 0 ? R8(Z_DONE) : c_done;
        if (d != rack) {                               /* a pass is done: take its marks, give the next one, show it */
            r_chg = engine == 0 ? (u32)Z_CHG : (u32)chg;
            RAMCALL(take_chg);
            ++passes_mode; ++passes_sec; ++total_passes;
            if (engine == 0) { grains = R16(Z_GRAINS); moved = R16(Z_MOVED); }
            else { grains = c_grains; moved = c_moved; }
            if (moved > moved_max) moved_max = moved;
            if (script_p >= P_TOTAL && !manual) {
                frames_m[mode] = (u16)(frame - mode_f0);
                moved_max_m[mode] = moved_max;
                state = ST_SWITCH;                     /* not acked: the engine stays idle */
            } else {
                if (engine == 0) {
                    u8 in[8];
                    next_inputs(in);
                    for (k = 0; k < 7; ++k) R8(Z_IN + k) = in[k];
                    rack = d; R8(Z_RACK) = rack;       /* the Z80 starts the next pass now ... */
                } else {
                    next_inputs(c_in);
                    rack = d;
                }
            }
            /* ... while its result is copied: a cell copied now may already show the next pass
               (it is then in the next marks and copied again), never an older one */
            copying = 1; ++rend_pass;
            l0 = R8(0x8009);
            render(engine == 0 ? (volatile u8 *)Z_GRID : (volatile u8 *)g, (volatile u8 *)0);
            l1 = R8(0x8009);
            copying = 0;
            l1 = (u16)(l1 >= l0 ? l1 - l0 : l1 + 198 - l0);
            render_lines_m[mode] += l1; ++render_n_m[mode]; ++render_n;
            if (l1 > render_max) render_max = l1;
        }
    }
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    pad();
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (passes_mode > 60 && state == ST_RUN) free_cpu[mode] = spins_last;
    }
    if (frame % 60 == 0) {
        pass_mark = passes_sec; passes_sec = 0;
        if (passes_mode > 120 && passes_mode < 400 && state == ST_RUN) pps_m[mode] = pass_mark;
    }
    if ((frame & 7) == 0) {
        num(12 * 32 + 16, passes_mode, 4);
        num(13 * 32 + 7, grains, 4);
        num(13 * 32 + 16, moved, 4);
        num(14 * 32 + 9, pass_mark, 2);
        num(14 * 32 + 15, spins_last, 5);
    }
}

/* Copy up to max next bytes of the song into the music ring, never past RD - 1. */
static void feed(u16 max)
{
    u8 rd, room;
    u16 n;
    rd = R8(Z_RD);
    room = (u8)(rd - wr - 1);
    n = 0;
    while (room && n < max) {
        R8(Z_RING + wr) = SONG[pos];
        ++wr; --room; ++n;
        if (++pos >= SONG_LEN) pos = SONG_LOOP;
    }
    R8(Z_WR) = wr;
}

static void show_text(void)
{
    text(12 * 32, mode == 0 ? "SABLE Z80  PASSE " : "SABLE TLCS PASSE ");
    text(13 * 32, "GRAINS      MOUV     ");
    text(14 * 32, "PASSES/S    CPU      ");
    text(16 * 32, "A VERSER  B CREUSER ");
    text(17 * 32, "OPTION RETOURNER    ");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) {
        c = (u16)(u8)*s++;
        R16(0x9000 + cell * 2) = c == ' ' ? (u16)FONT_BASE : (u16)(c + FONT_BASE - 32);
        ++cell;
    }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9000 + (--cell) * 2) = (u16)('0' + v % 10 + FONT_BASE - 32); v /= 10; }
}
