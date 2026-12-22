/* jeu.inc - VOLTIGE: the sprites and the flight (included by main.c). */
#define HIDE(k) oam[(u16)(k) << 1] = 0

static void but_courant(u16 *u, u16 *v, s16 *h)                 /* where to go now */
{
    const u16 __far *s;
    if (phase == 0 && but < nobj) { *u = ou[but]; *v = ov[but]; *h = oh[but]; return; }
    s = SITES + (u16)(ile * 6 + (mode == AVION ? 0 : 3)); *u = s[0] << 8; *v = s[1] << 8; *h = (s16)s[2];
}

#pragma section code f_ramc
/* the objects of the event: runs in RAM, the ROM is too slow when five balloons are in sight */
static void objets(void)
{
    u16 k, i, t, d; s16 x, y;
    taille = 0; i = (tick & 7) >= nobj;                                          /* i: one more test of sight allowed in this image */
    for (k = 0; k < 6; ++k) {
        HIDE(O_LOIN + k);
        if (k >= nobj || pris[k] || phase > 1 || phase) continue;
        PLACE(ou[k], ov[k]); if (!SCREEN(oh[k])) { vus[k] = 0; continue; }
        if (k != (tick & 7) && !vus[k]) { if (!i) continue; i = 0; vus[k] = 4; }
        if (!tard && (k == (tick & 7) || vus[k] == 4)) vus[k] = (u8)(1 + hidden(ou[k], ov[k], (s16)(oh[k] + 2)));
        if (vus[k] != 1) continue;
        t = TAILLE[(u16)rz >> 2];
        if (k == but && t) { taille = t; ex = sx; ey = sy; } else if (sy < 108) put(O_LOIN + k, sx - 4, sy - 4, rz < 640 ? T_ICONE : T_POINT, k == but ? 2 : 6);
    }
    if (taille) {                                               /* x and y wrap by themselves outside of the screen */
        u16 *o; u32 *q; q = (u32 *)(opal + O_OBJET); q[0] = q[1] = q[2] = q[3] = 0x02020202UL;    /* the scenery may have used them */
        o = oam + (O_OBJET << 1); t = (T_OBJET | FRONT); y = (s16)(ey - 16);
        for (i = 0; i < 4; ++i, y += 8) {
            d = (u16)(y << 8); if (y >= 106) { for (k = 0; k < 4; ++k) { *o = 0; o += 2; ++t; } continue; }
            for (x = (s16)(ex - 16), k = 0; k < 4; ++k, x += 8) { *o++ = t++; *o++ = (u16)((x & 255) | d); }
        }
    }
}

#pragma section code f_code
static void paysage(void)                                       /* the scenery takes the sprites that are left */
{
    R32(0x6988) = DECOR + 0x1000UL + (u16)((((u16)(u8)(CAP + 4) >> 3) << 6) | ((cu >> 11) & 1) << 4 | ((cv >> 11) & 1) << 5);
    R32(0x698C) = DECOR + (u16)(ile << 11); R32(0x6990) = (u32)(oam + O_DECOR * 2); R32(0x69AC) = (u32)(opal + O_DECOR);
    R8(0x6994) = taille ? 9 : 25; R8(0x6995) = tard ? 1 : 2; if (++revoir > 14) revoir = 1; R8(0x6996) = (u8)revoir;
    R8(0x6998) = (u8)((cu >> 12) - 8); R8(0x6999) = (u8)((cv >> 12) - 8);
    decor();
}

