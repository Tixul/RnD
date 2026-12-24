/* z80-demo-effects. Demo effects (PLASMA, TUNNEL, BARRES + wavy scroller) computed by the
 * Z80 while it plays the music; the TLCS-900 is left free.
 *   channel 0 (H-blank): the Z80's 152-line table (plane 2 scroll H, V) -> 0x8034;
 *   channel 1 (Timer1 in cascade): BARRES: the Z80's backdrop colours; else a ROM table -> 0x83E0.
 * Every VBlank the TLCS-900 copies the Z80's 48 palette words into plane 2's palettes (colour
 * cycling), writes BX / BY and the scene's parameters, re-arms the DMA and feeds the music; the
 * main loop loads a scene's tiles and map when the kind changes (plasma / tunnel / text).
 * Scenes loop (ARRET = the Z80 stops computing: reference of its idle time). A: next scene.
 * Fixed RAM: 0x6040..0x6053 (dma2.asm). */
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
#define Z_READY 0x7F09
#define Z_LATE 0x7F0F
#define Z_RUN 0x7F13
#define Z_PARAMS 0x7F20
#define BUF0 0x7380
#define BUF1 0x7660
#define O_PAL 0x130
#define O_TAIL 0x190
#define O_COL 0x1B0
#define HUD_FIRST 4

extern void dma2_arm(void);
extern u16 dma2_left0(void);
extern u16 dma2_left1(void);

volatile u16 frame, ph, ph_t, next_req, pos, underruns, left_max;
volatile u16 spins, spins_acc, spins_last, idle_last, idle_min_run, idle_stop;
volatile u16 tx, tx_col, pal_copies;
volatile u8 cur_kind, want_kind, loading, bx, by;
volatile u32 drawn;
volatile u8 wr;

static void __interrupt vblank(void);
static void feed(u16 max);
static void load_scene(u8 kind);
static void text_column(u16 cw);
static void hud_text(u16 slot, u16 y, const char __far *s);
static void hud_num(u16 slot, u16 y, u16 v, u16 digits);

void main(void)
{
    u16 i;
    u8 previous, keys, k;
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
    for (i = 0; i < 24; ++i) R8(Z_PARAMS + i) = SC_PRM[i];
    R8(Z_PARAMS + 1) = 48; R8(Z_PARAMS + 2) = 52;
    R16(0xB8) = 0x5555;
    R8(0x6F) = 0x4E;
    /* Video */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < sizeof(FONT); ++i) {               /* HUD font, opaque black background */
        u8 v;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x820A) = 0xFFF; R16(0x820C) = 0x000; R16(0x820E) = 0xFFF; /* sprite pal 1: HUD */
    R16(0x83E0) = 0;
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0xC000; R8(0x8C00 + i) = 0; }
    for (i = HUD_FIRST; i < HUD_FIRST + 27; ++i) { R8(0x8801 + i * 4) = (u8)(0x18 | (FONT_BASE >> 8)); R8(0x8C00 + i) = 1; }
    hud_text(HUD_FIRST, 1, NAMES[0]);
    hud_text(HUD_FIRST + 9, 134, "CPU      ");
    hud_text(HUD_FIRST + 18, 143, "Z80      ");
    cur_kind = 0xFF; want_kind = 0;
    load_scene(0);
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    idle_min_run = 0xFFFF;
    drawn = (u32)BUF0;
    /* Timer0 counts the H-blank pin (T0CLK = 00); Timer1 counts Timer0's matches
     * (T1CLK = 00 = TO0TRG). TREG0 = TREG1 = 1: INTT0 and INTT1 on every line, level 0. */
    R8(0x24) = (u8)(R8(0x24) & 0xF0); R8(0x22) = 1; R8(0x23) = 1;
    R8(0x20) = 0x83;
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
        if (want_kind != cur_kind) load_scene(want_kind);
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        previous = keys;
        ++spins;                                       /* free CPU, counted */
    }
}

/* tiles + map of a scene kind (0 plasma, 1 tunnel, 2 text); palettes blank while it loads */
static void load_scene(u8 kind)
{
    u16 i, n;
    const u16 __far *t;
    const u16 __far *m;
    loading = 1;
    for (i = 0; i < 64; ++i) R16(0x8300 + i * 2) = 0;
    if (kind == 2) {
        for (i = 0; i < BIG_TILES * 8; ++i) R16(0xA000 + i * 2) = BIG_TILE_DATA[i];
        for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = 0;
        tx = 0;
        for (i = 0; i < 22; ++i) text_column(i);
        tx_col = 22;
    } else {
        t = kind ? TUNNEL_TILE_DATA : PLASMA_TILE_DATA;
        m = kind ? TUNNEL_MAP : PLASMA_MAP;
        n = kind ? TUNNEL_TILES : PLASMA_TILES;
        for (i = 0; i < n * 8; ++i) { R16(0xA000 + i * 2) = t[i]; if ((i & 255) == 0) R8(0x6F) = 0x4E; }
        for (i = 0; i < 1024; ++i) R16(0x9800 + i * 2) = m[i];
    }
    R8(0x6F) = 0x4E;
    cur_kind = kind;
    loading = 0;
}

