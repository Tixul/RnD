/* Z80_CHEMINS - R&D 20/12/2026. The Z80 as a GAMEPLAY coprocessor: it computes
 * again and again the breadth-first map of the maze towards the player, every floor cell
 * holding the DIRECTION to take (1 left, 2 right, 3 up, 4 down, 5 the player's cell), into one
 * of 3 buffers in its RAM, while it plays the music. 32 enemies chase the player along shortest
 * paths, each reading ONE byte per cell crossed. Two modes, 10 s each, in a loop (A: next):
 *   0 IA Z80   the map comes from the Z80 (as often as it can make one);
 *   1 IA TLCS  the SAME map computed by the TLCS-900 in C, one every 4 frames (main loop).
 * Same player path (LFSR at every crossing), same enemies. Text on plane 1, rows 17-18.
 * Sprites: 0 = player, 1..32 = enemies. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#include "image.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define MODE_FRAMES 600
#define NMODES 2
#define FEED_MAX 64
#define NEN 32
#define TLCS_EVERY 4
/* Z80 shared variables, as the TLCS-900 sees them (Z80 address + 0x7000) */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02
#define Z_UND 0x7F03
#define Z_IDLE 0x7F04
#define Z_ENABLE 0x7F06
#define Z_PX 0x7F07
#define Z_PY 0x7F08
#define Z_READY 0x7F09
#define Z_ACK 0x7F0A
#define Z_MAPS 0x7F0B
#define Z_LATE 0x7F0C
#define Z_GOALS 0x7F20

volatile u16 frame, t, mode, want_mode, next_req;
volatile u16 spins, spins_acc, spins_last, free_z80, free_tlcs, underruns, pos;
volatile u16 maps_count, maps_last, maps_z80_s, maps_tlcs_s, z_maps_prev, caught;
volatile u16 shown_buf, shown_gx, shown_gy;       /* the map the enemies used this frame */
volatile u16 px, py, pdir, lfsr;                  /* player: pixels, direction */
volatile u16 t_need, t_ready, t_front, t_gx[2], t_gy[2], t_busy;
volatile u8 wr;
u16 ex[NEN], ey[NEN], edir[NEN], espawn[NEN];
u8 tmap0[NCELLS], tmap1[NCELLS];
u16 queue[NCELLS];

static void __interrupt vblank(void);
static void feed(u16 max);
static void show_text(void);
static void text(u16 cell, const char __far *s);
static void num(u16 cell, u16 v, u16 digits);
static void tlcs_bfs(u8 *d, u16 gx, u16 gy);

#define TMAP(b) ((b) ? tmap1 : tmap0)

