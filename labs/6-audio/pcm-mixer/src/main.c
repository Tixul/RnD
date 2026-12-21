/* MIXEUR_PCM - R&D 20/12/2026. Sound effects MIXED by the TLCS-900 (5 PCM voices, each on the
 * 0xA2 side, the 0xA3 side or both) and played by micro-DMA on the DAC at 8 kHz, while the Z80
 * plays the music (ultralight player). Brick of the "complete" driver.
 *   - blocks of 160 samples (20 ms), double buffer; the DMA end interrupt (INTTC0) switches
 *     the DMA to the other buffer (mix.asm); the VBlank mixes the next block(s) ahead;
 *   - voices 0..3 play a 4-second pattern (22 events placed to the SAMPLE: start offset
 *     inside their block); voice 4 = the buttons (A laser, B explosion);
 *   - the mixer (mix.asm, adds signed bytes onto 0x8080 words) runs from RAM 0x5800.
 * Two modes, 8 s each in a loop: MUSIQUE SEULE (no PCM) / MUSIQUE + BRUITAGES.
 * Fixed RAM: 0x6010, 0x6050..0x6065 (mix.asm); buffers 0x4C00..0x50FF (4 x 320). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define MODE_FRAMES 480
#define FEED_MAX 64
#define RAM_MIX 0x5800UL
#define BUF0 0x4C00UL
#define BUF1 0x4D40UL      /* 4 buffers of 320 bytes: 0x4C00 + (k & 3) * 0x140 */
#define PLAYING R16(0x6060)
#define FILLED R16(0x6062)
#define UNDERRUNS R16(0x6064)
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_EFFECT 0x7F06

extern void pcm_start(void);
extern void pcm_stop(void);
extern void pcm_isr(void);
extern void mix_fill(void);
extern void mix_add(void);
extern void mix_end(void);

volatile u16 frame, t, mode, want_mode, next_req, pcm_on, a_mod, manual_req, mix_size, mix_late;
volatile u16 spins, spins_acc, spins_last, music_und, pos, active;
volatile u32 sum_off, sum_on, sum_off_last, sum_on_last;    /* free CPU over 384 frames */
volatile u32 v_ptr[5];
volatile u16 v_rem[5], v_pan[5], v_off[5];
volatile u8 wr;

static void __interrupt vblank(void);
static void mix_block(void);
static void feed(u16 max);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void show_text(void);

void main(void)
{
    u16 i;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xA2) = 0x8080;                                /* both converters at mid-scale = silence */
    /* Z80: stop, clear its RAM, load the music player, prefill the ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_CODE_LEN; ++i) R8(0x7000 + i) = Z80_CODE[i];
    R8(Z_EFFECT) = 0;
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video: text only, SCR1, palette 0 white on black */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = 0xFFF;
    R16(0x83E0) = 0x000;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    {   /* hot RAM: the mixer (position-independent) */
        const u8 __far *src;
        src = (const u8 __far *)mix_fill;
        mix_size = (u16)((u32)mix_end - (u32)mix_fill);
        for (i = 0; i < mix_size; ++i) R8(RAM_MIX + i) = src[i];
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0;
    show_text();
    /* Timer2: 8 kHz sample clock (phiT1 = 48 kHz, console-measured; TREG2 = 6), INTT2 level 0:
     * only the micro-DMA takes its requests. */
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = PCM_TREG;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FF0 = (u32)pcm_isr;            /* DMA0_INT (SDK ngpc.h): INTTC0 */
    R8(0x20) = 0x84;                                   /* prescaler + Timer2 */
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;         /* interrupts on at a VBlank start */
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;                                 /* VBlank + HI.E (console-proven) */
    __asm(" db 0x06, 0x00");
    previous = 0;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) manual_req = 1;   /* A: laser */
        if ((keys & 0x20) && !(previous & 0x20)) manual_req = 2;   /* B: explosion */
        if ((keys & 0x40) && !(previous & 0x40)) next_req = 1;     /* OPTION: next mode */
        previous = keys;
        ++spins;
    }
}

static void call_ram(u32 entry)
{
    ((void (*)(void))(RAM_MIX + (entry - (u32)mix_fill)))();
}

/* Block FILLED: silence, then every voice that sounds in it (events of the pattern placed to
 * the sample, then the voices still playing). Twin: generate.model(). */