static void boussole(void)
{
    u16 k, i, t, u, v; s16 h;
    /* which way to go ; a mark over the landing place */
    but_courant(&u, &v, &h); PLACE(u, v); HIDE(O_REPERE);
    if (phase == 1 && SCREEN(h + 6)) put(O_REPERE, sx - 4, (s16)(sy - 8 - ((tick >> 2) & 1)), T_FLECHE | 0x4000u, 3);
    if (phase < 2 && mode != PARA) {
        i = absw(rx) > absw(rz) * 2 ? 2 : absw(rz) > absw(rx) * 2 ? 0 : 1; t = (u16)(T_FLECHE + i); if (rx < 0) t |= 0x8000u; if (rz < 0 && i != 2) t |= 0x4000u;
        put(O_FLECHE, 76, 4, t, 3);
    } else HIDE(O_FLECHE);
    if (ile && mode != AVION && mode != JET) {                  /* the wind blows east: its arrow, seen from here */
        i = (u16)((u8)(80 - CAP) >> 5); k = (tick >> 1) & 3;    /* eighths of a turn, 0 = ahead */
        t = (u16)(T_FLECHE + ((i & 3) == 0 ? 0 : (i & 3) == 2 ? 2 : 1)); if (i > 4) t |= 0x8000u; if (i > 2 && i < 6) t |= 0x4000u;
        put(O_VENT, (s16)(90 + (i == 0 || i == 4 ? 0 : i < 4 ? (s16)k : -(s16)k)), (s16)(119 + (i == 2 || i == 6 ? 0 : i > 2 && i < 6 ? (s16)k : -(s16)k)), t, 7);
    } else if (mode != JET) HIDE(O_VENT);                        /* the walk: that sprite is the adventurer's */
}

static void tableau(void)
{
    u16 k, t;
    /* the little map: objects, landing place, us (not in the walk: its sprites are the adventurer's) */
    if (mode != JET) {
        k = (tick >> 1) & 7;                                    /* one point of the map per image: they do not move */
        if (k < nobj && !pris[k] && (k != but || (tick & 16))) put(O_CARTE + 1 + k, (s16)(124 + ((u16)((ou[k] >> 8) * 3) >> 5)), (s16)(116 + ((u16)((ov[k] >> 8) * 3) >> 5)), T_POINT, 2); else HIDE(O_CARTE + 1 + k);
        k = (u16)(ile * 6 + (mode == AVION ? 0 : 3)); if (phase == 0 || (tick & 4)) put(O_CARTE + 9, (s16)(124 + ((u16)(SITES[k] * 3) >> 5)), (s16)(116 + ((u16)(SITES[k + 1] * 3) >> 5)), T_POINT, 5); else HIDE(O_CARTE + 9);
        if (tick & 2) put(O_CARTE, (s16)(124 + ((u16)((pu >> 8) * 3) >> 5)), (s16)(116 + ((u16)((pv >> 8) * 3) >> 5)), T_POINT, 3); else HIDE(O_CARTE);
    }
    if ((tick & 3) == 0) {                                      /* one figure of the panel in turn: height, speed, seconds */
        t = tick >> 2; k = t % 3; t = k == 0 ? (u16)(ph >> 8) : k == 1 ? spd >> 1 : temps; k *= 3;
        chif[k + 2] = (u16)((T_CHIFFRE + t % 10) | 0x200u); t /= 10; chif[k + 1] = (u16)((T_CHIFFRE + t % 10) | 0x200u); chif[k] = (u16)((T_CHIFFRE + t / 10) | 0x200u); chif[9] = (u16)((T_CHIFFRE + reste) | 0x200u);
    }
}

