/* COURSE_SON - R&D 20/12/2026. ROUTE_RIVAUX + the PCM mixer (../../6-audio/pcm-mixer) on micro-DMA CHANNEL 2:
 * Timer0+1 (H-blank, channels 0-1: road scroll, backdrop), Timer2 (8 kHz, channel 2: DAC), Timer3 (Z80),
 * the Z80 (music + road), the TLCS-900 (rival zoom + sound mixing). Sounds follow the race: engine
 * pitch (CURVE, HILL, ARRET), skid in bends (outer side), whoosh when a rival comes close (its side).
 * The main loop mixes FIRST (blocks of 160 samples, 3 ahead), then zooms the rivals.
 * Fixed RAM: 0x6000..0x6029 zm.asm, 0x6040..0x6053 dma2.asm, 0x6060..0x6079 mix.asm;
 * 0x4C00..0x50FF the 4 PCM buffers, 0x5100..0x513F the block records, 0x5800 zm, 0x5900 mixer,
 * 0x5B00 engine waveform.
 * Former header: ROUTE_RIVAUX - R&D 20/12/2026. ROUTE_Z80 + 2 rival karts: the Z80 also gives the screen line of
 * every depth row (ROWLINE, buffer + 0x134); the TLCS-900 zooms each rival (zm.asm in RAM 0x5800,
 * one 32x32 frame = 16 sprites) for the NEXT frame in its main loop, and in VBlank copies the tiles
 * and places them on the table the DMA is about to pour: line of the row, hidden if that line does
 * not show the row (behind a crest), x = road centre at that line + lane x half-width.
 * Former header: ROUTE_Z80 - R&D 20/12/2026. An arcade pseudo-3D road (bends, crests, dips, rushing stripes)
 * computed by the Z80, which still plays the music; the TLCS-900 is left free.
 *   channel 0 (H-blank): the Z80's 152-line table (plane 2 scroll H, V) -> 0x8034;
 *   channel 1 (Timer1 in cascade): a ROM table -> backdrop 0x83E0 (sky gradient, haze).
 * The TLCS-900 drives the track (CURVE / HILL targets from SEG_*), re-arms the DMA, feeds the music
 * ring, scrolls plane 1 (mountains) with the Z80's SKYX, and shows a HUD made of sprites.
 * One lap loops; the first segment (ARRET) stops the Z80's road work (reference of its idle time).
 * A: next segment. Fixed RAM: 0x6040..0x6053 (dma2.asm). */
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
#define Z_IDLE 0x7F04
#define Z_CURVE 0x7F06
#define Z_HILL 0x7F07
#define Z_SPEED 0x7F08
#define Z_READY 0x7F09
#define Z_LATE 0x7F0F
#define Z_RUN 0x7F13
#define KART_BASE 8
#define HUD_FIRST 4
#define RIVAL_FIRST 32
#define RIVAL_BASE 32                                  /* tiles 32..63 */
#define RAM_ZM 0x5800UL
#define RAM_MIX 0x5900UL
#define RAM_WAVE 0x5B00UL
#define BUF0 0x4C00UL
#define PLAYING R16(0x6070)
#define FILLED R16(0x6072)
#define PCM_UND R16(0x6074)

extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);
extern void zm_draw(void);
extern void zm_end(void);
extern void vcopy(void);
extern void pcm_start(void);
extern void pcm_isr(void);
extern void pcm_stop(void);
extern void mix_fill(void);
extern void mix_add(void);
extern void mix_eng(void);
extern void mix_end(void);

volatile u16 frame, seg, seg_t, lap_f, next_req, pos, underruns, left_max;
volatile u16 spins, spins_acc, spins_last, idle_last, idle_min_run, idle_stop;
volatile u16 shown_curve, shown_hill, shown_pos, shown_skyx;
volatile short cur_c, cur_h;
volatile u32 drawn;
volatile u8 wr;
volatile u16 vbl_end, rv_placed, rv_need, rv_ready, rv_late, rv_on, zm_size;
volatile u16 rv_r[2], rv_dirty[2], rv_draws, rv_turn, rv_deferred, rv_next[2], shown_r[2], shown_vis[2], shown_x[2], shown_line[2];
u8 rvbuf0[256], rvbuf1[256];
volatile u16 pcm_on, eng_step, eng_phase, skid_pos, w_pos[2], w_req[2], w_trig, mix_size, blocks_mixed;
volatile u16 rv_prev[2], snd_off, snd_req, mixing;
volatile u32 mix_lines, mix_frames0;   /* raster lines spent in mix_block (main loop), bench */

