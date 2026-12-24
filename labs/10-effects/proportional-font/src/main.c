/* proportional-font. A proportional font with French accents, drawn to the pixel into
 * tiles (generate.py has the design and the exact model of the layout below).
 * Plane 2 = header band, sunset, the text box. Plane 1 (in front) = two canvases of tiles (one tile per
 * cell): the header (palette 1, drawn once) and the box (palette 0, typewriter). Everything that touches
 * the canvas runs in the VBlank: no tearing, and the picture shown = the state left by the last VBlank. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "assets.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define FONT_BASE 448

volatile u16 frame;
u16 pos, pstart, full, wait, x, line, prev, pages, glyphs;   /* read by the bench after each frame */
volatile u16 t_step, t_stepc, t_vbl, t_vbl_max, t_clear_max, t_step_max;
static u16 lines(void) { return (u16)((R8(0x8009) + 47) % 199); }
static void __interrupt vblank(void);
static void snum(u16 slot, u16 x, u16 y, u16 v);

#define KERN(a, b) (KT[KRO[a] + GI[b]])

/* OR glyph c at canvas pixel (px, py): ink = colour 3, shadow (1 right, 1 down) = colour 1 (glyph.asm) */
extern void blit(void), blit_end(void), clear(void), clear_end(void);
#define BLIT ((void (*)(void))0x5800)            /* copies in internal RAM (see glyph.asm) */
#define CLEAR ((void (*)(void))0x5880)
static void put(u16 c, u16 px, u16 py, u16 base)
{
    u16 r0 = GR0[c];
    if (!GRN[c]) return;                                /* the non-breaking space draws nothing */
    py = (u16)(py + r0);
    R32(0x6000) = (u32)(PS + PSO[c] + (px & 7) * 24 + r0 * 2);
    R32(0x6004) = (u32)(0xA000 + (base + (py >> 3) * CW + (px >> 3)) * 16 + (py & 7) * 2);
    R8(0x6008) = (u8)(py & 7);
    R8(0x6009) = GRN[c];
    BLIT();
}

static u16 word_width(u16 p)
{
    const u8 *t = TEXT + p;
    u16 w = 0, pv, c;
    pv = *t++;                                          /* a word starts with a glyph */
    for (;;) {
        c = *t++;
        if (c == 32 || c < 13) break;                   /* space, NL, FF, END (no other code below 13) */
        w = (u16)(w + GW[pv] + 1 - KERN(pv, c));
        pv = c;
    }
    return (u16)(w + GW[pv]);
}

/* one glyph drawn (returns its code) or the page full (returns 0) - the same machine as generate.Layout */
static u16 step(void)
{
    u16 c;
    for (;;) {
        c = TEXT[pos];
        if (c == CEND) { pos = 0; full = 1; return 0; }
        if (c == FF) { ++pos; full = 1; return 0; }
        if (c == NL) {
            ++pos; ++line; x = XSTART; prev = 0;
            if (line == BOX_LINES) { full = 1; return 0; }
            continue;
        }
        if (c == 32) { ++pos; if (x != XSTART) x = (u16)(x + SPACE_ADV); prev = 0; continue; }
        if (!prev) {
            if (x != XSTART && x + word_width(pos) > XLIM) {
                ++line; x = XSTART;
                if (line == BOX_LINES) { full = 1; return 0; }
            }
        } else {
            x = (u16)(x - KERN(prev, c));
        }
        put(c, x, (u16)(line * LINE_H), CB);
        x = (u16)(x + GW[c] + 1);
        prev = c; ++pos; ++glyphs;
        return c;
    }
}

static u16 delay_after(u16 c)
{
    if (c == CDOT || c == CBANG || c == CQUE || c == CELL) return 14;
    if (c == CCOM || c == CSEMI || c == CCOL) return 7;
    return 2;
}

