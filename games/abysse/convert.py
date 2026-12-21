"""ABYSSE - genere src/assets.h (+ build/convert.json pour le banc, build/apercu_*.png).

Assets :
  - jeu de tuiles 10 Abysse de la banque tilesets_ngpc (plan 1 = salle : roches, sable, piliers,
    algues, coraux, meduses ; plan 2 = fond peint 256x152 des ruines englouties, defile par salle) ;
  - objets 10 Abysse (perle, fiole = pile, coeur, gemme, coffre, bulle) en sprites ;
  - sous-marin et baudroie : concepts ComfyUI choisis (sousmarin_g3, baudroie_g2), reduits a
    24x16, palettes ajustees par fit() du labo palette-bands-scrolling (comme CREPUSCULE) ;
  - police 5x7 de window-mask ; salles de 10 x 8 cases de 16x16 (vue de cote).
Toutes les tuiles 8x8 sont dedoublonnees ensemble (miroirs H/V compris).
"""
import json
import random
import runpy
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
BANK = HERE.parents[1] / 'common/art/bank'
DECOR = BANK / '10_abysse_plateforme_aquatique'
OBJETS = BANK / 'objets' / '10_abysse_objets'
FENETRE = LABS / '1-per-line/window-mask'
LAB = runpy.run_path(str(LABS / '2-colours/palette-bands-scrolling' / 'convert.py'), run_name='lab')

# ------------------------------------------------------------------ salles (10 x 8 cases, vue de cote)
# '#' roche  '=' sable  'I' pilier (2 cases de large)  '.' eau
# decor (on passe a travers) : 'a' algue (colonne)  'c' corail  'e' eponge  'q' coquillage  't' etoile
# 'j' meduse (pique : coque -1)
# 'S' depart  'M' baudroie  'P' perle (a ramasser : toutes = sortie ouverte)  'B' pile (fiole)
# 'H' coeur (coque +1)  'G' gemme (points)  'C' coffre (pile + points)  'X' sortie
SALLES = [
    ["S.........",
     "....##....",
     "....#..P..",
     "..M.#.....",
     "....#.###.",
     "..P.....#X",
     ".a..cq..#.",
     "=========="],
    [".........P",
     ".S..II....",
     "....II..M.",
     "#...II....",
     "#.......##",
     "#.P.II..G.",
     "#aB.II.j.X",
     "=========="],
    ["####..####",
     "#S.#..#P.#",
     "#..#..#..#",
     "#.....M..#",
     "##.####.##",
     "#P..j...G#",
     "#.ae#M..X#",
     "=========="],
    ["..........",
     ".II.S..II.",
     ".II....II.",
     "...M##....",
     ".P..##..P.",
     "##......##",
     "#C.j..j.MX",
     "=========="],
    ["S..#..#..P",
     "...#..#...",
     ".M.#..#.M.",
     "...#.P#...",
     "......B...",
     "#.##..##.#",
     "#P.jM..jPX",
     "=========="],
]
NOMS = ["LE SEUIL", "LES COLONNES", "LA FAILLE", "LE TEMPLE", "LE GOUFFRE"]
FOND_X = [0, 40, 96, 64, 20]                     # decalage du fond peint par salle (plan 2)
SOLIDE = set('#=I')
O_PERLE, O_PILE, O_COEUR, O_GEMME, O_COFFRE, O_BAUD = 0, 1, 2, 3, 4, 5


def verifie_salles():
    """tout l'eau relie au depart (les baudroies doivent pouvoir rejoindre le sous-marin) + sortie"""
    for n, L in enumerate(SALLES):
        assert len(L) == 8 and all(len(r) == 10 for r in L), n
        eau = {(x, y) for y in range(8) for x in range(10) if L[y][x] not in SOLIDE}
        s = next((x, y) for y in range(8) for x in range(10) if L[y][x] == 'S')
        vu, pile = {s}, [s]
        while pile:
            x, y = pile.pop()
            for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if v in eau and v not in vu:
                    vu.add(v); pile.append(v)
        assert vu == eau, (n, eau - vu)
        assert sum(r.count('X') for r in L) == 1 and sum(r.count('P') for r in L) >= 2, n
        assert sum(r.count('M') for r in L) <= 4, n
        for y in range(8):                       # piliers par paires
            assert all(L[y].count('I') % 2 == 0 for _ in [0]), n