static void __interrupt vblank(void);
static void feed(u16 max);
static void hud_text(u16 slot, u16 y, const char __far *s);
static void hud_num(u16 slot, u16 y, u16 v, u16 digits);
static void place_rival(u16 i);
static void mix_block(void);

/* mix_block timed with the raster line counter (0x8009 = current line, 0..198): real time,
 * interrupts and DMA included, independent of the main loop's spin count. */
static void timed_mix(void)
{
    u16 a, b;
    a = R8(0x8009);
    mix_block();
    b = R8(0x8009);
    mix_lines += (u32)(b >= a ? b - a : b + 199 - a);
}

static void zoom(u16 r, u8 *dst)
{
    R16(0x6000) = Z_U0[r]; R16(0x6002) = Z_DU[r]; R16(0x6004) = Z_V0[r]; R16(0x6006) = Z_DU[r];
    R16(0x6008) = Z_Y0[r];
    R32(0x600C) = (u32)dst; R32(0x6010) = TEX_ADDR;
    ((void (*)(void))RAM_ZM)();
}

void main(void)
{
    u16 i, c;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + tables, prefill the music ring, start. */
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
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 24; ++i) R16(0xA000 + 16 + i * 2) = MOUNT_TILES[i];        /* tiles 1..3 */
    for (i = 0; i < 32; ++i) R16(0xA000 + KART_BASE * 16 + i * 2) = KART[i];   /* tiles 8..11 */
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    R8(0x6F) = 0x4E;
    for (i = 0; i < ROAD_TILES * 8; ++i) R16(0xA000 + ROAD_BASE * 16 + i * 2) = ROAD_TILE_DATA[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = ROAD_MAP[i];
    for (c = 0; c < 32; ++c) {                         /* mountains: plane 1 rows 4..5 (lines 32..47) */
        R16(0x9000 + (4 * 32 + c) * 2) = (u16)((c % 4) == 1 ? 1 : (c % 4) == 2 ? 2 : 0);
        R16(0x9000 + (5 * 32 + c) * 2) = 3;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    for (i = 0; i < 8; ++i) R16(0x8300 + i * 2) = ROAD_PAL[i];     /* plane 2 palettes 0-1 */
    for (i = 0; i < 4; ++i) R16(0x8280 + i * 2) = MOUNT_PAL[i];    /* plane 1 palette 0 */
    R16(0x8202) = 0x22E; R16(0x8204) = 0x222; R16(0x8206) = 0x0EE; /* sprite pal 0: kart */
    R16(0x820A) = 0xFFF; R16(0x820C) = 0x000; R16(0x820E) = 0xFFF; /* sprite pal 1: HUD */
    R16(0x83E0) = BACKDROP[0];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = 0; i < 4; ++i) {                          /* the kart: 16x16, bottom centre */
        R8(0x8800 + i * 4) = (u8)(KART_BASE + i);
        R8(0x8801 + i * 4) = 0x18;
        R8(0x8802 + i * 4) = (u8)(72 + (i & 1) * 8);
        R8(0x8803 + i * 4) = (u8)(128 + (i >> 1) * 8);
    }
    for (i = HUD_FIRST; i < HUD_FIRST + 27; ++i) { R8(0x8801 + i * 4) = 0x18; R8(0x8C00 + i) = 1; }
    for (i = 0; i < 8; ++i) R16(0x8210 + i * 2) = RIVAL_PAL[i];  /* sprite pal 2-3: rivals */
    for (i = 0; i < 32; ++i) {                         /* rivals: sprites 32..63, hidden */
        R8(0x8800 + (RIVAL_FIRST + i) * 4) = (u8)(RIVAL_BASE + i);
        R8(0x8801 + (RIVAL_FIRST + i) * 4) = 0x18;
        R8(0x8803 + (RIVAL_FIRST + i) * 4) = 0xC0;
        R8(0x8C00 + RIVAL_FIRST + i) = (u8)(2 + (i >> 4));
    }
    {   /* hot RAM: zm.asm is position-independent */
        const u8 __far *src;
        src = (const u8 __far *)zm_draw;
        zm_size = (u16)((u32)zm_end - (u32)zm_draw);
        for (i = 0; i < zm_size; ++i) R8(RAM_ZM + i) = src[i];
        src = (const u8 __far *)mix_fill;               /* the mixer (position-independent) */
        mix_size = (u16)((u32)mix_end - (u32)mix_fill);
        for (i = 0; i < mix_size; ++i) R8(RAM_MIX + i) = src[i];
        for (i = 0; i < 256; ++i) R8(RAM_WAVE + i) = (u8)(ENG_WAVE[i] + 0x80);   /* biased */
        if (zm_size > 0x100 || mix_size > 0x200) for (;;) R8(0x6F) = 0x4E;   /* overlap: stop */
    }
    R16(0xA2) = 0x8080;                                /* both converters at mid-scale = silence */
    w_pos[0] = w_pos[1] = 0xFFFF; rv_prev[0] = rv_prev[1] = 255;
    hud_text(HUD_FIRST, 1, NAMES[SEG_NAME[0]]);
    hud_text(HUD_FIRST + 9, 10, "CPU      ");
    hud_text(HUD_FIRST + 18, 19, "Z80      ");
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    idle_min_run = 0xFFFF;
    rv_r[0] = rv_r[1] = 0xFFFE;                        /* nothing drawn yet */
    drawn = (u32)0x7500;
    /* Timer0 counts the H-blank pin (T0CLK = 00); Timer1 counts Timer0's matches
     * (T1CLK = 00 = TO0TRG). TREG0 = TREG1 = 1: INTT0 and INTT1 on every line, level 0. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    /* Timer2: 8 kHz sample clock (phiT1 = 48 kHz, TREG2 = 6), INTT2 level 0: only the DMA takes it */
    R8(0x28) = (u8)((R8(0x28) & 0x3C) | 0x01); R8(0x26) = PCM_TREG;
    R8(0x20) = 0x87;                                   /* prescaler + Timer0 + Timer1 + Timer2 */
    *(volatile u32 *)0x6FCC = (u32)vblank;
    *(volatile u32 *)0x6FF8 = (u32)pcm_isr;            /* DMA2_INT (SDK ngpc.h): INTTC2 */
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
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        if ((keys & 0x40) && !(previous & 0x40)) snd_req = 1;     /* OPTION: sound off / on */
        previous = keys;
        if (pcm_on && (u16)(FILLED - PLAYING) < 2) {  /* sound URGENT (< 1 block ahead): first */
            mixing = 1; timed_mix(); mixing = 0;
            continue;
        }
        if (rv_need) {                                 /* the rivals of the NEXT frame */
            u16 i, k, drawn_one;
            rv_need = 0;
            rv_ready = 0;         /* a late zoom must not be published while the next one draws */
                                  /* redraw only when the size changes, and at most ONE rival */
            drawn_one = 0;        /* per frame: the other keeps its size one more frame */
            rv_turn ^= 1;
            for (k = 0; k < 2; ++k) {
                i = (u16)(k ^ rv_turn);
                if (rv_next[i] == rv_r[i]) continue;
                if (rv_next[i] == 255) { rv_r[i] = 255; continue; }
                if (drawn_one) { ++rv_deferred; continue; }
                {   /* the target is FROZEN first: a VBlank during a late zoom changes rv_next */
                    u16 tgt;
                    tgt = rv_next[i];
                    zoom(tgt, i ? rvbuf1 : rvbuf0);
                    rv_dirty[i] = 1; ++rv_draws; rv_r[i] = tgt; drawn_one = 1;
                }
            }
            rv_ready = 1;
            continue;
        }
        if (pcm_on && (u16)(FILLED - PLAYING) < 3) {  /* then the sound, up to 3 blocks ahead */
            mixing = 1; timed_mix(); mixing = 0;
            continue;
        }
        ++spins;                                       /* free CPU, counted */
    }
}