void main(void)
{
    u16 i, f0, b, gx, gy;
    u8 keys, previous;
    for (i = 0x4000; i < 0x6100; i += 2) R16(i) = 0;   /* the console does not clear RAM */
    R8(0x6F) = 0x4E;
    R8(0x20) = 0x80; R8(0x73) = 0; R8(0x74) = 0; R8(0x79) = 0; R8(0x7A) = 0;
    R8(0x7C) = 0; R8(0x7D) = 0; R8(0x7E) = 0; R8(0x7F) = 0;
    /* Z80: stop, clear its RAM, load program + maze + buffers, prefill the ring, start. */
    R16(0xB8) = 0xAAAA;
    for (i = 0; i < 0x1000; ++i) R8(0x7000 + i) = 0;
    for (i = 0; i < Z80_IMAGE_LEN; ++i) R8(0x7000 + i) = Z80_IMAGE[i];
    R8(0xB8) = 0x55;
    for (i = 0; i < 4; ++i) { R8(0xA0) = (u8)(0x9F + i * 32); R8(0xA1) = (u8)(0x9F + i * 32); }
    wr = 0; pos = 0;
    feed(255);
    R16(0xB8) = 0x5555;
    /* Video: maze on plane 1 (palette 0), text rows 17-18 (palette 1) */
    for (i = 0; i < 1024; ++i) { R16(0x9000 + i * 2) = 0; R16(0x9800 + i * 2) = 0; }
    for (i = 0; i < 8; ++i) R16(0xA000 + i * 2) = 0;
    for (i = 0; i < 32; ++i) R16(0xA000 + 16 + i * 2) = TILES[i];
    R8(0x6F) = 0x4E;
    for (i = 0; i < sizeof(FONT); ++i) {               /* font, opaque black background */
        u8 v, k;
        v = FONT[i];
        for (k = 0; k < 8; k += 2) if (!((v >> k) & 3)) v = (u8)(v | (2 << k));
        R8(0xA000 + FONT_BASE * 16 + i) = v;
    }
    for (i = 0; i < MH; ++i) {
        u16 c;
        for (c = 0; c < MW; ++c)
            R16(0x9000 + (i * 32 + c) * 2) = WALLS[ROWOFS[i + 1] + c + 1] ? T_WALL : T_FLOOR;
    }
    for (i = 0; i < 256; ++i) R16(0x8200 + i * 2) = 0;
    R16(0x8282) = 0x333; R16(0x8284) = 0x822; R16(0x8286) = 0xC64;   /* plane 1 pal 0: maze */
    R16(0x828A) = 0xFFF; R16(0x828C) = 0x000;                        /* plane 1 pal 1: text */
    R16(0x8202) = 0x0FF;                                             /* sprite pal 0: player */
    R16(0x820A) = 0x22E; R16(0x820C) = 0xFFF; R16(0x820E) = 0x800;   /* sprite pal 1: enemy */
    for (i = 0; i < 64; ++i) { R16(0x8800 + i * 4) = 0; R16(0x8802 + i * 4) = 0; R8(0x8C00 + i) = 0; }
    R8(0x8002) = 0; R8(0x8003) = 0; R8(0x8004) = 160; R8(0x8005) = 152;
    R8(0x8030) = 0; R8(0x8032) = 0; R8(0x8033) = 0; R8(0x8034) = 0; R8(0x8035) = 0;
    R8(0x8020) = 0; R8(0x8021) = 0; R8(0x8012) = 0; R8(0x8118) = 0x80;
    R16(0x83E0) = 0x000;
    /* actors: player at (0,0) going right; enemies spread over the floor (32 spawn cells) */
    px = 0; py = 0; pdir = 2; lfsr = 0xACE1;
    for (i = 0; i < NEN; ++i) {
        espawn[i] = SPAWN[i];
        ex[i] = (u16)((espawn[i] % MAPW - 1) * 8); ey[i] = (u16)((espawn[i] / MAPW - 1) * 8); edir[i] = 0;
        R8(0x8C00 + 1 + i) = 1;
    }
    R8(0x6F86) = (u8)(R8(0x6F86) & 0x9F);
    mode = 0; want_mode = 0;
    tlcs_bfs(tmap0, 0, 0); t_gx[0] = 0; t_gy[0] = 0; t_front = 0;
    R8(Z_PX) = 0; R8(Z_PY) = 0;
    R8(Z_ENABLE) = 1;
    show_text();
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
        keys = R8(0x6F82);
        if ((keys & 0x10) && !(previous & 0x10)) next_req = 1;
        previous = keys;
        if (t_need) {                                  /* IA TLCS: one map into the back buffer */
            t_need = 0; t_busy = 1;
            b = (u16)(t_front ^ 1);
            gx = (u16)((px + 4) >> 3); gy = (u16)((py + 4) >> 3);
            tlcs_bfs(TMAP(b), gx, gy);
            t_gx[b] = gx; t_gy[b] = gy;
            t_ready = 1; t_busy = 0;
            continue;
        }
        f0 = frame;
        while (frame == f0 && !t_need) ++spins;        /* free CPU, counted */
    }
}

/* The same BFS as the Z80 (and generate.bfs): FIFO, neighbours c-1, c+1, c-22, c+22. */
static void tlcs_bfs(u8 *d, u16 gx, u16 gy)
{
    u16 h, tl, c, n;
    for (c = 0; c < NCELLS; ++c) d[c] = WALLS[c];
    c = (u16)(ROWOFS[gy + 1] + gx + 1);
    d[c] = 5; queue[0] = c; h = 0; tl = 1;
    while (h < tl) {
        c = queue[h++];
        n = (u16)(c - 1);    if (!d[n]) { d[n] = 2; queue[tl++] = n; }
        n = (u16)(c + 1);    if (!d[n]) { d[n] = 1; queue[tl++] = n; }
        n = (u16)(c - MAPW); if (!d[n]) { d[n] = 4; queue[tl++] = n; }
        n = (u16)(c + MAPW); if (!d[n]) { d[n] = 3; queue[tl++] = n; }
    }
}

static u16 open_dir(u16 cell, u16 dir)
{
    u16 n;
    n = dir == 1 ? cell - 1 : dir == 2 ? cell + 1 : dir == 3 ? cell - MAPW : cell + MAPW;
    return WALLS[n] == 0;
}

static void step(u16 *x, u16 *y, u16 dir)
{
    if (dir == 1) --*x; else if (dir == 2) ++*x; else if (dir == 3) --*y; else if (dir == 4) ++*y;
}

/* Player: at every cell centre, an LFSR picks among the open directions (no U-turn if avoidable). */
static void move_player(void)
{
    u16 cell, d, n, opts[4], back;
    if (!(px & 7) && !(py & 7)) {
        cell = (u16)(ROWOFS[(py >> 3) + 1] + (px >> 3) + 1);
        back = pdir == 1 ? 2 : pdir == 2 ? 1 : pdir == 3 ? 4 : 3;
        n = 0;
        for (d = 1; d <= 4; ++d) if (d != back && open_dir(cell, d)) opts[n++] = d;
        if (!n) opts[n++] = back;
        lfsr = (u16)((lfsr >> 1) ^ ((lfsr & 1) ? 0xB400 : 0));
        pdir = opts[lfsr % n];
        R8(Z_PX) = (u8)((px >> 3) + (pdir == 2) - (pdir == 1));   /* the cell it goes to */
        R8(Z_PY) = (u8)((py >> 3) + (pdir == 4) - (pdir == 3));
    }
    step((u16 *)&px, (u16 *)&py, pdir);
}

