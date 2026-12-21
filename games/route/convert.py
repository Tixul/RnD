"""ROUTE - petit jeu NGPC : course pseudo-3D sur la technique z80-scroll-tables.
Genere src/assets.h (tuiles, cartes, palettes, sprites, tables) et src/z80img.h (programme Z80 +
table de profondeur), plus build/apercu_route.png.

Plan 2 (256 x 256) :
  rangees   0..47  ciel + montagnes (boucle sur 256 px), defilement H = SKYX (parallaxe) ;
  rangees  48..151 route en perspective, copie A (palettes 0-1 : herbe claire, bordure rouge,
                   ligne blanche) ;
  rangees 152..255 la MEME route (memes tuiles), copie B (palettes 2-3 : herbe foncee, bordure
                   blanche, pas de ligne).
Pour chaque ligne, le Z80 calcule : H = virage + decalage du joueur (additions seulement),
V = 0 ou 104 selon la bande ((profondeur + POS) & 16) : les bandes defilent vers le joueur.
La DMA verse la table (H, V) dans 0x8034/0x8035 a chaque HBlank (labo z80-scroll-tables).
Voiture et decor : modele geometrique dessine a chaque taille (pas de mise a l'echelle de
pixels), d'apres les concepts ComfyUI concepts\\arriere_g1.png et decor_g2.png.
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
sys.path.insert(0, str(HERE.parents[1] / 'common'))
from z80asm import assemble  # noqa: E402
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

HORIZON = 48
W_BAS, W_HAUT = 76, 8           # demi-largeur de la route en bas (ligne 151) / a l'horizon
DEPTH_A, BUF0, BUF1 = 0x0440, 0x0500, 0x0700


def bgr(c):
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def demi_largeur(y):
    return W_HAUT + (y - HORIZON) * (W_BAS - W_HAUT) / (151 - HORIZON)


class Banque:
    def __init__(self, base):
        self.base, self.motifs, self.index = base, [], {}

    def ajoute(self, ix):
        t = tuple(tuple(r) for r in ix)
        if not any(any(r) for r in t):
            return 0, 0
        for flip, v in ((0, t), (1, tuple(r[::-1] for r in t)), (2, t[::-1]), (3, tuple(r[::-1] for r in t[::-1]))):
            if v in self.index:
                return self.index[v], flip
        n = self.base + len(self.motifs)
        self.motifs.append(t)
        self.index[t] = n
        return n, 0

    def mots(self):
        out = []
        for t in self.motifs:
            out += [sum(t[y][x] << (14 - 2 * x) for x in range(8)) for y in range(8)]
        return out


def dist(a, b):
    return sum((((a >> s) & 15) - ((b >> s) & 15)) ** 2 for s in (0, 4, 8))


def tuile_pal(px, palettes, transparent=None):
    """px = 8x8 de couleurs 0xRGB (None = transparent) -> (indices, n palette), palette qui
    couvre le mieux, le reste ramene a la plus proche."""
    cols = {c for r in px for c in r if c is not None and c != transparent}
    best = min(range(len(palettes)), key=lambda i: (len(cols - set(palettes[i])),
                                                   sum(min(dist(c, q) for q in palettes[i]) for c in cols)))
    pal = palettes[best]
    ix = [[0 if (c is None or c == transparent) else 1 + min(range(3), key=lambda k: dist(c, pal[k])) for c in r]
          for r in px]
    return ix, best


# ------------------------------------------------------------------ couleurs (0xRGB)
HERBE_A, HERBE_B = 0x5B3, 0x392
BORD_A, BORD_B = 0xE22, 0xEEE
ASPH_A, ASPH_B = 0x777, 0x666
LIGNE_A = 0xEEE
CIEL = [0x139, 0x24A, 0x35B, 0x46C, 0x68D, 0x8AE]
FOND = 0x9BE                     # couleur d'arriere-plan (ciel pres de l'horizon)
MONT, MONT_O, NEIGE = 0x79A, 0x578, 0xDEF
COLL, COLL_O = 0x4A3, 0x272

PAL2 = [
    [HERBE_A, BORD_A, ASPH_A], [ASPH_A, LIGNE_A, BORD_A],          # copie A
    [HERBE_B, BORD_B, ASPH_B], [ASPH_B, ASPH_B, BORD_B],           # copie B (ligne effacee)
    [CIEL[0], CIEL[1], CIEL[2]], [CIEL[2], CIEL[3], CIEL[4]], [CIEL[4], CIEL[5], FOND],
    [MONT, MONT_O, NEIGE], [COLL, COLL_O, MONT_O], [COLL, COLL_O, MONT],
]


def route_pixel(x, y):
    """Categorie du pixel de route (plan x 0..255, ligne y 48..151) : 0 herbe 1 bord 2 asphalte 3 ligne."""
    w = demi_largeur(y)
    d = abs(x + 0.5 - 128)
    bord = max(1.0, w / 7)
    lw = 0.6 + w / 34 if w >= 14 else 0
    if d < lw:
        return 3
    if d < w - bord:
        return 2
    if d < w:
        return 1
    return 0


def plan_route(T):
    carte = [0] * (32 * 32)
    for ty in range(6, 19):                     # rangees 48..151
        for tx in range(32):
            cats = [[route_pixel(tx * 8 + x, ty * 8 + y) for x in range(8)] for y in range(8)]
            s = {c for r in cats for c in r}
            if 3 in s:                           # palette 1 : 1 asphalte, 2 ligne, 3 bord
                ix = [[{2: 1, 3: 2, 1: 3, 0: 3}[c] for c in r] for r in cats]
                p = 1
            else:                                # palette 0 : 1 herbe, 2 bord, 3 asphalte
                ix = [[{0: 1, 1: 2, 2: 3}[c] for c in r] for r in cats]
                p = 0
            n, f = T.ajoute(ix)
            ent = n | ((f & 1) << 15) | ((f >> 1) << 14)
            carte[ty * 32 + tx] = ent | (p << 9)
            carte[(ty + 13) * 32 + tx] = ent | ((p + 2) << 9)      # copie B, 104 lignes plus bas
    return carte


def plan_ciel(T):
    """Ciel en degrade tramé + montagnes enneigees + collines, periodique sur 256 px."""
    rnd = random.Random(5)
    img = [[FOND] * 256 for _ in range(48)]
    # degrade (bandes de 8 avec trame 2x2 entre deux teintes)
    for y in range(48):
        f = min(1.0, y / 23) * (len(CIEL) - 1)
        i, t = int(f), f - int(f)
        for x in range(256):
            c0 = CIEL[min(i, len(CIEL) - 1)]
            c1 = CIEL[min(i + 1, len(CIEL) - 1)]
            seuil = [[0.2, 0.6], [0.8, 0.4]][y & 1][x & 1]
            img[y][x] = c1 if t > seuil else c0
            if y >= 24:
                img[y][x] = FOND

    def bruit(n_harm, amp, phase_seed):
        r = random.Random(phase_seed)
        hs = [(k, r.random() * 6.28, amp / k ** 0.9) for k in range(1, n_harm + 1)]
        return [sum(a * math.sin(2 * math.pi * k * x / 256 + p) for k, p, a in hs) for x in range(256)]
    m = bruit(9, 7, 11)
    for x in range(256):
        top = int(31 + m[x])
        for y in range(max(0, top), 48):
            # flanc d'ombre : pente descendante, decalee en diagonale avec la profondeur
            xs = int(x - (y - top) * 0.7) % 256
            pente = m[(xs + 1) % 256] - m[(xs - 1) % 256]
            c = MONT_O if pente > 0.05 else MONT
            if y < top + 2 + (2 if top < 27 else 0) and top < 31:
                c = NEIGE if c == MONT else MONT
            img[y][x] = c
    h = bruit(6, 2.5, 23)
    for x in range(256):
        top = int(42 + h[x])
        for y in range(top, 48):
            img[y][x] = COLL if y < top + 2 else COLL_O
    carte = [0] * (32 * 32)
    for ty in range(6):
        for tx in range(32):
            px = [[img[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)]
            ix, p = tuile_pal(px, PAL2[4:], transparent=FOND)
            n, f = T.ajoute(ix)
            carte[ty * 32 + tx] = n | ((f & 1) << 15) | ((f >> 1) << 14) | ((p + 4) << 9)
    return carte


# ------------------------------------------------------------------ sprites (modeles)
K, G, W = 0x111, 0x666, 0xEEE


def voiture(Wd, Ht, corps, clair):
    """Voiture vue de derriere a la taille Wd x Ht (d'apres concepts\\arriere_g1.png) : casque qui
    depasse de l'aileron, aileron large a liseré clair, caisse, gros pneus noirs aux coins."""
    img = [[None] * Wd for _ in range(Ht)]

    def rect(u0, v0, u1, v1, c):
        y0, y1 = int(v0 * Ht), max(int(v0 * Ht) + 1, int(round(v1 * Ht)))
        x0, x1 = int(u0 * Wd), max(int(u0 * Wd) + 1, int(round(u1 * Wd)))
        for y in range(max(0, y0), min(Ht, y1)):
            for x in range(max(0, x0), min(Wd, x1)):
                img[y][x] = c
    petit = Wd < 16
    # casque (dome clair, visiere sombre en bas)
    rc = max(1.0, 0.11 * Wd)
    cx, cy = Wd / 2 - 0.5, rc
    for y in range(Ht):
        for x in range(Wd):
            if (x - cx) ** 2 + ((y - cy) * 1.1) ** 2 <= rc * rc + 0.3:
                img[y][x] = clair
    # caisse
    rect(0.20, 0.40, 0.80, 0.88, corps)
    if not petit:
        rect(0.45, 0.40, 0.55, 0.88, clair)                  # bande centrale
        rect(0.34, 0.80, 0.66, 0.92, K)                      # diffuseur
        rect(0.26, 0.58, 0.36, 0.68, clair); rect(0.64, 0.58, 0.74, 0.68, clair)   # feux
    # pneus
    rect(0.0, 0.48, 0.22, 1.0, K); rect(0.78, 0.48, 1.0, 1.0, K)
    if Wd >= 24:
        for y in range(int(0.52 * Ht), Ht - 1, 2):
            for x in (1, 2, Wd - 3, Wd - 2):
                img[y][x] = G
    # aileron et montants
    rect(0.0, 0.18, 1.0, 0.36, corps)
    rect(0.0, 0.18, 1.0, 0.18 + (1.0 / Ht if Ht >= 16 else 0.0), clair)
    if not petit:
        rect(0.0, 0.30, 1.0, 0.36, K)
        rect(0.45, 0.18, 0.55, 0.30, clair)
        rect(0.30, 0.36, 0.36, 0.42, K); rect(0.64, 0.36, 0.70, 0.42, K)
    return img


PIN_F, PIN_C, TRONC = 0x262, 0x4A4, 0x742


def sapin(Wd, Ht):
    img = [[None] * Wd for _ in range(Ht)]
    tronc_h = max(1, Ht // 7)
    for y in range(Ht - tronc_h, Ht):
        for x in range(Wd // 2 - max(1, Wd // 10), Wd // 2 + max(1, Wd // 10)):
            img[y][x] = TRONC
    etages = 3 if Ht >= 16 else 2
    hh = (Ht - tronc_h) / etages
    for e in range(etages):
        y0 = e * hh * 0.85
        for y in range(int(y0), min(Ht - tronc_h, int(y0 + hh * 1.3))):
            t = (y - y0) / (hh * 1.3)
            half = (0.18 + 0.32 * t + 0.08 * e) * Wd
            for x in range(Wd):
                d = x + 0.5 - Wd / 2
                if abs(d) <= half:
                    img[y][x] = PIN_C if d < half * 0.1 else PIN_F
                    if abs(d) > half - 1 and Wd >= 16:
                        img[y][x] = K
    return img


def panneau(Wd, Ht, droite):
    img = [[None] * Wd for _ in range(Ht)]
    bh = int(Ht * 0.55)
    for y in range(bh):
        for x in range(Wd):
            img[y][x] = K if (y in (0, bh - 1) or x in (0, Wd - 1)) else W
    # fleche rouge
    for y in range(1, bh - 1):
        for x in range(1, Wd - 1):
            u, v = (x + 0.5) / Wd, (y + 0.5) / bh
            if not droite:
                u = 1 - u
            if (0.2 < u < 0.6 and 0.4 < v < 0.6) or (0.55 <= u < 0.85 and abs(v - 0.5) < (0.85 - u) * 1.2):
                img[y][x] = 0xD22
    for y in range(bh, Ht):
        for x in (Wd // 4, Wd - 1 - Wd // 4):
            img[y][x] = K
    return img


def en_sprites(img, palettes, B, pal_base):
    """Image -> liste (dx, dy, tuile, flip, palette) ; palette = pal_base + index local."""
    Ht, Wd = len(img), len(img[0])
    out = []
    for ty in range(0, Ht, 8):
        for tx in range(0, Wd, 8):
            px = [[img[ty + y][tx + x] if ty + y < Ht and tx + x < Wd else None for x in range(8)] for y in range(8)]
            if all(c is None for r in px for c in r):
                continue
            ix, p = tuile_pal(px, palettes)
            n, f = B.ajoute(ix)
            if n:
                out.append((tx, ty, n, f, pal_base + p))
    return out


def main():
    T = Banque(1)
    route = plan_route(T)
    ciel = plan_ciel(T)
    carte = [route[i] or ciel[i] for i in range(1024)]
    n_plan = len(T.motifs)
    # sprites : palettes ; 0-1 joueur, 2-3 / 4-5 / 6-7 rivaux, 8 sapin, 9 tronc, 10 panneau
    VAR = [(0xD22, 0xEEE), (0x24C, 0xEEE), (0x2A4, 0xEEE), (0xEB2, 0x222)]
    SPAL = []
    for corps, clair in VAR:
        SPAL += [[K, corps, clair], [K, G, corps]]
    SPAL += [[K, PIN_F, PIN_C], [K, TRONC, PIN_F], [K, W, 0xD22]]
    TAILLES = [(32, 24), (24, 16), (16, 12), (8, 8)]
    voitures = []                        # [variante][taille] -> sprites
    for v, (corps, clair) in enumerate(VAR):
        voitures.append([en_sprites(voiture(w, h, corps, clair), SPAL[2 * v:2 * v + 2], T, 2 * v) for w, h in TAILLES])
    OBJ_T = [(16, 32), (8, 16), (8, 8)]
    objets = [[en_sprites(sapin(w, h), SPAL[8:10], T, 8) for w, h in OBJ_T],
              [en_sprites(panneau(w, h, True), [SPAL[10]], T, 10) for w, h in OBJ_T],
              [en_sprites(panneau(w, h, False), [SPAL[10]], T, 10) for w, h in OBJ_T]]
    font_base = 1 + len(T.motifs)
    ns = {}
    exec((LABS / '1-per-line/window-mask/tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G_ = ns['GLYPHS']
    G_['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G_['?'] = ['01110', '10001', '00001', '00010', '00100', '00000', '00100']
    G_["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    font = []
    for code in range(32, 96):
        rows = G_.get(chr(code), ['00000'] * 7) + ['00000']
        for r in rows:
            font.append(sum(((1 if b == '1' else 0) << (14 - 2 * x)) for x, b in enumerate(r.ljust(8, '0'))))
    total = font_base + 64
    print(f'tuiles : plan {n_plan}, sprites {len(T.motifs) - n_plan}, police 64 -> {total} / 512')
    assert total <= 512
    # tables
    depth = []
    for n in range(104):
        y = 151 - n
        depth.append(min(255, int(2048 / (y - HORIZON + 8))))
    line_of = []
    for dz in range(256):
        y = 40 + 2048 / dz if dz else 999
        line_of.append(min(255, int(y)))
    hw = [max(0, round(demi_largeur(y))) if y >= HORIZON else 0 for y in range(152)]
    # programme Z80
    z80_src = (HERE / 'z80.asm').read_text(encoding='ascii')
    code, sym = assemble(z80_src)
    assert len(code) <= DEPTH_A, len(code)
    image = bytearray(DEPTH_A + 104)
    image[:len(code)] = code
    image[DEPTH_A:DEPTH_A + 104] = bytes(depth)

    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    out = ['/* Genere par convert.py - ne pas editer. */', f'#define NTILES {len(T.motifs)}',
           f'#define FONT_BASE {font_base}', f'#define HORIZON {HORIZON}', f'#define BG_COL 0x{bgr(FOND):03X}']
    out.append(arr('TILES', T.mots())); out.append(arr('FONT', font))
    out.append(arr('MAP2', carte))
    out.append(arr('PAL2', [bgr(c) for p in PAL2 for c in [0] + p]))
    out.append(arr('SPAL', [bgr(c) for p in SPAL for c in [0] + p]))
    out.append(f'#define NPAL2 {len(PAL2)}'); out.append(f'#define NSPAL {len(SPAL)}')
    data, st, nb = [], [], []
    for groupe in [v for vv in voitures for v in vv] + [o for oo in objets for o in oo]:
        st.append(len(data) // 5); nb.append(len(groupe))
        for dx, dy, tile, f, pal in groupe:
            attr = (0x80 if f & 1 else 0) | (0x40 if f & 2 else 0) | 0x18 | ((tile >> 8) & 1)
            data += [dx, dy, attr, tile & 0xFF, pal]
    out += [arr('SPR_ST', st), arr('SPR_N', nb, 'u8'), arr('SPR_D', data, 'u8')]
    out.append('/* images : voiture v taille t = v*4+t (t 0 grande..3 minuscule) ; objet o taille t = 16+o*3+t */')
    out += [arr('LINE_OF', line_of, 'u8'), arr('HWID', hw, 'u8'), arr('C_DEPTH', depth, 'u8')]
    print('sprites max par image :', max(nb))
    (HERE / 'src').mkdir(exist_ok=True)
    p = HERE / 'src/assets.h'; tmp = p.with_suffix('.tmp'); tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(p)
    zl = ['/* Genere par convert.py : programme Z80 (z80.asm) + table de profondeur. */',
          f'#define Z80_IMAGE_LEN {len(image)}', arr('Z80_IMAGE', list(image), 'u8')]
    for k in ('X0', 'D0', 'CURV', 'POS', 'SKYX', 'GO', 'READY', 'DONE'):
        zl.append(f'#define Z_{k} 0x{0x7000 + sym[k.lower()]:04X}')
    p = HERE / 'src/z80img.h'; tmp = p.with_suffix('.tmp'); tmp.write_text('\n'.join(zl) + '\n', encoding='ascii'); tmp.replace(p)
    print(f'Z80 : code {len(code)} octets')
    # apercu : plan 2 entier (copie A et B) + planche de sprites
    pal_rgb = lambda c: ((c >> 8) * 17, ((c >> 4) & 15) * 17, (c & 15) * 17)
    im = Image.new('RGB', (256, 256), pal_rgb(FOND))
    motifs = {1 + i: m for i, m in enumerate(T.motifs)}
    for ty in range(32):
        for tx in range(32):
            e = carte[ty * 32 + tx]
            n, pl = e & 511, (e >> 9) & 15
            if not n:
                continue
            m = motifs[n]
            if e & 0x8000:
                m = tuple(r[::-1] for r in m)
            if e & 0x4000:
                m = m[::-1]
            for y in range(8):
                for x in range(8):
                    if m[y][x]:
                        im.putpixel((tx * 8 + x, ty * 8 + y), pal_rgb(PAL2[pl][m[y][x] - 1]))
    im.resize((512, 512), Image.NEAREST).save(HERE / 'build/apercu_plan2.png')
    sp = Image.new('RGB', (200, 48), (60, 60, 80)); x0 = 0
    for img in [voiture(w, h, *VAR[0]) for w, h in TAILLES] + [sapin(16, 32), panneau(16, 32, True)]:
        for y, r in enumerate(img):
            for x, c in enumerate(r):
                if c is not None:
                    sp.putpixel((x0 + x, y), pal_rgb(c))
        x0 += len(img[0]) + 4
    sp.resize((800, 192), Image.NEAREST).save(HERE / 'build/apercu_sprites.png')


if __name__ == '__main__':
    main()
