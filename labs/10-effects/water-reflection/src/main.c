/* water-reflection. A sunset landscape mirrored in a lake that ripples line by line.
 * The Z80 computes, every frame, the 152-line table (plane 1 scroll H, V)
 * in its own RAM and plays the music; the TLCS-900 is left free.
 *   channel 0 (H-blank): Z80 table (plane 1 = the reflection, darker palettes) -> 0x8032;
 *   channel 1 (Timer1 in cascade): ROM table (sky gradient, tinted mirrored sky) -> 0x83E0.
 * Plane 1 holds the scene UPSIDE DOWN (map rows 10..19, V flip): a ripple is only V = -dv.
 * Plane 2 = the panorama (lines 0..79), H scroll = the PAN the Z80 used for the table shown.
 * Phases loop (ARRET = the Z80 stops computing: reference of its idle time). A: next phase.
 * Left / right: move the view. Fixed RAM: 0x6040..0x6053 (dma2.asm). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define FEED_MAX 64
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_IDLE 0x7F04
#define Z_READY 0x7F09
#define Z_LATE 0x7F0F
#define Z_RUN 0x7F13
#define Z_KH 0x7F22
#define Z_PAN 0x7F26
#define Z_WH 0x7F28
#define HUD_FIRST 8

extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, ph, ph_t, next_req, pos, underruns, left_max;
volatile u16 spins, spins_acc, spins_last, idle_last, idle_min_run, idle_stop;
volatile u16 pan_q, boat_x, shown_pan;
volatile u32 drawn;
volatile u8 wr, keys;

static void __interrupt vblank(void);
static void feed(u16 max);
static void set_phase(void);
static void hud_text(u16 slot, u16 y, const char __far *s);
static void hud_num(u16 slot, u16 y, u16 v, u16 digits);

void main(void)
{
    u16 i;
    u8 previous, k;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + tables, prefill the music ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    ph = 0; pan_q = 60 * 4; boat_x = 40 * 8;
    set_phase();
    R8(Z_PAN) = (u8)(pan_q >> 2);
    R16(0xB8) = 0x5555;
    R8(0x6F) = 0x4E;
    /* Video: plane 2 = panorama, plane 1 = the same map (reflection palettes) */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < SCENE_TILES * 8; ++i) R16(0xA000 + i * 2) = SCENE_TILE_DATA[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 16; ++i) R16(0xA000 + BOAT_BASE * 16 + i * 2) = BOAT[i];
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    R8(0x6F) = 0x4E;
    for (i = 0; i < SCENE_ROWS * 32; ++i) R16(0x9800 + i * 2) = SCENE_MAP[i];
    for (i = 0; i < SCENE_ROWS * 64; ++i) R16(0x9000 + i * 2) = MIRROR_MAP[i];   /* upside down, rows 10..19 */
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8300 + i * 2) = PAL_SCENE[i]; R16(0x8280 + i * 2) = PAL_WATER[i]; }
    for (i = 0; i < 4; ++i) { R16(0x8200 + i * 2) = BOAT_PAL[i]; R16(0x8210 + i * 2) = BOAT_PAL_W[i]; }
    R16(0x820A) = 0xFFF; R16(0x820C) = 0x000; R16(0x820E) = 0xFFF; /* sprite pal 1: HUD */
    R16(0x83E0) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 2; ++i) {                          /* the boat (pal 0) and its reflection (pal 2, V flip) */
        R8(0x8800 + i * 4) = (u8)(BOAT_BASE + i);
        R8(0x8801 + i * 4) = (u8)(0x18 | (BOAT_BASE >> 8));
        R8(0x8C00 + i) = 0;
        R8(0x8800 + (i + 2) * 4) = (u8)(BOAT_BASE + i);
        R8(0x8801 + (i + 2) * 4) = (u8)(0x58 | (BOAT_BASE >> 8));
        R8(0x8C00 + i + 2) = 2;
    }
    for (i = HUD_FIRST; i < HUD_FIRST + 27; ++i) { R8(0x8801 + i * 4) = (u8)(0x18 | (FONT_BASE >> 8)); R8(0x8C00 + i) = 1; }
    hud_text(HUD_FIRST, 1, NAMES[0]);
    hud_text(HUD_FIRST + 9, 134, "CPU      ");
    hud_text(HUD_FIRST + 18, 143, "Z80      ");
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    idle_min_run = 0xFFFF;
    drawn = (u32)0x7800;
    /* Timer0 counts the H-blank pin (T0CLK = 00); Timer1 counts Timer0's matches
     * (T1CLK = 00 = TO0TRG). TREG0 = TREG1 = 1: INTT0 and INTT1 on every line, level 0. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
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
        k = R8(0x6F82);
        keys = k;
        if ((k & 0x10) && !(previous & 0x10)) next_req = 1;
        previous = k;
        ++spins;                                       /* free CPU, counted */
    }
}