static void sprites(void)
{
    u16 k, i, t, d, best; s16 x, y, h, b;
    /* the player, 4 x 3 */
    b = turn > 150 ? 4 : turn > 50 ? 3 : turn < -150 ? 0 : turn < -50 ? 1 : 2;
    if (mode == AVION) image_j = b; else if (mode == DELTA) image_j = 5 + b;
    else if (mode == JET) image_j = !au_sol ? 3 : spd ? (u16)(2 + ((tick >> 1) & 3)) : (u16)((tick >> 3) & 1);      /* idle 0-1, walk 2-5 */
    else image_j = ouvert ? (u16)(18 + (b < 2 ? 0 : b > 2 ? 2 : 1)) : (u16)(16 + ((tick >> 2) & 1));
    y = (s16)(hz + (((cam - (ph >> 8)) * 37) >> 4) - (mode == JET ? 26 : 14));      /* the walk: feet on row 26 */ x = 64; if (y > 90) y = 90;
    if (mode == AVION || mode == DELTA) y += SIN[(tick * 6) & 255] >> 7;
    if (bosse & 2) { for (k = 0; k < 12; ++k) HIDE(k); for (k = 21; k < 32; ++k) HIDE(k); }
    else if (mode == JET) {                                    /* the adventurer: layer A in 0..11, B and C in 21..31 */
        const u8 __far *j; u16 *o; j = JSPR + image_j * 69;
        for (i = 0; i < 23; ++i, j += 3) {
            k = i < 12 ? i : i + 9; o = oam + (k << 1);
            if (j[0] == 255) { o[0] = 0; continue; }
            o[0] = (u16)((T_JOUEUR + j[0]) | FRONT); o[1] = (u16)(((68 + j[1]) & 255) | ((u16)((y + (j[2] & 63)) & 255) << 8)); opal[k] = (u8)(j[2] < 64 ? 0 : j[2] < 128 ? 5 : 7);
        }
    }
    else { u16 *o; o = oam; t = T_JOUEUR | FRONT; for (i = 0; i < 3; ++i, y += 8) for (k = 64; k < 96; k += 8) { *o++ = t++; *o++ = (u16)(k | (y << 8)); } }
    /* its shadow */
    h = (s16)ground(pu, pv); y = (s16)(hz + (((cam - h) * 37) >> 4) - (mode == JET ? 4 : 2));
    if (y < 109 && h && phase < 3) { put(O_OMBRE, 72, y, T_OMBRE, 1); put(O_OMBRE + 1, 80, y, T_OMBRE | 0x8000u, 1); } else { HIDE(O_OMBRE); HIDE(O_OMBRE + 1); }
    /* the next object is drawn big, the others small */
    if (mode == JET || mode == DELTA) {
        if (!(tick & 3) || but >= nobj || pris[but]) for (best = 0xFFFF, but = 255, k = 0; k < nobj; ++k) if (!pris[k]) { d = (u16)(absw((s16)(ou[k] - pu)) >> 1) + (u16)(absw((s16)(ov[k] - pv)) >> 1); if (d < best) { best = d; but = k; } }
    } else but = suivant < nobj ? suivant : 255;
    R16(0x6980) = SIN[CAP]; R16(0x6982) = SIN[(u8)(CAP + 64)]; R16(0x6984) = (u16)cam; R16(0x6986) = (u16)hz;
    objets(); paysage();
    if (eclat || eclat_vu) for (eclat_vu = eclat, k = 0; k < 6; ++k) if (eclat) { i = (u16)(k * 43 + 9); d = (u16)(18 - eclat); put(O_ECLAT + k, (s16)(76 + ((SIN[i & 255] * (s16)d) >> 7)), (s16)(74 - ((SIN[(i + 64) & 255] * (s16)d) >> 7)), T_POINT, (u8)(2 + (k & 1))); } else HIDE(O_ECLAT + k);
    if (eclat) --eclat;
    if ((tick & 1) || phase == 1) boussole();                   /* the panel: one half per image, and what does not move can wait for the next one */
    if (!(tick & 1) && !tard) tableau();
}

#pragma section code f_code
/* ---------------------------------------------------------------- the flight */
static void gagne(u16 k) { pris[k] = 1; if (reste) --reste; eclat = 18; hud = 1; cost += 65; suite += 60; son_sfx(SFX_BALLON, 2); }

static s16 devant(u8 a)                                       /* the land 14 to 28 texels ahead, in direction a */
{
    s16 s, c, g, h; s = SIN[a]; c = SIN[(u8)(a + 64)];
    g = (s16)ground((u16)(pu + (u16)(s * 14)), (u16)(pv - (u16)(c * 14))); h = (s16)ground((u16)(pu + (u16)(s * 28)), (u16)(pv - (u16)(c * 28)));
    return g > h ? g : h;
}

