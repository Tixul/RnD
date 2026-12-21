/* menu.inc - VOLTIGE: an event from its start to its end, the results, the title (included by main.c). */
static void cell(u16 x, u16 y, u16 v) { R16(0x9800 + ((y << 5) + x) * 2) = v; }
static void load(const u8 __far *p, u16 t, u16 n) { u16 i; for (i = 0; i < n; ++i) R8(0xA000 + t * 16 + i) = p[i]; }
static void pal(u16 at, u16 a, u16 b, u16 c) { R16(at + 2) = a; R16(at + 4) = b; R16(at + 6) = c; }
static void number(u16 x, u16 y, u16 v, u16 n) { u16 k; for (k = n; k; --k) { cell((u16)(x + k - 1), y, (u16)((T_CHIFFRE + v % 10) | 0x200u)); v /= 10; } }
static void text(u16 x, u16 y, const char __far *t, u16 p) { while (*t) { cell(x, y, (u16)((T_POLICE + (u8)*t - 32) | (p << 9))); ++x; ++t; } }
static void nombre(u16 x, u16 y, u16 v, u16 n, u16 p) { u16 k; for (k = n; k; --k) { cell((u16)(x + k - 1), y, (u16)((T_POLICE + 16 + v % 10) | (p << 9))); v /= 10; } }
static void bande(u16 y, u16 n, u16 p) { u16 x; for (; n; --n, ++y) for (x = 0; x < 20; ++x) cell(x, y, (u16)(T_POLICE | (p << 9))); }
static void attends(u16 n) { u16 f; f = frame; while ((u16)(frame - f) < n) ; }
static void vide(void) { u16 k; for (k = 0; k < 64; ++k) R16(0x8800 + k * 4) = 0; for (k = 0; k < 608; ++k) R16(0x9800 + k * 2) = 0; }

static void vue(u16 v)                                          /* the projection: 0 the horizon, 1 looking down */
{
    u16 i; const u8 __far *src;
    plonge = v; hz = v ? HZ2 : HZ1; src = (const u8 __far *)(RANGEES + (v ? 2848UL : 0UL));
    for (i = 0; i < (VUE + 1) * 32; ++i) if ((i & 31) < 30 && (i & 30) != 26 && (i & 30) != 20) R8(ROWS + i) = src[i];
    R8(KER + ((const u16 __far *)vox_hm)[1]) = (u8)(v ? 0x2C : 0x2D); cam_done = -1; ciel = (u16)(ile * 240 + v * 120);
}

