"""CARREFOUR - petit jeu NGPC : traverser 4 voies de circulation.
Technique : sprite-layer-shift (labs/) : le decalage des sprites (0x8020 PO.H, 0x8021 PO.V)
est reecrit a chaque ligne par le micro-DMA. Les voitures (60 entrees OAM) sont rangees HORS ecran
(rangees 160 et 192 de l'espace sprite) ; chaque voie de 24 lignes va chercher une de ces rangees
avec son propre decalage horizontal : 4 voies de voitures qui roulent chacune a sa vitesse,
sans jamais toucher l'OAM. Le champi du joueur vit sur le PLAN 1 (4 cases), place par le
defilement du plan 1 : les sprites sont tous decales par voie, lui ne doit pas l'etre.

Genere src/assets.h. Ressources : tilesets_ngpc 13 (circuit, plan 2), persos 03 (voiture vue de
dessus, cap 90, 3 couleurs) et 08 (champi, 2 calques ramenes a 3 couleurs par case).
"""
import json
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
BANK = HERE.parents[1] / 'common/art/bank'
CIRC = BANK / '13_tilleuls_vuededessus_course'
VOIT = BANK / 'persos' / '03_voiture_vue_dessus'
CHAMPI = BANK / 'persos' / '08_champi_ennemi_vue_dessus'

LANE_Y = [32, 56, 80, 104]            # haut de chaque voie (24 lignes)
ROW_R, ROW_L = 160, 192               # rangees de l'espace sprite : voitures vers la droite / la gauche
CARS_R = [(0, 1), (128, 3)]           # (x dans la rangee, variante) : 2 voitures
CARS_L = [(0, 2), (85, 1), (170, 3)]  # 3 voitures


def hx(s):
    return int(s, 16)


def bgr(c):
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def c12(p):
    return ((p[0] >> 4) << 8) | ((p[1] >> 4) << 4) | (p[2] >> 4)


def dist(a, b):
    return sum((((a >> s) & 15) - ((b >> s) & 15)) ** 2 for s in (0, 4, 8))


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


def pixels(im, x0, y0):
    """8x8 de couleurs 0xRGB, None = transparent."""
    return [[(c12(im.getpixel((x0 + x, y0 + y))) if im.getpixel((x0 + x, y0 + y))[3] > 0 else None)
             for x in range(8)] for y in range(8)]


def indexe(px, pal, fond=None):
    return [[0 if (c is None or c == fond) else 1 + min(range(3), key=lambda k: dist(c, pal[k])) for c in r]
            for r in px]