static u16 made_p, made_q, coince, virage;
static u8 pilote(void)                                          /* the machine plays */
{
    u16 u, v, d, su, sv; s16 h, a, z, x; u8 k;
    but_courant(&u, &v, &h); a = ph >> 8; k = 0;
    R16(0x6980) = SIN[CAP]; R16(0x6982) = SIN[(u8)(CAP + 64)]; R16(0x6500) = pu; R16(0x6502) = pv; PLACE(u, v); z = rz; x = rx; d = (u16)(absw(z) + absw(x));
    if (mode == PARA) {
        if (x > 5) k |= K_D; else if (x < -5) k |= K_G;
        if (z > 5) k |= K_HAUT; else if (z < -5) k |= K_BAS;
        if (phase && !ouvert && a < 34) k |= K_A;
        return k;
    }
    if (mode == JET) {                                          /* the walk: turn to it, walk, jump what is in the way */
        if (z <= 0 || absw(x) > (z >> 2)) k |= x > 0 ? K_D : K_G;
        if (z > 0 && absw(x) < z) k |= K_HAUT;
        su = (u16)(pu + (u16)(SIN[CAP] * 3)); sv = (u16)(pv - (u16)(SIN[(u8)(CAP + 64)] * 3));
        if ((s16)ground(su, sv) > a + MARCHE && (tick & 1)) k |= K_A;
        if (spd && pu == made_p && pv == made_q && ++coince > 12) { coince = 0; virage = 30; }
        made_p = pu; made_q = pv; if (virage) { --virage; k = (u8)(K_D | K_HAUT | ((tick & 7) ? 0 : K_A)); }
        return k;
    }
    if (mode == DELTA && phase == 0 && chaud && d < 130) return (u8)(K_G | K_BAS);              /* round and round in the warm air */
    if (z <= 0 || absw(x) > z >> 3) { if (z > 0 || d > 200 || mode != AVION) k |= (mode == DELTA && z < 0 && absw(x) < 120 ? turn >= 0 : x > 0) ? K_D : K_G; }
    if (mode == AVION) {
        if (phase) { h += (s16)(d >> 5); if (d < 300) { k |= K_B; h -= 3; } if (d > 700) h = 27; } else k |= K_A;
        if (h > a + 1) k |= K_HAUT; else if (h < a - 1) k |= K_BAS;
    } else if (mode == DELTA) {
        if (phase) {                                            /* arrive high, lose height going away, then straight in */
            a -= h;                                             /* d: eighths of a texel ; `ouvert` = too high, flying away */
            if (a > (s16)((d >> 4) + (d >> 6)) + 2) ouvert = 1; else if (a < (s16)(d >> 4)) ouvert = 0;
            if (ouvert) k = (u8)(K_B | (absw(x) > 8 || z > 0 ? (x > 0 ? K_G : K_D) : 0));
            else if (z <= 0 || absw(x) > z) k |= K_BAS;         /* a tight turn, without sinking */
            else if (a > (s16)((d >> 5) + (d >> 6))) k |= K_B;
            a += h; if (d > 240 && devant((u8)(ang >> 8)) > a - 6)      /* a hill: turn to the lower side */
                k = (u8)(K_BAS | (devant((u8)((ang >> 8) + 40)) < devant((u8)((ang >> 8) - 40)) ? K_D : K_G));
        }
    } else {
        if (phase == 0) { if (a < h - 1 || (vz < -70 && a < h + 6)) k |= K_A; }
        else if (d < 40 ? vz < -100 : a < h + 6 + (s16)(d >> 4) || (vz < -60 && a < h + 18)) k |= K_A;
        if (z > 0 && absw(x) < z && d > 24) { if (d > 120 || spd < 60) k |= K_HAUT; else if (spd > 90) k |= K_BAS; } else if (spd > 30) k |= K_BAS;
    }
    return k;
}

/* the contact with the land: 1 = the flight is over */
static u16 contact(u16 g)
{
    u16 u, v; const u16 __far *s; s = SITES + (u16)(ile * 6); u = pu >> 8; v = pv >> 8;
    if (mode == AVION) {
        if ((u8)(u - s[0] + 5) < 11 && (u8)(v - s[1] + 26) < 53) { dur = vz < -230; return 1; }
        ph = (s16)((g + 2) << 8); vz = 200; bosse = 24; if (spd > 160) spd -= 60; son_sfx(SFX_SOL, 2); return 0;
    }
    if (mode == JET) {
        u = (u16)(absw((s16)(pu - (s[3] << 8))) >> 8) + (u16)(absw((s16)(pv - (s[4] << 8))) >> 8);
        if (phase && u < 14) { dur = vz < -230; return 1; }
        if (vz < -520) { bosse = 24; son_sfx(SFX_SOL, 2); }       /* a fall from high */
        ph = (s16)(g << 8); vz = 0; au_sol = 1; vu -= vu >> 2; vv -= vv >> 2; return 0;
    }
    dur = mode == PARA ? vz < -110 : vz < -170; return 1;
}

