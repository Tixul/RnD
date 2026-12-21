"""LES 5 ERREURS - tableaux -> src/assets.h (+ build/apercu_*.png, build/convert.json).

Technique : palette-bands (labo labs/2-colours/palette-bands, idee de Thor « HiColor ») :
chaque bande de 8 lignes a SES 8 palettes (bandes paires 0-7, impaires 8-15 du plan 2) + sa couleur
de fond versee ligne par ligne par micro-DMA. Ecran : rangees 0..8 = l'ORIGINAL (160x72), rangee 9 =
bandeau (plan 1), rangees 10..18 = la COPIE avec 5 erreurs.
Les palettes de la bande r servent AUSSI a la bande r+10 (meme parite) et sont choisies sur les
deux images ensemble (fit() du labo) : hors des erreurs, les deux moities sont identiques au pixel.
Les erreurs sont fabriquees ici (couleur tournee, objet efface, morceau retourne, assombri) aux
endroits les plus detailles, puis VERIFIEES apres quantification (assez de pixels changes)."""
import json
import runpy
import random
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
LAB = runpy.run_path(str(LABS / '2-colours/palette-bands' / 'convert.py'), run_name='lab')
fit, most_common, word, tile_words = LAB['fit'], LAB['most_common'], LAB['word'], LAB['tile_words']
FENETRE = LABS / '1-per-line/window-mask'
W, H = 160, 72
TILE_BASE, SPR_BASE, FONT_BASE = 1, 440, 448
NDIFF = 5
TABLEAUX = [('port_g1', 'LE PORT'), ('neige_g2', 'LE VILLAGE'), ('jardin_g1', 'LE JARDIN'),
            ('atelier_g2', "L'ATELIER"), ('foret_g2', 'LA FORET'), ('fete_g2', 'LA FETE')]
OPS = ['couleur', 'efface', 'miroir', 'sombre', 'renverse', 'couleur2']


def charge(nom):
    im = Image.open(HERE / 'concepts' / f'{nom}.png').convert('RGB')
    w, h = im.size
    cw = int(h * W / H)
    x0 = (w - cw) // 2
    im = im.crop((x0, 0, x0 + cw, h)).resize((W, H), Image.LANCZOS)
    a = np.asarray(im).astype(np.float64)
    return np.clip(np.rint(a * 15 / 255), 0, 15)


