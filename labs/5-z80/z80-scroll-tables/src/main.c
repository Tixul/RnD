/* Z80_COPRO - R&D 19/12/2026. The Z80 as a RASTER COPROCESSOR, while it plays the music.
 * Every frame, the Z80 computes a 152-line table (SCR2 scroll H, V per line) in ITS OWN RAM;
 * the micro-DMA (HBlank, channel 0) reads it from there into 0x8034/0x8035, line by line.
 * The same three effects are also computed in C by the TLCS-900, to compare the CPU left.
 * 6 phases of 4 s in a loop: wave / road / lens, each computed by the Z80 then by the TLCS-900.
 * A: next phase. B: pause the effect (photo). Pad: drive the effect (back to auto after 3 s).
 * Fixed RAM: 0x6000 table pointer, 0x6010 DMA dummy (copper.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#include "song.h"
#include "z80prog.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define PHASES 6
#define PHASE_FRAMES 240
#define FEED_MAX 64
/* Z80 shared variables, as the TLCS-900 sees them (Z80 address + 0x7000) */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_IDLE 0x7F04
#define Z_EFFECT 0x7F06
#define Z_P1 0x7F07
#define Z_P2 0x7F08
#define Z_READY 0x7F09
#define Z_LATE 0x7F13

extern void copper_arm(void);
extern u16 copper_left(void);

volatile u16 frame, t, phase, paused, next_req, manual, spins, spins_acc, spins_last, left_at_vbl, left_max;
volatile u16 pos, underruns, idle_last, c_late, keys_now, fed_max;
volatile u16 p1, p2, eff, engine_z80, sky_shown;
volatile u16 free_z80[3], free_c[3];          /* CPU left (32-frame sums) per effect and engine */
volatile u32 drawn;
volatile u8 wr;
/* TLCS-900 version: two tables in its own RAM, its own effect state */
volatile u16 c_need, c_ready, c_eff, c_p1, c_p2, c_pos, c_phase, c_skyx, c_done;
u8 cbuf[2][304];

static const char __far *const NAMES[3] = {"VAGUE   ", "ROUTE   ", "LOUPE   "};

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void feed(u16 max);
static void params(u8 keys);
static void compute_c(void);
static void sky(u16 on);

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + tables, prefill the music ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(Z_EFFECT) = 0xFF;
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video */
    for (i = 0; i < 1024; ++i) R16(0x9000 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    /* Font with an OPAQUE background: every pixel of colour 0 becomes colour 2 (black), so
     * the text stays readable over the moving checker. One byte = 4 pixels. */
    for (i = 0; i < sizeof(FONT); ++i) {
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    R16(0x8284) = 0x000;
    R8(0x6F) = 0x4E;
    for (i = 0; i < BG_TILES * 8; ++i) R16(0xA000 + BG_BASE * 16 + i * 2) = BG_TILE_DATA[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = BG_MAP[i];
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < BG_PALS * 4; ++i) R16(0x8300 + i * 2) = BG_PAL[i];
    R16(0x8282) = 0xFFF;                               /* SCR1 palette 0: text */
    for (i = 0; i < 8; ++i) R16(0x8288 + i * 2) = SKY_PAL[i];   /* SCR1 palettes 1-2: sky */
    for (i = 0; i < 24; ++i) R16(0xA000 + SKY_BASE * 16 + i * 2) = SKY_TILE_DATA[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; }
    R16(0x83E0) = 0x000;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    text(17 * 32, "CPU LIBRE");
    text(18 * 32, "Z80 LIBRE");
    /* Timer0 counts the H-blank pin, one request per line; INTT0 stays at level 0. */
    R8(0x24) = (u8)(R8(0x24) & 0xFC); R8(0x22) = 1;
    R8(0x20) = 0x81;
    drawn = (u32)0x7500;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    /* Interrupts on at the START of a VBlank: a VBlank request latched during the set-up
     * would otherwise run at once, mid-display, and arm the first table late (bench: 105 lines
     * left at boot, and one late Z80 frame). 0x8010 bit 6 = in VBlank. */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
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
        if ((keys & 0x20) && !(previous & 0x20)) paused ^= 1;
        previous = keys;
        keys_now = keys;
        if (c_need) { compute_c(); c_need = 0; }
        ++spins;
    }
}

/* ---- TLCS-900 version of the three effects (bit-identical to the Z80 one) ---- */
static void compute_c(void)
{
    u8 *b;
    u16 y, ang, sh, x, dx, curve, k, v;
    b = c_ready ? cbuf[0] : cbuf[1];
    if (c_eff == 0) {
        c_pos = (u16)((c_pos + 1) & 255);
        c_phase = (u16)((c_phase + 3) & 255);
        sh = (u16)(3 - (c_p1 & 3));
        ang = c_phase;
        for (y = 0; y < 152; ++y) {
            v = C_SIN[ang];
            if (v & 0x80) v |= 0xFF00;
            b[0] = (u8)((short)v >> sh);
            b[1] = (u8)c_pos;
            b += 2;
            ang = (u16)((ang + c_p2) & 255);
        }
    } else if (c_eff == 1) {
        c_pos = (u16)((c_pos + 2) & 255);
        v = c_p1; if (v & 0x80) v |= 0xFF00;
        c_skyx = (u16)((c_skyx - (u16)((short)v >> 1)) & 255);
        for (y = 0; y < HORIZON; ++y) { b[0] = (u8)c_skyx; b[1] = 0; b += 2; }
        curve = c_p1; if (curve & 0x80) curve |= 0xFF00;
        x = 0; dx = 0;
        b = (c_ready ? cbuf[0] : cbuf[1]) + 302;
        for (k = 152 - HORIZON; k-- > 0;) {
            b[1] = (u8)(C_PERSP[k] + c_pos);
            dx += curve; x += dx;
            b[0] = (u8)(x >> 8);
            b -= 2;
        }
    } else {
        c_pos = (u16)((c_pos + 1) & 255);
        k = (u16)((32 - c_p1) & 255);
        for (y = 0; y < 152; ++y) {
            b[0] = (u8)c_pos;
            b[1] = (u8)(k < 64 ? C_LENS[k] : 0);
            b += 2;
            k = (u16)((k + 1) & 255);
        }
    }
    c_ready ^= 1;
    ++c_done;
}