verifie_salles()


def c12(rgb):
    r, g, b = rgb[:3]
    return (round(r / 17) << 8) | (round(g / 17) << 4) | round(b / 17)


def bgr(c):
    """0xRGB (notation des JSON) -> mot materiel 0x0BGR."""
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def hx(s):
    return int(s, 16)


class Tuiles:
    """Banque de motifs 8x8 (indices 0..3), dedoublonnes avec miroirs."""
    def __init__(self, base):
        self.base, self.motifs, self.index = base, [], {}

    def ajoute(self, ix):
        t = tuple(tuple(int(v) for v in r) for r in ix)
        if not any(any(r) for r in t):
            return 0, 0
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


def indexe(im, x0, y0, pal, w=8, h=8):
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
                d = [sum((((c >> s) & 15) - ((q >> s) & 15)) ** 2 for s in (0, 4, 8)) for q in pal]
                row.append(d.index(min(d)) + 1)
        out.append(row)
    return out


def flipbits(f):
    return (0x8000 if f & 1 else 0) | (0x4000 if f & 2 else 0)


# ------------------------------------------------------------------ sprites des concepts
def decoupe(nom, w, h):
    a = np.asarray(Image.open(HERE / 'concepts' / f'{nom}.png').convert('RGB')).astype(int)
    fond = np.abs(a - a[2, 2]).sum(-1) < 40
    lab, _ = ndimage.label(fond)
    bord = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1]); bord.discard(0)
    fond = np.isin(lab, list(bord))
    ys, xs = np.where(~fond)
    bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    im = np.asarray(Image.fromarray(a.astype(np.uint8)).crop(bb).resize((w, h), Image.BOX)).astype(float)
    m = np.asarray(Image.fromarray((~fond * 255).astype(np.uint8)).crop(bb).resize((w, h), Image.BOX)) >= 110
    return np.clip(np.rint(im * 15 / 255), 0, 15), m


