"""SPECTRE - assets -> src/assets.h (+ build/apercu_*.png).

  - SALLES : 4 salles de la bibliotheque 27 Arcane (tilesets_ngpc), plans 1 + 2 du jeu de tuiles
    FUSIONNES dans le seul plan 2 (le plan 1 est pris par le fantome) : chaque case 8x8 est
    ramenee a 3 couleurs OPAQUES (index 0 = transparent : interdit, sinon le fantome
    se verrait a travers le sol meme quand la salle passe devant), palettes regroupees en 15 (palette 15 = police).
  - FANTOME : concept ComfyUI g2 (concepts/fantome_g2.png) -> 48x48, 3 couleurs, 3 images (la
    traine ondule), dans le plan 1 (6 x 6 cases a l'origine de la carte, bouge par defilement).
  - HEROS : aventurier 02 (3 calques, 24x32), attente + marche (images 0..17).
  - FEUX FOLLETS : 8x8, 2 images, dessines ici.
  - FONDUS EN DEMI-CRANS (labo temporal-blend, « palettes alternees ») : pour 31 niveaux vers
    le noir et 31 vers le blanc, DEUX jeux de palettes (images paire / impaire) dont la moyenne
    tombe entre deux crans : 193 mots (sprites, plan 1, plan 2, fond) par niveau et par phase.
  - Table de priorite par ligne (mode LIGNE : une ligne sur deux en opposition).
"""
import json
import math
import random
import zlib
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
BANK = HERE.parents[1] / 'common/art/bank'
ARC = BANK / '27_arcane_vuededessus_bibliotheque'
HEROS = BANK / 'persos' / '02_aventurier_vue_dessus'
FENETRE = LABS / '1-per-line/window-mask'
FOND = 0x854                     # couleur de fond (index 0 du plan 2) = la dalle ("fond" d'arcane.json)
GHOST_TILES = 6                  # fantome 6 x 6 cases
NLEV = 31                        # niveaux de fondu (demi-crans : 0..30)


def c12(rgb):
    r, g, b = rgb[:3]
    return (round(r / 17) << 8) | (round(g / 17) << 4) | round(b / 17)


def bgr(c):
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def hx(s):
    return int(s, 16)


def comp(c):
    return (c >> 8) & 15, (c >> 4) & 15, c & 15


def dist(a, b):
    ra, ga, ba = comp(a)
    rb, gb, bb = comp(b)
    return 3 * (ra - rb) ** 2 + 4 * (ga - gb) ** 2 + 2 * (ba - bb) ** 2


class Tuiles:
    def __init__(self, base):
        self.base = base
        self.motifs = []
        self.index = {}

    def ajoute(self, ix):
        t = tuple(tuple(r) for r in ix)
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


def flipbits(f):
    return (0x8000 if f & 1 else 0) | (0x4000 if f & 2 else 0)


