"""SILLAGE (repris de GALERIE) - generateur de tables (src/tables.h) + JUMEAUX Python des deux calculs.
SILLAGE : la galerie devient un CANYON a ciel ouvert (couleurs : haze_table), sprites du jeu de tir,
16 palettes de sprites, tables des pieces des acteurs (ACT_P), poses du vaisseau dans build/pre.bin.


Base : lab raster-polygons (console OK le 21/12/2026). Deux usages du MEME moteur
(plans de couleur unie + defilement par ligne par micro-DMA, aucun pixel dessine) :

  GENRE 0 - OBJET (ecran titre) : le cube plein et ombre du labo, silhouette = FENETRE par ligne
            (canal 1 -> 0x8002). Limite decouverte : la fenetre coupe AUSSI les sprites, donc sur
            les lignes de l'objet aucun sprite n'est visible hors de sa silhouette.
  GENRE 1 - LIEU (le jeu) : on est DEDANS : une galerie de mine rectangulaire vue de l'interieur.
            Chaque ligne = mur gauche | plafond ou sol (ou fond noir) | mur droit : 2 bords
            seulement, donnes par les deux plans. La fenetre reste PLEINE -> sprites libres
            partout. Le canal 1 est libre : il ecrit la couleur du milieu A CHAQUE LIGNE
            (0x8304) = traverses du sol / poutres du plafond qui defilent + brouillard.
"""
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
import importlib.util as _ilu                    # noqa: E402
_sp = _ilu.spec_from_file_location('acteurs', HERE / 'acteurs.py')
ACT = _ilu.module_from_spec(_sp); _sp.loader.exec_module(ACT)
SIN = [round(256 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
F = 100                      # focale (pixels)
D = 200                      # distance camera du cube titre
RECIP = [0] * 512
for z in range(64, 401):
    RECIP[z] = round(F * 16384 / z)                     # cube : sx = cx + (x * RECIP[z]) >> 14
INV = [0] + [min(32767, round(32768 / d)) for d in range(1, 160)]
R12 = [0] * 1280                                        # sprites : sx = vx + (dx * R12[z]) >> 12
for z in range(16, 1280):
    R12[z] = round(F * 4096 / z)
HUD = 136                    # lignes 136..151 : texte dans le plan 2 (rangees 26-27)

# ---------------------------------------------------------------- GENRE 0 : le cube du titre
CX0, CY0 = 80, 82
PATHX = [round(CX0 + 16 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
PATHY = [round(CY0 + 4 * math.sin(4 * math.pi * i / 256)) for i in range(256)]
S = 40
CUBE_V = [(-S, -S, -S), (S, -S, -S), (S, S, -S), (-S, S, -S),
          (-S, -S, S), (S, -S, S), (S, S, S), (-S, S, S)]
# un cristal de la mine : faces dans les bleus / violets / cyan (r, g, b 0..15)
CUBE_F = [((0, 3, 2, 1), (4, 10, 15)), ((4, 5, 6, 7), (9, 5, 15)), ((0, 1, 5, 4), (6, 15, 15)),
          ((3, 7, 6, 2), (3, 7, 13)), ((0, 4, 7, 3), (12, 8, 15)), ((1, 2, 6, 5), (8, 14, 15))]
LX, LY, LZ = -0.45, -0.65, -0.62
LI = (round(LX * 64), round(LY * 64), round(LZ * 64))
NSLOT = 5
R2BLANK = 25
DS, DW = 0, 1                # entree de la ligne y : defilement y+DS, canal 1 (fenetre/palette) y+DW
TITLE_TOP = 24               # le cube reste sous la ligne 24 : le titre en sprites au-dessus


def rot(v, a, b):
    x, y, z = v
    ca, sa, cb, sb = SIN[(a + 64) & 255], SIN[a & 255], SIN[(b + 64) & 255], SIN[b & 255]
    x1 = (x * ca - z * sa) >> 8
    z1 = (x * sa + z * ca) >> 8
    y2 = (y * cb - z1 * sb) >> 8
    z2 = (y * sb + z1 * cb) >> 8
    return x1, y2, z2


def normals(V, Fc):
    out = []
    for f, _ in Fc:
        u = [V[i] for i in f]
        a = [u[1][k] - u[0][k] for k in range(3)]
        b = [u[2][k] - u[0][k] for k in range(3)]
        n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        m = math.sqrt(sum(c * c for c in n))
        n = [c / m for c in n]
        ctr = [sum(v[k] for v in u) / 4 for k in range(3)]
        if sum(ctr[k] * n[k] for k in range(3)) < 0:
            n = [-c for c in n]
        out.append(tuple(round(c * 64) for c in n))
    return out


NORM = normals(CUBE_V, CUBE_F)


def cube_bounds(f):
    """lignes occupees par le cube a l'image f (memes calculs que xform_run)."""
    a, b = f & 255, (f + (f >> 1)) & 255
    cy = PATHY[f & 255]
    ys = []
    for v in CUBE_V:
        x, y, z = rot(v, a, b)
        assert 64 <= z + D <= 400
        ys.append(cy + ((y * RECIP[z + D] + 8192) >> 14))
    return min(ys), max(ys)


# ---------------------------------------------------------------- GENRE 1 : la galerie
TW, TH = 120, 80             # demi-largeur, demi-hauteur de la galerie (unites monde)
ZF = 1200                    # le fond noir (portee de la lampe)
FZ = round(256 * F / ZF)     # 21 : projection du fond en 8.8
PXMAX, PYMAX = 104, 60       # la camera reste dans la galerie
ROW_HUD = 26                 # plan 2 rangees 26-27 = texte du bas
ROW_BLANK1 = 31              # plan 1 rangee 31 = vide (lignes du texte, les deux genres)
EB = 24                      # noyau : bord biaise, indice de table = e + EB (0..207)
ELO, EHI = -12, 172          # au-dela, le bord est constant (0 ou 160) : sous-intervalles
NQ, NPH, NDY = 31, 16, 137   # couleurs : |Y| = 20 + 4q, phase = (camz >> 3) & 15, dy 0..136
BLK = 2 * NDY                # par (q, phase) : sol (dy croissant) puis plafond (dy decroissant)
COLT_ADDR = 0x210000         # le bloc de couleurs en ROM (build/colt.bin)
PRE_ADDR = 0x253000          # acteurs 3D pre-calcules (build/pre.bin, acteurs.prerendu)
TITLE_ADDR = 0x28D000        # ecran titre : le vaisseau qui tourne (build/titre.bin, acteurs.title_blob)
FARW = NQ * NPH * BLK        # puis 152 mots couleur du fond, puis 152 mots blancs (eclair)
WHITEW = FARW + 152


def col(r, g, b):
    return (min(15, max(0, round(r)))) | (min(15, max(0, round(g))) << 4) | (min(15, max(0, round(b))) << 8)


def fog_table(c0, c1):
    """16 niveaux (0 = noir .. 15 = pleine lumiere) x 2 bandes (traverse / roche)."""
    out = []
    for c in (c0, c1):
        for lvl in range(16):
            k = (lvl / 15) ** 1.3
            out.append(col(c[0] * k, c[1] * k, c[2] * k))
    return out


# SILLAGE : la galerie devient un CANYON a ciel ouvert. Le "plafond" = le CIEL (degrade : bleu
# profond en haut, voile clair vers l'horizon), le sol = sable a bandes qui se fond dans la brume,
# le "fond" = la brume de l'horizon, les murs = falaises.
HAZE = (14, 11, 9)


def haze_table(c0, c1, cfar):
    """comme fog_table, mais le lointain tend vers la brume (cfar) au lieu du noir"""
    out = []
    for c in (c0, c1):
        for lvl in range(16):
            k = (lvl / 15) ** 1.2
            out.append(col(*(cfar[j] + (c[j] - cfar[j]) * k for j in range(3))))
    return out


CEIL = haze_table((2, 5, 12), (2, 5, 12), HAZE)   # ciel : une seule teinte (pas de bandes)
FLOOR = haze_table((13, 9, 5), (10, 6, 3), HAZE)  # sable : bandes claires / sombres
FARCOL = col(*HAZE)
WALLL = col(8, 4, 3)                             # falaises : gauche dans l'ombre,
WALLR = col(12, 7, 4)                            # droite eclairee


def variant(e):
    """coupure de la rangee (64, 128 ou 192 du plan) : toujours valable (voir TECHNIQUES)."""
    return 0 if e <= 64 else 1 if e <= 128 else 2


def qy(a):
    return min(NQ - 1, max(0, (a - 20 + 2) >> 2))


def mid(yabs, dy, ph, tab):
    """couleur du milieu a la distance dy du point de fuite (|Y| quantifie, phase des bandes)."""
    z = (F * yabs * INV[dy]) >> 15
    lvl = max(0, 15 - ((z * 13) >> 10))
    st = (((z + ph * 8) & 0xFFFF) >> 6) & 1
    if z > 640:
        st = 1
    return tab[st * 16 + lvl]


def colt():
    out = []
    for q in range(NQ):
        y = 20 + 4 * q
        for ph in range(NPH):
            out += [mid(y, dy, ph, FLOOR) if dy else FARCOL for dy in range(NDY)]
            out += [mid(y, 136 - i, ph, CEIL) if i < 136 else FARCOL for i in range(NDY)]
    out += [FARCOL] * 152 + [0xFFF] * 152
    return out


def edge_tables():
    sxt, v8t = [], []
    for i in range(208):
        c = min(160, max(0, i - EB))
        v = variant(c)
        sxt.append(((v + 1) * 64 - c) & 255)
        v8t.append(8 * v)
    return sxt, v8t


def tunnel(vx, vy, px, py, camz, flash):
    """JUMEAU de tunnel() (main.c) : (table de defilement 608 o, table couleur 304 o = 152 mots)."""
    XL, XR, YT, YB = -TW - px, TW - px, -TH - py, TH - py

    def slope(X, Y):                 # dx par ligne en 8.8 : x = vx + (y - vy) * X / Y
        t = (X * INV[abs(Y)]) >> 7
        return -t if Y < 0 else t
    sTL, sTR, sBL, sBR = slope(XL, YT), slope(XR, YT), slope(XL, YB), slope(XR, YB)
    fxl, fxr = vx + ((XL * FZ) >> 8), vx + ((XR * FZ) >> 8)
    yft, yfb = vy + ((YT * FZ) >> 8), vy + ((YB * FZ) >> 8)
    base = (vx << 8) + 128
    eTL, eTR, eBL, eBR = base - vy * sTL, base - vy * sTR, base - vy * sBL, base - vy * sBR
    sc = bytearray(608)
    pl = bytearray(304)
    ph = (camz >> 3) & 15
    yc, yf = 20 + 4 * qy(-YT), 20 + 4 * qy(YB)
    for y in range(HUD):
        if y < yft:
            e2, e1 = eTL >> 8, eTR >> 8
            c = mid(yc, vy - y, ph, CEIL)
        elif y < yfb:
            e2, e1, c = fxl, fxr, FARCOL
        else:
            e2, e1 = eBL >> 8, eBR >> 8
            c = mid(yf, y - vy, ph, FLOOR)
        e2 = min(160, max(0, e2))
        e1 = min(160, max(0, e1))
        v2, v1 = variant(e2), variant(e1)
        sc[4 * y:4 * y + 4] = bytes((((v1 + 1) * 64 - e1) & 255, (8 * v1 + 4 - y) & 255,
                                     ((v2 + 1) * 64 - e2) & 255, (8 * v2 + 4 - y) & 255))
        if flash:
            c = 0xFFF
        o = 2 * (y + DW)
        pl[o:o + 2] = bytes((c & 255, c >> 8))
        eTL += sTL; eTR += sTR; eBL += sBL; eBR += sBR
    pl[0:2] = pl[2:4]
    return bytes(sc), bytes(pl)


def tunnel_ecran(sc, pl):
    """Ce que l'ecran doit montrer (lignes 0..HUD-1) d'apres des tables : couleur par pixel."""
    img = np.zeros((HUD, 160), np.int64)
    for y in range(HUD):
        s1x, s1y, s2x, s2y = sc[4 * y:4 * y + 4]
        e1 = 64 * (((s1y + y - 4) & 255) // 8 + 1) - s1x
        e2 = 64 * (((s2y + y - 4) & 255) // 8 + 1) - s2x
        o = 2 * (y + DW)
        c = pl[o] | pl[o + 1] << 8
        img[y, :e2] = WALLL
        img[y, e2:e1] = c
        img[y, e1:] = WALLR
    return img


# ---------------------------------------------------------------- graphismes (sprites)
def font_glyphs():
    txt = (HERE / 'src/font.h').read_text()
    vals = [int(v) for v in txt[txt.index('{') + 1:txt.index('}')].replace('\n', '').split(',') if v.strip()]
    glyph = {}
    for c in range(len(vals) // 16):
        g = np.zeros((8, 8), int)
        for r in range(8):
            w = vals[c * 16 + 2 * r] | vals[c * 16 + 2 * r + 1] << 8
            for i in range(8):
                g[r, i] = (w >> (14 - 2 * i)) & 3
        glyph[chr(32 + c)] = g
    return glyph


def enc(tile):
    """8x8 indices 0..3 -> 16 octets NGPC (pixel i dans les bits 15-2i du mot de la rangee)."""
    out = []
    for r in range(8):
        w = 0
        for i in range(8):
            w |= int(tile[r, i]) << (14 - 2 * i)
        out += [w & 255, w >> 8]
    return out


def cut(img):
    """image n*8 x n*8 -> liste de tuiles (rangee par rangee)."""
    n = img.shape[0] // 8
    return [img[r * 8:r * 8 + 8, c * 8:c * 8 + 8] for r in range(n) for c in range(n)]


def rock(size, d):
    """rocher : disque bossele, eclaire en haut a gauche (1 sombre, 2 moyen, 3 clair)."""
    n = ((size + 7) // 8) * 8
    img = np.zeros((n, n), int)
    c = (n - 1) / 2
    for y in range(n):
        for x in range(n):
            dx, dy = (x - c) / (d / 2), (y - c) / (d / 2)
            ang = math.atan2(dy, dx)
            rr = 1 + 0.12 * math.sin(3 * ang + 1) + 0.08 * math.sin(5 * ang)
            r = math.hypot(dx, dy)
            if r <= rr:
                l = -dx * 0.55 - dy * 0.7 + 0.35 * (1 - r)
                img[y, x] = 3 if l > 0.35 else 2 if l > -0.25 else 1
    return img


def gem(size, d):
    """gemme : losange taille, facette claire, contour sombre."""
    n = ((size + 7) // 8) * 8
    img = np.zeros((n, n), int)
    c = (n - 1) / 2
    h = d / 2
    for y in range(n):
        for x in range(n):
            dx, dy = abs(x - c) / (h * 0.8), abs(y - c) / h
            if dx + dy <= 1:
                edge = dx + dy > 1 - 1.6 / h
                top = (y - c) < -h * 0.25
                img[y, x] = 1 if edge else (3 if top or (x - c) < -h * 0.2 else 2)
    if d <= 3:
        img[:] = 0
        img[int(c) - 1:int(c) + 1, int(c) - 1:int(c) + 1] = 3
    return img


def spark():
    img = np.zeros((8, 8), int)
    for i in range(8):
        img[i, i] = img[i, 7 - i] = 2
    img[3:5, 3:5] = 3
    return img


# tuiles : 0 vide, 1..3 pleines (plans) ; 4.. sprites ; police a 448
T_TITLE = 4                  # SILLAGE en lettres doubles : 6 lettres differentes x 4 tuiles
TITLE_LETTERS = 'SILAGE'
T_SPARK = T_TITLE + 4 * len(TITLE_LETTERS)
T_LASER = T_SPARK + 1        # tirs du joueur : 3 tailles (pres, moyen, loin)
T_EBALL = T_LASER + 3        # tirs ennemis : 3 tailles
T_BOOM = T_EBALL + 3         # explosion : 3 images
NTILES = T_BOOM + 3
T_SHIP = 256                 # vaisseau : 12 tuiles par tampon (256..291), copiees de la ROM


def laser(k):
    img = np.zeros((8, 8), int)
    h = (6, 4, 2)[k]
    for y in range(4 - h // 2, 4 + h // 2):
        img[y, 3:5] = 3 if k == 2 else 2
        if k < 2:
            img[y, 3] = 3
    if k == 0:
        img[1:7, 2] = img[1:7, 5] = 2
    return img


def eball(k):
    img = np.zeros((8, 8), int)
    r = (3.6, 2.6, 1.6)[k]
    for y in range(8):
        for x in range(8):
            d = ((x - 3.5) ** 2 + (y - 3.5) ** 2) ** 0.5
            if d < r:
                img[y, x] = 3 if d < r * 0.45 else 1
    return img


def boom(k):
    img = np.zeros((8, 8), int)
    r = (2.0, 3.4, 4.2)[k]
    rng = np.random.default_rng(7 + k)
    for y in range(8):
        for x in range(8):
            d = ((x - 3.5) ** 2 + (y - 3.5) ** 2) ** 0.5
            if d < r:
                img[y, x] = 3 if d < r * (0.6 - 0.2 * k) else 2 if rng.random() < 0.8 - 0.2 * k else 0
    return img


def tiles():
    out = [None] * NTILES
    gl = font_glyphs()
    for i, ch in enumerate(TITLE_LETTERS):
        g = gl[ch]
        big = np.zeros((16, 16), int)
        for r in range(8):
            for c in range(8):
                if g[r, c]:
                    big[2 * r + 1:2 * r + 3, 2 * c + 2:2 * c + 4] = 3
        # ombre portee (couleur 1) en bas a droite
        sh = np.zeros_like(big)
        sh[1:, 1:] = (big[:-1, :-1] == 3)
        big = np.where(big == 3, 3, np.where(sh == 1, 1, 0))
        big[1:16:2] = np.where(big[1:16:2] == 3, 2, big[1:16:2])      # lignes paires plus sombres
        for k, t in enumerate(cut(big)):
            out[T_TITLE + 4 * i + k] = t
    out[T_SPARK] = spark()
    for k in range(3):
        out[T_LASER + k] = laser(k)
        out[T_EBALL + k] = eball(k)
        out[T_BOOM + k] = boom(k)
    return out


SPR_PAL = {
    0: (col(15, 12, 3), col(15, 15, 9), col(15, 15, 15)),      # titre (1 ombre, 2, 3)
    1: (col(2, 1, 1), col(4, 3, 2), col(6, 5, 4)),             # rocher loin
    2: (col(4, 3, 2), col(8, 6, 4), col(11, 9, 7)),            # rocher moyen
    3: (col(5, 4, 3), col(10, 8, 5), col(15, 13, 10)),         # rocher pres
    4: (col(0, 2, 3), col(1, 5, 7), col(3, 8, 10)),            # gemme loin
    5: (col(0, 4, 6), col(2, 10, 12), col(8, 14, 15)),         # gemme moyenne
    6: (col(0, 5, 9), col(3, 13, 15), col(13, 15, 15)),        # gemme pres
    7: (col(15, 8, 2), col(15, 12, 4), col(15, 15, 12)),       # etincelle, explosion
    8: (col(1, 2, 6), col(15, 8, 2), col(15, 15, 15)),         # vaisseau du joueur
    9: (col(2, 1, 4), col(5, 2, 8), col(8, 5, 11)),            # chasseur loin
    10: (col(3, 1, 6), col(7, 3, 11), col(11, 7, 14)),         # chasseur moyen
    11: (col(3, 1, 6), col(9, 4, 13), col(13, 9, 15)),         # chasseur pres
    12: (col(3, 3, 4), col(1, 6, 3), col(4, 10, 6)),           # mine loin
    13: (col(4, 4, 5), col(2, 10, 4), col(8, 14, 9)),          # mine pres
    14: (col(15, 2, 2), col(15, 13, 3), col(15, 15, 13)),      # tirs (ennemi : rouge ; joueur : jaune)
    15: (col(2, 9, 15), col(6, 13, 15), col(14, 15, 15)),      # tir du joueur (bleu glace)
}
SPR_PAL[0] = (col(3, 2, 1), col(13, 9, 2), col(15, 14, 6))


def write_headers():
    out = ['/* genere par convert.py - ne pas editer */']

    def arr(name, typ, vals, per=16):
        out.append(f'const {typ} {name}[{len(vals)}] = {{')
        for i in range(0, len(vals), per):
            out.append('  ' + ','.join(str(v) for v in vals[i:i + per]) + ',')
        out.append('};')
    arr('SIN', 'short', SIN)
    mv, mf, mn, idx, pt = ACT.tables()                # acteurs 3D (acteurs.py)
    arr('ACT_V', 'signed char', mv)
    arr('ACT_F', 'unsigned char', mf)
    arr('ACT_N', 'signed char', mn)
    arr('ACT_I', 'unsigned char', idx)
    arr('ACT_P', 'signed char', pt)
    pre, pofs = ACT.prerendu(SIN)
    arr('PRE_OFS', 'unsigned long', pofs)
    ship = ACT.ship_blob()
    ship_ofs = (len(pre) + 255) & ~255
    (HERE / 'build').mkdir(exist_ok=True)
    blob = pre + bytes(ship_ofs - len(pre)) + ship
    tmpb = HERE / 'build/pre.tmp'
    tmpb.write_bytes(blob)
    tmpb.replace(HERE / 'build/pre.bin')
    assert PRE_ADDR + len(blob) <= TITLE_ADDR
    tb = ACT.title_blob()                              # ecran titre : le vaisseau qui tourne
    assert TITLE_ADDR - 0x200000 + len(tb) <= 0xF0000  # pas dans les 64 Kio du haut (BIOS)
    tmpb = HERE / 'build/titre.tmp'
    tmpb.write_bytes(tb)
    tmpb.replace(HERE / 'build/titre.bin')
    sky = []
    for r in range(17):                                # 14 bandes de ciel (bleu nuit -> brume), 3 de sable
        if r < 14:
            k = (r / 13) ** 1.4
            sky.append(col(*(c0 + (c1 - c0) * k for c0, c1 in zip((1, 2, 7), HAZE))))
        else:
            sky.append(col(*((13, 9, 5), (11, 7, 4), (9, 6, 3))[r - 14]))
    arr('TSKY', 'unsigned short', sky)
    arr('TSHIP', 'unsigned short', [col(1, 2, 5), col(15, 8, 2), col(15, 15, 15)])
    arr('RECIP', 'short', RECIP)
    arr('INV', 'short', INV)
    arr('R12', 'short', R12)
    arr('PATHX', 'unsigned char', PATHX)
    arr('PATHY', 'unsigned char', PATHY)
    arr('CUBE_V', 'signed char', [c for v in CUBE_V for c in v])
    arr('CUBE_F', 'unsigned char', [i for f, _ in CUBE_F for i in f])
    arr('CUBE_C', 'unsigned char', [c for _, cc in CUBE_F for c in cc])
    arr('CUBE_N', 'signed char', [c for n in NORM for c in n])
    sxt, v8t = edge_tables()
    arr('SXT', 'unsigned char', sxt)
    arr('V8T', 'unsigned char', v8t)
    sp = []
    for p in range(16):
        sp += list(SPR_PAL[p])
    arr('SPRPAL', 'unsigned short', sp)
    t = tiles()
    arr('TILES', 'unsigned char', [b for tt in t[T_TITLE:] for b in enc(tt)])
    defs = dict(PRE_ADDR=f'{PRE_ADDR:#x}UL', PRE_RMAX=ACT.PRE_RMAX, LX=ACT.LIGHT[0], LY=ACT.LIGHT[1], LZ=ACT.LIGHT[2], NMODEL=len(ACT.MODELS), HUD=HUD, DCAM=D, NSLOT=NSLOT, R2BLANK=R2BLANK, DS=DS, DW=DW, LIX=LI[0], LIY=LI[1],
                LIZ=LI[2], TW=TW, TH=TH, ZF=ZF, FZ=FZ, PXMAX=PXMAX, PYMAX=PYMAX, EB=EB, ELO=ELO,
                EHI=EHI, NQ=NQ, NPH=NPH, NDY=NDY, BLK=BLK, COLT_ADDR=f'{COLT_ADDR:#x}UL', FARW=FARW,
                WHITEW=WHITEW, WALLL=WALLL, WALLR=WALLR, ROW_HUD=ROW_HUD, ROW_BLANK1=ROW_BLANK1, FARCOL=FARCOL, T_TITLE=T_TITLE,
                T_SPARK=T_SPARK, T_LASER=T_LASER, T_EBALL=T_EBALL, T_BOOM=T_BOOM, T_SHIP=T_SHIP,
                NTILES=NTILES, TITLE_TOP=TITLE_TOP, SHIP_ADDR=f'{PRE_ADDR + ship_ofs:#x}UL',
                M_ROCK=ACT.M_ROCK, M_GEM=ACT.M_GEM, M_CHASSEUR=ACT.M_CHASSEUR, M_MINE=ACT.M_MINE,
                NROLL=len(ACT.SHIP_ROLLS), TITLE_ADDR=f'{TITLE_ADDR:#x}UL', TITLE_N=ACT.TITLE_N)
    # negatif entre parentheses : un macro -12 nu change de sens dans une expression
    out += [f'#define {k} ({v})' if isinstance(v, int) and v < 0 else f'#define {k} {v}' for k, v in defs.items()]
    p = HERE / 'src/tables.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii', newline='\r\n')
    tmp.replace(p)
    blob = b''.join(v.to_bytes(2, 'little') for v in colt())
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'build/colt.bin').write_bytes(blob)
    return t


if __name__ == '__main__':
    t = write_headers()
    lo, hi = 999, -999
    for f in range(0, 2048):
        a, b = cube_bounds(f)
        lo, hi = min(lo, a), max(hi, b)
    assert lo >= TITLE_TOP and hi < HUD, (lo, hi)
    # tunnel : bornes et toutes les positions extremes de la camera
    for vx in (40, 80, 120):
        for vy in (44, 64, 84):
            for px in (-PXMAX, 0, PXMAX):
                for py in (-PYMAX, 0, PYMAX):
                    tunnel(vx, vy, px, py, 0, 0)
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'build/convert.json').write_text(json.dumps(dict(cube_lines=[lo, hi], tiles=NTILES)))
    print(f'tables.h : cube lignes {lo}..{hi}, {NTILES} tuiles (sprites {T_TITLE}..{NTILES - 1})')
