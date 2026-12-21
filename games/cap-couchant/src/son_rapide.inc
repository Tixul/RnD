/* son_rapide.inc - CAP COUCHANT : son_vblank() de ..\son.inc, MEME comportement octet pour octet,
 * sans appel de fonction par octet (z_put) : l'image de musique et celle du bruitage sont copiees
 * par pointeur. Mesure : 5 lignes (jusqu'a 18 avec un bruitage) -> voir TECHNIQUES.txt. */
static void son_vblank_r(void)
{
    u8 n, w;
    const u8 __far *p;
    *(volatile u8 *)Z_TICK = ++z_tick;              /* horloge du Z80 EN PREMIER */
    if ((u8)(*(volatile u8 *)Z_RD - z_wr - 1) < 160) return;   /* anneau assez plein */
    w = z_wr;
    if (mus_on) {
        p = mus_data + mus_pos;
        n = *p++;
        mus_pos += (u16)n + 1;
        while (n--) { *(volatile u8 *)(Z_RING + w) = *p++; ++w; }
        if (mus_pos >= mus_len) mus_pos = mus_loop;
    } else if (mus_mute) {
        mus_mute = 0;
        z_wr = w;
        z_put(0x44); z_put(0x9F); z_put(0xBF); z_put(0x9F); z_put(0xBF);
        z_put(0x04); z_put(0x9F); z_put(0xBF); z_put(0x9F); z_put(0xBF);
        w = z_wr;
    }
    if (sfx_on) {
        p = SFX_DATA + sfx_pos;
        n = *p;
        if (n == 255) {
            sfx_on = 0;
            z_wr = w;
            z_put(0x42); z_put(0xDF); z_put(0xFF); z_put(0x02); z_put(0xDF); z_put(0xFF);
            w = z_wr;
        } else {
            ++p;
            sfx_pos += (u16)n + 1;
            while (n--) { *(volatile u8 *)(Z_RING + w) = *p++; ++w; }
        }
    }
    *(volatile u8 *)(Z_RING + w) = 0; ++w;
    z_wr = w;
    *(volatile u8 *)Z_WR = w;
}
