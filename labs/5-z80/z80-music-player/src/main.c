/* Z80_ULTRALEGER - R&D 19/12/2026. The ULTRALIGHT music driver.
 * The music was baked offline (bake.py) into its PSG writes, frame by frame.
 * The Z80 only replays them: a 109-byte player + a 256-byte ring = ~380 bytes of its 4 KB,
 * and no music computing at all. The TLCS-900 feeds the ring from the cartridge in VBlank.
 * A: feed every frame <-> feed only every 8th frame (the ring must absorb it, 0 underrun).
 * B: music stop / restart from the start.
 * Z80 addresses (seen by the TLCS-900 at 0x7000 + a): see generate.py. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "song.h"
#include "z80prog.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FONT_BASE 128
#define RING 0x7E00
#define WR 0x7F00
#define RD 0x7F01
#define TICK 0x7F02
#define UND 0x7F03
#define IDLE 0x7F04
#define FEED_MAX 64

volatile u16 frame, pos, fed_total, fed_last, fed_max, underruns, idle_last, idle_min, idle_max;
volatile u16 sparse, playing, request;
volatile u8 wr;

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void feed(u16 max);
static void start_music(void);

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; }
    R16(0x8280) = 0; R16(0x8282) = 0xFFF; R16(0x8284) = 0xFFF; R16(0x8286) = 0xFFF;
    R16(0x83E0) = 0x420;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    text(0 * 32, "Z80 ULTRALEGER   R+D");
    text(2 * 32, "MUSIQUE: EN MARCHE ");
    text(4 * 32, "RAM Z80 PRISE");
    text(5 * 32, "  (NATIF: 2301)");
    text(7 * 32, "Z80 LIBRE");
    text(8 * 32, "  MIN");
    text(9 * 32, "  MAX");
    text(11 * 32, "OCTETS/IMAGE");
    text(12 * 32, "  MAX");
    text(13 * 32, "TROUS ANNEAU");
    text(15 * 32, "A REMPLIR");
    text(16 * 32, "B: STOP / REPRISE");
    num(4 * 32 + 14, Z80_LEN + 256 + 6 + 8, 5);
    playing = 1; request = 1; sparse = 0;
    idle_min = 0xFFFF;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");                  /* ei 0 */
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) { sparse ^= 1; idle_min = 0xFFFF; idle_max = 0; fed_max = 0; }
        if ((keys & 0x20) && !(previous & 0x20)) { playing ^= 1; request = 1; }
        previous = keys;
    }
}

/* Stop the Z80, mute the 4 voices, load the player, prefill the ring, restart. */
static void start_music(void)
{
    u16 i;
    R16(0xB8) = 0xAAAA;                       /* Z80 held in reset */
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_LEN; ++i) R8(0x7000 + i) = Z80_PROG[i];
    R8(0xB8) = 0x55;                          /* sound chip on, the TLCS-900 mutes it itself */
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    if (playing) { feed(255); R16(0xB8) = 0x5555; }
}

/* Copy up to max next bytes of the song into the ring, never past RD - 1. */
static void feed(u16 max)
{
    u8 rd, room;
    u16 n;
    rd = R8(RD);
    room = (u8)(rd - wr - 1);
    n = 0;
    while (room && n < max) {
        R8(RING + wr) = SONG[pos];
        ++wr; --room; ++n;
        if (++pos >= SONG_LEN) pos = SONG_LOOP;
    }
    R8(WR) = wr;
    fed_last = n;
    fed_total += n;
    if (n > fed_max) fed_max = n;
}

static void __interrupt vblank(void)
{
    u16 idle;
    R8(0x6F) = 0x4E;
    ++frame;
    if (request) { request = 0; start_music(); }
    if (playing) {
        /* The Z80's clock FIRST: one shared-RAM write at a fixed point of the frame. The Z80 only
         * reads up to WR, so feeding after it is safe; feeding before would delay the tick by
         * the copy time (the 1-in-8 mode then split heavy frames across two frames). */
        R8(TICK) = (u8)frame;
        if (!sparse || (frame & 7) == 0) feed(FEED_MAX);
    }
    idle = R16(IDLE);
    if (R8(UND)) { R8(UND) = 0; ++underruns; }
    if (playing && frame > 4) {
        idle_last = idle;
        if (idle < idle_min) idle_min = idle;
        if (idle > idle_max) idle_max = idle;
    }
    if ((frame & 7) == 0) {
        num(7 * 32 + 14, idle_last, 5);
        num(8 * 32 + 14, idle_min == 0xFFFF ? 0 : idle_min, 5);
        num(9 * 32 + 14, idle_max, 5);
        num(11 * 32 + 14, fed_last, 5);
        num(12 * 32 + 14, fed_max, 5);
        num(13 * 32 + 14, underruns, 5);
        text(15 * 32 + 10, sparse ? "1 IMG / 8 " : "CHAQUE IMG");
        text(2 * 32, playing ? "MUSIQUE: EN MARCHE " : "MUSIQUE: ARRETEE   ");
    }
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