# ------------------------------------------------------------------ salles
# haut : 4 meubles de 32 de large (colonnes 2..17) ; sol : objets (nom, x, y) en pixels ecran ;
# tapis : (x0, y0, x1, y1) en pixels (multiples de 16) ; medaillon (x, y) ou None
SALLES = [
    dict(nom='SALLE DE LECTURE', haut=['bibliotheque_a', 'bibliotheque_b', 'fenetre', 'bibliotheque_a'],
         tapis=(48, 72, 112, 120), medaillon=(64, 80),
         objets=[('pupitre', 16, 64), ('bougie_0', 48, 56), ('globe', 128, 64), ('tabouret', 24, 104),
                 ('pile_livres', 136, 104), ('pupitre', 112, 128), ('fioles', 16, 136), ('rune_2', 88, 128)]),
    dict(nom="CABINET D'ETUDE", haut=['bibliotheque_b', 'fenetre', 'bibliotheque_b', 'bibliotheque_a'],
         tapis=None, medaillon=None,
         objets=[('pupitre', 32, 80), ('pupitre', 96, 80), ('boule_cristal', 72, 64), ('fioles', 24, 128),
                 ('bougie_0', 48, 128), ('bougie_1', 104, 128), ('pile_livres', 128, 128), ('tabouret', 64, 104),
                 ('rune_0', 40, 72), ('rune_1', 112, 112)]),
    dict(nom='LA GALERIE', haut=['fenetre', 'bibliotheque_a', 'bibliotheque_b', 'fenetre'],
         tapis=(32, 80, 128, 112), medaillon=None,
         objets=[('globe', 16, 64), ('boule_cristal', 136, 64), ('tabouret', 40, 128), ('tabouret', 112, 128),
                 ('bougie_1', 104, 64), ('pile_livres', 16, 128), ('fioles', 136, 128), ('rune_1', 72, 64)]),
    dict(nom='LE SANCTUAIRE', haut=['bibliotheque_a', 'bibliotheque_a', 'bibliotheque_b', 'bibliotheque_b'],
         tapis=(48, 72, 112, 136), medaillon=(64, 88),
         objets=[('bougie_0', 32, 72), ('bougie_1', 120, 72), ('bougie_0', 32, 120), ('bougie_1', 120, 120),
                 ('rune_0', 56, 64), ('rune_2', 96, 64), ('rune_1', 80, 128), ('boule_cristal', 16, 96),
                 ('globe', 136, 96)]),
]
DECALS = {'rune_0', 'rune_1', 'rune_2', 'livre_ouvert'}          # au sol : on marche dessus
NIVEAUX = [0, 1, 2, 3, 1, 0]                                      # 6 salles de jeu
FEUX = [8, 10, 12, 12, 14, 16]                                    # feux follets a ramasser par salle (4 a la fois)
GSPEED = [10, 12, 14, 16, 18, 20]                                  # vitesse max du fantome (1/16 px ; heros = 16)


def charge_meta():
    aj = json.loads((ARC / 'arcane.json').read_text(encoding='utf-8'))
    im1 = Image.open(ARC / 'arcane_plan1.png').convert('RGBA')
    im2 = Image.open(ARC / 'arcane_plan2.png').convert('RGBA')
    meta = {}
    for m in aj['metatuiles']:
        im = im1 if m['plan'] == 1 else im2
        meta[m['nom']] = (m['plan'], im.crop((m['x'], m['y'], m['x'] + m['l'], m['y'] + m['h'])))
    return meta