static void set_phase(void)
{
    u16 i;
    R8(Z_WH) = PH_PRM[ph * 6 + 0];
    R8(Z_WH + 1) = PH_PRM[ph * 6 + 1];
    for (i = 0; i < 4; ++i) R8(Z_KH + i) = PH_PRM[ph * 6 + 2 + i];
}

static void __interrupt vblank(void)
{
    u16 l0, l1, idle, bx, rx;
    R8(0x6F) = 0x4E;
    ++frame;
    l0 = dma2_left0(); l1 = dma2_left1();
    if (frame > 2 && l0 > left_max) left_max = l0;
    if (frame > 2 && l1 > left_max) left_max = l1;
    if (next_req || ph_t >= PH_LEN[ph]) {
        next_req = 0; ph_t = 0;
        if (++ph >= NPHASE) ph = 0;
        set_phase();
        hud_text(HUD_FIRST, 1, NAMES[ph]);
    }
    ++ph_t;
    /* the view drifts right (1 pixel every 4 frames); left / right move it faster */
    if (keys & 0x04) pan_q -= 8;
    else if (keys & 0x08) pan_q += 8;
    else ++pan_q;
    pan_q &= 0x3FF;
    /* the table shown by THIS frame = the one the Z80 finished last */
    drawn = (u32)(R8(Z_READY) ? 0x7A00 : 0x7800);
    shown_pan = R8(drawn + 0x136);
    R8(0x8034) = (u8)shown_pan;                        /* the panorama, with the reflection's PAN */
    R8(Z_PAN) = (u8)(pan_q >> 2);
    R8(Z_RUN) = (u8)(ph != 0 || ph_t <= 8);            /* ARRET: reflection kept, Z80 idle */
    R8(Z_TICK) = (u8)frame;                            /* the Z80 starts: music, next table */
    R32(0x6040) = drawn; R32(0x6044) = (u32)BACKDROP;
    dma2_arm();                                        /* before line 198: entry 0 lands there */
    feed(FEED_MAX);
    /* the boat drifts left on the water line; its reflection takes the ripple of line HOR + 3 */
    if ((frame & 3) == 0) boat_x = (u16)((boat_x - 1) & 0x7FF);
    bx = (u16)(((boat_x >> 3) - shown_pan) & 255);
    rx = (u16)((bx - (u8)(R8(drawn + 2 * (HOR + 3)) - shown_pan)) & 255);
    R8(0x8802) = (u8)bx; R8(0x8806) = (u8)(bx + 8);
    R8(0x8803) = (u8)(HOR - 8); R8(0x8807) = (u8)(HOR - 8);
    R8(0x880A) = (u8)rx; R8(0x880E) = (u8)(rx + 8);
    R8(0x880B) = (u8)HOR; R8(0x880F) = (u8)HOR;
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    idle = R16(Z_IDLE);
    idle_last = idle;
    if (ph_t > 30) {
        if (ph == 0) idle_stop = idle;
        else if (idle < idle_min_run) idle_min_run = idle;
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if ((frame & 7) == 0) {
        hud_num(HUD_FIRST + 13, 134, spins_last, 5);
        hud_num(HUD_FIRST + 22, 143, idle_last, 5);
    }
}

static void feed(u16 max)
{
    u8 rd, room;
    u16 k;
    rd = R8(Z_RD);
    room = (u8)(rd - wr - 1);
    k = 0;
    while (room && k < max) {
        R8(Z_RING + wr) = SONG[pos];
        ++wr; --room; ++k;
        if (++pos >= SONG_LEN) pos = SONG_LOOP;
    }
    R8(Z_WR) = wr;
}

/* HUD = sprites, slot = first sprite, 8 pixels apart. */
static void hud_text(u16 slot, u16 y, const char __far *s)
{
    u16 c, x;
    x = 2 + (slot - HUD_FIRST) % 9 * 8;
    while (*s) {
        c = (u16)(u8)*s++;
        R8(0x8800 + slot * 4) = (u8)(c + FONT_BASE - 32);
        R8(0x8802 + slot * 4) = (u8)x;
        R8(0x8803 + slot * 4) = (u8)y;
        ++slot; x += 8;
    }
}

static void hud_num(u16 slot, u16 y, u16 v, u16 digits)
{
    u16 x;
    x = 2 + (slot - HUD_FIRST) % 9 * 8;
    while (digits) {
        --digits;
        R8(0x8800 + (slot + digits) * 4) = (u8)(FONT_BASE + 16 + v % 10);
        R8(0x8802 + (slot + digits) * 4) = (u8)(x + digits * 8);
        R8(0x8803 + (slot + digits) * 4) = (u8)y;
        v = (u16)(v / 10);
    }
}
