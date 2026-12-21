/* LA VERRIERE : la fuite devant l'aube (inclus par main.c, avant spr/draw).
 * Le moteur de lumiere retourne : la couleur HORS fenetre est l'or de l'aube, la fenetre est l'ombre qui reste.
 * 8 couloirs de 2 cases, du bas vers le haut, un pas de 48 px ; pairs vers la droite, impairs vers la gauche.
 * L'aube remplit le couloir fc comme un liquide : tout ce qui est dessous est brule, tout ce qui est dessus est a
 * l'ombre, et dans le couloir (mur du dessus compris, 48 lignes) un bord en biais avance. Une plage par ligne. */
#define F_LONG ((s16)224)                /* longueur utile d'un couloir, de x = 16 a 240 */
#define F_TOUR ((s16)30)                 /* temps d'arret au tournant, en pixels de parcours */
#define S_PORTE(l, c) (MT_F[cases[((l) << 4) + (c)]] & 2)
#define F_NC ((s16)8)
#define F_BIAIS ((s16)24)                /* avance du bas du bord sur le haut */
#define F_CHAUD ((u16)30)                /* exposition par image, en plein soleil (en plus de EXPO_PLUS) */

s16 fs16, fs;                            /* parcours de l'aube : 1/16 px (relatif au couloir) et px */
s16 fc, f_ecart;                         /* couloir de l'aube ; avance de Nour en px de parcours */
u16 f_brule, f_porte, f_px, f_py, f_attente;

static s16 f_couloir(s16 y)              /* couloir de Nour : 0 en bas ; mur du dessus compris */
{
    s16 c;
    c = (s16)(((s16)(haut << 4) - 17 - y) / 48);
    return c < 0 ? 0 : c >= F_NC ? (s16)(F_NC - 1) : c;
}

static s16 f_haut(s16 c) { return (s16)((s16)(haut << 4) - 16 - 48 * (c + 1)); }   /* 1re ligne du couloir c (son mur) */

/* bord de l'aube dans son couloir, a la ligne l (0..47) */
static s16 f_bord(s16 l)
{
    s16 e;
    e = (s16)(fs + ((l * F_BIAIS) / 48) - 12);
    return (s16)((fc & 1) ? 240 - e : 16 + e);
}

static u8 e_t[3], e_y[3];                /* 3 etincelles : age et ligne, tires au hasard */
static u16 e_h;
static void fuite_debut(void)
{
    e_t[0] = e_t[1] = e_t[2] = 0; e_y[0] = e_y[1] = e_y[2] = 0; e_h = 7;
    fc = 0; fs = -70; fs16 = (s16)(-70 * (s16)16); f_brule = 0; f_porte = 0; f_ecart = 100; f_attente = 0; lamp_on = 0;
}

static void f_ouvre(u16 k)               /* les deux battants du couloir */
{
    put4(f_px, f_py, E_PORTE + k * 4); put4(f_px, (u16)(f_py + 1), E_PORTE + k * 4);
}

static void fuite(void)
{
    s16 c, x, b, l, v;
    u16 cx, cy;
    /* ---- l'aube avance ; elle colle un peu si on la distance, attend un peu si elle nous tient */
    c = f_couloir(hy);
    x = (s16)((c & 1) ? 240 - hx : hx - 16);
    f_ecart = (s16)((c - fc) * (F_LONG + F_TOUR) + x - fs);
    v = repit ? 6 : f_brule ? 9 : f_ecart > 190 ? 23 : f_ecart > 110 ? 18 : 15;      /* facile et normal : un cran plus lent */
    if (NAD.difficulte > 1 && !repit) ++v;
    fs16 = (s16)(fs16 + v);
    fs = (s16)(fs16 >> 4);
    if (fs > F_LONG + F_TOUR && fc < F_NC - 1) { ++fc; fs16 = 0; fs = 0; }
    /* ---- Nour est-elle au soleil ? meme bord que celui affiche, a la ligne de ses pieds */
    b = f_haut(fc);
    l = (s16)(hy + 4 - b);
    if (l >= 48) f_brule = 1;
    else if (l < 0) f_brule = 0;
    else { b = f_bord(l); f_brule = (u16)((fc & 1) ? hx > b : hx < b); }
    if (f_brule && !held) bruit(SFX_VU, 4);
    held = f_brule;
    if (!sfx_on && f_ecart < 170 && (f_ecart < 90 || (frame & 128))) bruit(SFX_AUBE, 0);   /* grondement : de plus en plus continu quand elle approche */
    if (held && !repit) expo += F_CHAUD;
    /* ---- portes : A devant */
    near_obj = 0;
    if (f_porte) {
        ++f_porte;
        if (f_porte == 8) {
            f_ouvre(2);
            col[(f_py << 4) + f_px] = 0; col[((f_py + 1) << 4) + f_px] = 0;
            f_porte = 0;
        }
    } else {
        cx = (u16)(hx >> 4); cy = (u16)(hy >> 4);
        cx = (u16)((c & 1) ? cx - 1 : cx + 1);
        l = (s16)(f_haut(c) / 16 + 1);                 /* rangee haute du couloir */
        if (cx < 16 && cy < haut && S_PORTE(l, cx) && col[(l << 4) + cx]) {
            near_obj = 1;
            if (press & K_A) {
                a_lock = 1; f_porte = 1; f_px = cx; f_py = (u16)l; f_ouvre(1); bruit(SFX_PORTE, 5);
            }
        }
    }
    if ((u16)(hx >> 4) == (u16)P_SOR_X && (u16)(hy >> 4) == (u16)P_SOR_Y) { state = ST_EXIT; st_t = 0; held = 0; }
}

