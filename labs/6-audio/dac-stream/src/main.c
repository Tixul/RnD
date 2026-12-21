/* DAC_DMA - R&D 19/12/2026. Stereo PCM played by micro-DMA (no CPU work per sample)
 * while the Z80 keeps the music. Console listening ROM: 6 phases of 3 s, in a loop.
 * A: switch the sample clock Timer2 <-> Timer0. B: restart the current phase.
 * Fixed RAM: 0x6000..0x6011 parameters of dac_arm (see dac.asm).
 * Z80 shared RAM: 0x7FF0 tick (one write per VBlank), 0x7FF1 melody on/off. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "pcm.h"
#include "z80prog.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define FONT_BASE 128
#define PHASE_FRAMES 180
#define PHASES 6

extern void dac_arm(void);
extern void dac_stop(void);
extern u16 dac_remaining(void);

volatile u16 frame, spins, spins_acc, spins_last, spins_ref, remain_mid, phase, tick, mode, restart;
static const char __far *const NAMES[PHASES] = {
    "0 PSG SEUL          ",
    "1 DAC MONO          ",
    "2 DAC + PSG EN RESET",
    "3 DAC GAUCHE SEUL   ",
    "4 DAC DROITE SEUL   ",
    "5 PSG + DAC         "};
static const char __far *const HEAR[PHASES] = {
    "MELODIE CARREE Z80  ",
    "MELODIE DOUCE DAC   ",
    "MELODIE DOUCE DAC   ",
    "DOUCE OREILLE GAUCHE",
    "DOUCE OREILLE DROITE",
    "LES DEUX ENSEMBLE   "};

static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void start_phase(void);

void main(void)
{
    u16 i;
    u8 keys, previous;
    /* The console does not clear RAM. */
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xA2) = 0x8080;                       /* both converters at mid-scale = silence */
    /* Z80: stop, load the melody player, clear the shared bytes it reads, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_LEN; ++i) R8(0x7000 + i) = Z80_PROG[i];
    R16(0xB8) = 0x5555;
    /* Video: text on SCR1, everything else blank. */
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
    text(0 * 32, "DAC PAR DMA  R+D");
    text(5 * 32, "ON DOIT ENTENDRE:");
    text(8 * 32, "HORLOGE      A:AUTRE");
    text(10 * 32, "DMA RESTE");
    text(11 * 32, "CPU LIBRE");
    text(12 * 32, "REF PSG");
    text(13 * 32, "COUT /1000");
    text(16 * 32, "B: REJOUER LA PHASE");
    /* Sample clocks, both at 8 kHz: phiT1 = 48 kHz (128 cycles, console-measured), TREG = 6.
     * Timer2 (T23MOD bits1-0 = 01) and Timer0 (T01MOD bits1-0 = 01, NOT the HBlank pin).
     * INTT0/INTT2 stay at level 0: only the micro-DMA takes their requests. */
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = PCM_TREG;
    R8(0x24) = (u8)((R8(0x24) & 0xFC) | 0x01); R8(0x22) = PCM_TREG;
    R8(0x20) = 0x85;                          /* prescaler + Timer0 + Timer2 */
    mode = 0; phase = 0; tick = 0; restart = 1;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");                  /* ei 0 */
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) { mode ^= 1; restart = 1; }
        if ((keys & 0x20) && !(previous & 0x20)) restart = 1;
        previous = keys;
        ++spins;
    }
}

static void start_phase(void)
{
    const u16 __far *src;
    src = 0;
    dac_stop();
    R16(0xA2) = 0x8080;
    R8(0xB8) = (u8)((phase == 2) ? 0xAA : 0x55);   /* 0xAA = sound chip held in reset */
    R8(0x7FF1) = (u8)((phase == 0 || phase == 5) ? 1 : 0);
    if (phase == 1 || phase == 2 || phase == 5) src = PCM_MONO;
    if (phase == 3) src = PCM_LEFT;
    if (phase == 4) src = PCM_RIGHT;
    if (src) {
        R32(0x6000) = (u32)src;
        R16(0x6004) = PCM_WORDS;
        R8(0x6006) = (u8)(mode ? 0x10 : 0x12);
        dac_arm();
    }
    text(3 * 32, NAMES[phase]);
    text(6 * 32, HEAR[phase]);
    text(8 * 32 + 8, mode ? "T0" : "T2");
}

static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame;
    R8(0x7FF0) = (u8)frame;                   /* the Z80's clock: one shared-RAM write */
    /* Free CPU = main-loop turns, summed over 32 frames (one turn is ~200 cycles:
     * a single frame cannot show a 2 % cost). */
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if (restart) { restart = 0; tick = 0; }
    if (tick == 0) start_phase();
    if (tick == 90) remain_mid = dac_remaining();
    if (phase == 0 && tick == 100) spins_ref = spins_last;
    num(10 * 32 + 14, dac_remaining(), 5);
    if ((frame & 7) == 0) {
        num(11 * 32 + 14, spins_last, 5);
        num(12 * 32 + 14, spins_ref, 5);
        /* 16-bit only (no runtime library): per mille = diff * 10 / (ref / 100). */
        if (spins_ref >= 10 && spins_last <= spins_ref && spins_ref - spins_last < 6000)
            num(13 * 32 + 15, (u16)((u16)((spins_ref - spins_last) * 10u) / (u16)(spins_ref / 100u)), 4);
    }
    if (++tick >= PHASE_FRAMES) {
        tick = 0;
        if (++phase >= PHASES) phase = 0;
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
