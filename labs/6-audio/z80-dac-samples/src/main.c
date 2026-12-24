/* z80-dac-samples. A sampler CLOCKED BY THE Z80 (generate.py has the design).
 * The Z80 writes 0xC000 at the sample rate it wants (= the pitch); each write raises INT5, and
 * micro-DMA channel 0, armed on vector 0x0C, moves one word of sample to the DAC (0xA2).
 * The Z80 also sequences the song (drums, pitched toms, orchestra hits) and plays bass + lead
 * on the PSG. The TLCS-900 only arms the DMA channel when the Z80 posts a new sample (VBlank).
 * A: clock = Z80 (INT5) / Timer2 at a FIXED 8 kHz (vector 0x12: no pitch, the fallback that
 * dac_dma proved on the console). On screen: the clock, the last sample, DMA words left. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define FONT_BASE 448
#define Z_TICK 0x7F00
#define Z_NOTEID 0x7F08
#define Z_NOTESEQ 0x7F09
#define Z_STEPS 0x7F0A
#define NLOG 200

extern void dac_arm(void);
extern void dac_stop(void);
extern u16 dac_remaining(void);

volatile u16 frame, nlog, armed;
volatile u8 last_seq, clock_t2, switch_req, last_id;
u16 log_f[NLOG];
u8 log_v[NLOG];

static void __interrupt vblank(void);
static void text(u16 row, u16 col, const char __far *s);
static void num(u16 row, u16 col, u16 v);

void main(void)
{
    u16 i;
    u8 previous, k;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R8(0x71) = 0x0C;                                   /* INT4 (VBlank) level 4 kept; INT5 level 0 + flag cleared */
    R16(0xA2) = 0x8080;                                /* both converters at mid-scale = silence */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    R16(0xB8) = 0x5555;                                /* Z80 + PSG running */
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R16(0x8282) = 0xFFF;
    R16(0x83E0) = 0x302;
    text(0, 1, "ECHANTILLONS Z80");
    text(2, 0, "LE Z80 EST L HORLOGE");
    text(3, 0, "DU DAC: 1 ECRITURE");
    text(4, 0, "= 1 ECHANTILLON");
    text(7, 0, "HORLOGE");
    text(9, 0, "ECHANTILLON");
    text(11, 0, "DMA RESTE");
    text(13, 0, "PAS");
    text(16, 0, "A: HORLOGE Z80/T2");
    /* Timer2 at 8 kHz for the fallback clock: phiT1 = 48 kHz, TREG2 = 6 (dac_dma, console-proven).
     * INTT2 stays at level 0: only the micro-DMA takes its requests. */
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = 6;
    R8(0x20) = 0x84;                                   /* prescaler + Timer2 */
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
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
        if ((k & 0x10) && !(previous & 0x10)) switch_req = 1;
        previous = k;
    }
}

static void __interrupt vblank(void)
{
    u8 seq, id;
    R8(0x6F) = 0x4E;
    ++frame;
    if (switch_req) { switch_req = 0; clock_t2 ^= 1; dac_stop(); }
    /* a new sample posted by the Z80 during the last frame: arm the channel BEFORE the tick */
    seq = R8(Z_NOTESEQ);
    if (seq != last_seq) {
        last_seq = seq;
        id = (u8)(R8(Z_NOTEID) - 1);
        if (id < NSAMPLE) {
            last_id = id;
            R32(0x6000) = (u32)PCM[id];
            R16(0x6004) = PCM_LEN[id];
            R8(0x6006) = (u8)(clock_t2 ? 0x12 : 0x0C);
            dac_arm();
            ++armed;
            if (nlog < NLOG) { log_f[nlog] = frame; log_v[nlog] = id; ++nlog; }
        }
    }
    R8(Z_TICK) = (u8)frame;
    if ((frame & 3) == 0) {
        text(7, 12, clock_t2 ? "T2 8KHZ " : "Z80 INT5");
        text(9, 12, PCM_NAME[last_id]);
        num(11, 12, dac_remaining());
        num(13, 12, R16(Z_STEPS));
    }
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
