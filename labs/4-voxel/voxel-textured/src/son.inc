/* son.inc - C code shared by the demos (include it AFTER the generated son*.h).
 * Ultralight Z80 player of ../../5-z80/z80-music-player (109 bytes, confirmed on a console):
 * the Z80 replays a stream of PSG writes; the TLCS-900 pushes ONE frame of it per VBlank
 * (music on voices 0-1, then the effect on voice 2 + noise, then 0x00 = end of frame).
 * Z80 addresses seen from the 900: ring 0x7E00, WR 0x7F00, RD 0x7F01, TICK 0x7F02.
 * son_vblank() goes FIRST in the VBlank handler (the Z80's clock before anything else). */
#define Z_RING 0x7E00
#define Z_WR 0x7F00
#define Z_RD 0x7F01
#define Z_TICK 0x7F02

u8 z_wr, z_tick;
u16 mus_pos, mus_len, mus_loop, mus_on, mus_mute, sfx_pos, sfx_on, sfx_prio;
const u8 __far *mus_data;

static void z_put(u8 v)
{
    *(volatile u8 *)(Z_RING + z_wr) = v;
    ++z_wr;
}

/* img/len: Z80 program (Z80_PROG/Z80_LEN = player alone, or a player + coprocessor program). */
static void son_init(const u8 __far *img, u16 len)
{
    u16 i;
    *(volatile u16 *)0xB8 = 0xAAAA;                 /* Z80 in reset */
    for (i = 0; i < 0x1000; ++i) *(volatile u8 *)(0x7000 + i) = 0;
    for (i = 0; i < len; ++i) *(volatile u8 *)(0x7000 + i) = img[i];
    *(volatile u8 *)0xB8 = 0x55;                    /* sound chip on */
    for (i = 0; i < 4; ++i) { *(volatile u8 *)0xA0 = (u8)(0x9F + i * 32); *(volatile u8 *)0xA1 = (u8)(0x9F + i * 32); }
    z_wr = 0;
    z_put(0); z_put(0);                             /* 2 empty frames in advance */
    *(volatile u8 *)Z_WR = z_wr;
    mus_on = 0; sfx_on = 0;
    *(volatile u16 *)0xB8 = 0x5555;                 /* Z80 running */
}

static void son_musique(const u8 __far *d, u16 len, u16 loop)
{
    mus_data = d; mus_len = len; mus_loop = loop; mus_pos = 0; mus_on = 1;
}

static void son_stop(void)
{
    mus_on = 0; mus_mute = 1;
}

/* prio: an effect never cuts a more important one in progress */
static void son_sfx(u16 id, u16 prio)
{
    if (sfx_on && prio < sfx_prio) return;
    sfx_pos = SFX_ST[id]; sfx_on = 1; sfx_prio = prio;
}

static void son_vblank(void)
{
    u8 n;
    *(volatile u8 *)Z_TICK = ++z_tick;              /* the Z80's clock FIRST */
    if ((u8)(*(volatile u8 *)Z_RD - z_wr - 1) < 160) return;   /* ring full enough */
    if (mus_on) {
        n = mus_data[mus_pos];
        ++mus_pos;
        while (n--) z_put(mus_data[mus_pos++]);
        if (mus_pos >= mus_len) mus_pos = mus_loop;
    } else if (mus_mute) {
        mus_mute = 0;
        z_put(0x44); z_put(0x9F); z_put(0xBF); z_put(0x9F); z_put(0xBF);
        z_put(0x04); z_put(0x9F); z_put(0xBF); z_put(0x9F); z_put(0xBF);
    }
    if (sfx_on) {
        n = SFX_DATA[sfx_pos];
        if (n == 255) {
            sfx_on = 0;
            z_put(0x42); z_put(0xDF); z_put(0xFF); z_put(0x02); z_put(0xDF); z_put(0xFF);
        } else {
            ++sfx_pos;
            while (n--) z_put(SFX_DATA[sfx_pos++]);
        }
    }
    z_put(0);
    *(volatile u8 *)Z_WR = z_wr;
}