def rend_salle(S, meta):
    """-> image RGBA 160x152 (rangee 0 = HUD, noire) + carte de collision 20x19 (1 = solide)."""
    im = Image.new('RGBA', (160, 152), (0x88, 0x55, 0x44, 255))
    col = [[0] * 20 for _ in range(19)]

    def pose(nom, x, y, solide):
        _, t = meta[nom]
        im.alpha_composite(t, (x, y))
        if solide:
            w, h = t.size
            for cy in range(y // 8, (y + h) // 8):
                for cx in range(x // 8, (x + w) // 8):
                    if 0 <= cy < 19 and 0 <= cx < 20:
                        col[cy][cx] = 1
    # murs du haut (rangees 1..6) : panneaux, puis meubles
    for i, x in enumerate(range(16, 144, 16)):
        pose('mur_a' if i % 2 == 0 else 'mur_b', x, 8, False)
    # sol (rangees 7..17), dalles en quinconce
    rnd = random.Random(zlib.crc32(S['nom'].encode()))
    for r, y in enumerate(range(56, 144, 16)):
        for x in range(16 - (16 if r % 2 else 0), 144, 32):
            pose(rnd.choice(['dalle_a', 'dalle_a', 'dalle_b', 'dalle_c']), x, y, False)
    # bords
    for y in range(8, 152, 16):
        pose('mur_cote_g', 0, y, False)
        pose('mur_cote_d', 144, y, False)
    im.paste((0, 0, 0, 255), (0, 0, 160, 8))
    # tapis
    if S['tapis']:
        x0, y0, x1, y1 = S['tapis']
        for y in range(y0, y1, 16):
            for x in range(x0, x1, 16):
                h = 'h' if y == y0 else ('b' if y == y1 - 16 else '')
                v = 'g' if x == x0 else ('d' if x == x1 - 16 else '')
                pose('tapis_' + (h + v) if h + v else 'tapis', x, y, False)
    if S['medaillon']:
        pose('tapis_medaillon', *S['medaillon'], False)
    for k, nom in enumerate(S['haut']):
        pose(nom, 16 + k * 32, 8, False)
    # bas : la bordure haute d'un panneau en plinthe
    _, mur = meta['mur_a']
    for x in range(16, 144, 16):
        im.alpha_composite(mur.crop((0, 0, 16, 8)), (x, 144))
    for nom, x, y in S['objets']:
        pose(nom, x, y, nom not in DECALS)
    for cy in range(19):
        for cx in range(20):
            if cy <= 6 or cy >= 18 or cx <= 1 or cx >= 18:
                col[cy][cx] = 1
    return im, col


def palettes_salles(images):
    """cases 8x8 de toutes les salles -> 15 palettes de 3 couleurs opaques + couleurs par case."""
    cases = []
    for im in images:
        px = im.load()
        for cy in range(1, 19):
            for cx in range(20):
                cnt = {}
                for y in range(8):
                    for x in range(8):
                        c = c12(px[cx * 8 + x, cy * 8 + y])
                        if c == 0x000:
                            c = 0x200
                        cnt[c] = cnt.get(c, 0) + 1
                # plus de 3 couleurs : fusionner les 2 plus proches (la moins peuplee disparait)
                while len(cnt) > 3:
                    ks = list(cnt)
                    best = min(((dist(a, b), a, b) for i, a in enumerate(ks) for b in ks[i + 1:]))
                    _, a, b = best
                    lo, hi = (a, b) if cnt[a] < cnt[b] else (b, a)
                    cnt[hi] += cnt.pop(lo)
                cases.append(cnt)
    # histogramme de couleurs (exactes) par jeu de couleurs reduit
    hist = {}
    for im in images:
        px = im.load()
    for k, cnt in enumerate(cases):
        s = frozenset(cnt)
        h = hist.setdefault(s, {})
        for c, n in cnt.items():
            h[c] = h.get(c, 0) + n
    cand = list(hist)

    def err(h, pal):
        q = list(pal)
        return sum(n * min(dist(c, x) for x in q) for c, n in h.items())
    # choix glouton de 15 palettes : a chaque pas, le candidat qui fait le plus baisser l'erreur totale
    pals = []
    cur = {s: 10 ** 12 for s in hist}
    while len(pals) < 15:
        best = None
        for c in cand:
            if c in pals:
                continue
            gain = 0
            for s, h in hist.items():
                e = err(h, c)
                if e < cur[s]:
                    gain += cur[s] - e
            if best is None or gain > best[0]:
                best = (gain, c)
        if best[0] <= 0:
            break
        pals.append(best[1])
        for s, h in hist.items():
            cur[s] = min(cur[s], err(h, best[1]))
    print('erreur residuelle des salles :', sum(cur.values()))
    pals = [set(p) for p in pals]
    pals = [sorted(p) for p in pals]
    for p in pals:
        while len(p) < 3:
            p.append(p[0])
    return pals


def quant_case(px, x0, y0, pals):
    """case 8x8 -> (palette, indices) au moindre ecart."""
    best = None
    pix = [c12(px[x0 + x, y0 + y]) for y in range(8) for x in range(8)]
    for pi, p in enumerate(pals):
        cand = p
        err, ix = 0, []
        for c in pix:
            if c == 0x000:
                c = 0x200
            d = [dist(c, q) for q in cand]
            k = d.index(min(d))
            err += d[k]
            ix.append(k + 1)
        if best is None or err < best[0]:
            best = (err, pi, ix)
    _, pi, ix = best
    return pi, [ix[y * 8:(y + 1) * 8] for y in range(8)]


# ------------------------------------------------------------------ fantome
def fantome():
    src = Image.open(HERE / 'concepts' / 'fantome_g2.png').convert('RGB')
    w, h = src.size
    px = src.load()
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            if sum(px[x, y]) > 90:
                xs.append(x); ys.append(y)
    box = (min(xs), min(ys), max(xs) + 1, max(ys) + 1)
    crop = src.crop(box)
    bw, bh = crop.size
    th = 46
    tw = max(8, round(bw * th / bh))
    small = crop.resize((tw, th), Image.LANCZOS)
    # 0 transparent, 1 blanc, 2 bleu pale, 3 sombre (yeux, bouche, contour)
    g = [[0] * 48 for _ in range(48)]
    ox, oy = (48 - tw) // 2, 1
    sp = small.load()
    for y in range(th):
        for x in range(tw):
            r, gg, b = sp[x, y]
            lum = (r + gg + b) / 3
            if lum < 45:
                continue
            g[oy + y][ox + x] = 3 if lum < 120 or (r > gg + 40) else (1 if lum > 215 else 2)
    # trous interieurs (yeux, bouche) : un pixel noir entoure de corps = sombre
    for y in range(1, 47):
        for x in range(1, 47):
            if g[y][x] == 0:
                l = next((g[y][k] for k in range(x - 1, -1, -1) if g[y][k]), 0)
                r = next((g[y][k] for k in range(x + 1, 48) if g[y][k]), 0)
                u = next((g[k][x] for k in range(y - 1, -1, -1) if g[k][x]), 0)
                d = next((g[k][x] for k in range(y + 1, 48) if g[k][x]), 0)
                if l and r and u and d and y < 30:
                    g[y][x] = 3
    # contour sombre d'un pixel
    out = [row[:] for row in g]
    for y in range(48):
        for x in range(48):
            if g[y][x] == 0 and any(0 <= y + dy < 48 and 0 <= x + dx < 48 and g[y + dy][x + dx] in (1, 2)
                                    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0))):
                out[y][x] = 3
    frames = []
    for f in range(3):
        fr = [row[:] for row in out]
        for y in range(30, 48):
            sh = round((y - 29) / 18 * 2.2 * math.sin(2 * math.pi * (f / 3 + (y - 30) / 14)))
            row = out[y]
            fr[y] = [row[x - sh] if 0 <= x - sh < 48 else 0 for x in range(48)]
        frames.append(fr)
    return frames