static void mix_block(void)
{
    u16 e, v, d, n, s;
    u32 dst;
    dst = BUF0 + (u32)(u16)((FILLED & 3) * 0x140);
    R32(0x6054) = dst; R16(0x6058) = BLOCK;
    call_ram((u32)mix_fill);
    for (e = 0; e < NEVENTS; ++e) {
        d = (u16)(EV_T[e] - a_mod);
        if (EV_T[e] < a_mod) d = (u16)(d + LOOP);
        if (d < BLOCK) {
            v = EV_V[e]; s = EV_S[e];
            v_ptr[v] = (u32)(SFX_DATA + SFX_OFS[s]); v_rem[v] = SFX_LEN[s]; v_pan[v] = EV_PAN[e]; v_off[v] = d;
        }
    }
    if (manual_req) {
        s = (u16)(manual_req == 1 ? 0 : 1);
        v_ptr[4] = (u32)(SFX_DATA + SFX_OFS[s]); v_rem[4] = SFX_LEN[s]; v_pan[4] = 3; v_off[4] = 0;
        manual_req = 0;
    }
    active = 0;
    for (v = 0; v < 5; ++v) {
        if (!v_rem[v]) continue;
        ++active;
        n = (u16)(BLOCK - v_off[v]);
        if (n > v_rem[v]) n = v_rem[v];
        R32(0x6050) = v_ptr[v]; R32(0x6054) = dst + v_off[v] * 2; R16(0x6058) = n; R8(0x605A) = (u8)v_pan[v];
        call_ram((u32)mix_add);
        v_ptr[v] += n; v_rem[v] -= n; v_off[v] = 0;
    }
    a_mod = (u16)(a_mod + BLOCK);
    if (a_mod >= LOOP) a_mod = (u16)(a_mod - LOOP);
    FILLED = (u16)(FILLED + 1);                        /* only now may the ISR play it */
}

static void pcm_begin(void)
{
    u16 v;
    for (v = 0; v < 5; ++v) v_rem[v] = 0;
    a_mod = 0; PLAYING = 0; FILLED = 0; UNDERRUNS = 0;
    mix_block(); mix_block(); mix_block();
    pcm_start();
    pcm_on = 1;
}

static void pcm_end(void)
{
    pcm_stop();
    R16(0xA2) = 0x8080;
    pcm_on = 0;
}

static void __interrupt vblank(void)
{
    R8(0x6F) = 0x4E;
    ++frame;
    R8(Z_TICK) = (u8)frame;                            /* the Z80: one music frame */
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++music_und; }
    if (want_mode != mode) {
        mode = want_mode;
        if (mode) pcm_begin(); else pcm_end();
        show_text();
    }
    if (pcm_on) {
        if ((u16)(FILLED - PLAYING) < 3) { while ((u16)(FILLED - PLAYING) < 3) mix_block(); }
        else if (FILLED - PLAYING > 3) ++mix_late;     /* never: at most 3 ahead (4 buffers) */
    }
    if (t >= 64 && t < 448) { if (mode) sum_on += spins; else sum_off += spins; }   /* 384 frames */
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if (next_req || ++t >= MODE_FRAMES) {
        next_req = 0; t = 0;
        if (mode) { sum_on_last = sum_on; sum_on = 0; } else { sum_off_last = sum_off; sum_off = 0; }
        want_mode = (u16)(1 - mode);
    }
    if ((frame & 7) == 0) {
        num(6 * 32 + 14, spins_last, 5);
        num(7 * 32 + 14, active, 1);
        num(8 * 32 + 14, PLAYING, 5);
        num(9 * 32 + 14, UNDERRUNS, 5);
    }
}

/* Copy up to max next bytes of the song into the music ring, never past RD - 1. */
static void feed(u16 max)
{
    u8 rd, room;
    u16 n;
    rd = R8(Z_RD);
    room = (u8)(rd - wr - 1);
    n = 0;
    while (room && n < max) {
        R8(Z_RING + wr) = SONG[pos];
        ++wr; --room; ++n;
        if (++pos >= SONG_LEN) pos = SONG_LOOP;
    }
    R8(Z_WR) = wr;
}

static void show_text(void)
{
    text(1 * 32 + 1, "MIXEUR PCM 5 VOIX");
    text(3 * 32 + 1, mode ? "MUSIQUE + BRUITAGES" : "MUSIQUE SEULE      ");
    text(6 * 32 + 1, "CPU LIBRE");
    text(7 * 32 + 1, "VOIX");
    text(8 * 32 + 1, "BLOCS JOUES");
    text(9 * 32 + 1, "TROUS");
    text(12 * 32 + 1, "A:LASER B:EXPLOSION");
    text(13 * 32 + 1, "OPTION MODE SUIVANT");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) { c = (u16)(u8)*s++; R16(0x9000 + cell * 2) = c == ' ' ? 0 : (u16)(c + FONT_BASE - 32); ++cell; }
}

static void num(u16 cell, u16 v, u16 digits)
{
    while (digits) {
        --digits;
        R16(0x9000 + (cell + digits) * 2) = (u16)('0' + v % 10 + FONT_BASE - 32);
        v = (u16)(v / 10);
    }
}