static void prepare(u16 n, u16 m)                               /* event m on island n ; the screen is black */
{
    u16 k; const u16 __far *p; s16 g;
    static const u8 __far GENRE[] = {0, 2, 1, 0};
    ile = n; mode = m; hmap = n ? 0x240000UL : 0x210000UL; R8(KER + *(const u16 __far *)vox_hm) = (u8)(n ? 0x24 : 0x21); R8(KER + ((const u16 __far *)vox_hm)[8]) = (u8)(n ? 0x25 : 0x22); R8(KER + ((const u16 __far *)vox_hm)[9]) = (u8)(n ? 0x26 : 0x23); R8(KER + ((const u16 __far *)vox_hm)[2]) = R8(KER + ((const u16 __far *)vox_hm)[3]) = R8(KER + ((const u16 __far *)vox_hm)[5]) = R8(KER + ((const u16 __far *)vox_hm)[6]) = (u8)(n ? 0x0D : 0x0C);
    vue(m == PARA);
    for (k = 0; k < 64; ++k) R16(0x8280 + k * 2) = PALS[(u16)(n * 64 + k)];
    for (k = 0; k < 80; ++k) { ptop[k] = VUE; }
    load(MINI + n * 144, T_MINI, 144); load(NUAGE, T_NUAGE, 64); load(CHIFFRES, T_CHIFFRE, sizeof(CHIFFRES)); type_obj = GENRE[m]; load(DIVERS + type_obj * 16, T_ICONE, 16);
    load(DECOTUILE, 22, 112); load(DECOTUILE + 112, 35, 16); load(DECOTUILE + 128, 511, 16); load(DECOTUILE + 144, 496, 64); if (n) pal(0x8220, 0x324, 0x769, 0xBAD); else pal(0x8220, 0x444, 0x889, 0xCCD); for (k = 0; k < 32; ++k) R16(0x8240 + k * 2) = DECOPAL[(u16)(n * 32 + k)];
    for (k = 0x6900; k < 0x69C0; k += 2) R16(k) = 0;
    R32(0x69A4) = (u32)INV; R32(0x69A8) = DECOR + 0x1800UL; R32(0x69B4) = hmap;
    if (m == AVION) pal(0x8200, 0x214, 0x23E, 0xFFF); else if (m == DELTA) pal(0x8200, 0x522, 0xE63, 0x3DF); else if (m == JET) pal(0x8200, 0x433, 0xDCC, 0x19F); else pal(0x8200, 0x523, 0x63E, 0x6EF);
    if (type_obj == 0) { pal(0x8210, 0x136, 0x0AE, 0x9FF); pal(0x8230, 0x247, 0x29C, 0x8CD); pal(0x8318, 0x136, 0x0AE, 0x9FF); }
    else if (type_obj == 1) { pal(0x8210, 0x317, 0x22F, 0x5EF); pal(0x8230, 0x317, 0x22F, 0x5EF); pal(0x8318, 0x317, 0x22F, 0x5EF); }
    else { pal(0x8210, 0x953, 0xDB8, 0xFFF); pal(0x8230, 0x953, 0xDB8, 0xFFF); pal(0x8318, 0x953, 0xDB8, 0xFFF); }
    if (n) pal(0x8310, 0x943, 0x387, 0x8BF); else pal(0x8310, 0xC73, 0x4A5, 0x8AC);       /* the little map */
    p = DEPART + (u16)((n * 4 + m) * 29); pu = p[0] << 8; pv = p[1] << 8; ph = (s16)(p[2] << 8); ang = p[3] << 8; nobj = reste = p[4]; p += 5;
    for (k = 0; k < 8; ++k) { pris[k] = 0; vus[k] = 0; ou[k] = p[0] << 8; ov[k] = p[1] << 8; oh[k] = (s16)p[2]; p += 3; }
    suivant = 0; prises = 0; temps = 0; phase = 0; attente = 0; eclat = 0; ouvert = 0; dur = 0; bosse = 0; turn = 0; vz = 0; vu = 0; vv = 0; tick = 0; idle = 0; monte = 0; chaud = 0;
    alt_dep = alt_max = (u16)(ph >> 8); spd = m == AVION ? 220 : m == DELTA ? 170 : 0; if (m == DELTA) reste = 1; if (m == JET) ph += 256;
    cu = (u16)(pu - (u16)(SIN[CAP] * DEVANT)); cv = (u16)(pv + (u16)(SIN[(u8)(CAP + 64)] * DEVANT)); cam = (s16)((ph >> 8) + (plonge ? 40 : 22)); g = (s16)(ground(cu, cv) + 6); if (cam < g) cam = g; if (cam > 128) cam = 128;
    for (k = 0; k < NSPR; ++k) { oam[k << 1] = 0; opal[k] = (u8)(k < 12 ? 0 : 2); }
    but = 255; objet_vu = 0xFFFF; image_vue = 0xFFFF; hud = 1; { u16 q; for (q = 0; q < 10; ++q) chif[q] = T_CHIFFRE | 0x200u; }
}

static void bords(u16 set)                                      /* one more column on each side, mirrored: the land slides up to 7 pixels */
{
    volatile u16 *a; u16 k; a = (volatile u16 *)(set ? 0x9400 : 0x9000);
    for (k = 11; k; --k) { a[31] = a[0] ^ 0x8000u; a[20] = a[19] ^ 0x8000u; a += 32; }
}

