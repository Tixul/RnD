/* SPRITE_COPPER - R&D 19/12/2026. The sprite position offset (0x8020 PO.H / 0x8021 PO.V)
 * rewritten on EVERY line by micro-DMA, from tables stored in the cartridge: no OAM write
 * during the display, no CPU work per line. 5 scenes of 4 s, in a loop.
 * A: next scene. B: freeze (for a photo). Fixed RAM: 0x6000 table pointer, 0x6010 dummy. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "tables.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define SCENES 5
#define SCENE_FRAMES 240

extern void copper_arm(void);
extern u16 copper_left(void);

volatile u16 frame, t, scene, paused, next_req, new_scene, left_at_vbl, left_max, anim;
volatile u32 armed, drawn;               /* table armed for the next frame / used by the last one */

static const u16 __far *const TABLES[SCENES] = {T_IDENTITY, T_MIRROR, T_BANDS, T_STRETCH, T_WAVE};
/* per scene: 4 ships (x, y), then the boss (x, y); y = 255 = hidden */
static const u8 __far POS[SCENES][10] = {
    {12, 24, 44, 40, 76, 24, 108, 40, 68, 84},
    {12, 30, 44, 52, 76, 36, 108, 64, 122, 62},
    {4, BAND_ROW, 40, BAND_ROW, 76, BAND_ROW, 112, BAND_ROW, 0, 255},
    {0, 255, 0, 255, 0, 255, 0, 255, 68, BOSS_C - 16},
    {12, 24, 44, 40, 76, 24, 108, 40, 68, 84}};
static const char __far *const NAMES[SCENES] = {
    "0 SANS EFFET        ",
    "1 MIROIR            ",
    "2 BANDES            ",
    "3 ETIREMENT         ",
    "4 VAGUE             "};
/* OAM entries used / sprites seen on screen */
static const char __far *const COUNTS[SCENES] = {
    "OAM 28  VISIBLES  28",
    "OAM 28  VISIBLES  48",
    "OAM 16  VISIBLES 128",
    "OAM 12  VISIBLES  12",
    "OAM 28  VISIBLES  28"};
static const u8 __far ANIM[8] = {0, 0, 4, 4, 8, 8, 4, 4};

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void load_words(u16 dst, const u16 __far *src, u16 n);
static void setup_scene(void);

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;                                /* no sound in this experiment */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    R8(0x6F) = 0x4E;
    load_words(0xA000 + BG_BASE * 16, BG_TILE_DATA, BG_TILES * 8);
    for (i = 0; i < 8; ++i) R16(0xA000 + WATER_TILE * 16 + i * 2) = (i & 1) ? 0x1111 : 0x4444;
    load_words(0xA000 + SHIP_BASE * 16, SHIP_TILE_DATA, 96);
    load_words(0xA000 + BOSS_BASE * 16, BOSS_TILE_DATA, 96);
    load_words(0x9800, BG_MAP, 32 * 19);
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 4; ++i) { R16(0x8200 + i * 2) = SHIP_PAL[i]; R16(0x8208 + i * 2) = BOSS_PAL[i]; }
    for (i = 0; i < BG_PALS * 4; ++i) R16(0x8300 + i * 2) = BG_PAL[i];
    R16(0x8282) = 0xFFF;                               /* SCR1 palette 0: text */
    R16(0x828A) = 0xB50;                               /* SCR1 palette 1: water dots */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = (u8)(i >= 16); }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    /* Timer0 counts the H-blank pin (T01MOD bits1-0 = 00), one request per line.
     * INTT0 stays at level 0: only the micro-DMA takes it. */
    R8(0x24) = (u8)(R8(0x24) & 0xFC); R8(0x22) = 1;
    R8(0x20) = 0x81;
    scene = 0; t = 0; new_scene = 1; left_max = 0;
    *(volatile u32 *)0x6FCC = (u32)vblank;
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
    }
}

static void setup_scene(void)
{
    u16 i, j, x, y, tile, cell;
    const u8 __far *p;
    p = POS[scene];
    for (i = 0; i < 4; ++i) {
        x = p[i * 2]; y = p[i * 2 + 1];
        tile = (y == 255) ? SHIP_BASE : (u16)(0x1000 | SHIP_BASE);   /* PR.C 2 (under the text), or hidden */
        R16(0x8800 + i * 16) = tile;       R16(0x8802 + i * 16) = (u16)((y << 8) | x);
        R16(0x8804 + i * 16) = (u16)(tile + 1); R16(0x8806 + i * 16) = (u16)((y << 8) | (x + 8));
        R16(0x8808 + i * 16) = (u16)(tile + 2); R16(0x880A + i * 16) = (u16)(((y + 8) << 8) | x);
        R16(0x880C + i * 16) = (u16)(tile + 3); R16(0x880E + i * 16) = (u16)(((y + 8) << 8) | (x + 8));
    }
    x = p[8]; y = p[9];
    for (i = 0; i < 12; ++i) {
        j = (u16)(BOSS_BASE + i);
        if (y != 255) j |= 0x1000;
        R16(0x8840 + i * 4) = j;
        R16(0x8842 + i * 4) = (u16)((((y + (i / 3) * 8) & 255) << 8) | (x + (i % 3) * 8));
    }
    /* SCR1: text rows 0-1, water dots under the mirror line in scene 1 only */
    for (cell = 13 * 32; cell < 19 * 32; ++cell)
        R16(0x9000 + cell * 2) = (scene == 1) ? (u16)(WATER_TILE | 0x200) : 0;
    text(0, NAMES[scene]);
    text(32, COUNTS[scene]);
    text(17 * 32 + 0, (scene == 1) ? "" : "DMA RESTE");
}

static void __interrupt vblank(void)
{
    u16 f;
    R8(0x6F) = 0x4E;
    ++frame;
    /* Every line consumed its word? 0 = yes. A console where the DMA never runs shows 152. */
    left_at_vbl = copper_left();
    if (left_at_vbl > left_max) left_max = left_at_vbl;
    if (next_req) { next_req = 0; t = 0; scene = (u16)((scene + 1 == SCENES) ? 0 : scene + 1); new_scene = 1; }
    if (!paused && ++t >= SCENE_FRAMES) { t = 0; scene = (u16)((scene + 1 == SCENES) ? 0 : scene + 1); new_scene = 1; }
    if (new_scene) { new_scene = 0; setup_scene(); }
    f = (u16)(t & 63);
    drawn = armed;
    armed = (u32)(TABLES[scene] + (u16)((f << 7) + (f << 4) + (f << 3)));   /* f * 152, no multiply */
    R32(0x6000) = armed;
    copper_arm();
    if (!paused) {
        anim = ANIM[(t >> 2) & 7];
        for (f = 0; f < 4; ++f)
            if (R8(0x8801 + f * 16) & 0x18) {          /* PR.C != 0: shown */
                R16(0x8800 + f * 16) = (u16)(0x1000 | (SHIP_BASE + anim));
                R16(0x8804 + f * 16) = (u16)(0x1000 | (SHIP_BASE + anim + 1));
                R16(0x8808 + f * 16) = (u16)(0x1000 | (SHIP_BASE + anim + 2));
                R16(0x880C + f * 16) = (u16)(0x1000 | (SHIP_BASE + anim + 3));
            }
        R8(0x8034) = (u8)(frame >> 1);
    }
    if (scene != 1) { num(17 * 32 + 10, left_at_vbl, 3); num(17 * 32 + 14, left_max, 3); }
}

static void load_words(u16 dst, const u16 __far *src, u16 n)
{
    u16 i;
    for (i = 0; i < n; ++i) { R16(dst + i * 2) = src[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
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
