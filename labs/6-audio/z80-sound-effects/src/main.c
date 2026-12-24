/* z80-sound-effects. Sound effects over the music, both played by the Z80
 * (generate.py has the design). The TLCS-900 only posts "effect k" in the Z80 RAM (REQ0 for
 * the tone slot, REQ1 for the noise slot), BEFORE writing TICK in its VBlank.
 * A jump, B coin, up laser, down explosion, OPTION shot, left / right coin on the left / right
 * speaker only. Untouched for 3 s: a demo sequence (two effects at once included).
 * Every request is logged (frame, slot, effect) for the bench. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FONT_BASE 448
#define FEED_MAX 64
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_IDLE 0x7F04
#define Z_REQ0 0x7F10
#define Z_REQ1 0x7F11
#define Z_ID0 0x7F1C
#define Z_ID1 0x7F24
#define NLOG 128

volatile u16 frame, pos, underruns, idle_last, idle_min, quiet, demo_t, demo_i;
volatile u8 wr, pend0, pend1;
u16 log_f[NLOG];
u8 log_v[NLOG];
volatile u16 nlog;

/* demo: (frames to wait, effect) ; two in a row with 0 = at the same time */
static const u8 __far DEMO[] = {
    30, 0, 40, 1, 40, 2, 50, 3, 60, 4, 30, 5, 40, 6, 50, 0, 0, 3, 50, 2, 0, 4, 40, 1, 20, 1, 60, 3 };
#define NDEMO (sizeof(DEMO) / 2)

static void __interrupt vblank(void);
static void feed(u16 max);
static void text(u16 row, u16 col, const char __far *s);
static void num(u16 row, u16 col, u16 v);
static void request(u8 k);

void main(void)
{
    u16 i;
    u8 previous, k, e;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R16(0x8282) = 0xFFF;                               /* plane 1 pal 0: text */
    R16(0x828A) = 0x0FF;                               /* pal 1: yellow (effect playing) */
    R16(0x8292) = 0x888;                               /* pal 2: grey */
    R16(0x83E0) = 0x420;
    text(0, 3, "BRUITAGES Z80");
    text(2, 0, "A SAUT     B PIECE");
    text(3, 0, "HAUT LASER");
    text(4, 0, "BAS EXPLOSION");
    text(5, 0, "OPTION TIR");
    text(6, 0, "GAUCHE  PIECE A G.");
    text(7, 0, "DROITE  PIECE A D.");
    text(10, 0, "VOIE 3 :");
    text(11, 0, "BRUIT  :");
    text(13, 0, "Z80 ATTENTE");
    text(14, 0, "Z80 PIRE");
    text(17, 0, "SEUL APRES 3 S: DEMO");
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    idle_min = 0xFFFF;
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
        e = (u8)(k & ~previous);
        previous = k;
        if (e) {
            quiet = 0;
            if (e & 0x10) request(0);
            if (e & 0x20) request(1);
            if (e & 0x01) request(2);
            if (e & 0x02) request(3);
            if (e & 0x40) request(4);
            if (e & 0x04) request(5);
            if (e & 0x08) request(6);
        }
    }
}

static void request(u8 k)
{
    __asm(" db 0x06, 0x07");                           /* di: VBlank reads pend0 / pend1 */
    if (SFX_SLOT[k]) pend1 = (u8)(k + 1); else pend0 = (u8)(k + 1);
    __asm(" db 0x06, 0x00");
}

static void __interrupt vblank(void)
{
    u16 idle;
    u8 a;
    R8(0x6F) = 0x4E;
    ++frame;
    /* demo when nobody plays */
    if (quiet < 180) ++quiet;
    else if (demo_t) --demo_t;
    else {
        do {
            a = DEMO[demo_i * 2 + 1];
            if (SFX_SLOT[a]) pend1 = (u8)(a + 1); else pend0 = (u8)(a + 1);
            if (++demo_i >= NDEMO) demo_i = 0;
        } while (DEMO[demo_i * 2] == 0);
        demo_t = DEMO[demo_i * 2];
    }
    /* requests BEFORE the tick: the Z80 frame of this tick starts them */
    if (pend0) {
        R8(Z_REQ0) = pend0;
        if (nlog < NLOG) { log_f[nlog] = frame; log_v[nlog] = pend0; ++nlog; }
        pend0 = 0;
    }
    if (pend1) {
        R8(Z_REQ1) = pend1;
        if (nlog < NLOG) { log_f[nlog] = frame; log_v[nlog] = (u8)(pend1 | 0x80); ++nlog; }
        pend1 = 0;
    }
    R8(Z_TICK) = (u8)frame;
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    idle = R16(Z_IDLE);
    idle_last = idle;
    if (frame > 10 && idle < idle_min) idle_min = idle;
    if ((frame & 3) == 0) {
        a = R8(Z_ID0);
        text(10, 9, a ? SFX_NAME[a - 1] : (const char __far *)"         ");
        a = R8(Z_ID1);
        text(11, 9, a ? SFX_NAME[a - 1] : (const char __far *)"         ");
        num(13, 12, idle_last);
        num(14, 12, idle_min);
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

static void text(u16 row, u16 col, const char __far *s)
{
    u16 p;
    p = (u16)((row == 10 || row == 11) && col > 0 && *s != ' ' ? 1 : 0);
    while (*s) {
        R16(0x9000 + (row * 32 + col) * 2) = (u16)((FONT_BASE - 32 + (u8)*s) | (p << 9));
        ++s; ++col;
    }
}

static void num(u16 row, u16 col, u16 v)
{
    u16 d;
    for (d = 5; d; --d) {
        R16(0x9000 + (row * 32 + col + d - 1) * 2) = (u16)(FONT_BASE - 32 + '0' + v % 10);
        v = (u16)(v / 10);
    }
}
