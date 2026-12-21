"""CAP COUCHANT - assets -> src/assets.h, build/tex.bin, build/tex4.bin, tex4f.bin, tex8.bin, build/rows.bin, build/apercu_*.png.

  - CIRCUIT : spline fermee (Catmull-Rom) dans la texture 256 x 256 du sol mode 7 (un octet par
    texel, stocke c x 5 comme mode7-floor) : 0 herbe claire (TRANSPARENTE : le fond = DMA par
    ligne), 1 herbe foncee (bandes de tonte en diagonale), 2 piste, 3 blanc (bords, tirets,
    vibreurs blanc/gris dans les virages serres, damier de depart). Copie LOD (c x 0x55) et
    table des lignes (256 caps x 32 lignes) des labos mode7-lod / mode7-floor.
  - TRAJET : ligne centrale reechantillonnee tous les 1 texel : X, Y (8.8), cap (256 par tour).
  - PANORAMA DU COUCHANT (plan 2, 256 x 32, rangees 7..10) : soleil a bandes, deux chaines de
    montagnes, palmiers ; palettes ajustees par tuile (3 couleurs + transparent = le ciel DMA).
  - VOITURES : planches dessinees pour un autre jeu de course de Tixul (common/art/cars :
    "a nous") : le joueur = car_01_complete_sheet (6 couleurs -> 2 couches de sprites,
    3 crans de braquage + miroir), les 4 rivaux = planches "_adversaire" 02..05 (3 couleurs,
    vue arriere + 5 tailles d'eloignement), chacun en grille fixe 2x2 (sprites chaines).
  - CIEL / BRUME : tables des 2 canaux DMA (couleurs 1-2 du sol, fond) : degrade du couchant
    au-dessus de l'horizon, sol qui se fond dans une brume doree avec la distance.
"""
import math
import runpy
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
M7 = runpy.run_path(str(LABS / '3-rendering/mode7-floor/generate.py'))
SHEETS = HERE.parents[1] / 'common/art/cars'
RIVAL_SHEETS = [SHEETS / 'car_02_complete_sheet_adversaire.png', SHEETS / 'car_03_complete_sheet_adversaire.png',
                SHEETS / 'car_04_complete_sheet_adversaire.png',
                SHEETS / 'car_05_complete_sheet_adversaire.png']
PLAYER_SHEET = SHEETS / 'car_01_complete_sheet.png'
HALF = 11.0
HORIZON_LINE = 88
FONT_CHARS = ' 0123456789:./!-ABCDEFGHIJKLMNOPRSTUVXYZ'
SET_B, SET_A = 192, 352
FONT_BASE = SET_B - len(FONT_CHARS)

PTS = [(40, 200), (96, 232), (170, 228), (222, 196), (230, 150), (196, 118), (150, 128),
       (118, 100), (134, 60), (190, 46), (214, 18), (150, 8), (80, 20), (30, 60), (22, 130)]

# ------------------------------------------------------------------ couleurs (r, g, b sur 0..15)
SKY = [(0, (3, 1, 7)), (30, (8, 2, 9)), (55, (13, 5, 7)), (72, (15, 8, 4)), (87, (15, 12, 6))]
FOG = (14, 10, 7)
GRASS_DARK = (3, 7, 2)
ROAD = (7, 6, 7)
GRASS_LIGHT = (6, 10, 2)
WHITE = (15, 12, 9)        # couleur 3 FIXE du sol : blanc CREME (couchant). Pas de 3e canal DMA possible
                           # (le timer 2 ne peut pas compter les lignes) : un blanc chaud, proche de la
                           # brume, reste net devant et ne grouille plus au loin.
FOG_MAX = 0.8


def rgb(c):
    r, g, b = c
    return (b << 8) | (g << 4) | r


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def sky_of_line(y):
    for (y0, c0), (y1, c1) in zip(SKY, SKY[1:]):
        if y <= y1:
            return mix(c0, c1, (y - y0) / (y1 - y0))
    return SKY[-1][1]


def fog_of_line(y):
    j = (y - HORIZON_LINE) // 2
    z = M7['HEIGHT'] * M7['FOCAL'] / (89 + 2 * j - M7['HORIZON'])
    z0 = M7['HEIGHT'] * M7['FOCAL'] / (89 + 2 * 31 - M7['HORIZON'])
    z1 = M7['HEIGHT'] * M7['FOCAL'] / (89 - M7['HORIZON'])
    return FOG_MAX * ((z - z0) / (z1 - z0)) ** 0.55