static void note(void)                                          /* the points */
{
    u16 d, k; const u16 __far *s; s16 x, y;
    s = SITES + (u16)(ile * 6 + (mode == AVION ? 0 : 3));
    x = absw((s16)(pu - (s[0] << 8))) >> 8; y = absw((s16)(pv - (s[1] << 8))) >> 8;
    if (mode == AVION) d = (u16)(x * 3); else d = (u16)(x > y ? x + (y >> 1) : y + (x >> 1));
    pose = d > 99 ? 99 : d; pts_pose = d < 2 ? 30 : d < 15 ? 30 - d * 2 : 0; if (dur) pts_pose >>= 1;
    if (mode == DELTA) { x = (s16)(alt_max - alt_dep); y = (s16)(BUT_ALT - alt_dep); pts_obj = x >= y ? 50 : (u16)(x * 50) / (u16)y; }
    else pts_obj = (u16)(prises * 50) / nobj;
    d = mode == AVION ? 25 : mode == DELTA ? 70 : mode == JET ? 45 : 16;       /* seconds given */
    pts_temps = temps <= d ? 20 : temps < d + 40 ? 20 - ((temps - d) >> 1) : 0; if (pts_obj + pts_pose < 20) pts_temps = 0;
    total = pts_obj + pts_pose + pts_temps; k = (u16)(ile * 4 + mode); if (!demo && total > record[k]) record[k] = total;
}