def main():
    T = Banque(1)
    # ------------------------------------------------------------ plan 2 : le carrefour
    cj = json.loads((CIRC / 'circuit.json').read_text(encoding='utf-8'))
    fond = hx(cj['fond'])
    pal2 = [[hx(c) for c in p['couleurs']] for p in cj['palettes']['plan2']]
    meta = {m['nom']: m for m in cj['metatuiles'] if m['plan'] == 2}
    im2 = Image.open(CIRC / 'circuit_plan2.png').convert('RGBA')

    def meta_case(nom, cx, cy):
        m = meta[nom]
        pi = m['palettes'][cy][cx]
        ix = indexe(pixels(im2, m['x'] + cx * 8, m['y'] + cy * 8), pal2[pi], fond)
        t, f = T.ajoute(ix)
        return t | ((f & 1) << 15) | ((f >> 1) << 14) | (pi << 9)

    carte = [0] * 1024
    herbes = ['herbe_a', 'herbe_b', 'herbe_c', 'pelouse_tondue']
    for row in range(19):
        for col in range(20):
            y = row * 8
            if 32 <= y < 128:
                e = meta_case('droite_h', col & 1, ((y - 32) // 8) % 6)
            elif y >= 8:
                k = (col // 2 * 7 + row // 2 * 3) % 4
                e = meta_case(herbes[0 if k == 3 else k] if row not in (3, 16) else 'gravier', col & 1, row & 1)
            else:
                e = 0
            carte[row * 32 + col] = e
    n_plan2 = len(T.motifs)
    # ------------------------------------------------------------ voitures (sprites)
    vj = {'rouge': VOIT / 'voiture_rouge.json', 'bleue': VOIT / 'variante_bleue' / 'voiture_bleue.json',
          'verte': VOIT / 'variante_verte' / 'voiture_verte.json'}
    spal = []                                   # palettes sprites : (caisse, vitres) x 3 variantes
    for nom in ('rouge', 'bleue', 'verte'):
        d = json.loads(vj[nom].read_text(encoding='utf-8'))
        for cq in d['calques']:
            spal.append([hx(c) for c in cq['palette']])
    sheet = Image.open(VOIT / 'voiture_rouge_feuille.png').convert('RGBA')
    car_frames = []                             # 2 images (pneus) : [(dx, dy, tile, flip, calque)]
    for fr in (8, 9):
        spr = []
        for layer in (1, 0):                    # vitres devant la caisse (indice OAM plus petit = devant)
            for cy in range(2):
                for cx in range(3):
                    ix = indexe(pixels(sheet, fr * 24 + cx * 8, layer * 24 + 4 + cy * 8), spal[layer])
                    t, f = T.ajoute(ix)
                    if t:
                        spr.append((cx * 8, cy * 8, t, f, layer))
        car_frames.append(spr)
    oam = []                                    # 2 images x 64 entrees (4 octets) + palettes (64 octets)
    for spr in car_frames:
        o, p = [], []
        for row, cars, hflip in ((ROW_R, CARS_R, False), (ROW_L, CARS_L, True)):
            for x0, var in cars:
                for dx, dy, t, f, layer in spr:
                    if hflip:
                        dx, f = 16 - dx, f ^ 1
                    attr = 0x10 | ((f & 1) << 7) | ((f >> 1) << 6) | ((t >> 8) & 1)
                    o += [t & 255, attr, (x0 + dx) & 255, row + dy]
                    p.append((var - 1) * 2 + layer)
        assert len(p) <= 64, len(p)
        nspr = len(p)
        o += [0] * (256 - len(o)); p += [0] * (64 - len(p))
        oam.append((o, p))
    # ------------------------------------------------------------ champi (plan 1, 2x2 cases)
    csheet = Image.open(CHAMPI / 'champi_feuille.png').convert('RGBA')
    cases = []                                  # (image, cx, cy, pixels)
    for fr in range(15):
        for cy in range(2):
            for cx in range(2):
                cases.append(pixels(csheet, fr * 16 + cx * 8, 2 * 16 + cy * 8))
    sets = []
    for px in cases:
        cnt = {}
        for r in px:
            for c in r:
                if c is not None:
                    cnt[c] = cnt.get(c, 0) + 1
        top = tuple(sorted(sorted(cnt, key=lambda c: -cnt[c])[:3]))
        sets.append(top)
    pals = []
    for s in sorted(set(sets), key=lambda s: -len(s)):
        if not any(set(s) <= set(q) for q in pals):
            pals.append(s)
    while len(pals) > 14:                       # fusion : la palette la moins utile rejoint la plus proche
        pals.sort(key=lambda s: sum(1 for t in sets if set(t) <= set(s)))
        pals.pop(0)
    pals = [list(p) + [p[-1]] * (3 - len(p)) for p in pals]

    def meilleure(px):
        cols = [c for r in px for c in r if c is not None]
        return min(range(len(pals)), key=lambda i: sum(min(dist(c, q) for q in pals[i]) for c in cols))
    ch_map = []
    for px in cases:
        pi = meilleure(px)
        t, f = T.ajoute(indexe(px, pals[pi]))
        ch_map.append(t | ((f & 1) << 15) | ((f >> 1) << 14) | (pi << 9))
    # ------------------------------------------------------------ police (plan 2, palette 15, fond sombre)
    font_base = 1 + len(T.motifs)
    ns = {}
    exec((LABS / '1-per-line/window-mask/tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G_ = ns['GLYPHS']
    G_['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G_['?'] = ['01110', '10001', '00001', '00010', '00100', '00000', '00100']
    G_[':'] = ['00000', '00100', '00000', '00000', '00000', '00100', '00000']
    G_['-'] = ['00000', '00000', '00000', '11111', '00000', '00000', '00000']
    font = []
    for code in range(32, 96):
        rows = [r.ljust(8, '0') for r in G_.get(chr(code), ['00000'] * 7)] + ['0' * 8]
        g = [[1 if b == '1' else 0 for b in r] for r in rows]
        g = [[0] + r[:7] for r in g]            # 1 px de marge a gauche
        for y in range(8):
            v = 0
            for x in range(8):
                if g[y][x]:
                    c = 1
                elif (y and x and g[y - 1][x - 1]):
                    c = 2                       # ombre en bas a droite
                else:
                    c = 3                       # fond sombre
                v |= c << (14 - 2 * x)
            font.append(v)
    total = font_base + 64
    print(f'tuiles : plan 2 {n_plan2}, voitures+champi {len(T.motifs) - n_plan2}, police 64 -> {total} / 512 ; '
          f'sprites voitures {nspr} / 64 ; palettes champi {len(pals)}')
    assert total <= 512

    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    pal2_out = [bgr(c) for p in pal2 for c in [0] + p]
    pal2_out += [0] * (60 - len(pal2_out)) + [0, bgr(0xFFF), bgr(0x000), bgr(0x235)]
    out = ['/* Genere par convert.py - ne pas editer. */', f'#define NTILES {len(T.motifs)}',
           f'#define FONT_BASE {font_base}', f'#define BG_COL 0x{bgr(fond):03X}', f'#define NCARSPR {nspr}',
           f'#define ROW_R {ROW_R}', f'#define ROW_L {ROW_L}',
           'static const u8 __far LANE_Y[4] = {' + ','.join(map(str, LANE_Y)) + '};',
           'static const u8 __far CAR_RX[2] = {' + ','.join(str(x) for x, _ in CARS_R) + '};',
           'static const u8 __far CAR_LX[3] = {' + ','.join(str(x) for x, _ in CARS_L) + '};']
    out.append(arr('TILES', T.mots())); out.append(arr('FONT', font))
    out.append(arr('MAP2', carte))
    out.append(arr('PAL2', pal2_out))
    out.append(arr('PAL1', [bgr(c) for p in pals for c in [0] + p]))
    out.append(f'#define NPAL1 {len(pals)}')
    out.append(arr('SPAL', [bgr(c) for p in spal for c in [0] + p]))
    out.append(arr('OAM0', oam[0][0], 'u8')); out.append(arr('OAM1', oam[1][0], 'u8'))
    out.append(arr('OAMP', oam[0][1], 'u8'))
    out.append(arr('CHMAP', ch_map))
    p = HERE / 'src' / 'assets.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)


if __name__ == '__main__':
    main()
