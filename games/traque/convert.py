"""TRAQUE - repris de LANTERNE (technique window-mask), niveaux a boucles.
Genere src/assets.h a partir des assets de la banque tilesets_ngpc :
  - donjon 04 Ombrevigne (plan 1 = murs/objets, plan 2 = dalles) ;
  - objets 04 (fiole, cle) en sprites ;
  - aventurier 02 (3 calques, 24x32) et champi 08 (2 calques, 16x16) en sprites ;
  - police 5x7 ; niveaux (10 x 8 cases de 16x16) ; tables du disque (demi-largeurs).
Toutes les tuiles 8x8 sont dedoublonnees ensemble (miroirs H/V compris).
Lancer avec le Python 3.11 qui a PIL (build.ps1 le fait).
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
BANK = HERE.parents[1] / 'common/art/bank'
DONJON = BANK / '04_ombrevigne_vuededessus_donjon'
OBJETS = BANK / 'objets' / '04_ombrevigne_objets'
HEROS = BANK / 'persos' / '02_aventurier_vue_dessus'
CHAMPI = BANK / 'persos' / '08_champi_ennemi_vue_dessus'
FENETRE = LABS / '1-per-line/window-mask'
RMAX = 112

# ------------------------------------------------------------------ niveaux (10 x 8 cases)
# '#' mur  'T' mur + torche  '.' sol  'P' pilier  '~' bave (draine l'huile)  'E' eboulis
# 'X' cranes  'D' dalle a pression  'C' coffre (donne une fiole)  'S' escalier 2x2 (sortie)
# 'H' depart  'K' cle  'F' fiole  'M' champi
NIVEAUX = [
    ["##T###T###",
     "#H...#...#",
     "#.##...#K#",
     "#.#..#.#.#",
     "#...M#...#",
     "#SS.##.#F#",
     "#SS....M.#",
     "##########"],
    ["###T##T###",
     "#K...#..F#",
     "#.##.#.#.#",
     "#M.....#.#",
     "#.#.##.M.#",
     "#.#..~.#H#",
     "#..P.#.SS#",
     "#######SS#"],
    ["#T####T###",
     "#H..#...C#",
     "#.#.#.#..#",
     "#.#M..#M.#",
     "#...#.##.#",
     "#.#.~...K#",
     "#F#.SS.M.#",
     "####SS####"],
    ["##T####T##",
     "#M..~..#K#",
     "#.##.#...#",
     "#..#H#.#M#",
     "##.#.....#",
     "#..~.F##.#",
     "#M##.SSC.#",
     "#####SS###"],
    ["#T##T##T##",
     "#K.#M..~.#",
     "#..#.##..#",
     "#~...M#.M#",
     "#.##..#..#",
     "#F..M...~#",
     "#.~SS.P.H#",
     "###SS#####"],
]
NOMS = ["LES GALERIES", "LE PUITS", "LES CAVES", "L'OSSUAIRE", "LE COEUR"]
HUILE_DEPART = [220, 200, 190, 180, 170]
SOLIDE = set('#TPEXC')


def verifie_niveaux():
    """chaque niveau : tout le sol relie (les champis doivent pouvoir rejoindre le heros)"""
    for n, L in enumerate(NIVEAUX):
        assert len(L) == 8 and all(len(r) == 10 for r in L), n
        sol = {(x, y) for y in range(8) for x in range(10) if L[y][x] not in SOLIDE and L[y][x] != 'S'}
        h = next((x, y) for y in range(8) for x in range(10) if L[y][x] == 'H')
        vu, pile = {h}, [h]
        while pile:
            x, y = pile.pop()
            for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if v in sol and v not in vu:
                    vu.add(v); pile.append(v)
        assert vu == sol, (n, sol - vu)
        sortie = any(L[y][x] == 'S' and any(v in vu for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
                     for y in range(8) for x in range(10))
        assert sortie, n


verifie_niveaux()


def c12(rgb):
    r, g, b = rgb[:3]
    return (round(r / 17) << 8) | (round(g / 17) << 4) | round(b / 17)     # notation 0xRGB (JSON)


def bgr(c):
    """0xRGB (notation des JSON) -> mot materiel 0x0BGR."""
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def hx(s):
    return int(s, 16)


class Tuiles:
    """Banque de motifs 8x8 (indices 0..3), dedoublonnes avec miroirs."""
    def __init__(self, base):
        self.base = base
        self.motifs = []
        self.index = {}

    def ajoute(self, ix):
        t = tuple(tuple(r) for r in ix)
        if not any(any(r) for r in t):
            return 0, 0                                     # tuile 0 = vide
        for flip, v in ((0, t), (1, tuple(r[::-1] for r in t)), (2, t[::-1]),
                        (3, tuple(r[::-1] for r in t[::-1]))):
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


def indexe(im, x0, y0, pal, w=8, h=8, strict=True):
    """Pixels -> indices 0..3 dans la palette (3 couleurs 12 bits), alpha 0 = 0."""
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            p = im.getpixel((x0 + x, y0 + y))
            if p[3] < 128:
                row.append(0); continue
            c = c12(p)
            if c in pal:
                row.append(pal.index(c) + 1)
            else:
                if strict:
                    raise SystemExit(f'couleur {c:03X} hors palette {pal} en {x0 + x},{y0 + y}')
                # plus proche
                d = [sum((((c >> s) & 15) - ((q >> s) & 15)) ** 2 for s in (0, 4, 8)) for q in pal]
                row.append(d.index(min(d)) + 1)
        out.append(row)
    return out


def flipbits(f):
    return (0x8000 if f & 1 else 0) | (0x4000 if f & 2 else 0)


def main():
    T = Tuiles(1)
    # ---------------- palettes de plans
    dj = json.loads((DONJON / 'ombrevigne.json').read_text(encoding='utf-8'))
    p1 = [[hx(c) for c in p['couleurs']] for p in dj['palettes']['plan1']]
    p2 = [[hx(c) for c in p['couleurs']] for p in dj['palettes']['plan2']]
    FONTPAL = [0xFFF, 0x000, 0x4CF]
    assert len(p1) <= 15 and len(p2) <= 15
    pal1 = p1 + [[0, 0, 0]] * (15 - len(p1)) + [FONTPAL]          # police = palette 15
    # sol plus sombre que les cretes des murs (lisibilite dans la lanterne) : memes indices,
    # couleurs changees seulement a l'ecriture des palettes
    SOMBRE = {'dalle': [0x545, 0x434, 0x323], 'dalle_ombre': [0x434, 0x323, 0x101],
              'lueur_dalle': [0x543, 0x434, 0x323]}
    p2_ecran = [SOMBRE.get(p['nom'], [hx(c) for c in p['couleurs']]) for p in dj['palettes']['plan2']]
    pal2 = p2_ecran + [[0, 0, 0]] * (15 - len(p2)) + [FONTPAL]
    # ---------------- metatuiles 16x16 -> 4 entrees de carte
    im1 = Image.open(DONJON / 'ombrevigne_plan1.png').convert('RGBA')
    im2 = Image.open(DONJON / 'ombrevigne_plan2.png').convert('RGBA')
    meta = {}
    for m in dj['metatuiles']:
        im, pals = (im1, p1) if m['plan'] == 1 else (im2, p2)
        ent = []
        for ty in range(2):
            for tx in range(2):
                pi = m['palettes'][ty][tx]
                ix = indexe(im, m['x'] + tx * 8, m['y'] + ty * 8, pals[pi], strict=False)
                n, f = T.ajoute(ix)
                ent.append(n | (pi << 9) | flipbits(f) if n else 0)
        meta[m['nom']] = ent
    # ---------------- sprites
    spr_pals = []

    def spal(cols):
        spr_pals.append(list(cols))
        return len(spr_pals) - 1

    def frames_from(sheet, fw, fh, n, layers):
        """layers = [(rangee, palette sprite)] -> liste d'images, chaque image = [(dx,dy,tile,flip,pal)]."""
        out = []
        for i in range(n):
            spr = []
            for k, (row, sp) in enumerate(layers):
                for ty in range(fh // 8):
                    for tx in range(fw // 8):
                        ix = indexe(sheet, i * fw + tx * 8, row * fh + ty * 8, spr_pals[sp])
                        tile, f = T.ajoute(ix)
                        if tile:
                            spr.append((tx * 8, ty * 8, tile, f, sp, k))
            out.append(spr)
        return out

    hj = json.loads((HEROS / 'aventurier.json').read_text(encoding='utf-8'))
    hl = [spal([hx(c) for c in cq['palette']]) for cq in hj['calques']]
    hsheet = Image.open(HEROS / 'aventurier_feuille.png').convert('RGBA')
    hero = frames_from(hsheet, 24, 32, 27, [(k, hl[k]) for k in range(3)])
    cj = json.loads((CHAMPI / 'champi.json').read_text(encoding='utf-8'))
    cl = [spal([hx(c) for c in cq['palette']]) for cq in cj['calques']]
    csheet = Image.open(CHAMPI / 'champi_feuille.png').convert('RGBA')
    champi = frames_from(csheet, 16, 16, 15, [(k, cl[k]) for k in range(2)])
    oj = json.loads((OBJETS / 'ombrevigne_objets.json').read_text(encoding='utf-8'))
    op = [[hx(c) for c in p['couleurs']] for p in oj['palettes']['plan1']]
    oim = Image.open(OBJETS / 'ombrevigne_objets_plan1.png').convert('RGBA')
    objets = []
    pal_map = {}
    for nom in ('fiole', 'cle', 'piece_0'):
        m = next(mm for mm in oj['metatuiles'] if mm['nom'] == nom)
        spr = []
        for ty in range(2):
            for tx in range(2):
                pi = m['palettes'][ty][tx]
                if pi not in pal_map:
                    pal_map[pi] = spal(op[pi])
                ix = indexe(oim, m['x'] + tx * 8, m['y'] + ty * 8, op[pi], strict=False)
                tile, f = T.ajoute(ix)
                if tile:
                    spr.append((tx * 8, ty * 8, tile, f, pal_map[pi], 0))
        objets.append(spr)
    assert len(spr_pals) <= 16, len(spr_pals)
    # ---------------- police (tuiles a part, juste apres)
    font_base = T.base + len(T.motifs)
    ns = {}
    exec((FENETRE / 'tools' / 'make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G = ns['GLYPHS']
    G["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G['?'] = ['01110', '10001', '00001', '00010', '00100', '00000', '00100']
    G['#'] = ['11111', '11111', '11111', '11111', '11111', '11111', '11111']   # barre pleine
    font = []
    for code in range(32, 96):
        rows = G.get(chr(code), ['00000'] * 7) + ['00000']
        for r in rows:
            # 1 = blanc, fond = 2 (noir opaque)
            font.append(sum(((1 if b == '1' else 2) << (14 - 2 * x)) for x, b in enumerate(r.ljust(8, '0'))))
    ntiles = font_base + 64
    print('tuiles :', len(T.motifs), '+ police 64 =', ntiles, '/ 512 ; palettes sprites', len(spr_pals))
    assert ntiles <= 512
    # ---------------- niveaux
    rnd = random.Random(3)
    lv_map1, lv_map2, lv_col, lv_info = [], [], [], []
    sol = ['dalle', 'dalle', 'dalle', 'dalle2', 'dalle2', 'dalle_fissure']
    for li, L in enumerate(NIVEAUX):
        assert len(L) == 8 and all(len(r) == 10 for r in L), li
        m1 = [0] * (32 * 16)
        m2 = [0] * (32 * 16)
        col = [0] * 80          # 0 libre, 1 solide, 2 bave, 3 sortie
        objs = []               # (type, x, y) en pixels (pieds)
        hero_xy = None
        torches = []
        stairs = None

        def put(m, cx, cy, ent):
            for k in range(4):
                m[(cy * 2 + k // 2) * 32 + cx * 2 + k % 2] = ent[k]
        wall = lambda c: c in '#T'
        for y in range(8):
            for x in range(10):
                c = L[y][x]
                below = L[y + 1][x] if y < 7 else '#'
                above = L[y - 1][x] if y > 0 else '#'
                if wall(c):
                    col[y * 10 + x] = 1
                    if c == 'T':
                        put(m1, x, y, meta['torche_0_01']); torches.append(y * 32 * 2 + x * 2)
                    elif not wall(below):
                        put(m1, x, y, meta['mur_n_face' if rnd.random() < .7 else 'mur_n_face2'])
                    else:
                        put(m1, x, y, meta['mur_plein'])
                    continue
                # sol
                f = 'dalle_ombre' if wall(above) else rnd.choice(sol)
                if above == 'T':
                    f = 'dalle_lueur_0'
                put(m2, x, y, meta[f])
                if c == 'P':
                    put(m1, x, y, meta['pilier_1']); col[y * 10 + x] = 1
                    if not wall(above):
                        put(m1, x, y - 1, meta['pilier_0'])
                elif c == 'E':
                    put(m1, x, y, meta['eboulis']); col[y * 10 + x] = 1
                elif c == 'X':
                    put(m1, x, y, meta['cranes'])
                elif c == 'D':
                    put(m1, x, y, meta['dalle_pression'])
                elif c == '~':
                    put(m1, x, y, meta['bave_0']); col[y * 10 + x] = 2
                elif c == 'C':
                    put(m1, x, y, meta['coffre']); col[y * 10 + x] = 1
                    objs.append((4, x * 16 + 8, y * 16 + 14))
                elif c == 'S':
                    col[y * 10 + x] = 3
                    if stairs is None:
                        stairs = (x, y)
                        for k, nm in enumerate(('escalier_00', 'escalier_01', 'escalier_10', 'escalier_11')):
                            put(m1, x + k % 2, y + k // 2, meta[nm])
                elif c == 'H':
                    hero_xy = (x * 16 + 8, y * 16 + 14)
                elif c == 'K':
                    objs.append((1, x * 16 + 8, y * 16 + 14))
                elif c == 'F':
                    objs.append((0, x * 16 + 8, y * 16 + 14))
                elif c == 'M':
                    objs.append((2, x * 16 + 8, y * 16 + 14))
        assert hero_xy and stairs, li
        lv_map1.append(m1); lv_map2.append(m2); lv_col.append(col)
        lv_info.append((hero_xy, objs, torches))
    # ---------------- disque
    ofs, hw = [], []
    for r in range(RMAX + 1):
        ofs.append(len(hw))
        hw += [math.isqrt(r * r - d * d) for d in range(r + 1)]
    # ---------------- ecriture
    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(v) for v in vals[i:i + 20]) for i in range(0, len(vals), 20))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    out = ['/* Genere par convert.py - ne pas editer. */',
           f'#define NTILES {len(T.motifs)}', f'#define FONT_BASE {font_base}', f'#define RMAX {RMAX}',
           f'#define NLEVELS {len(NIVEAUX)}', f'#define NSPRPAL {len(spr_pals)}']
    out.append(arr('TILES', T.mots()))
    out.append(arr('FONT', font))
    out.append(arr('PAL1', [bgr(c) for p in pal1 for c in [0] + p]))
    out.append(arr('PAL2', [bgr(c) for p in pal2 for c in [0] + p]))
    out.append(arr('SPAL', [bgr(c) for p in spr_pals for c in [0] + p]))

    def frames(name, fr, layer_rev=True):
        start, cnt, data = [], [], []
        for spr in fr:
            # ordre OAM : calque le plus haut d'abord (index bas = devant, a verifier au banc)
            s = sorted(spr, key=lambda e: -e[5]) if layer_rev else spr
            start.append(len(data) // 5); cnt.append(len(s))
            for dx, dy, tile, f, pal, _ in s:
                attr = (0x80 if f & 1 else 0) | (0x40 if f & 2 else 0) | 0x18 | ((tile >> 8) & 1)
                data += [dx, dy, attr, tile & 0xFF, pal]
        return [arr(name + '_ST', start), arr(name + '_N', cnt, 'u8'), arr(name + '_D', data, 'u8')]
    out += frames('HERO', hero)
    out += frames('CHMP', champi)
    out += frames('OBJ', objets)
    print('sprites max : heros', max(len(f) for f in hero), 'champi', max(len(f) for f in champi))
    for i in range(len(NIVEAUX)):
        out.append(arr(f'LV{i}_M1', lv_map1[i][:32 * 16]))
        out.append(arr(f'LV{i}_M2', lv_map2[i][:32 * 16]))
    out.append(arr('LV_COL', [v for c in lv_col for v in c], 'u8'))
    # objets : par niveau, liste (type, x, y), terminee par 255
    od, ost = [], []
    for (hxy, objs, torches) in lv_info:
        ost.append(len(od))
        od += [hxy[0], hxy[1]]
        for t, x, y in objs:
            od += [t, x, y]
        od.append(255)
    out.append(arr('LV_OBJ', od, 'u8'))
    out.append(arr('LV_OBJ_ST', ost))
    ts, td = [], []
    for (_, _, torches) in lv_info:
        ts.append(len(td)); td += torches + [0xFFFF]
    out.append(arr('LV_TORCH', td)); out.append(arr('LV_TORCH_ST', ts))
    out.append(arr('LV_HUILE', HUILE_DEPART, 'u8'))
    # noms (chaines terminees par 0 dans un tableau commun)
    nd, nst = [], []
    for n in NOMS:
        nst.append(len(nd)); nd += [ord(c) for c in n] + [0]
    out.append(arr('LV_NOM', nd, 'u8')); out.append(arr('LV_NOM_ST', nst))
    # torches : entrees des 3 images de flamme (4 cases), bave : 2 images
    out.append(arr('TORCH_FR', meta['torche_0_01'] + meta['torche_1_01'] + meta['torche_2_01']))
    out.append(arr('BAVE_FR', meta['bave_0'] + meta['bave_1']))
    out.append(arr('COFFRE_OUVERT', meta['coffre_ouvert']))
    out.append(arr('OFS', ofs)); out.append(arr('HW', hw, 'u8'))
    # trajet de la lanterne de l'ecran titre (en 8 couche, comme le labo)
    out.append(arr('PX', [round(80 + 56 * math.sin(2 * math.pi * i / 256)) for i in range(256)], 'u8'))
    out.append(arr('PY', [round(62 + 40 * math.sin(2 * math.pi * 2 * i / 256 + 0.6)) for i in range(256)], 'u8'))
    tmp = HERE / 'src' / 'assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(HERE / 'src' / 'assets.h')
    print('assets.h ecrit')


if __name__ == '__main__':
    main()