def floor_line(y):
    """couleurs du sol a la ligne y : (1 herbe sombre, 2 route, 0 herbe claire = fond).
    Le CONTRASTE des bandes de tonte s'eteint avec la brume : au loin elles se fondent en un vert
    moyen au lieu de grouiller, sans jamais de coupure nette."""
    f = fog_of_line(y)
    k = max(0.0, 1 - f / FONDU_TONTE) ** 0.7
    mean = mix(GRASS_DARK, GRASS_LIGHT, 0.5)
    return mix(mix(mean, GRASS_DARK, k), FOG, f), mix(ROAD, FOG, f), mix(mix(mean, GRASS_LIGHT, k), FOG, f)


FONDU_TONTE = 0.8


def tables():
    """152 entrees : l'entree e est montree a la ligne e - 1 (entree 0 posee en VBlank).
    FOG0 = couleurs 1 et 2 du sol (canal 0), FOG1 = fond (canal 1) ; la couleur 3 (blanc) est fixe."""
    t0, t1 = [], []
    for e in range(152):
        y = max(0, e - 1)
        if y < HORIZON_LINE:
            t0 += [rgb(GRASS_DARK), rgb(ROAD)]; t1.append(rgb(sky_of_line(y)))
        else:
            d, r, l = floor_line(y)
            t0 += [rgb(d), rgb(r)]; t1.append(rgb(l))
    return t0, t1


# ------------------------------------------------------------------ circuit
def spline(pts, n=48):
    out = []
    m = len(pts)
    for i in range(m):
        p0, p1, p2, p3 = (np.array(pts[(i + k) % m], float) for k in (-1, 0, 1, 2))
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


