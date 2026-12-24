/* z80-synth. The Z80 GETS A DAC (generate.py has the design).
 * The Z80 computes a 4-voice wavetable synth, writes each stereo sample at 0x0F80 in its RAM and
 * then 0xC000; micro-DMA channel 0 (vector 0x0C = INT5, mode 0x11 = word, both addresses fixed)
 * copies 0x7F80 -> 0xA2/0xA3. The TLCS-900 does nothing per sample: it arms the channel once,
 * then in each VBlank counts the transfers of the frame and refreshes the count. On screen: the
 * transfers per frame (~114), the step, a volume bar per voice. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define FONT_BASE 448
#define Z_STEPS 0x7F04
#define Z_VOL0 0x7F08
#define Z_DVOL 0x7F10
#define NHIST 64

extern void dac_arm(void);
extern void dac_refresh(void);
extern u16 dac_left(void);

volatile u16 frame, per_frame, min_pf, max_pf;
u16 hist[NHIST];                                       /* transfers in each of the first frames */

static void __interrupt vblank(void);
static void text(u16 row, u16 col, const char __far *s);
static void num(u16 row, u16 col, u16 v);
static void bar(u16 row, u16 v);

void main(void)
{
    u16 i;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x71) = 0x0C;                                   /* INT4 (VBlank) level 4 kept; INT5 level 0 + flag cleared */
    R16(0xA2) = 0x8080;                                /* both converters at mid-scale = silence */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    dac_arm();                                         /* BEFORE the Z80 starts (0xB8 = 0x55 starts it) */
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R16(0x8282) = 0xFFF;
    R16(0x83E0) = 0x213;
    text(0, 1, "SYNTHE Z80");
    text(2, 0, "LE Z80 CALCULE 4");
    text(3, 0, "VOIX ET LES ENVOIE");
    text(4, 0, "AU DAC PAR DMA");
    text(6, 0, "DMA/IMAGE");
    text(7, 0, "MIN");
    text(7, 10, "MAX");
    text(9, 0, "PAS");
    text(11, 0, "BASSE");
    text(12, 0, "CHANT");
    text(13, 0, "ARPEGE");
    text(14, 0, "ECHO D");
    text(15, 0, "BRUIT");
    min_pf = 0xFFFF;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R16(0xB8) = 0x5555;                                /* Z80 + PSG running */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    R8(0x7F12) = 1;                                    /* GO: the Z80 starts its samples now */
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
    }
}

static void __interrupt vblank(void)
{
    u16 n;
    R8(0x6F) = 0x4E;
    ++frame;
    n = (u16)(0xFFFF - dac_left());                    /* transfers since the last VBlank */
    dac_refresh();
    per_frame = n;
    if (frame < NHIST) hist[frame] = n;
    if (frame > 4) {
        if (n < min_pf) min_pf = n;
        if (n > max_pf) max_pf = n;
    }
    if ((frame & 3) == 0) {
        num(6, 12, per_frame);
        num(7, 4, min_pf == 0xFFFF ? 0 : min_pf);
        num(7, 14, max_pf);
        num(9, 12, R16(Z_STEPS));
        bar(11, R8(Z_VOL0));
        bar(12, R8(Z_VOL0 + 1));
        bar(13, R8(Z_VOL0 + 2));
        bar(14, (u16)((R8(0x7E20 + ((R8(0x7F06) - 12) & 15)) & 0x0E) >> 1 << 1));
        bar(15, (u16)(15 - R8(Z_DVOL)));
    }
}

static void bar(u16 row, u16 v)
{
    u16 i;
    for (i = 0; i < 12; ++i)
        R16(0x9000 + (row * 32 + 7 + i) * 2) = (u16)(FONT_BASE - 32 + (i < v ? '#' : ' '));
}

static void text(u16 row, u16 col, const char __far *s)
{
    while (*s) {
        R16(0x9000 + (row * 32 + col) * 2) = (u16)(FONT_BASE - 32 + (u8)*s);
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