/* SCR1 rows 1..5 (lines 8..47): the sky of the road, 5 shades; cleared for the other effects. */
static void sky(u16 on)
{
    u16 r, c, e;
    for (r = 1; r < 6; ++r) {
        e = (r < 4) ? (u16)((SKY_BASE + r - 1) | 0x200) : (u16)((SKY_BASE + r - 4) | 0x400);
        for (c = 0; c < 20; ++c) R16(0x9000 + (r * 32 + c) * 2) = on ? e : 0;
    }
    sky_shown = on;
}

/* Effect parameters: automatic, or from the pad for 3 s after a press. */
static void params(u8 keys)
{
    u16 k;
    if (keys & 0x0F) manual = 180;
    if (manual) {
        --manual;
        if (eff == 0) {
            if ((keys & 1) && (frame & 7) == 0 && p1 < 3) ++p1;
            if ((keys & 2) && (frame & 7) == 0 && p1 > 0) --p1;
            if ((keys & 8) && (frame & 7) == 0 && p2 < 15) ++p2;
            if ((keys & 4) && (frame & 7) == 0 && p2 > 1) --p2;
        } else if (eff == 1) {
            if ((keys & 8) && (frame & 3) == 0 && p1 != 8) p1 = (u16)((p1 + 1) & 255);
            if ((keys & 4) && (frame & 3) == 0 && p1 != 0xF8) p1 = (u16)((p1 - 1) & 255);
        } else {
            if ((keys & 2) && p1 < 134) p1 += 2;
            if ((keys & 1) && p1 > 18) p1 -= 2;
        }
        return;
    }
    if (eff == 0) { p1 = (u16)((t >> 6) & 3); p2 = (u16)(2 + ((t >> 5) & 7)); }
    else if (eff == 1) {                          /* -8 .. 8 .. -8, one step every 8 frames */
        k = (u16)((t >> 3) & 31);
        p1 = (u16)(((k < 16) ? k - 8 : 24 - k) & 255);
    } else {                                      /* centre 24 .. 128 .. 24 */
        k = (u16)((t >> 1) & 127);
        p1 = (u16)(24 + ((k < 64) ? k + (k >> 1) : (127 - k) + ((127 - k) >> 1)));
    }
}

static void __interrupt vblank(void)
{
    u16 idle;
    R8(0x6F) = 0x4E;
    ++frame;
    left_at_vbl = copper_left();                  /* 0 = every line got its word */
    if (left_at_vbl > left_max) left_max = left_at_vbl;
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 40 && !paused && !manual) {
            if (engine_z80) free_z80[eff] = spins_last; else free_c[eff] = spins_last;
        }
    }
    if (!paused) {
        if (next_req || ++t >= PHASE_FRAMES) {
            next_req = 0; t = 0;
            if (++phase >= PHASES) phase = 0;
        }
        eff = (u16)(phase >> 1);
        engine_z80 = (u16)!(phase & 1);
        params((u8)keys_now);
        if (sky_shown != (eff == 1)) sky((u16)(eff == 1));
    }
    /* The table shown by THIS frame = the one finished during the last frame. */
    if (paused) {
        R8(Z_EFFECT) = 0xFF;
    } else if (engine_z80) {
        R8(Z_P1) = (u8)p1; R8(Z_P2) = (u8)p2; R8(Z_EFFECT) = (u8)eff;
        drawn = (u32)(R8(Z_READY) ? 0x7700 : 0x7500);
    } else {
        R8(Z_EFFECT) = 0xFF;
        drawn = (u32)(c_ready ? cbuf[1] : cbuf[0]);
        if (c_need) ++c_late;                     /* the C version missed a frame: keep its job */
        else { c_eff = eff; c_p1 = p1; c_p2 = p2; c_need = 1; }
    }
    R8(Z_TICK) = (u8)frame;                       /* the Z80 starts: music frame, next table */
    feed(FEED_MAX);
    R32(0x6000) = drawn;
    copper_arm();
    idle = R16(Z_IDLE);
    idle_last = idle;
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    if ((frame & 7) == 0) {
        text(0, NAMES[eff]);
        text(8, engine_z80 ? "CALCUL Z80 " : "CALCUL TLCS");
        text(16 * 32, paused ? "PAUSE " : (manual ? "MANUEL" : "AUTO  "));
        num(17 * 32 + 11, spins_last, 5);
        num(18 * 32 + 11, idle_last, 5);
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
    if (n > fed_max) fed_max = n;
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; R16(0x9000 + cell * 2) = (u16)(c + FONT_BASE - 32); ++cell; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        R16(0x9000 + (cell + digits) * 2) = (u16)(FONT_BASE + 16 + v % 10);
        v = (u16)(v / 10);
    }
}