static void __interrupt vblank(void)
{
    u16 l0, l1, idle;
    R8(0x6F) = 0x4E;
    ++frame;
    l0 = dma2_left0(); l1 = dma2_left1();
    if (frame > 2 && l0 > left_max) left_max = l0;
    if (frame > 2 && l1 > left_max) left_max = l1;
    /* the track: one step of CURVE every 4 frames, of HILL every 2, towards the segment's targets */
    if (next_req || seg_t >= SEG_LEN[seg]) {
        next_req = 0; seg_t = 0;
        if (++seg >= NSEG) { seg = 0; lap_f = 0; cur_c = 0; cur_h = 0; }
        hud_text(HUD_FIRST, 1, NAMES[SEG_NAME[seg]]);
    }
    if ((lap_f & 3) == 0 && cur_c != SEG_CURVE[seg]) cur_c += (cur_c < SEG_CURVE[seg]) ? 1 : -1;
    if ((lap_f & 1) == 0 && cur_h != SEG_HILL[seg]) cur_h += (cur_h < SEG_HILL[seg]) ? 1 : -1;
    ++seg_t; ++lap_f;
    /* the table shown by THIS frame = the one the Z80 finished last */
    drawn = (u32)(R8(Z_READY) ? 0x7700 : 0x7500);
    shown_curve = R8(drawn + 0x130); shown_hill = R8(drawn + 0x131);
    shown_pos = R8(drawn + 0x132); shown_skyx = R8(drawn + 0x133);
    R8(0x8032) = (u8)shown_skyx;                       /* the mountains turn with the road */
    R8(Z_CURVE) = (u8)cur_c; R8(Z_HILL) = (u8)cur_h; R8(Z_SPEED) = 1;
    R8(Z_RUN) = (u8)(seg != 0 || seg_t <= 8);       /* ARRET: road kept, Z80 idle */
    R8(Z_TICK) = (u8)frame;                            /* the Z80 starts: music, next table */
    R32(0x6040) = drawn; R32(0x6044) = (u32)BACKDROP;
    dma2_arm();                                        /* before line 198: entry 0 lands there */
    feed(FEED_MAX);
    if (snd_req) {                                     /* OPTION: same main loop, sound cut */
        snd_req = 0;
        if (pcm_on) { pcm_stop(); R16(0xA2) = 0x8080; pcm_on = 0; snd_off = 1; }
        else snd_off = 0;
    }
    if (!pcm_on && !snd_off && !mixing && frame >= 2) {                       /* sound on: 3 blocks ahead, then the DMA */
        eng_step = ENG_IDLE; eng_phase = 0;
        PLAYING = 0; FILLED = 0; PCM_UND = 0;
        mix_block(); mix_block(); mix_block();
        pcm_start();
        pcm_on = 1;
    }
    /* rivals (after the Z80's clock and the music: they must not delay them): tiles drawn during
     * the last frame (only when the size changed), placed on the table shown by THIS frame */
    if (rv_on && rv_ready) {
        if (rv_dirty[0]) {
            R32(0x6020) = (u32)rvbuf0; R32(0x6024) = 0xA000UL + RIVAL_BASE * 16; R16(0x6028) = 128;
            vcopy(); rv_dirty[0] = 0;
        }
        if (rv_dirty[1]) {
            R32(0x6020) = (u32)rvbuf1; R32(0x6024) = 0xA000UL + (RIVAL_BASE + 16) * 16; R16(0x6028) = 128;
            vcopy(); rv_dirty[1] = 0;
        }
        place_rival(0); place_rival(1);
        rv_placed = frame;
        rv_ready = 0;
    } else if (rv_on && frame > 4) ++rv_late;
    rv_on = (u16)(seg != 0);
    if (rv_on) {
        u16 k;
        k = (u16)((frame + 1) % RIVAL_PERIOD);
        rv_next[0] = RIVAL_R0[k]; rv_next[1] = RIVAL_R1[k];
        rv_need = 1;
        for (k = 0; k < 2; ++k) {                      /* a rival comes close: whoosh on its side */
            if (rv_next[k] != 255 && rv_next[k] >= WHOOSH_ROW && (rv_prev[k] == 255 || rv_prev[k] < WHOOSH_ROW)) {
                w_req[k] = 1; ++w_trig;
            }
            rv_prev[k] = rv_next[k];
        }
    } else {
        for (l0 = 0; l0 < 32; ++l0) R8(0x8803 + (RIVAL_FIRST + l0) * 4) = 0xC0;
        shown_vis[0] = shown_vis[1] = 0; rv_ready = 0;
        rv_prev[0] = rv_prev[1] = 255;
    }
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    idle = R16(Z_IDLE);
    idle_last = idle;
    if (seg_t > 30) {
        if (seg == 0) idle_stop = idle;
        else if (idle < idle_min_run) idle_min_run = idle;
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if ((frame & 7) == 0) {
        hud_num(HUD_FIRST + 13, 10, spins_last, 5);
        hud_num(HUD_FIRST + 22, 19, idle_last, 5);
    }
    vbl_end = frame;                                   /* the bench: VBlank work complete */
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

/* Rival i (tiles of depth row rv_r[i]) on the table at 'drawn': line = ROWLINE of the row; it is
 * visible iff that line shows the row ((V + line) & 0x7F == r); x = road centre (128 - H) +/- the
 * half lane (rival 0 left, 1 right). The 32x32 frame's bottom row sits on the line. */
static void place_rival(u16 i)
{
    u16 r, line, v, h, t, vis;
    short x, y, half;
    r = rv_r[i];
    vis = 0; line = 0; x = 0;
    if (r != 255) {
        line = R8(drawn + 0x134 + 103 - r);
        if (line <= 151) {
            v = R8(drawn + line * 2 + 1);
            if (((v + line) & 0x7F) == r) vis = 1;
        }
    }
    shown_r[i] = r; shown_vis[i] = vis; shown_line[i] = line;
    if (vis) {
        h = R8(drawn + line * 2);
        half = (short)((r + 8) * 37 / 111);                /* half of the half-width */
        x = (short)(128 - (short)h);
        if (x < -48) x += 256;
        x = (short)(i ? x + half : x - half);
        shown_x[i] = (u16)x;
        y = (short)(line - 31);
        for (t = 0; t < 16; ++t) {
            R8(0x8802 + (RIVAL_FIRST + i * 16 + t) * 4) = (u8)(x - 16 + (t & 3) * 8);
            R8(0x8803 + (RIVAL_FIRST + i * 16 + t) * 4) = (u8)(y + (t >> 2) * 8);
        }
    } else {
        for (t = 0; t < 16; ++t) R8(0x8803 + (RIVAL_FIRST + i * 16 + t) * 4) = 0xC0;
    }
}

/* HUD = sprites (plane 1 scrolls with the mountains): slot = first sprite, 8 pixels apart. */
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

static void call_mix(u32 entry)
{
    ((void (*)(void))(RAM_MIX + (entry - (u32)mix_fill)))();
}

/* Block FILLED: silence, engine (pitch glides towards the target of the race state read NOW),
 * skid (outer side of the bend), whooshes (one per rival). Its record (REC_BASE + (k & 3) * 16)
 * says what it was mixed with; twin: generate.block_model(). */
static void mix_block(void)
{
    u16 k, v, n, p, tgt;
    short c, h, d;
    u8 *rec;
    u32 dst;
    k = FILLED;
    dst = BUF0 + (u32)(u16)((k & 3) * 0x140);
    rec = (u8 *)(REC_BASE + (u16)((k & 3) * 16));
    c = cur_c; h = cur_h; v = seg;
    tgt = v == 0 ? ENG_IDLE : (u16)(ENG_RUN - 6 * h - 12 * (c < 0 ? -c : c));
    d = (short)(tgt - eng_step);
    if (d > ENG_GLIDE) d = ENG_GLIDE;
    if (d < -ENG_GLIDE) d = -ENG_GLIDE;
    eng_step = (u16)(eng_step + d);
    *(u16 *)(rec + 0) = eng_step; *(u16 *)(rec + 2) = eng_phase;
    rec[4] = (u8)c; rec[5] = (u8)h; rec[6] = (u8)v;
    R32(0x6064) = dst; R16(0x6068) = BLOCK;         /* the engine WRITES the block (no fill) */
    R16(0x606C) = eng_phase; R16(0x606E) = eng_step;
    call_mix((u32)mix_eng);
    eng_phase = R16(0x606C);
    /* skid: on the outer side (right bend, CURVE > 0 -> left = 0xA3 = pan 2) */
    p = (u16)(v != 0 && (c >= SKID_MIN || c <= -SKID_MIN) ? (c > 0 ? 2 : 1) : 0);
    rec[7] = (u8)p; *(u16 *)(rec + 8) = skid_pos;
    if (p) {
        n = (u16)(SKID_LEN - skid_pos);
        if (n > BLOCK) n = BLOCK;
        R32(0x6060) = (u32)(SKID_DATA + skid_pos); R32(0x6064) = dst; R16(0x6068) = n; R8(0x606A) = (u8)p;
        call_mix((u32)mix_add);
        if (n < BLOCK) {
            R32(0x6060) = (u32)SKID_DATA; R32(0x6064) = dst + n * 2; R16(0x6068) = (u16)(BLOCK - n);
            call_mix((u32)mix_add);
        }
        skid_pos = (u16)((skid_pos + BLOCK) & (SKID_LEN - 1));
    }
    /* whooshes: rival 0 on the left (pan 2), rival 1 on the right (pan 1) */
    for (v = 0; v < 2; ++v) {
        if (w_req[v]) { w_req[v] = 0; w_pos[v] = 0; }
        p = w_pos[v];
        *(u16 *)(rec + 10 + v * 2) = p;
        if (p == 0xFFFF) continue;
        n = (u16)(WHOOSH_LEN - p);
        if (n > BLOCK) n = BLOCK;
        R32(0x6060) = (u32)(WHOOSH_DATA + p); R32(0x6064) = dst; R16(0x6068) = n; R8(0x606A) = (u8)(v ? 1 : 2);
        call_mix((u32)mix_add);
        p = (u16)(p + n);
        w_pos[v] = p >= WHOOSH_LEN ? 0xFFFF : p;
    }
    *(u16 *)(rec + 14) = k;
    ++blocks_mixed;
    FILLED = (u16)(k + 1);                             /* only now may the DMA end interrupt play it */
}
