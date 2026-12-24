/* palette-lighting. Dynamic lighting by PALETTE (idea: scene.py).
 * The tiles hold the ORIENTATION of the relief (slope up-left, face, slope down-right), the 16
 * palettes of a plane are 16 LIGHT ZONES. Each VBlank the TLCS-900:
 *   - copies the 128 colours (+ backdrop + lantern) of the current mode and level from ROM;
 *   - rewrites the palette bits of the 380 wall cells and 53 door cells: zone of the cell for the
 *     lantern's position, read in ZLUT (zones.asm, unrolled).
 * Modes loop: TORCHE (flicker), CRISTAL (cold pulse), ORAGE (lightning through a window up-left),
 * SOLEIL (no lantern: a sun crosses the sky, all zones alike), ZONES (each zone in its own hue).
 * Cross = move the lantern (it walks alone after 2 s), A = next mode. The Z80 plays the music. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FEED_MAX 64
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define HUD_FIRST 8

extern void light_update(void);
extern void light_update_end(void);
#define ZCODE_MAX 3200

volatile u32 zl_ptr, pal_src;
u8 zcode[ZCODE_MAX];
volatile u16 old_lx, old_ly, lu_lines, lu_lines_max;
volatile u16 zu_n;
volatile u16 frame, pos, underruns, spins, spins_acc, spins_last;
volatile u16 mode, ph_t, next_req, lx, ly, pidx, manual_t, level;
volatile u16 shown_lx, shown_ly, shown_mode, shown_level, vb_lines, vb_lines_max;
volatile u8 wr, keys;

static void __interrupt vblank(void);
static void feed(u16 max);
static void set_mode(void);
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
    /* Z80: stop, clear its RAM, load the music player, prefill the ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    R8(0x6F) = 0x4E;
    /* Video */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < NTILES * 8; ++i) R16(0xA000 + i * 2) = TILE_DATA[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 64; ++i) R16(0xA000 + LANTERN_BASE * 16 + i * 2) = LANTERN[i];
    for (i = 0; i < sizeof(FONT); ++i) {               /* HUD font, opaque black background */
        u8 v;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    R8(0x6F) = 0x4E;
    for (i = 0; i < 20; ++i) {                         /* the words of the map, zone 0 for now */
        for (k = 0; k < 19; ++k) R16(0x9800 + (k * 32 + i) * 2) = BASE2[k * 20 + i];
    }
    for (i = 0; i < P1_N; ++i) R16(P1_LIST[i * 3]) = P1_LIST[i * 3 + 1];
    {                                                  /* the lighting routine runs from RAM */
        const u8 __far *c;
        u16 n;
        c = (const u8 __far *)light_update;
        n = (u16)((u32)light_update_end - (u32)light_update);
        if (n > ZCODE_MAX) for (;;) ;
        for (i = 0; i < n; ++i) zcode[i] = c[i];
    }
    old_lx = 0xFFFF;
    R16(0x820A) = 0xFFF; R16(0x820C) = 0x000; R16(0x820E) = 0xFFF; /* sprite pal 1: HUD */
    R16(0x83E0) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 4; ++i) { R8(0x8800 + i * 4) = (u8)(LANTERN_BASE + i); R8(0x8C00 + i) = 0; }
    for (i = HUD_FIRST; i < HUD_FIRST + 18; ++i) { R8(0x8801 + i * 4) = (u8)(0x18 | (FONT_BASE >> 8)); R8(0x8C00 + i) = 1; }
    hud_text(HUD_FIRST + 9, 143, "CPU      ");
    mode = 0; set_mode();
    zu_n = P1_N;
    lx = PATH[0]; ly = PATH[1]; manual_t = 1000;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    shown_mode = 0xFFFF;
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

static void set_mode(void)
{
    u16 i;
    u8 pr;
    hud_text(HUD_FIRST, 134, NAMES[mode]);
    pr = (u8)(mode == 3 ? 0x00 : 0x18);                /* SOLEIL: no lantern */
    for (i = 0; i < 4; ++i) R8(0x8801 + i * 4) = (u8)(pr | (LANTERN_BASE >> 8));
}

static void __interrupt vblank(void)
{
    u16 i, l;
    const u16 __far *src;
    u8 k;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                            /* the Z80 plays one frame of music */
    if (next_req || ph_t >= MODE_LEN[mode]) {
        next_req = 0; ph_t = 0;
        if (++mode >= NMODE) mode = 0;
        set_mode();
    }
    /* the lantern: the cross moves it, alone it walks its path */
    k = keys;
    if (k & 0x0F) {
        manual_t = 0;
        if ((k & 0x04) && lx >= 2) lx -= 2;
        if ((k & 0x08) && lx <= 156) lx += 2;
        if ((k & 0x01) && ly >= 2) ly -= 2;
        if ((k & 0x02) && ly <= 148) ly += 2;
    } else if (++manual_t > 120) {
        manual_t = 1000;
        pidx = (u16)((pidx + 1) & 511);
        lx = PATH[pidx * 2]; ly = PATH[pidx * 2 + 1];
    }
    level = LEVELS[mode * 512 + (ph_t & 511)];
    src = PAL_BLOCKS + (u32)(MODE_BASE[mode] + level) * 132;
    pal_src = (u32)src;
    R16(0x83E0) = src[128];
    R16(0x8202) = src[129]; R16(0x8204) = src[130]; R16(0x8206) = src[131];
    if (lx != old_lx || ly != old_ly) {
        zl_ptr = (u32)(ZLUT + (u16)(((156 - ly) >> 1) * 160 + ((164 - lx) >> 1)));
        old_lx = lx; old_ly = ly;
    } else zl_ptr = 0;
    ((void (*)(void))zcode)();
    lu_lines = (u16)((R8(0x8009) + 47) % 199);         /* lines since the VBlank start */
    if (frame > 2 && lu_lines > lu_lines_max) lu_lines_max = lu_lines;
    R8(0x8802) = (u8)(lx - 8); R8(0x8806) = (u8)lx; R8(0x880A) = (u8)(lx - 8); R8(0x880E) = (u8)lx;
    R8(0x8803) = (u8)(ly - 8); R8(0x8807) = (u8)(ly - 8); R8(0x880B) = (u8)ly; R8(0x880F) = (u8)ly;
    shown_lx = lx; shown_ly = ly; shown_mode = mode; shown_level = level;
    ++ph_t;
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if ((frame & 7) == 0) hud_num(HUD_FIRST + 13, 143, spins_last, 5);
    l = (u16)((R8(0x8009) + 47) % 199);                /* lines since the VBlank start */
    vb_lines = l;
    if (frame > 2 && l > vb_lines_max) vb_lines_max = l;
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
