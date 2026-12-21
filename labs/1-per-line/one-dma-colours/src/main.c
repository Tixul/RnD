/* R&D 2026-12-06. Palette recycling, no per-line CPU interrupt.
 * A: static / word DMA / dword DMA. B: stress OAM+tile RAM reads.
 * Fixed RAM: pairs 5000..525F, words 5300..542F, stats 5500..551F.
 * No C runtime: explicitly initialize every global and used VRAM byte.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define PAIRS ((volatile u32 *)0x5000)
#define WORDS ((volatile u16 *)0x5300)
#define STATS ((volatile u16 *)0x5500)
#define MAP1 ((volatile u16 *)0x9000)
#define MAP2 ((volatile u16 *)0x9800)
#define CHARS ((volatile u16 *)0xA000)
extern void arm_word(void);
extern void arm_pair(void);
extern u16 dma_remaining(void);
static volatile u16 frames;
static volatile u8 mode;
static volatile u8 stress;
static void __interrupt vblank(void);

void main(void)
{
    u16 i, y, old_frame;
    u8 keys, previous;
    volatile u16 sink;
    frames = 0; mode = 2; stress = 0; previous = 0; sink = 0;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0;
    R8(0x79) = 0; R8(0x7A) = 0; /* no CPU DMA-completion ISR */
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    R16(0xB8) = 0xAAAA; /* stop Z80, dedicated graphics experiment */
    for (i = 0; i < 16; ++i) STATS[i] = 0;
    R8(0x5520)=0; /* dummy DMA purge byte */
    for (i = 0; i < 4096; ++i) {
        CHARS[i] = 0;
        if ((i & 63) == 0) R8(0x6F) = 0x4E;
    }
    /* tile 1 = solid index 2; tile 2 = solid index 3 (packed 2bpp). */
    for (i = 0; i < 8; ++i) { CHARS[8+i] = 0xAAAA; CHARS[16+i] = 0xFFFF; }
    for (i = 0; i < 1024; ++i) {
        MAP1[i] = ((i & 31) < 10) ? 1 : 2;
        MAP2[i] = 0;
        if ((i & 63) == 0) R8(0x6F) = 0x4E;
    }
    for (i = 0; i < 128; ++i) R16(0x8800 + i*2) = 0;
    for (i = 0; i < 64; ++i) R8(0x8C00+i) = 0;
    for (i = 0; i < 256; ++i) R16(0x8200+i*2) = 0;
    for (y = 0; y < 152; ++y) {
        /* Disjoint 152-colour ramps: blue nibble 0 versus 15. */
        WORDS[y] = y;
        PAIRS[y] = ((u32)(0x0F00 | y) << 16) | (u32)y;
    }
    R8(0x8002)=0; R8(0x8003)=0; R8(0x8004)=160; R8(0x8005)=152;
    R8(0x8030)=0; R8(0x8032)=0; R8(0x8033)=0;
    R8(0x8034)=0; R8(0x8035)=0; R8(0x8012)=0;
    R8(0x8118)=0x80;
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F); /* standard inactivity policy */
    *(volatile u32 *)0x6FCC = (u32)vblank;
    R8(0x24)=0; R8(0x22)=1; R8(0x8000)=0x80;
    __asm(" db 0x06, 0x00"); /* ei 0: BIOS VBlank path stays active */
    old_frame = frames;
    for (;;) {
        if (R8(0x6F85) || (R8(0x6F82) & 0x80)) {
            __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
        }
        if (frames != old_frame) {
            old_frame = frames;
            keys = R8(0x6F82);
            if ((keys & 0x10) && !(previous & 0x10)) {
                if (mode == 2) mode = 0; else ++mode;
            }
            if ((keys & 0x20) && !(previous & 0x20)) stress ^= 1;
            previous = keys;
        }
        if (stress) {
            sink = R16(0x8800); sink = R16(0xA010);
            /* A dedicated stress experiment, not a game-workload benchmark. */
        }
    }
}

static void __interrupt vblank(void)
{
    R8(0x6F)=0x4E;
    R8(0x20)=0x80; R8(0x7C)=0;
    STATS[3]=dma_remaining();
    STATS[0]=++frames; STATS[1]=mode; STATS[2]=stress;
    STATS[4]=(u16)R8(0x8010); /* sample only, not a whole-frame overrun latch */
    /* Initial palette is deterministic even in static mode. */
    R16(0x8284)=0x0000; R16(0x8286)=0x0F00;
    if (mode == 1) arm_word();
    if (mode == 2) arm_pair();
    if (mode) R8(0x20)=0x81;
}
