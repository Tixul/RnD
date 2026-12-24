/* two-voice-samples. TWO sample voices at once, one per converter (generate.py
 * has the design).
 *   MELODY : micro-DMA channel 0 on INT5 (the Z80 writes 0xC000 at the rate = the pitch) -> 0xA3 left
 *   DRUMS  : micro-DMA channel 1 on INTT2 (Timer2, fixed 8 kHz)                       -> 0xA2 right
 * The Z80 sequences the song and plays the bass on the PSG; the TLCS-900 only arms a channel when
 * the Z80 posts a new note on it (VBlank). A: both voices / melody only / drums only. */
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
#define Z_MELID 0x7F08
#define Z_MELSEQ 0x7F09
#define Z_STEPS 0x7F0A
#define Z_DRMID 0x7F0C
#define Z_DRMSEQ 0x7F0D
#define NLOG 400

extern void dac_arm0(void);
extern void dac_arm1(void);
extern void dac_stop0(void);
extern void dac_stop1(void);
extern u16 dac_left0(void);
extern u16 dac_left1(void);

volatile u16 frame, nlog;
volatile u8 mel_seq, drm_seq, mode, switch_req, mel_id, drm_id;
u16 log_f[NLOG];
u16 log_s[NLOG];
u8 log_v[NLOG];                                        /* sample id ; + 0x80 = channel 1 (drums) */

static void __interrupt vblank(void);
static void text(u16 row, u16 col, const char __far *s);
static void num(u16 row, u16 col, u16 v);
static void logn(u8 v);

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
    R16(0x83E0) = 0x320;
    text(0, 0, "ECHANTILLONS 2 VOIX");
    text(2, 0, "2 DAC ET 2 MICRO DMA");
    text(3, 0, "G: MELODIE PAR Z80");
    text(4, 0, "D: BATTERIE TIMER2");
    text(6, 0, "MELODIE");
    text(7, 1, "DMA RESTE");
    text(9, 0, "BATTERIE");
    text(10, 1, "DMA RESTE");
    text(12, 0, "PAS");
    text(14, 0, "ECOUTE");
    text(16, 0, "A: 2 VOIX/MELO/BATT");
    /* Timer2 at 8 kHz for the drums: phiT1 = 48 kHz, TREG2 = 6 (dac_dma, console-proven).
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
    if (switch_req) {
        switch_req = 0;
        mode = (u8)(mode == 2 ? 0 : mode + 1);
        if (mode == 1) { dac_stop1(); R8(0xA2) = 0x80; }   /* melody only: drums silent */
        if (mode == 2) { dac_stop0(); R8(0xA3) = 0x80; }   /* drums only: melody silent */
    }
    /* new notes posted by the Z80 during the last frame: arm BEFORE the tick */
    seq = R8(Z_MELSEQ);
    if (seq != mel_seq) {
        mel_seq = seq;
        id = (u8)(R8(Z_MELID) - 1);
        if (id < NMELODIC && mode != 2) {
            mel_id = id;
            R32(0x6000) = (u32)PCM[id];
            R16(0x6004) = PCM_LEN[id];
            dac_arm0();
            logn(id);
        }
    }
    seq = R8(Z_DRMSEQ);
    if (seq != drm_seq) {
        drm_seq = seq;
        id = (u8)(R8(Z_DRMID) - 1);
        if (id >= NMELODIC && id < NSAMPLE && mode != 1) {
            drm_id = id;
            R32(0x6000) = (u32)PCM[id];
            R16(0x6004) = PCM_LEN[id];
            dac_arm1();
            logn((u8)(id | 0x80));
        }
    }
    R8(Z_TICK) = (u8)frame;
    if ((frame & 3) == 0) {
        text(6, 12, PCM_NAME[mel_id]);
        num(7, 12, dac_left0());
        text(9, 12, PCM_NAME[drm_id]);
        num(10, 12, dac_left1());
        num(12, 12, R16(Z_STEPS));
        text(14, 12, mode == 0 ? "2 VOIX  " : (mode == 1 ? "MELODIE " : "BATTERIE"));
    }
}

static void logn(u8 v)
{
    if (nlog < NLOG) { log_f[nlog] = frame; log_s[nlog] = R16(Z_STEPS); log_v[nlog] = v; ++nlog; }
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