def disque(cx, cy, r):
    yy, xx = np.mgrid[0:H, 0:W]
    return (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r


def applique(img, op, cx, cy, rnd):
    b = img.copy()
    m = disque(cx, cy, 6)
    if op == 'couleur':
        b[m] = img[m][:, [2, 0, 1]]
    elif op == 'couleur2':
        b[m] = img[m][:, [1, 2, 0]]
    elif op == 'sombre':
        b[m] = np.clip(img[m] * 0.35, 0, 15)
    elif op == 'efface':
        dx = 14 if cx < W - 20 else -14
        src = np.roll(img, -dx, axis=1)
        b[m] = src[m]
    elif op == 'miroir':
        x0, y0 = cx - 6, cy - 6
        b[y0:y0 + 12, x0:x0 + 12] = img[y0:y0 + 12, x0:x0 + 12][:, ::-1]
    elif op == 'renverse':
        x0, y0 = cx - 6, cy - 6
        b[y0:y0 + 12, x0:x0 + 12] = img[y0:y0 + 12, x0:x0 + 12][::-1, :]
    return b


def quantifie(A, B):
    """palettes par bande sur A et B ensemble -> (entrees de carte A, B, motifs, palettes, fonds, attendus)"""
    patterns, pidx = [], {}
    mapA, mapB = [], []
    pals, bgs = [], []
    expA = np.zeros((H, W, 3), int)
    expB = np.zeros((H, W, 3), int)
    for r in range(H // 8):
        ta = [A[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64, 3) for c in range(W // 8)]
        tb = [B[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64, 3) for c in range(W // 8)]
        tiles = np.array(ta + tb)
        bg = most_common(np.concatenate([A[r * 8:r * 8 + 8], B[r * 8:r * 8 + 8]]))
        pal, assign, idx = fit(tiles, 8, bg)
        pals.append([[0] + [word(c) for c in pal[p]] for p in range(8)])
        bgs.append(word(bg))
        for half, (mp, ex) in enumerate(((mapA, expA), (mapB, expB))):
            for c in range(W // 8):
                t = half * (W // 8) + c
                key = tuple(int(v) for v in idx[t])
                if key not in pidx:
                    pidx[key] = len(patterns); patterns.append(key)
                p = int(assign[t])
                mp.append(TILE_BASE + pidx[key] + (((r & 1) * 8 + p) << 9))
                cand = np.concatenate([bg[None], pal[p]], 0)
                ex[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = cand[np.array(key)].reshape(8, 8, 3)
    return mapA, mapB, patterns, pals, bgs, expA, expB


def tableau(nom, seed):
    A = charge(nom)
    rnd = random.Random(seed)
    # endroits detailles : ecart type sur 12x12
    cand = []
    for cy in range(8, H - 8, 2):
        for cx in range(10, W - 10, 2):
            w = A[cy - 6:cy + 6, cx - 6:cx + 6]
            cand.append((float((w.std(axis=(0, 1)) * [3, 4, 2]).sum()), cx, cy))
    cand.sort(reverse=True)
    ops = OPS[:]
    rnd.shuffle(ops)
    choisis = []
    k = 0
    for sc, cx, cy in cand:
        if len(choisis) >= NDIFF:
            break
        if any(max(abs(cx - x), abs(cy - y)) < 26 for _, x, y in choisis):
            continue
        # essayer les operations dans l'ordre : garder la premiere qui se voit apres quantification
        for j in range(len(ops)):
            op = ops[(k + j) % len(ops)]
            B1 = applique(A, op, cx, cy, rnd)
            d = (np.abs(B1 - A) * [3, 4, 2]).sum(-1)
            if (d >= 10).sum() >= 30:
                choisis.append((op, cx, cy))
                k += 1
                break
    assert len(choisis) == NDIFF, (nom, choisis)
    B = A.copy()
    for op, cx, cy in choisis:
        B = applique(B, op, cx, cy, rnd)
    mapA, mapB, patterns, pals, bgs, expA, expB = quantifie(A, B)
    # boites des erreurs = pixels differents apres quantification, autour de chaque erreur
    diff = (np.abs(expA - expB) * [3, 4, 2]).sum(-1) > 0
    boites = []
    for op, cx, cy in choisis:
        x0, x1 = max(0, (cx - 6) // 8 * 8 - 8), min(W, (cx + 6) // 8 * 8 + 16)
        y0, y1 = max(0, (cy - 6) // 8 * 8 - 8), min(H, (cy + 6) // 8 * 8 + 16)
        ys, xs = np.nonzero(diff[y0:y1, x0:x1])
        vis = int(((np.abs(expA - expB) * [3, 4, 2]).sum(-1)[y0:y1, x0:x1] >= 8).sum())
        assert len(xs) and vis >= 12, (nom, op, cx, cy, vis)
        boites.append((x0 + xs.min(), y0 + ys.min(), x0 + xs.max(), y0 + ys.max(), op, vis))
    # aucune difference hors des boites (garanti par construction : on le verifie)
    hors = diff.copy()
    for x0, y0, x1, y1, *_ in boites:
        hors[y0:y1 + 1, x0:x1 + 1] = False
    assert not hors.any(), (nom, 'differences hors des boites', int(hors.sum()))
    return dict(nom=nom, mapA=mapA, mapB=mapB, patterns=patterns, pals=pals, bgs=bgs, expA=expA, expB=expB,
                boites=boites, A=A)


def sprites():
    """curseur (viseur 16x16) et anneau (16x16) : un quart chacun, les 3 autres par miroir."""
    cur = ["........", "........", "...11111", "..122222", ".12.....", ".12.....", ".12.....", ".12....."]
    ring = ["........", ".....111", "...11222", "..1222..", ".122....", ".12.....", "122.....", "12......"]
    mk = lambda q: [[0 if ch == '.' else int(ch) for ch in row] for row in q]
    out = []
    for q in (cur, ring):
        ix = mk(q)
        out += [sum(ix[y][x] << (14 - 2 * x) for x in range(8)) for y in range(8)]
    return out


def police():
    ns = {}
    exec((FENETRE / 'tools' / 'make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G = ns['GLYPHS']
    G["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G['?'] = ['01110', '10001', '00001', '00010', '00100', '00000', '00100']
    G['#'] = ['01110', '11111', '11111', '11111', '11111', '11111', '01110']   # erreur trouvee
    G['%'] = ['01110', '10001', '10001', '10001', '10001', '10001', '01110']   # erreur a trouver
    font = []
    for code in range(32, 96):
        rows = G.get(chr(code), ['00000'] * 7) + ['00000']
        for r in rows:
            font.append(sum(((1 if b == '1' else 2) << (14 - 2 * x)) for x, b in enumerate(r.ljust(8, '0'))))
    return font


def main():
    out = ['/* Genere par convert.py - ne pas editer. */', f'#define TILE_BASE {TILE_BASE}',
           f'#define SPR_BASE {SPR_BASE}', f'#define FONT_BASE {FONT_BASE}', f'#define NTAB {len(TABLEAUX)}',
           f'#define NDIFF {NDIFF}']

    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    rep = []
    (HERE / 'build').mkdir(exist_ok=True)
    nts, boxes = [], []
    for ti, (nom, titre) in enumerate(TABLEAUX):
        T = tableau(nom, 9 + ti)
        nt = len(T['patterns'])
        assert nt <= SPR_BASE - TILE_BASE, (nom, nt)
        nts.append(nt)
        out.append(arr(f'T{ti}_TILES', [w for p in T['patterns'] for w in tile_words(p)]))
        # carte 19 rangees x 20 : 0..8 original, 9 vide, 10..18 copie
        mp = T['mapA'] + [0] * 20 + T['mapB']
        out.append(arr(f'T{ti}_MAP', mp))
        # palettes : 20 bandes x 32 mots (bande 9 vide, 19 = factice)
        pl = []
        for b in range(20):
            src = T['pals'][b] if b < 9 else (T['pals'][b - 10] if 10 <= b < 19 else [[0, 0, 0, 0]] * 8)
            pl += [w for p in src for w in p]
        out.append(arr(f'T{ti}_PAL', pl))
        bgb = T['bgs'] + [0] + T['bgs']
        out.append(arr(f'T{ti}_BG', [bgb[0]] + [bgb[(j - 1) >> 3] for j in range(1, 152)]))
        for x0, y0, x1, y1, op, vis in T['boites']:
            boxes += [x0, y0, x1, y1]
        rep.append(dict(nom=nom, tuiles=nt, erreurs=[(int(a), int(b), int(c), int(d), op, vis)
                                                    for a, b, c, d, op, vis in T['boites']],
                        expA=[[word(T['expA'][y, x]) for x in range(W)] for y in range(H)],
                        expB=[[word(T['expB'][y, x]) for x in range(W)] for y in range(H)]))
        # apercu : original / copie (+ boites)
        ap = np.concatenate([T['expA'], np.zeros((8, W, 3), int), T['expB']]) * 17
        img = Image.fromarray(ap.astype(np.uint8)).resize((W * 3, 152 * 3), Image.NEAREST)
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        for x0, y0, x1, y1, *_ in T['boites']:
            d.rectangle([x0 * 3 - 2, (y0 + 80) * 3 - 2, x1 * 3 + 4, (y1 + 80) * 3 + 4], outline=(255, 0, 255))
        img.save(HERE / 'build' / f'apercu_{ti}.png')
        print(titre, ':', nt, 'tuiles ; erreurs', [(op, vis) for *_, op, vis in T['boites']])
    out.append(arr('NT', nts))
    out.append(arr('BOX', boxes, 'u8'))
    nd, nst = [], []
    for _, titre in TABLEAUX:
        nst.append(len(nd)); nd += [ord(c) for c in titre] + [0]
    out.append(arr('TNOM', nd, 'u8')); out.append(arr('TNOM_ST', nst))
    out.append(arr('SPR_TILES', sprites()))
    out.append(arr('FONT', police()))
    (HERE / 'src').mkdir(exist_ok=True)
    tmp = HERE / 'src' / 'assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(HERE / 'src' / 'assets.h')
    (HERE / 'build' / 'convert.json').write_text(json.dumps(rep), encoding='ascii')
    print('assets.h ecrit')


if __name__ == '__main__':
    main()