static void fly(u8 keys)
{
    s16 want, s, c, g, h, k, v; u16 d;
    if (keys & 0x3F) idle = 0; else ++idle;
    if (demo) { if (keys & 0x3F) { phase = 9; return; } keys = pilote(); }
    ++tick; if (bosse) --bosse; s = SIN[ang >> 8]; c = SIN[((ang >> 8) + 64) & 255];
    if (phase >= 2) keys = 0;
    want = (keys & K_G) ? -210 : (keys & K_D) ? 210 : 0; monte = 0;
    if (mode == AVION) {
        if (phase == 2) { if (spd > 12) spd -= 6; else spd = 0; want = 0; vz = 0; }
        else {
            if (keys & K_A) { if (spd < 330) spd += 5; } else if (keys & K_B) { if (spd > 130) spd -= 5; } else if (spd < 220) spd += 2; else if (spd > 224) spd -= 2;
            v = (keys & K_HAUT) ? 190 : (keys & K_BAS) ? -200 : 0; if (v > 0 && spd < 150) v = 0;
            if (absw((s16)(vz - v)) < 24) vz = v; else if (vz < v) vz += 24; else vz -= 24;
        }
    } else if (mode == DELTA) {
        if (keys & (K_BAS | K_B)) want += want >> 2; v = -34; d = 170;
        if (keys & K_HAUT) { v = -150; d = 270; } else if (keys & K_B) { v = -112; d = 110; } else if (keys & K_BAS) { v = -22; d = 125; }
        chaud = 0; if (phase == 0) for (k = 0; k < (s16)nobj; ++k) if (absw((s16)(ou[k] - pu)) < 4000 && absw((s16)(ov[k] - pv)) < 4000) chaud = 1;
        if (chaud && ph < 25600) v += 150;
        if (spd < d) spd += 4; else if (spd > d + 4) spd -= 4;
        if (vz < v) vz += 8; else if (vz > v + 8) vz -= 8;
        if (phase == 2) { spd = 0; vz = 0; }
    } else if (mode == JET) {                                   /* VOXEL_HORIZON: the walk */
        want = (keys & K_G) ? -WTURN : (keys & K_D) ? WTURN : 0;
        v = (keys & K_HAUT) ? WSPD : (keys & K_BAS) ? -(WSPD / 2) : 0;
        vu = (s16)(mul(s, v) >> 8); vv = (s16)-(s16)(mul(c, v) >> 8);
        if ((keys & K_A) && au_sol) { vz = SAUT; au_sol = 0; son_sfx(SFX_SOL, 1); }
        vz -= GRAV; if (vz < -700) vz = -700;
        if (phase == 2) { vu = 0; vv = 0; vz = 0; }
        spd = (u16)(absw(vu) + absw(vv));
    } else {
        k = ouvert ? 120 : 150;
        v = (keys & K_G) ? (s16)-k : (keys & K_D) ? k : 0; if (vu < v) vu += 12; else if (vu > v) vu -= 12;
        v = (keys & K_HAUT) ? (s16)-k : (keys & K_BAS) ? k : 0; if (vv < v) vv += 12; else if (vv > v) vv -= 12;
        if (!ouvert && ((keys & K_A) || (ph >> 8) < (s16)ground(pu, pv) + 20)) { ouvert = 1; son_sfx(SFX_SOL, 2); }
        v = ouvert ? ((keys & K_B) ? -52 : -78) : -88; if (vz < v) vz += 6; else if (vz > v) vz -= 6;
        turn = (s16)(vu << 1); want = turn; if (phase == 2) { vu = 0; vv = 0; vz = 0; }
    }
    if (mode == JET) turn = want;
    else if (turn < want) { turn += 21; if (turn > want) turn = want; } else if (turn > want) { turn -= 21; if (turn < want) turn = want; }
    if (mode != PARA && phase < 2) ang = (u16)(ang + turn + (turn >> 1));
    if (mode < JET) { vu = (s16)(mul(s, (s16)spd) >> 8); vv = (s16)-(s16)(mul(c, (s16)spd) >> 8); }
    if (mode == JET) {                                          /* no sea, no wall higher than a step (or than the jump) */
        h = (s16)(ph >> 8) + (au_sol ? MARCHE : 0);
        g = (s16)ground((u16)(pu + (u16)vu), (u16)(pv + (u16)vv)); if (g && g <= h) { pu += (u16)vu; pv += (u16)vv; }
        else { g = (s16)ground((u16)(pu + (u16)vu), pv); if (g && g <= h) pu += (u16)vu; else { g = (s16)ground(pu, (u16)(pv + (u16)vv)); if (g && g <= h) pv += (u16)vv; } }
    } else { pu += (u16)vu; pv += (u16)vv; }
    if (ile && mode != AVION && mode != JET && phase < 2) pu += 14;            /* the second island: a west wind */
    ph += vz; if (mode != PARA && ph > 26000) { ph = 26000; if (vz > 0) vz = 0; }
    g = (s16)ground(pu, pv);
    if (mode == JET && au_sol && vz <= 0 && ph - (s16)(g << 8) <= (s16)(MARCHE << 8)) ph = (s16)(g << 8);     /* walking down: stays on the ground */
    if (mode == JET) au_sol = ph <= (s16)(g << 8);
    if (phase < 2 && ph <= (s16)((g + 1) << 8) && contact((u16)g)) { note(); cost += 65; phase = 2; attente = 50; vz = 0; bosse = dur ? 20 : 0; son_sfx(dur ? SFX_SOL : SFX_GAGNE, 3); }
    if (phase == 2) ph = (s16)((g + 1) << 8);
    g = ph >> 8; if ((s16)alt_max < g) alt_max = (u16)g;
    /* objects */
    if (phase == 0) {
        d = mode == JET ? 1400 : 1500;
        if (mode != DELTA) for (k = 0; k < (s16)nobj; ++k) if (!pris[k] && (mode == JET || k == (s16)suivant)) {
            if (absw((s16)(ou[k] - pu)) < (s16)d && absw((s16)(ov[k] - pv)) < (s16)d && absw((s16)(oh[k] - g - 2)) < 11) { gagne((u16)k); ++suivant; ++prises; }
            else if (mode == PARA && g < oh[k] - 5) { pris[k] = 1; ++suivant; if (reste) --reste; hud = 1; }        /* missed */
        }
        if (mode == DELTA && g >= BUT_ALT) { reste = 0; eclat = 18; hud = 1; cost += 65; suite += 60; son_sfx(SFX_GAGNE, 2); }
        if (reste == 0) phase = 1;
    }
    if (phase < 2 && ++attente >= 20) { attente = 0; if (temps < 999) ++temps; hud = 1; }
    if (phase == 2 && --attente == 0) phase = 3;
    /* the camera: behind and above */
    s = SIN[CAP]; c = SIN[(u8)(CAP + 64)];
    if (phase < 2) houle += (u16)(s16)((mul(vu, s) - mul(vv, c)) >> 8);
    houle += 12;                                                /* and the swell comes to us */
    cu = (u16)(pu - (u16)(s * DEVANT)); cv = (u16)(pv + (u16)(c * DEVANT));
    v = (s16)(g + (plonge ? 40 : mode == JET ? CAMH : 22)); h = (s16)(ground(cu, cv) + 6); if (v < h) v = h; if (v > 128) v = 128;
    if (cam > v + 3) cam -= 3; else if (cam < v - 3) cam += 3; else cam = v;
    if (cam < h) cam = h;
}