/* Enemies: at every cell centre, ONE byte of the map gives the direction. */
static void move_enemies(const volatile u8 *map)
{
    u16 k, cell, d;
    for (k = 0; k < NEN; ++k) {
        if (!(ex[k] & 7) && !(ey[k] & 7)) {
            cell = (u16)(ROWOFS[(ey[k] >> 3) + 1] + (ex[k] >> 3) + 1);
            d = map[cell];
            if (d == 5) {                               /* caught: back to its spawn cell */
                ++caught;
                ex[k] = (u16)((espawn[k] % MAPW - 1) * 8); ey[k] = (u16)((espawn[k] / MAPW - 1) * 8);
                edir[k] = 0;
                continue;
            }
            edir[k] = d <= 4 ? d : 0;
        }
        if ((frame & 3) != 0) step(&ex[k], &ey[k], edir[k]);   /* 3/4 of the player's speed */
    }
}

static void draw(void)
{
    u16 k;
    R16(0x8800) = (u16)(T_PLAYER | (0x18 << 8)); R16(0x8802) = (u16)(px | (py << 8));
    for (k = 0; k < NEN; ++k) {
        R16(0x8800 + (k + 1) * 4) = (u16)(T_ENEMY | (0x18 << 8));
        R16(0x8802 + (k + 1) * 4) = (u16)(ex[k] | (ey[k] << 8));
    }
}

static void __interrupt vblank(void)
{
    u16 b, z;
    R8(0x6F) = 0x4E;
    ++frame;
    draw();
    R8(Z_TICK) = (u8)frame;                            /* the Z80: one music frame */
    feed(FEED_MAX);
    if (R8(Z_UND)) { R8(Z_UND) = 0; ++underruns; }
    if (want_mode != mode) {
        mode = want_mode;
        R8(Z_ENABLE) = (u8)(mode == 0);
        maps_count = 0; z_maps_prev = R8(Z_MAPS);
        show_text();
    }
    if (mode == 0) {
        b = R8(Z_READY);
        R8(Z_ACK) = (u8)b;                             /* the Z80 will not touch it now */
        shown_buf = b; shown_gx = R8(Z_GOALS + b * 2); shown_gy = R8(Z_GOALS + b * 2 + 1);
        z = R8(Z_MAPS);
        maps_count += (u8)(z - z_maps_prev); z_maps_prev = z;
        move_enemies((const volatile u8 *)(0x7400 + b * 0x200));
    } else {
        if (t_ready) { t_front ^= 1; t_ready = 0; ++maps_count; }
        shown_buf = 3 + t_front; shown_gx = t_gx[t_front]; shown_gy = t_gy[t_front];
        move_enemies(TMAP(t_front));
        if ((frame & (TLCS_EVERY - 1)) == 0 && !t_busy) t_need = 1;
    }
    move_player();
    spins_acc += spins; spins = 0;
    if ((frame & 31) == 0) {
        spins_last = spins_acc; spins_acc = 0;
        if (t > 64) { if (mode == 0) free_z80 = spins_last; else free_tlcs = spins_last; }
    }
    if (t == 300) { maps_last = maps_count; if (mode == 0) maps_z80_s = maps_count; else maps_tlcs_s = maps_count; }
    if (next_req || ++t >= MODE_FRAMES) { next_req = 0; t = 0; want_mode = (u16)(mode == NMODES - 1 ? 0 : mode + 1); }
    if ((frame & 7) == 0) {
        num(17 * 32 + 17, (u16)(maps_count * 60 / (t + 1)), 3);
        num(18 * 32 + 4, spins_last, 5);
        num(18 * 32 + 16, caught, 4);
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
    text(17 * 32, mode == 0 ? "IA Z80  CARTES/S" : "IA TLCS CARTES/S");
    text(18 * 32, "CPU       PRIS");
}

static void text(u16 cell, const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while (*s) {
        c = (u16)(u8)*s++;
        R16(0x9000 + cell * 2) = c == ' ' ? (u16)(FONT_BASE | (1 << 9)) : (u16)((c + FONT_BASE - 32) | (1 << 9));
        ++cell;
    }
}

static void num(u16 cell, u16 v, u16 digits)
{
    u16 d;
    cell += digits;
    for (d = 0; d < digits; ++d) { R16(0x9000 + (--cell) * 2) = (u16)(('0' + v % 10 + FONT_BASE - 32) | (1 << 9)); v /= 10; }
}