static void fuite_camera(void)
{
    s16 c;
    c = f_couloir(hy);
    camera((s16)(hx + ((c & 1) ? -26 : 26)), (s16)(f_haut(c) + 22), 4);
}

static void fuite_sprites(void)          /* etincelles irregulieres qui montent le long du bord, cote ombre */
{
    s16 y, x, k;
    if (state != ST_PLAY) return;
    for (k = 0; k < 48; k += 8) {        /* lisere clair, une tuile en biais toutes les 8 lignes */
        x = f_bord(k);
        if (fc & 1) spr(F_BORD, (s16)(x - cam_x - 8), (s16)(f_haut(fc) + k - cam_y), 1);
        else spr(F_BORD, (s16)(x - cam_x), (s16)(f_haut(fc) + k - cam_y), 0);
    }
    for (k = 0; k < 3; ++k) {
        if (e_t[k] == 0) {
            e_h = (u16)(e_h * 25 + 13849 + frame);
            if ((e_h & 0x700) == 0) { e_t[k] = (u8)(18 + ((e_h >> 11) & 15)); e_y[k] = (u8)(14 + (e_h & 31)); }
            continue;
        }
        --e_t[k];
        if ((e_t[k] & 1) && e_y[k]) --e_y[k];
        y = (s16)e_y[k];
        x = f_bord(y);
        x = (s16)((fc & 1) ? x - 4 - (e_t[k] >> 3) : x + 4 + (e_t[k] >> 3));
        spr((u16)(F_ETIN0 + (e_t[k] > 20 ? 2 : e_t[k] > 9 ? 1 : 0)), (s16)(x - cam_x - 4), (s16)(f_haut(fc) + y - cam_y - 4), 0);
    }
}

static void f_plein(s16 y0, s16 y1, u16 ouvert)
{
    if (y0 < 0) y0 = 0;
    if (y1 > HUD_LINE) y1 = HUD_LINE;
    if (y1 <= y0) return;
    lt_dst(y0, (s16)(y1 - y0)); LT_CX = ouvert ? 0xA000 : 0; lt_fill();
}

static void f_ligne(s16 y0, s16 n, s16 x0, s16 pente, u16 d)
{
    s32 x;
    x = (s32)x0 << 16;
    if (y0 < 0) { x += (s32)pente * 512 * -y0; n = (s16)(n + y0); y0 = 0; }
    if (y0 + n > HUD_LINE) n = (s16)(HUD_LINE - y0);
    if (n <= 0) return;
    LT_X = (u32)x; LT_DX = (u32)((s32)pente * 512); lt_dst(y0, n);
    if (d) lt_liner(); else lt_linel();
}

static void fuite_lumiere(s16 nx, s16 ny)
{
    s16 a, x, p, t;
    ext0[win_back] = 0; ext1[win_back] = 0;
    out_out = 0x37D;
    /* entree k de la DMA = ligne k - 1 ; la ligne 8 + a est le haut du couloir de l'aube */
    fond = flash ? AUBE_FLASH : AUBE + ((frame >> 3) & 7) * AUBE_N + AUBE_OFF - (HUD_H + 1) - (s16)(f_haut(fc) - cam_y);
    out_pal = 0;                                       /* l'ombre reste froide : elle est l'abri */
    if (state == ST_EXIT || state == ST_DYING || (state == ST_OPEN && st_t < 8)) {
        out_out = NOIR; fond = AUBE_NOIR;              /* tout se ferme, au noir */
        f_plein(0, HUD_LINE, 0);
        if (state != ST_OPEN && st_t < 40) lt_table(nx, (s16)(ny - GLOW), (s16)(2 * GLOW + 1), HALO_20);
        lt_etendue(0, HUD_LINE);
        return;
    }
    a = (s16)(f_haut(fc) - cam_y);
    f_plein(0, a, 1);
    f_plein((s16)(a + 48), HUD_LINE, 0);
    x = (s16)(f_bord(0) - cam_x);
    p = (s16)((fc & 1) ? -64 : 64);                    /* 1/2 px par ligne, en 1/128 */
    t = (s16)(ny + 4 - a);                             /* ligne des pieds dans le couloir de l'aube */
    if (fc & 1) f_ligne(a, 48, 0, 0, 0); else f_ligne(a, 48, x, p, 0);
    lr = 9; lhalo = HALO_9;                        /* rond a la taille de Nour : le bleu ne doit pas dire << abri >> dans la lumiere */
    if (f_brule && t < 48 + 4 + 9 && !(fc & 1)) arc(nx, (s16)(ny - 9), 19, 0, 0);      /* l'ombre s'accroche a Nour */
    if (fc & 1) f_ligne(a, 48, x, p, 1); else f_ligne(a, 48, 160, 0, 1);
    if (f_brule && t < 48 + 4 + 9 && (fc & 1)) arc(nx, (s16)(ny - 9), 19, 0, 1);
    if (f_brule && t >= 48 - 9) {                     /* sous le couloir : seulement son halo */
        t = (s16)(a + 48 > ny - 9 ? a + 48 : ny - 9);
        lt_table(nx, t, (s16)(ny + 10 - t), HALO_9 + (t - ny + 9) * 2);
    }
    lt_etendue(0, HUD_LINE);
}