void main(void)
{
    u16 i, cy, cx;
    for (i = 0x4000; i < 0x5800; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R16(0xB8) = 0xAAAA;                                 /* no sound in this lab */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;    /* tile 0 = empty */
    for (i = 0; i < NBG * 8; ++i) R16(0xA000 + 16 + i * 2) = BGTILES[i];
    for (i = 0; i < (72 + 108) * 8; ++i) R16(0xA000 + HB * 16 + i * 2) = 0;   /* both canvases empty */
    for (i = 0; i < 8; ++i) R16(0xA000 + ARROW * 16 + i * 2) = ARRTILE[i];
    for (i = 0; i < sizeof(FONT); ++i) R8(0xA000 + FONT_BASE * 16 + i) = FONT[i];
    for (i = 0; i < 32 * 19; ++i) R16(0x9800 + i * 2) = BGMAP[i];
    for (cy = 0; cy < 4; ++cy)
        for (cx = 0; cx < CW; ++cx) R16(0x9000 + ((cy + 1) * 32 + cx + 1) * 2) = (u16)((HB + cy * CW + cx) | (1 << 9));
    for (cy = 0; cy < 6; ++cy)
        for (cx = 0; cx < CW; ++cx) R16(0x9000 + ((cy + 12) * 32 + cx + 1) * 2) = (u16)(CB + cy * CW + cx);
    for (i = 0; i < 28; ++i) R16(0x8300 + i * 2) = BGPAL[i];
    for (i = 0; i < 8; ++i) R16(0x8280 + i * 2) = TXTPAL[i];
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R16(0x820A) = 0x0000;                               /* sprite palette 1: black digits */
    R16(0x8212) = 0x05DF; R16(0x8216) = 0x0201;         /* sprite palette 2: the arrow, gold + dark */
    R16(0x83E0) = BACKCOL;
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0;                                     /* plane 1 in FRONT of plane 2 */
    R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    for (i = 0; i < (u16)((u32)blit_end - (u32)blit); ++i) R8(0x5800 + i) = ((const u8 *)blit)[i];
    for (i = 0; i < (u16)((u32)clear_end - (u32)clear); ++i) R8(0x5880 + i) = ((const u8 *)clear)[i];
    for (i = 0; i < NHDR; ++i) put(HDR[i * 3], HDR[i * 3 + 1], HDR[i * 3 + 2], HB);   /* the header, once */
    x = XSTART; wait = 30;
    *(volatile u32 *)0x6FCC = (u32)vblank;
    while (R8(0x8010) & 0x40) R8(0x6F) = 0x4E;
    while (!(R8(0x8010) & 0x40)) R8(0x6F) = 0x4E;
    R8(0x8000) = 0xC0;
    __asm(" db 0x06, 0x00");
    for (;;) {
        R8(0x6F) = 0x4E;
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
    }
}

static void __interrupt vblank(void)
{
    u16 n, c, t0;
    u16 fast = (u16)(R8(0x6F82) & 0x10);               /* A held: 8 glyphs a frame, short pauses */
    R8(0x6F) = 0x4E;
    ++frame;
    if (full) {
        if (wait && !(fast && wait > 30)) --wait;
        else if (wait) wait = 30;
        else {                                          /* next page: clear the box canvas (108 tiles) */
            t0 = lines();
            R32(0x6004) = (u32)(0xA000 + CB * 16);
            CLEAR();
            n = (u16)(lines() - t0); if (n > t_clear_max) t_clear_max = n;
            full = 0; x = XSTART; line = 0; prev = 0; pstart = pos; ++pages; wait = 20;
        }
    } else if (wait && !fast) {
        --wait;
    } else {
        t0 = lines();
        do {                                            /* A held: glyphs while the VBlank has room */
            c = step();
            if (full) { wait = 150; break; }
            wait = delay_after(c);
        } while (fast && lines() < 20);
        n = (u16)(lines() - t0); t_step = n; t_stepc = c; if (n > t_step_max) t_step_max = n;
    }
    /* the arrow "next page" blinks while the page is full */
    R8(0x8800) = ARROW; R8(0x8801) = (u8)((full && (frame & 16)) ? 0x18 : 0);
    R8(0x8802) = 144; R8(0x8803) = 142; R8(0x8C00) = 2;
    if ((frame & 7) == 0) snum(1, 8, 64, t_vbl_max);
    if ((frame & 7) == 4) snum(6, 112, 64, pages);
    t_vbl = lines(); if (t_vbl > t_vbl_max && t_vbl < 100) t_vbl_max = t_vbl;
}

/* a 5-digit number in sprites (slots slot..slot + 4), palette 1 */
static void snum(u16 slot, u16 sx, u16 sy, u16 v)
{
    u16 d;
    for (d = 5; d; --d) {
        u16 s = (u16)(slot + d - 1);
        R8(0x8800 + s * 4) = (u8)(FONT_BASE - 32 + '0' + v % 10);
        R8(0x8801 + s * 4) = (u8)(0x18 | ((FONT_BASE >> 8) & 1));
        R8(0x8802 + s * 4) = (u8)(sx + (d - 1) * 8);
        R8(0x8803 + s * 4) = (u8)sy;
        R8(0x8C00 + s) = 1;
        v = (u16)(v / 10);
    }
}