/* text scroller: world column cw (8 px) -> plane 2 rows 8..9, one palette per letter */
static void text_column(u16 cw)
{
    u16 i, half, c, col, p;
    i = (u16)((cw >> 1) % MSG_LEN);
    half = cw & 1;
    c = MSG[i];
    p = (u16)((cw >> 1) & 15);
    col = cw & 31;
    R16(0x9800 + (8 * 32 + col) * 2) = (u16)((c + half) | (p << 9));
    R16(0x9800 + (9 * 32 + col) * 2) = (u16)((c + 2 + half) | (p << 9));
}

static void __interrupt vblank(void)
{
    u16 l0, l1, idle, i;
    u8 kind;
    R8(0x6F) = 0x4E;
    ++frame;
    l0 = dma2_left0(); l1 = dma2_left1();
    if (frame > 2 && !loading && l0 > left_max) left_max = l0;
    if (frame > 2 && !loading && l1 > left_max) left_max = l1;
    if (next_req || ph_t >= SC_LEN[ph]) {
        next_req = 0; ph_t = 0;
        if (++ph >= NSCENE) ph = 0;
        want_kind = SC_KIND[ph];
        hud_text(HUD_FIRST, 1, NAMES[ph]);
    }
    ++ph_t;
    /* the table / palette shown by THIS frame = the ones the Z80 finished last */
    drawn = (u32)(R8(Z_READY) ? BUF1 : BUF0);
    /* next frame's parameters: the scene's, BX / BY moved here */
    for (i = 0; i < 24; ++i) R8(Z_PARAMS + i) = SC_PRM[ph * 24 + i];
    if (SC_KIND[ph] == 2) {
        bx = (u8)tx; by = 0;
        if (cur_kind == 2 && !loading) {
            ++tx;
            if ((tx >> 3) + 21 >= tx_col) { text_column(tx_col); ++tx_col; }
        }
    } else if (SC_KIND[ph] == 1) {
        bx = (u8)(48 + SIN40T[(u8)(ph_t * 2)] * 3 / 4);
        by = (u8)(52 + SIN40T[(u8)(ph_t * 3 + 64)] / 2);
    } else {
        bx = (u8)(48 + SIN40T[(u8)ph_t] / 2);
        by = (u8)(52 + SIN40T[(u8)(ph_t * 2 + 64)] / 2);
    }
    R8(Z_PARAMS + 1) = bx; R8(Z_PARAMS + 2) = by;
    R8(Z_RUN) = (u8)(ph != 0 || ph_t <= 8);            /* ARRET: picture kept, Z80 idle */
    R8(Z_TICK) = (u8)frame;                            /* the Z80 starts: music, next frame (it writes
                                                          the OTHER buffer: the copy below is safe) */
    kind = R8(drawn + O_TAIL);
    if (!loading && kind == cur_kind && want_kind == cur_kind) {
        for (i = 0; i < 16; ++i) {
            R16(0x8302 + i * 8) = R16(drawn + O_PAL + i * 6);
            R16(0x8304 + i * 8) = R16(drawn + O_PAL + i * 6 + 2);
            R16(0x8306 + i * 8) = R16(drawn + O_PAL + i * 6 + 4);
        }
        ++pal_copies;
    }
    R32(0x6040) = drawn;
    R32(0x6044) = R8(drawn + O_TAIL + 19) ? drawn + O_COL : (u32)BACKT;
    dma2_arm();                                        /* before line 198: entry 0 lands there */
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    idle = R16(Z_IDLE);
    idle_last = idle;
    if (ph_t > 30) {
        if (ph == 0) idle_stop = idle;
        else if (idle < idle_min_run) idle_min_run = idle;
    }
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) { spins_last = spins_acc; spins_acc = 0; }
    if ((frame & 7) == 0) {
        hud_num(HUD_FIRST + 13, 134, spins_last, 5);
        hud_num(HUD_FIRST + 22, 143, idle_last, 5);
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