def resample(poly, step=1.0):
    seg = np.linalg.norm(np.roll(poly, -1, 0) - poly, axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    total = cum[-1]
    n = int(round(total / step))
    s = np.arange(n) * total / n
    closed = np.vstack([poly, poly[:1]])
    x = np.interp(s, cum, closed[:, 0]); y = np.interp(s, cum, closed[:, 1])
    return np.stack([x, y], 1), total


def heading(path, k0=3):
    N = len(path)
    return [round(math.atan2(path[(k + k0) % N][1] - path[(k - k0) % N][1],
                             path[(k + k0) % N][0] - path[(k - k0) % N][0]) * 128 / math.pi) & 255 for k in range(N)]


GEO = {}
ECHELLE = 0.88            # circuit reduit : la carte proche (tore de 256) ne montre plus ses copies
CENTRE = (126.5, 121.0)
MIP_MJ = 16               # rangees j < 16 : carte LOINTAINE (1 texel = 2 x 2 du monde, monde de 512) ;
                          # v4 : 16 (et non 20) pour permettre le niveau 16/4 ; 1 seul echantillon de copie mesure
MIP_BORD = 0.55           # largeur du bord blanc = 0,55 x empreinte (texels du monde)
MIP_BORD_MAX = 4.5
MIP_F = (2.0, 4.0, 10.0)  # empreintes (monde) : 4x2 proche, 4x2 lointain, 8x2


def paint(f, grille='proche', blanc=True):
    """texture du sol pour une EMPREINTE de f texels du monde par echantillon (MIP dessine) :
    f < 2 : detail complet (tirets, vibreurs, damier) ; au-dela le bord blanc S'ELARGIT et les
    tirets / vibreurs disparaissent. Les bandes de tonte sont gardees partout (meme geometrie du
    monde a toutes les distances : pas de coupure), c'est la brume qui eteint leur contraste.
    grille 'lointaine' : texel (X, Y) = monde (2X - 128, 2Y - 128), le circuit au milieu d'un monde
    de 512 : aucune copie du circuit visible jusqu'a l'horizon (213 texels)."""
    G = GEO[grille]
    dist, idx, xs, ys = G['dist'], G['idx'], G['xi'], G['yi']
    curv = GEO['curv']
    t = ((((xs + ys) >> 3) & 1)).astype(int)                       # herbe : bandes de tonte (0 / 1)
    road = dist < HALF
    t[road] = 2
    ew = min(max(1.6, MIP_BORD * f), MIP_BORD_MAX)
    if blanc:
        t[(dist >= HALF - ew) & road] = 3
    start = road & (idx < max(4, round(f)))
    if f < 2:
        kerb = (dist >= HALF - 2.6) & road & (curv[idx] >= 10)      # vibreurs dans les virages serres
        t[kerb] = np.where((idx[kerb] // 3) % 2 == 0, 3, 2)
        t[(dist < 0.75) & ((idx // 6) % 2 == 0)] = 3                # tirets du milieu
        t[start] = np.where(((xs[start] >> 2) + (ys[start] >> 2)) & 1, 3, 2)
    else:
        t[start] = 3 if blanc else 2                                # ligne de depart pleine au loin
    return t


def dist_field(X, Y, path, wrap):
    P = np.stack([X.ravel(), Y.ravel()], 1)
    best = np.full(len(P), 1e9); idx = np.zeros(len(P), int)
    for k in range(len(path)):
        d = P - path[k]
        if wrap:
            d = (d + 128) % 256 - 128
        dd = (d ** 2).sum(1)
        m = dd < best
        best[m] = dd[m]; idx[m] = k
    return np.sqrt(best).reshape(X.shape), idx.reshape(X.shape)


def track():
    cx, cy = CENTRE
    poly = spline([(cx + (x - cx) * ECHELLE, cy + (y - cy) * ECHELLE) for x, y in PTS])
    path, total = resample(poly, 1.0)
    N = len(path)
    hd = heading(path, 6)
    GEO['curv'] = np.array([abs(((hd[(k + 6) % N] - hd[(k - 6) % N] + 128) & 255) - 128) for k in range(N)])
    ys, xs = np.mgrid[0:256, 0:256]
    d, i = dist_field(xs + 0.5, ys + 0.5, path, True)
    GEO['proche'] = dict(dist=d, idx=i, xi=xs, yi=ys)
    Xw, Yw = xs * 2 - 128 + 1.0, ys * 2 - 128 + 1.0
    d, i = dist_field(Xw, Yw, path, False)
    GEO['lointaine'] = dict(dist=d, idx=i, xi=np.floor(Xw).astype(int), yi=np.floor(Yw).astype(int))
    t = paint(1.0)
    mind = 1e9
    for k in range(0, N, 4):
        d = path - path[k]
        d = (d + 128) % 256 - 128
        dd = np.sqrt((d ** 2).sum(1))
        gap = np.abs((np.arange(N) - k + N // 2) % N - N // 2)
        far = gap > 3 * HALF * 1.6
        mind = min(mind, dd[far].min())
    return t, path, mind, heading(path)


def rows_bytes():
    """table des rangees (mode7-floor) ; rangees j < MIP_MJ en unites de la carte LOINTAINE (/ 2)."""
    rb = bytearray()
    for n, r in enumerate(M7['ROWS']):
        j = n % 32
        for v in r:
            if j < MIP_MJ:
                s = v - 65536 if v >= 32768 else v
                v = round(s / 2) & 0xFFFF
            rb += v.to_bytes(2, 'little')
    return bytes(rb)


# ------------------------------------------------------------------ police (compacte)
def font_words():
    g = {}
    exec((LABS / '1-per-line/window-mask/tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], g)
    G = g['GLYPHS']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G[':'] = ['00000', '00100', '00100', '00000', '00100', '00100', '00000']
    G['/'] = ['00001', '00010', '00010', '00100', '01000', '01000', '10000']
    G['.'] = ['00000', '00000', '00000', '00000', '00000', '01100', '01100']
    G['-'] = ['00000', '00000', '00000', '11111', '00000', '00000', '00000']
    out = []
    for ch in FONT_CHARS:
        assert ch == ' ' or ch in G, ch
        rows = [r.ljust(8, '0') for r in G.get(ch, ['00000'] * 7)] + ['0' * 8]
        gg = [[0] + [1 if b == '1' else 0 for b in r][:7] for r in rows]
        for y in range(8):
            v = 0
            for x in range(8):
                c = 1 if gg[y][x] else (2 if y and x and gg[y - 1][x - 1] else 0)   # fond transparent
                v |= c << (14 - 2 * x)
            out.append(v)
    fmap = [0] * 64
    for i, ch in enumerate(FONT_CHARS):
        fmap[ord(ch) - 32] = FONT_BASE + i
    return out, fmap


# ------------------------------------------------------------------ tuiles
class Banque:
    def __init__(self, first):
        self.first = first
        self.tiles = []
        self.index = {}

    def add(self, px):
        """px : 8x8 d'indices 0..3 -> numero de tuile (0 = vide, partagee)."""
        key = tuple(int(v) for v in np.asarray(px).ravel())
        if not any(key):
            return 0
        if key not in self.index:
            self.index[key] = self.first + len(self.tiles)
            self.tiles.append(key)
        return self.index[key]

    def words(self):
        out = []
        for key in self.tiles:
            for y in range(8):
                v = 0
                for x in range(8):
                    v |= key[y * 8 + x] << (14 - 2 * x)
                out.append(v)
        return out


def nib(c):
    return (int(c[2]) >> 4 << 8) | (int(c[1]) >> 4 << 4) | (int(c[0]) >> 4)


def sheet_indices(path, layers):
    """layers : liste de listes de couleurs RGB (ordre = indice 1, 2, 3) -> une carte par couche."""
    a = np.array(Image.open(path).convert('RGBA'))
    out = []
    for cols in layers:
        m = np.zeros(a.shape[:2], int)
        for i, c in enumerate(cols):
            m[(a[:, :, 3] > 0) & (a[:, :, :3] == np.array(c)).all(2)] = i + 1
        out.append(m)
    return out


def colours_of(path):
    a = np.array(Image.open(path).convert('RGBA'))
    cols = {tuple(int(v) for v in c[:3]) for c in a.reshape(-1, 4) if c[3] > 0}
    return sorted(cols, key=lambda c: c[0] * .3 + c[1] * .59 + c[2] * .11)


def place_in_grid(img, gw, gh):
    """centre en bas l'image (h x w d'indices) dans une grille gw x gh tuiles."""
    h, w = img.shape
    g = np.zeros((gh * 8, gw * 8), int)
    x0 = (gw * 8 - w) // 2
    g[gh * 8 - h:, x0:x0 + w] = img
    return g


def crop(m, x0, x1):
    sub = m[:, x0:x1]
    rows = np.where((sub > 0).any(1))[0]
    cols = np.where((sub > 0).any(0))[0]
    return sub[rows.min():rows.max() + 1, cols.min():cols.max() + 1]


def rivals(B):
    """4 rivaux x 6 vues (arriere + 5 eloignements) en grille 2x2 : tuiles [riv][vue][4]."""
    out, pals = [], []
    for p in RIVAL_SHEETS:
        cols = colours_of(p)
        assert len(cols) == 3, (p, cols)
        m, = sheet_indices(p, [cols])
        views = [crop(m, 0, 24)]
        occ = (m[:, 144:] > 0).any(0)
        x = 0
        while x < len(occ):
            if occ[x]:
                s = x
                while x < len(occ) and occ[x]:
                    x += 1
                views.append(crop(m, 144 + s, 144 + x))
            else:
                x += 1
        assert len(views) == 6, len(views)
        vt = []
        for v in views:
            g = place_in_grid(v, 2, 2)
            vt.append([B.add(g[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]) for ty in range(2) for tx in range(2)])
        out.append(vt)
        pals.append([0] + [nib(c) for c in cols])
    return out, pals, [v.shape for v in views]


def player(B):
    """5 poses (-2..2) x 12 entrees (couche feux 3x2 puis couche carrosserie 3x2) : (tuile, attribut)."""
    body = [(0, 0, 0), (16, 96, 40), (48, 192, 80)]
    lights = [(255, 255, 255), (255, 32, 16), (255, 174, 0)]
    mb, ml = sheet_indices(PLAYER_SHEET, [body, lights])
    poses = []
    for k in (2, 1, 0, 1, 2):
        poses.append([place_in_grid(m[:, 24 * k:24 * k + 24][2:16, :], 3, 2) for m in (ml, mb)])
    out = []
    for pi, (gl, gb) in enumerate(poses):
        flip = pi < 2                                    # a gauche : miroir de la vue de droite
        ent = []
        for layer, g in enumerate((gl, gb)):
            if flip:
                g = g[:, ::-1]
            for ty in range(2):
                for tx in range(3):
                    cell = g[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
                    if flip:
                        t = B.add(cell[:, ::-1])
                    else:
                        t = B.add(cell)
                    ent.append((t, layer, flip))
        out.append(ent)
    pals = [[0] + [nib(c) for c in lights], [0] + [nib(c) for c in body]]
    return out, pals


# ------------------------------------------------------------------ panorama du couchant
PAN_W, PAN_H = 256, 32


def panorama():
    """Image 256 x 32 de couleurs (None = transparent : le ciel DMA)."""
    rng = np.random.default_rng(7)
    img = [[None] * PAN_W for _ in range(PAN_H)]
    SUN1, SUN2, FAR1, NEAR1, DARK = (15, 14, 8), (15, 9, 3), (10, 5, 10), (6, 2, 8), (2, 1, 4)
    cx, cy, R = 70, 30, 22                                      # le soleil, a moitie couche
    for y in range(PAN_H):
        for x in range(PAN_W):
            dx = min(abs(x - cx), PAN_W - abs(x - cx))
            if dx * dx + (y - cy) ** 2 <= R * R:
                band = y - (cy - R)
                if y >= 16 and (y - 16) % 4 >= 4 - min(3, (y - 14) // 4):
                    continue                                    # bandes : le ciel passe dessous
                img[y][x] = SUN1 if y < 16 else SUN2

    def ridge(base, amp, freqs, seed):
        r = np.random.default_rng(seed)
        ph = r.uniform(0, 2 * math.pi, len(freqs))
        return [base - amp * sum(math.sin(2 * math.pi * f * x / PAN_W + p) / (i + 1)
                                 for i, (f, p) in enumerate(zip(freqs, ph))) for x in range(PAN_W)]
    far = ridge(20, 6, [2, 5, 11], 3)
    near = ridge(26, 4, [3, 7, 13], 5)
    for x in range(PAN_W):
        for y in range(PAN_H):
            if y >= far[x]:
                img[y][x] = FAR1
            if y >= near[x]:
                img[y][x] = NEAR1
    for px in (14, 120, 168, 214):                               # palmiers (silhouettes)
        h = 14 + int(rng.integers(0, 6))
        for k in range(h):
            x = px + (k * k) // 40
            img[PAN_H - 1 - k][x % PAN_W] = DARK
        tx, ty = px + (h * h) // 40, PAN_H - h
        for a in range(5):
            ang = math.pi * (0.15 + 0.175 * a)
            for r in range(1, 8):
                x = int(round(tx + math.cos(ang) * r * (1 if a % 2 else -1)))
                y = int(round(ty + math.sin(ang) * r * 0.35 + (r * r) / 14))
                if 0 <= y < PAN_H:
                    img[y][x % PAN_W] = DARK
    return img


def fit_panorama(img, B):
    """Tuiles + palettes du plan 2 : chaque tuile 8x8 <= 3 couleurs d'une des palettes."""
    sets, cells = [], []
    for ty in range(PAN_H // 8):
        for tx in range(PAN_W // 8):
            cs = {img[y][x] for y in range(ty * 8, ty * 8 + 8) for x in range(tx * 8, tx * 8 + 8)} - {None}
            assert len(cs) <= 3, (tx, ty, cs)
            sets.append(frozenset(cs)); cells.append((tx, ty))
    pals = []
    for s in sorted(set(sets), key=len, reverse=True):
        for p in pals:
            if s <= set(p) or len(set(p) | s) <= 3:
                for c in s:
                    if c not in p:
                        p.append(c)
                break
        else:
            pals.append(list(s))
    assert len(pals) <= 16, len(pals)
    mp = []
    for s, (tx, ty) in zip(sets, cells):
        pi = next(i for i, p in enumerate(pals) if s <= set(p))
        px = np.zeros((8, 8), int)
        for y in range(8):
            for x in range(8):
                c = img[ty * 8 + y][tx * 8 + x]
                px[y, x] = 0 if c is None else pals[pi].index(c) + 1
        t = B.add(px)
        mp.append(t | (pi << 9) if t else 0)
    return mp, [[0] + [rgb(c) for c in p] + [0] * (3 - len(p)) for p in pals]


def arr(name, vals, typ='u16'):
    body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
    return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'


def main():
    t, path, mind, hd = track()
    assert mind > 2 * HALF + 4, f'piste qui se touche : {mind:.1f}'
    tex = bytes(int(v) * 5 for v in t.ravel())
    (HERE / 'build/tex.bin').write_bytes(tex)
    enc4 = lambda tt: bytes(int(v) * 0x55 for v in tt.ravel())          # 4 pixels de la meme couleur
    (HERE / 'build/tex4.bin').write_bytes(enc4(paint(MIP_F[0])))                 # 4x2, carte proche
    far4 = paint(MIP_F[1], 'lointaine')
    (HERE / 'build/tex4f.bin').write_bytes(enc4(far4))                           # 4x2, carte lointaine
    (HERE / 'build/tex8.bin').write_bytes(enc4(paint(MIP_F[2], 'lointaine', blanc=False)))  # 8x2 : sans bord
    (HERE / 'build/rows.bin').write_bytes(rows_bytes())
    B = Banque(1)
    rv, rpal, rshapes = rivals(B)
    pl, ppal = player(B)
    n_spr = len(B.tiles)
    pan = panorama()
    pmap, ppan = fit_panorama(pan, B)
    font, fmap = font_words()
    assert 1 + len(B.tiles) <= FONT_BASE, (len(B.tiles), FONT_BASE)
    fog0, fog1 = tables()
    spal = ppal + rpal
    N = len(path)
    out = ['/* Genere par convert.py - ne pas editer. */',
           f'#define SET_A {SET_A}', f'#define SET_B {SET_B}', f'#define FONT_BASE {FONT_BASE}', f'#define NFONT {len(FONT_CHARS)}',
           f"#define TEX_ADDR 0x{0x200000 + M7['TEX_OFS']:06X}UL", f"#define ROWS_ADDR 0x{0x200000 + M7['ROWS_OFS']:06X}UL",
           '#define TEX4_ADDR 0x250000UL', '#define TEX4F_ADDR 0x260000UL', '#define TEX8_ADDR 0x270000UL',
           f'#define MIP_MJ {MIP_MJ}', f'#define BLANC_SOL 0x{rgb(WHITE):03X}', f'#define NPATH {N}', f'#define NTILES_SPR {len(B.tiles)}',
           f'#define NPPAL {len(ppan)}',
           arr('PATH_X', [round(p[0] * 256) & 0xFFFF for p in path]),
           arr('PATH_Y', [round(p[1] * 256) & 0xFFFF for p in path]),
           arr('PATH_A', hd, 'u8'),
           arr('TILES', B.words()), arr('FONT', font), arr('FONT_MAP', fmap),
           arr('PAN_MAP', pmap), arr('PAN_PAL', [c for p in ppan for c in p]),
           arr('SPAL', [c for p in spal for c in p]),
           arr('RIV_T', [tt for r in rv for v in r for tt in v], 'u8'),
           arr('PL_T', [e[0] for pose in pl for e in pose], 'u8'),
           arr('PL_F', [(0x80 if e[2] else 0) | 0x18 for pose in pl for e in pose], 'u8'),
           arr('PL_P', [e[1] for pose in pl for e in pose], 'u8'),
           arr('FOG0', fog0), arr('FOG1', fog1),
           arr('SIN', [round(256 * math.sin(2 * math.pi * i / 256)) & 0xFFFF for i in range(256)])]
    p = HERE / 'src' / 'assets.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(p)
    pal = {0: (150, 160, 40), 1: (70, 110, 30), 2: (110, 100, 110), 3: (240, 240, 240)}
    im = Image.new('RGB', (256, 256))
    im.putdata([pal[int(v)] for v in t.ravel()])
    im.resize((512, 512), Image.NEAREST).save(HERE / 'build' / 'apercu_circuit.png')
    im = Image.new('RGB', (256, 256))
    im.putdata([pal[int(v)] for v in far4.ravel()])
    im.resize((512, 512), Image.NEAREST).save(HERE / 'build' / 'apercu_carte_lointaine.png')
    pi = Image.new('RGB', (PAN_W, PAN_H + 16))
    for y in range(PAN_H + 16):
        for x in range(PAN_W):
            c = pan[y][x] if y < PAN_H else None
            c = c or sky_of_line(56 + y)
            pi.putpixel((x, y), tuple(v * 17 for v in c))
    pi.resize((PAN_W * 3, (PAN_H + 16) * 3), Image.NEAREST).save(HERE / 'build' / 'apercu_panorama.png')
    print(f'circuit : trajet {N} texels, separation mini {mind:.1f} ; tuiles sprites {n_spr}, '
          f'panorama {len(B.tiles) - n_spr} ({len(ppan)} palettes), fin {len(B.tiles)} < police {FONT_BASE} ; '
          f'vues rivaux {rshapes}')


if __name__ == '__main__':
    main()