static void image(u16 set)                                      /* draws, then asks for the flip */
{
    heure = now_line();
    draw(set); bords(set); sprites(); made_u = cu; made_v = cv; made_a = (u16)((ang + 128) & 0xFF00); made_t = ang; made_w = houle; made_h = (u16)cam; ready = 1;
}

static void eteint(void)                                        /* the console's POWER button */
{
    if (R8(0x6F85) || (R8(0x6F82) & 0x80)) { __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1"); }
}

static void vol(u16 n, u16 m)                                   /* one event, from the start to the last image */
{
    u16 r, c, i, t0, t1;
    static const u8 __far NX[] = {1, 8, 13, 19, 24, 28}, NY[] = {1, 3, 0, 2, 1, 3};
    while (ready) ;
    en_vol = 0; noir = 1; attends(2); vide(); R8(0x8030) = 0; prepare(n, m);
    if (m != PARA) for (i = 0; i < 6; ++i) for (c = 0; c < 4; ++c) for (r = 0; r < 2; ++r) cell((u16)((NX[i] + c) & 31), (u16)(NY[i] + r), (u16)((T_NUAGE + r * 2 + (c < 2 ? c : 3 - c)) | (c < 2 ? 0u : 0x8000u)));
    for (r = 0; r < 3; ++r) for (c = 0; c < 3; ++c) cell((u16)(16 + c), (u16)(15 + r), (u16)((T_MINI + r * 3 + c) | 0x400u));
    cell(1, 15, T_ICONE | 0x600u); cell(1, 17, T_FLECHE | 0x200u); if (m == DELTA) { cell(7, 17, (T_CHIFFRE + 10) | 0x200u); number(8, 17, BUT_ALT, 3); }
    image((u16)(front ^ 1)); while (ready) ;
    vrai = ang; glisse = 0; noir = 0; en_vol = 1; kt = 5; cost = 520; suite = 80; R16(0x6584) = 230;
    for (;;) {
        eteint();
        if (ready) continue;
        if (phase >= 3) break;
        t0 = now_line(); fly((u8)(R8(0x6F82) & 0x7F)); if (phase == 9) break;
        t1 = now_line(); heure = t0; draw((u16)(front ^ 1)); suite = (u16)(now_line() - t0); t1 = (u16)(now_line() - t1); if (t1 > kernel_max) kernel_max = t1;
        bords((u16)(front ^ 1)); tard = (u16)(now_line() - t0) > 466; sprites(); made_u = cu; made_v = cv; made_a = (u16)((ang + 128) & 0xFF00); made_t = ang; made_w = houle; made_h = (u16)cam;
        cost = (u16)(now_line() - t0); suite = cost - suite; if (cost > cost_max) cost_max = cost;
        ready = 1;
    }
}

static void fond(void)                                          /* the last landscape stays, in tile set A ; the letters replace set B */
{
    while (ready) ;
    en_vol = 0; R8(0x8032) = 0;
    if (front) { image(0); while (ready) ; }
    vide(); load(POLICE, T_POLICE, sizeof(POLICE)); load(LOGO, T_LOGO, sizeof(LOGO));
    R8(0x8030) = 0x80; noir = 0;
}

static u8 avant;
static u8 touche(void) { u8 k, n; k = (u8)(R8(0x6F82) & 0x7F); n = (u8)(k & ~avant); avant = k; eteint(); return n; }

static const char __far *nom(u16 m) { return m == 0 ? "AVION" : m == 1 ? "DELTAPLANE" : m == 2 ? "JETPACK" : "PARACHUTE"; }

static u16 resultat(void)                                       /* 1 = a key ended the demonstration */
{
    u16 k, n; u8 q;
    fond(); bande(1, 13, 5); text(4, 2, demo ? "DEMONSTRATION" : "RESULTAT", 6); text(4, 3, nom(mode), 5);
    text(1, 5, mode == JET ? "BALLONS" : mode == DELTA ? "ALTITUDE" : "ANNEAUX", 5);
    if (mode == DELTA) nombre(10, 5, alt_max, 3, 5); else { nombre(10, 5, prises, 1, 5); text(11, 5, "/", 5); nombre(12, 5, nobj, 1, 5); }
    nombre(17, 5, pts_obj, 2, 6);
    text(1, 7, "ECART", 5); nombre(11, 7, pose, 2, 5); nombre(17, 7, pts_pose, 2, 6); if (dur) text(1, 8, "POSE TROP RUDE", 7);
    text(1, 9, "TEMPS", 5); nombre(10, 9, temps, 3, 5); nombre(17, 9, pts_temps, 2, 6);
    text(1, 11, "TOTAL", 5); nombre(16, 11, total, 3, 6);
    text(1, 13, total >= 90 ? "MAGNIFIQUE" : total >= 60 ? "EPREUVE REUSSIE" : "IL FAUT 60 POINTS", total >= 60 ? 6 : 7);
    if (!demo) { n = 0; for (k = 0; k < 4; ++k) if (record[ile * 4 + k] >= 60) ++n; if (n == 4) { bande(15, 3, 5); text(1, 16, "BREVET DE PILOTE", 6); } }
    touche(); attends(20); touche();
    for (k = 0;; ++k) { q = touche(); if (demo) { if (q) return 1; if (k > 240) return 0; } else if (q & 0x30) return 0; attends(1); }
}

static u16 titre(u16 sel)                                       /* -> the event chosen ; 100 = demonstration */
{
    u16 k, t, r, i; u8 q;
    fond();
    for (k = 0; k < 60; ++k) cell((u16)(k % 20), (u16)(k / 20), (u16)((T_LOGO + k) | 0x1000u));
    bande(4, 1, 5); text(0, 4, "LES BREVETS DU CIEL", 5); touche(); t = 0; r = 1;
    for (;;) {
        if (r) {
            r = 0; bande(6, 7, 5); text(0, 6, ile ? "ILE 2 : SOIR ET VENT" : "ILE 1 : LE MATIN", 6);
            for (k = 0; k < 4; ++k) { i = record[ile * 4 + k]; text(2, (u16)(8 + k), nom(k), k == sel ? 6 : 5); if (k == sel) text(0, (u16)(8 + k), "*", 6); nombre(16, (u16)(8 + k), i, 3, i >= 60 ? 6 : 5); }
            bande(14, 4, 5);
            if (sel == AVION) { text(0, 14, "PASSE LES ANNEAUX", 5); text(0, 15, "PUIS LA PISTE", 5); text(0, 16, "A GAZ - B FREIN", 5); }
            else if (sel == DELTA) { text(0, 14, "MONTE A 72 PAR LES", 5); text(0, 15, "VENTS PUIS LA CIBLE", 5); text(0, 16, "HAUT PIQUE B FREIN", 5); }
            else if (sel == JET) { text(0, 14, "CREVE LES BALLONS", 5); text(0, 15, "PUIS LA CIBLE", 5); text(0, 16, "A MONTER B FLOTTER", 5); }
            else { text(0, 14, "ANNEAUX EN CHUTE", 5); text(0, 15, "PUIS LA CIBLE", 5); text(0, 16, "A OUVRIR B FREINER", 5); }
        }
        q = touche(); if (q) t = 0; else if (++t > 420) return 100;
        if (q & K_HAUT) { sel = (u16)((sel + 3) & 3); r = 1; } if (q & K_BAS) { sel = (u16)((sel + 1) & 3); r = 1; }
        if (q & 12) { ile ^= 1; r = 1; }
        if (q & 0x30) return sel;
        attends(1);
    }
}
