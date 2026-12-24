/* tile-video. Full-screen video (160 x 152, 15 images/s, 24 s in a loop) from
 * a TILE CODEC (encoder.py): per image, the new tile patterns, the map words that changed and
 * 48 palette words, decoded by the TLCS-900 (decode.asm) into the HIDDEN plane while the other
 * plane shows the previous image; at a VBlank the priority bit (0x8030 bit 7) swaps them.
 * The Z80 plays the music. Stream in ROM at STREAM_ADDR (tools/insert_blob.py).
 * HUD (sprites, B hides it): part, image number, CPU (free TLCS-900 over 32 frames), RETARD
 * (images not ready in time). At the end of the loop: one black image, then image 0 again. */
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
#define Z_RUN 0x7F13
#define HUD_FIRST 4

extern void decode(void);

volatile u32 dec_src, dec_map, dec_pal;
volatile u16 frame, pos, underruns, spins, spins_acc, spins_last, late, shown, decn, tick;
volatile u16 dec_lines_max, dec_frames;
volatile u32 dec_lines_sum;
volatile u8 ready, blank_req, hud_on, wr;

static void __interrupt vblank(void);
static void feed(u16 max);
static void hud_text(u16 slot, u16 y, const char __far *s);
static void hud_num(u16 slot, u16 y, u16 v, u16 digits);
static void hud_show(u8 on);

void main(void)
{
    u16 i, l0, l1, f0;
    u8 previous, keys, k;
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
    /* Video: both maps, all palettes black */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) {               /* HUD font, opaque black background */
        u8 v;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    R16(0x820A) = 0xFFF; R16(0x820C) = 0x000; R16(0x820E) = 0xFFF; /* sprite pal 1: HUD */
    R16(0x83E0) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = HUD_FIRST; i < HUD_FIRST + 27; ++i) { R8(0x8801 + i * 4) = (u8)(0x18 | (FONT_BASE >> 8)); R8(0x8C00 + i) = 1; }
    hud_text(HUD_FIRST, 134, PARTS[0]);
    hud_text(HUD_FIRST + 9, 143, "CPU      ");
    hud_text(HUD_FIRST + 18, 125, "RET      ");
    hud_on = 1;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0x80; R8(0x8032) = 0;                  /* plane 2 in front: image 0 goes to plane 1 */ R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    dec_src = STREAM_ADDR + R32(STREAM_ADDR);
    decn = 0; shown = 0xFFFF; ready = 0;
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
        if (!ready && !blank_req) {                    /* decode image decn into the hidden plane */
            if (decn & 1) { dec_map = 0x9800; dec_pal = 0x8302; }
            else { dec_map = 0x9000; dec_pal = 0x8282; }
            f0 = frame; l0 = (u16)((R8(0x8009) + 47) % 199);   /* line counted from the VBlank */
            decode();
            l1 = (u16)((R8(0x8009) + 47) % 199);
            l1 = (u16)((frame - f0) * 199 + l1 - l0);  /* lines spent (one frame = 199 lines) */
            if (l1 > dec_lines_max && decn) dec_lines_max = l1;
            dec_lines_sum += l1;
            ++dec_frames;
            ready = 1;
        }
        keys = R8(0x6F82);
        if ((keys & 0x20) && !(previous & 0x20)) { hud_on ^= 1; hud_show(hud_on); }
        previous = keys;
        ++spins;                                       /* free CPU, counted */
    }
}

static void __interrupt vblank(void)
{
    u16 i;
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                            /* the Z80: one frame of music */
    if (++tick >= FPS_DIV) {
        tick = 0;
        if (blank_req) {                               /* end of the loop: black, then image 0 */
            for (i = 0; i < 64; ++i) { R16(0x8280 + i * 2) = 0; R16(0x8300 + i * 2) = 0; }
            blank_req = 0;
            decn = 0; dec_src = STREAM_ADDR + R32(STREAM_ADDR);
            shown = 0xFFFF;
        } else if (ready) {                            /* swap: the decoded plane comes in front */
            R8(0x8030) = (u8)((decn & 1) ? 0x80 : 0x00);
            shown = decn;
            if (++decn >= NFRAMES) blank_req = 1;
            ready = 0;
            if (hud_on && shown % PART_LEN == 0) hud_text(HUD_FIRST, 134, PARTS[shown / PART_LEN]);
        } else {
            ++late;
        }
    }
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if (hud_on && (frame & 7) == 0) {
        hud_num(HUD_FIRST + 13, 143, spins_last, 5);
        hud_num(HUD_FIRST + 22, 125, late, 5);
    }
}

static void hud_show(u8 on)
{
    u16 i;
    for (i = HUD_FIRST; i < HUD_FIRST + 27; ++i) R8(0x8801 + i * 4) = (u8)(on ? (0x18 | (FONT_BASE >> 8)) : (FONT_BASE >> 8));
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