GHOST_PAL = [0xEFF, 0x9CE, 0x125]
GHOST_STUN = [0xFFF, 0xFFC, 0x531]            # fige par la lanterne : blanc chaud, plein
WISP_PAL = [0x48F, 0x8EF, 0xFFF]
WISP = [["...1....", "..121...", "..1221..", ".12321..", ".12321..", "..1221..", "...11...", "........"],
        ["....1...", "...12...", "..1221..", "..12321.", ".12321..", "..1221..", "...11...", "........"]]


def main():
    meta = charge_meta()
    imgs, cols = [], []
    for S in SALLES:
        im, col = rend_salle(S, meta)
        imgs.append(im); cols.append(col)
    pals = palettes_salles(imgs)
    print('palettes plan 2 :', len(pals))
    T = Tuiles(1)
    maps = []
    for si, im in enumerate(imgs):
        px = im.load()
        m = [0] * (32 * 19)
        for cy in range(1, 19):
            for cx in range(20):
                pi, ix = quant_case(px, cx * 8, cy * 8, pals)
                n, f = T.ajoute(ix)
                m[cy * 32 + cx] = (n | (pi << 9) | flipbits(f)) if n else 0
        maps.append(m)
    n_salles = len(T.motifs)
    # rendu de verification (ce que le plan 2 montrera)
    for si, m in enumerate(maps):
        ap = Image.new('RGB', (160, 152))
        for cy in range(1, 19):
            for cx in range(20):
                e = m[cy * 32 + cx]
                n, pi, fh, fv = e & 511, (e >> 9) & 15, e & 0x8000, e & 0x4000
                t = T.motifs[n - T.base] if n else tuple((0,) * 8 for _ in range(8))
                for y in range(8):
                    for x in range(8):
                        k = t[7 - y if fv else y][7 - x if fh else x]
                        c = FOND if k == 0 else pals[pi][k - 1]
                        r, g, b = comp(c)
                        ap.putpixel((cx * 8 + x, cy * 8 + y), (r * 17, g * 17, b * 17))
        (HERE / 'build').mkdir(exist_ok=True)
        big = Image.new('RGB', (330, 152))
        big.paste(imgs[si].convert('RGB'), (0, 0)); big.paste(ap, (170, 0))
        big.resize((990, 456), Image.NEAREST).save(HERE / 'build' / f'apercu_salle{si}.png')
    # fantome (plan 1, palette 0)
    gfr = fantome()
    gmaps = []
    for fr in gfr:
        ent = []
        for ty in range(GHOST_TILES):
            for tx in range(GHOST_TILES):
                ix = [fr[ty * 8 + y][tx * 8:tx * 8 + 8] for y in range(8)]
                n, f = T.ajoute(ix)
                ent.append((n | flipbits(f)) if n else 0)
        gmaps.append(ent)
    n_ghost = len(T.motifs) - n_salles
    gp = Image.new('RGB', (48 * 3 + 8, 48), (90, 60, 40))
    for k, fr in enumerate(gfr):
        for y in range(48):
            for x in range(48):
                if fr[y][x]:
                    r, g, b = comp(GHOST_PAL[fr[y][x] - 1])
                    gp.putpixel((k * 52 + x, y), (r * 17, g * 17, b * 17))
    gp.resize((gp.width * 4, 192), Image.NEAREST).save(HERE / 'build' / 'apercu_fantome.png')
    # sprites : heros (3 calques) + feux follets
    spr_pals = []

    def spal(c):
        spr_pals.append(list(c)); return len(spr_pals) - 1

    def indexe(sheet, x0, y0, pal):
        out = []
        for y in range(8):
            row = []
            for x in range(8):
                p = sheet.getpixel((x0 + x, y0 + y))
                if p[3] < 128:
                    row.append(0); continue
                c = c12(p)
                d = [dist(c, q) for q in pal]
                row.append(d.index(min(d)) + 1 if c in pal or min(d) < 6 else 0)
            out.append(row)
        return out
    hj = json.loads((HEROS / 'aventurier.json').read_text(encoding='utf-8'))
    hl = [spal([hx(c) for c in cq['palette']]) for cq in hj['calques']]
    hsheet = Image.open(HEROS / 'aventurier_feuille.png').convert('RGBA')
    hero = []
    for i in range(18):
        spr = []
        for k in range(3):
            for ty in range(4):
                for tx in range(3):
                    ix = indexe(hsheet, i * 24 + tx * 8, k * 32 + ty * 8, spr_pals[hl[k]])
                    tile, f = T.ajoute(ix)
                    if tile:
                        spr.append((tx * 8, ty * 8, tile, f, hl[k], k))
        hero.append(spr)
    n_hero = len(T.motifs) - n_salles - n_ghost
    wp = spal(WISP_PAL)
    wisp = []
    for fr in WISP:
        ix = [[0 if ch == '.' else int(ch) for ch in row] for row in fr]
        tile, f = T.ajoute(ix)
        wisp.append(tile)
    # police (64 caracteres 0x20..0x5F, 1 = blanc, 2 = noir opaque)
    font_base = T.base + len(T.motifs)
    ns = {}
    exec((FENETRE / 'tools' / 'make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G = ns['GLYPHS']
    G["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G['#'] = ['11111', '11111', '11111', '11111', '11111', '11111', '11111']
    G['/'] = ['00001', '00010', '00010', '00100', '01000', '01000', '10000']
    G['*'] = ['00000', '01010', '11111', '11111', '01110', '00100', '00000']     # coeur
    font = []
    for code in range(32, 96):
        rows = G.get(chr(code), ['00000'] * 7) + ['00000']
        for r in rows:
            font.append(sum(((1 if b == '1' else 2) << (14 - 2 * x)) for x, b in enumerate(r.ljust(8, '0'))))
    ntiles = font_base + 64
    print(f'tuiles : salles {n_salles} + fantome {n_ghost} + heros {n_hero} + feux 2 + police 64 = {ntiles} / 512 ;'
          f' palettes sprites {len(spr_pals)}')
    assert ntiles <= 512
    # ---------------- palettes completes (193 mots : sprites 64, plan 1 64, plan 2 64, fond)
    FONTPAL = [0xFFF, 0x000, 0x4CF]
    sp = []
    for p in spr_pals:
        sp += [0] + p
    sp += [0] * (64 - len(sp))
    p1 = [0] + GHOST_PAL + [0] * 60
    p2 = []
    for p in pals:
        p2 += [0] + p
    p2 += [0, 0, 0, 0] * (15 - len(pals)) + [0] + FONTPAL
    base = sp + p1 + p2 + [FOND]
    assert len(base) == 193

    def niveau(c, f, blanc):
        out = []
        for v in comp(c):
            h = round(2 * (v + (15 - v) * f / 30)) if blanc else round(2 * v * (30 - f) / 30)
            out.append(h)
        return out

    palt = []
    for blanc in (0, 1):
        for f in range(NLEV):
            for ph in (0, 1):
                for c in base:
                    r, g, b = [(h + ph) >> 1 for h in niveau(c, f, blanc)]
                    palt.append(bgr((min(r, 15) << 8) | (min(g, 15) << 4) | min(b, 15)))
    # ---------------- collisions, places possibles des feux follets, depart
    coll = []
    spots = []
    for col in cols:
        coll += [col[cy][cx] for cy in range(19) for cx in range(20)]
        s = []
        for cy in range(8, 17):
            for cx in range(3, 17):
                if all(col[cy + dy][cx + dx] == 0 for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    s.append(cx | (cy << 8))
        spots.append(s)
        assert col[17][10] == 0 and col[17][9] == 0, 'depart bloque'
    print('places de feux par salle :', [len(s) for s in spots])

    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    out = ['/* Genere par convert.py - ne pas editer. */',
           f'#define NTILES {len(T.motifs)}', f'#define FONT_BASE {font_base}', f'#define NSALLES {len(SALLES)}',
           f'#define NNIV {len(NIVEAUX)}', f'#define NLEV {NLEV}', f'#define PALW 193',
           f'#define WISP_T0 {wisp[0]}', f'#define WISP_T1 {wisp[1]}', f'#define WISP_PAL {wp}',
           f'#define GHOST_FRAMES {len(gmaps)}']
    out.append(arr('TILES', T.mots()))
    out.append(arr('FONT', font))
    out.append(arr('PALT', palt))
    out.append(arr('GHOST_STUN', [bgr(c) for c in GHOST_STUN]))
    for i, m in enumerate(maps):
        out.append(arr(f'ROOM{i}', m))
    out.append(arr('COLL', coll, 'u8'))
    ss, sd = [], []
    for s in spots:
        ss.append(len(sd)); sd += s
    out.append(arr('SPOT_ST', ss + [len(sd)]))
    out.append(arr('SPOT', sd))
    out.append(arr('GHOST_MAP', [e for g in gmaps for e in g]))
    out.append(arr('LV_ROOM', NIVEAUX, 'u8'))
    out.append(arr('LV_FEUX', FEUX, 'u8'))
    out.append(arr('LV_GSPD', GSPEED, 'u8'))
    nd, nst = [], []
    for S in SALLES:
        nst.append(len(nd)); nd += [ord(c) for c in S['nom']] + [0]
    out.append(arr('ROOM_NOM', nd, 'u8')); out.append(arr('ROOM_NOM_ST', nst))

    def frames(name, fr):
        start, cnt, data = [], [], []
        for spr in fr:
            s = sorted(spr, key=lambda e: -e[5])
            start.append(len(data) // 5); cnt.append(len(s))
            for dx, dy, tile, f, pal, _ in s:
                attr = (0x80 if f & 1 else 0) | (0x40 if f & 2 else 0) | 0x18 | ((tile >> 8) & 1)
                data += [dx, dy, attr, tile & 0xFF, pal]
        return [arr(name + '_ST', start), arr(name + '_N', cnt, 'u8'), arr(name + '_D', data, 'u8')]
    out += frames('HERO', hero)
    print('sprites max heros :', max(len(f) for f in hero))
    # priorite par ligne (mode LIGNE) : 2 phases x 152 octets ; 0x80 = plan 2 devant
    out.append(arr('PRIO', [0x80 if (k + ph) & 1 else 0 for ph in (0, 1) for k in range(152)], 'u8'))
    # petite oscillation du fantome
    out.append(arr('SINF', [round(3 * math.sin(2 * math.pi * i / 64)) & 0xFF for i in range(64)], 'u8'))
    tmp = HERE / 'src' / 'assets.h.tmp'
    (HERE / 'src').mkdir(exist_ok=True)
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(HERE / 'src' / 'assets.h')
    print('assets.h ecrit')


if __name__ == '__main__':
    main()