def palettes_sprite(images, P, seed=1):
    cases = []
    for img, m in images:
        im = img.copy()
        noir = m & (im.sum(-1) == 0)
        im[noir] = (1, 0, 1)
        im[~m] = 0
        hh, ww = m.shape
        for r in range(hh // 8):
            for c in range(ww // 8):
                cases.append(im[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64, 3))
    return LAB['fit'](np.array(cases), P, np.zeros(3), seed=seed)


def code_sprite(T, img, m, pal, p0):
    """-> liste (dx, dy, tuile, flip, palette) + rendu attendu"""
    hh, ww = m.shape
    spr = []
    rendu = np.zeros((hh, ww, 3)) - 1
    for r in range(hh // 8):
        for c in range(ww // 8):
            t = img[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; mk = m[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
            if not mk.any():
                continue
            best = None
            for p in range(len(pal)):
                d = (((t[:, :, None, :] - pal[p][None, None]) ** 2) * LAB['WEIGHT']).sum(-1)
                e = (d.min(-1) * mk).sum()
                if best is None or e < best[0]:
                    best = (e, p, d.argmin(-1))
            _, p, ix = best
            ix = np.where(mk, ix + 1, 0)
            tile, f = T.ajoute(ix)
            if tile:
                spr.append((c * 8, r * 8, tile, f, p0 + p))
            rendu[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = np.where(mk[:, :, None], pal[p][np.clip(ix - 1, 0, 2)], -1)
    return spr, rendu


def sous_marin():
    img, m = decoupe('sousmarin_g3', 24, 16)
    # 2e image : l'helice (3 colonnes de gauche) decalee d'un pixel vers le haut
    i2, m2 = img.copy(), m.copy()
    for x in range(0, 4):
        i2[:, x] = np.roll(img[:, x], -1, axis=0); m2[:, x] = np.roll(m[:, x], -1, axis=0)
        m2[-1, x] = False
    return [(img, m), (i2, m2)]


def baudroie():
    img, m = decoupe('baudroie_g2', 24, 16)
    # le violet du concept est trop sombre dans l'eau : on eclaircit le corps, pas le leurre
    corps = m & (img[:, :, 0] + img[:, :, 1] < 14)
    img[corps] = np.clip(img[corps] * 1.55 + np.array([1.0, 0.0, 2.0]), 0, 15)
    # 2e image : queue (4 colonnes de droite) decalee d'un pixel
    i2, m2 = img.copy(), m.copy()
    for x in range(20, 24):
        i2[:, x] = np.roll(img[:, x], 1, axis=0); m2[:, x] = np.roll(m[:, x], 1, axis=0)
        m2[0, x] = False
    return [(img, m), (i2, m2)]



# ------------------------------------------------------------------ persos redessines au pixel
# D'apres les concepts ComfyUI choisis (concepts/sousmarin_g3.png, concepts/baudroie_g2.png) :
# la reduction automatique perdait le hublot, le phare, le leurre et les dents (3 couleurs par
# case de 8x8) -> deux CALQUES de sprites : corps (A) + details (B, dessine devant).
SUB_PALS = {'A': (('Y', 0xFE4), ('y', 0xEA1), ('k', 0x420)),
            'B': (('w', 0xEFF), ('b', 0x3BE), ('g', 0x68A))}
_SUB = ["........................",
        "..........kkkkkk........",
        "..........kYYYyk........",
        "...........kkYk.........",
        "..........kkYyykk.......",
        ".......kkkYYYYYYykkk....",
        ".kk..kkYYYYYYYYYYYykk...",
        "kYyk.kYYYYYgggYYYYgggk..",
        "kYyykYYYYYgbbbgYYYgwwwk.",
        "kYyyyYYYYYgbwbgYYYgwwwk.",
        "kYyykyYYYYgbbbgYYYgwwgk.",
        "kyyk.kyyyyygggyyyygggk..",
        ".kk..kyyyyyyyyyyyyyykk..",
        "......kkyyyyyyyyyykk....",
        "........kkkkkkkkkk......",
        "........................"]
_TAIL2 = {6: "..k..", 7: ".kYk.", 8: "kYyyk", 9: "kYyyy", 10: "kYyyk", 11: ".kyk.", 12: "..k.."}
_SUB2 = [r if y not in _TAIL2 else _TAIL2[y] + r[5:] for y, r in enumerate(_SUB)]
SUB_PIX = [_SUB, _SUB2]

BAUD_PALS = {'A': (('P', 0xA6E), ('p', 0x74C), ('d', 0x318)),
             'B': (('L', 0xFF5), ('W', 0xFFF), ('e', 0x102))}
_BD = ["..LL..........dd........",
       ".LLLL........dPPd.......",
       "..LL........dPPPPd......",
       "...d......ddPPPPPPdd....",
       "....d...ddPPPPPPPPPPd.dd",
       "....ddPPPPWePPPPPPPPPdPd",
       ".....eWeWPPPPPPpPPPPPPPd",
       ".....eeeePPPPPppppPPPPPd",
       ".....eeeePPPPpppppPPPPPd",
       ".....eWeWPPPPPpppPPPPdPd",
       "....ddPPPPPPPPPPPPPPd.dd",
       ".....dpPPPPPPPPPPPPpd...",
       "......ddpppppppppppd....",
       "........dddpd..ddpd.....",
       "..........dd.....d......",
       "........................"]
_BD2 = list(_BD)
_BD2[0] = "........................"
_BD2[1] = "..LL.........dPPd......."
_BD2[2] = "..LL........dPPPPd......"
_BD2[6] = ".....dWdWPPPPPPpPPPPPPPd"
_BD2[7] = ".....eeeePPPPPppppPPPPPd"
_BD2[8] = ".....dWdWPPPPpppppPPPPPd"
_BD2[9] = ".....dPPPPPPPPpppPPPPdPd"
BAUD_PIX = [_BD, _BD2]


def dessin_calques(T, frames, pals, spal):
    """-> images [(dx, dy, tuile, flip, palette)] (calque B d'abord = devant), rendus"""
    pa = spal([c for _, c in pals['A']]); pb = spal([c for _, c in pals['B']])
    out, rendus = [], []
    for fr in frames:
        assert len(fr) == 16 and all(len(r) == 24 for r in fr), fr
        spr = {'A': [], 'B': []}
        rendu = np.zeros((16, 24, 3)) - 1
        for lay, p in (('B', pb), ('A', pa)):
            keys = [k for k, _ in pals[lay]]
            for ty in range(2):
                for tx in range(3):
                    ix = [[keys.index(fr[ty * 8 + y][tx * 8 + x]) + 1 if fr[ty * 8 + y][tx * 8 + x] in keys else 0
                           for x in range(8)] for y in range(8)]
                    tile, f = T.ajoute(ix)
                    if tile:
                        spr[lay].append((tx * 8, ty * 8, tile, f, p))
        for y in range(16):
            for x in range(24):
                ch = fr[y][x]
                for lay in 'AB':
                    for k, c in pals[lay]:
                        if k == ch:
                            rendu[y, x] = [(c >> 8) & 15, (c >> 4) & 15, c & 15]
                assert ch == '.' or rendu[y, x, 0] >= 0, ch
        out.append(spr['B'] + spr['A']); rendus.append(rendu)
    return out, rendus


def main():
    T = Tuiles(1)
    dj = json.loads((DECOR / 'abysse.json').read_text(encoding='utf-8'))
    p1 = [[hx(c) for c in p['couleurs']] for p in dj['palettes']['plan1']]
    p2 = [[hx(c) for c in p['couleurs']] for p in dj['palettes']['plan2']]
    FONTPAL = [0xFFF, 0x012, 0x4CF]
    assert len(p1) <= 15 and len(p2) <= 16
    pal1 = p1 + [[0, 0, 0]] * (15 - len(p1)) + [FONTPAL]          # police = palette 15 du plan 1
    pal2 = p2 + [[0, 0, 0]] * (16 - len(p2))
    im1 = Image.open(DECOR / 'abysse_plan1.png').convert('RGBA')
    im2 = Image.open(DECOR / 'abysse_plan2.png').convert('RGBA')
    meta, fond = {}, None
    for mt in dj['metatuiles']:
        im, pals = (im1, p1) if mt['plan'] == 1 else (im2, p2)
        tw, th = mt['l'] // 8, mt['h'] // 8
        ent = []
        for ty in range(th):
            for tx in range(tw):
                pi = mt['palettes'][ty][tx]
                ix = indexe(im, mt['x'] + tx * 8, mt['y'] + ty * 8, pals[pi])
                n, f = T.ajoute(ix)
                ent.append(n | (pi << 9) | flipbits(f) if n else 0)
        if mt['nom'] == 'fond':
            fond = ent                                      # 32 x 19
        else:
            meta[mt['nom']] = (tw, ent)
    n_decor = len(T.motifs)
    # ---------------- sprites
    spr_pals = []

    def spal(cols):
        cols = list(cols)
        if cols in spr_pals:
            return spr_pals.index(cols)
        spr_pals.append(cols)
        return len(spr_pals) - 1

    oj = json.loads((OBJETS / 'abysse_objets.json').read_text(encoding='utf-8'))
    op = [[hx(c) for c in p['couleurs']] for p in oj['palettes']['plan1']]
    oim = Image.open(OBJETS / 'abysse_objets_plan1.png').convert('RGBA')
    objets = []
    for nom in ('perle', 'fiole', 'coeur', 'gemme_0', 'coffre', 'coffre_ouvert', 'gemme_1'):
        mt = next(mm for mm in oj['metatuiles'] if mm['nom'] == nom)
        spr = []
        for ty in range(2):
            for tx in range(2):
                pi = mt['palettes'][ty][tx]
                sp = spal(op[pi])
                ix = indexe(oim, mt['x'] + tx * 8, mt['y'] + ty * 8, op[pi])
                tile, f = T.ajoute(ix)
                if tile:
                    spr.append((tx * 8, ty * 8, tile, f, sp))
        objets.append(spr)
    n_obj_pals = len(spr_pals)
    sub_fr, sub_rendu = dessin_calques(T, SUB_PIX, SUB_PALS, spal)
    bd_fr, bd_rendu = dessin_calques(T, BAUD_PIX, BAUD_PALS, spal)
    assert len(spr_pals) <= 16, len(spr_pals)
    # ---------------- police
    font_base = T.base + len(T.motifs)
    ns = {}
    exec((FENETRE / 'tools' / 'make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G = ns['GLYPHS']
    G["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G['?'] = ['01110', '10001', '00001', '00010', '00100', '00000', '00100']
    G['#'] = ['11111', '11111', '11111', '11111', '11111', '11111', '11111']
    G['/'] = ['00001', '00010', '00010', '00100', '01000', '01000', '10000']
    G['<'] = ['01010', '11111', '11111', '11111', '01110', '00100', '00000']   # coeur
    font = []
    for code in range(32, 96):
        rows = G.get(chr(code), ['00000'] * 7) + ['00000']
        for r in rows:
            font.append(sum(((1 if b == '1' else 2) << (14 - 2 * x)) for x, b in enumerate(r.ljust(8, '0'))))
    ntiles = font_base + 64
    print('tuiles : decor', n_decor, '+ sprites', len(T.motifs) - n_decor, '+ police 64 =', ntiles,
          '/ 512 ; palettes sprites', len(spr_pals), '(objets', n_obj_pals, ')')
    assert ntiles <= 512
    # ---------------- salles
    rnd = random.Random(7)
    lv_m1, lv_col, lv_info, lv_meduse = [], [], [], []
    for li, L in enumerate(SALLES):
        m1 = [0] * (32 * 16)
        col = [0] * 80          # 0 eau, 1 solide, 2 meduse, 3 sortie
        objs, sub_xy, sortie, meduses = [], None, None, []

        def put(cx, cy, nom, part=0):
            tw, ent = meta[nom]
            for k in range(4):
                ty, tx = k // 2, k % 2
                m1[(cy * 2 + ty) * 32 + cx * 2 + tx] = ent[ty * tw + part * 2 + tx]

        def at(x, y):
            if x < 0 or x >= 10 or y < 0:
                return '#'
            if y >= 8:
                return '='
            return L[y][x]
        sol = lambda c: c in SOLIDE
        for y in range(8):
            for x in range(10):
                c = L[y][x]
                if c == '#':
                    col[y * 10 + x] = 1
                    if not sol(at(x, y - 1)):
                        g, d = not sol(at(x - 1, y)), not sol(at(x + 1, y))
                        put(x, y, 'dalle_g' if g and not d else 'dalle_d' if d and not g else rnd.choice(['dalle_m1', 'dalle_m2']))
                    else:
                        put(x, y, rnd.choice(['bloc', 'bloc', 'bloc2']))
                elif c == '=':
                    col[y * 10 + x] = 1
                    if not sol(at(x, y - 1)):
                        g, d = not sol(at(x - 1, y)), not sol(at(x + 1, y))
                        put(x, y, 'sable_g' if g and not d else 'sable_d' if d and not g else rnd.choice(['sable_m1', 'sable_m2']))
                    else:
                        put(x, y, 'sable_fond')
                elif c == 'I':
                    col[y * 10 + x] = 1
                    part = 0 if at(x - 1, y) != 'I' or (x > 0 and L[y][:x].count('I') % 2 == 0) else 1
                    part = L[y][:x].count('I') % 2
                    top, bot = at(x, y - 1) != 'I', at(x, y + 1) != 'I'
                    nom = 'pilier_haut' if top else 'pilier_base' if bot else 'pilier_fut'
                    if top and y > 0 and li % 2 == 1 and x > 5:
                        nom = 'pilier_brise'
                    put(x, y, nom, part)
                else:
                    if c == 'a':
                        top, bot = at(x, y - 1) != 'a', at(x, y + 1) != 'a'
                        put(x, y, 'algue_pied' if bot else 'algue_haut' if top else 'algue')
                    elif c == 'c':
                        put(x, y, 'corail_rose')
                    elif c == 'e':
                        put(x, y, 'eponge_orange')
                    elif c == 'q':
                        put(x, y, 'coquillage')
                    elif c == 't':
                        put(x, y, 'etoile_mer')
                    elif c == 'j':
                        put(x, y, 'meduse_0'); col[y * 10 + x] = 2
                        meduses.append((y * 2) * 32 + x * 2)
                    elif c == 'X':
                        col[y * 10 + x] = 3; sortie = (x * 16 + 8, y * 16 + 8)
                    elif c == 'S':
                        sub_xy = (x * 16 + 8, y * 16 + 8)
                    elif c in 'PBHGCM':
                        objs.append(('PBHGCM'.index(c), x * 16 + 8, y * 16 + 8))
        assert sub_xy and sortie, li
        lv_m1.append(m1); lv_col.append(col)
        lv_info.append((sub_xy, sortie, objs)); lv_meduse.append(meduses)
    # ---------------- ecriture
    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(int(v)) for v in vals[i:i + 20]) for i in range(0, len(vals), 20))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    out = ['/* Genere par convert.py - ne pas editer. */',
           f'#define NTILES {len(T.motifs)}', f'#define FONT_BASE {font_base}',
           f'#define NLEVELS {len(SALLES)}', f'#define NSPRPAL {len(spr_pals)}',
           f'#define BG_COL {bgr(hx(dj["fond"]))}']
    out.append(arr('TILES', T.mots()))
    out.append(arr('FONT', font))
    out.append(arr('PAL1', [bgr(c) for p in pal1 for c in [0] + p]))
    out.append(arr('PAL2', [bgr(c) for p in pal2 for c in [0] + p]))
    out.append(arr('SPAL', [bgr(c) for p in spr_pals for c in [0] + p] + [0] * (64 - 4 * len(spr_pals))))
    out.append(arr('FOND', fond))

    def frames(name, fr):
        start, cnt, data = [], [], []
        for spr in fr:
            start.append(len(data) // 5); cnt.append(len(spr))
            for dx, dy, tile, f, pal in spr:
                attr = (0x80 if f & 1 else 0) | (0x40 if f & 2 else 0) | 0x18 | ((tile >> 8) & 1)
                data += [dx, dy, attr, tile & 0xFF, pal]
        return [arr(name + '_ST', start), arr(name + '_N', cnt, 'u8'), arr(name + '_D', data, 'u8')]
    out += frames('SUB', sub_fr)
    out += frames('BAUD', bd_fr)
    out += frames('OBJ', objets)
    print('sprites : sous-marin', [len(f) for f in sub_fr], 'baudroie', [len(f) for f in bd_fr],
          'objets', [len(f) for f in objets])
    for i in range(len(SALLES)):
        out.append(arr(f'LV{i}_M1', lv_m1[i]))
    out.append(arr('LV_COL', [v for c in lv_col for v in c], 'u8'))
    od, ost = [], []
    for (sxy, sortie, objs) in lv_info:
        ost.append(len(od))
        od += [sxy[0], sxy[1], sortie[0], sortie[1]]
        for t, x, y in objs:
            od += [t, x, y]
        od.append(255)
    out.append(arr('LV_OBJ', od, 'u8'))
    out.append(arr('LV_OBJ_ST', ost))
    md, mst = [], []
    for ms in lv_meduse:
        mst.append(len(md)); md += ms + [0xFFFF]
    out.append(arr('LV_MED', md)); out.append(arr('LV_MED_ST', mst))
    out.append(arr('MED_FR', meta['meduse_0'][1] + meta['meduse_1'][1]))
    out.append(arr('BULLES', meta['bulles'][1]))
    out.append(arr('LV_FONDX', FOND_X, 'u8'))
    nd, nst = [], []
    for n in NOMS:
        nst.append(len(nd)); nd += [ord(c) for c in n] + [0]
    out.append(arr('LV_NOM', nd, 'u8')); out.append(arr('LV_NOM_ST', nst))
    tmp = HERE / 'src' / 'assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(HERE / 'src' / 'assets.h')
    # apercus des sprites (x6) pour juger le passage concept -> pixel
    (HERE / 'build').mkdir(exist_ok=True)
    can = np.zeros((20, 110, 3)) + np.array([1, 3, 5])
    for k, r in enumerate(sub_rendu + bd_rendu):
        sl = can[2:18, 2 + k * 27:26 + k * 27]
        sl[r[:, :, 0] >= 0] = r[r[:, :, 0] >= 0]
    Image.fromarray((can * 17).astype(np.uint8)).resize((660, 120), Image.NEAREST).save(HERE / 'build' / 'apercu_sprites.png')
    j = {'salles': SALLES, 'noms': NOMS, 'solide': sorted(SOLIDE), 'font_base': font_base}
    (HERE / 'build' / 'convert.json').write_text(json.dumps(j), encoding='ascii')
    print('assets.h ecrit')


if __name__ == '__main__':
    main()
