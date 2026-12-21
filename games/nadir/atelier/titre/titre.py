"""TITRE 160x152 (v2) : trois etages francs. Montagne = silhouette + UNE arete centrale : versant tourne vers l'aube clair, l'autre sombre.
L'or suit le bord interieur, continu depuis le sommet ; peindre(etat) le fait descendre (etat 0..NB_ETATS-1). Logo = logo.py, valide, intouche.
Etoiles qui scintillent, Martinet et voiles de brume sont des sprites : peindre() ne les pose que si sprites=True."""
from pathlib import Path
from PIL import Image, ImageDraw
import logo
I = Path(__file__).resolve().parent
W, H, HZ = 160, 152, 99; NB_ETATS = 6
CIEL = [(0, 0x113), (46, 0x125), (55, 0x236), (64, 0x347), (73, 0x458), (81, 0x669), (87, 0x966), (91, 0xD75), (94, 0xD95)]
OR1, OR2, BRUME, BRUME2, PRES = 0xFE9, 0xD95, 0x569, 0x458, 0x002
LOIN = [(34, 99), (48, 96), (54, 97), (62, 86), (65, 88), (70, 95), (75, 93), (79, 98), (85, 97), (91, 99), (98, 93), (102, 95), (108, 91), (115, 97), (126, 99)]
# (bord interieur du sommet vers le bas, silhouette exterieure du sommet vers le bord d'ecran, arete centrale, clair, sombre, fin de l'or au depart, a la fin)
MONTS = [
    ([(43, 66), (47, 77), (49, 79), (52, 92), (56, 97), (60, 111), (66, 120), (74, 128)], [(43, 66), (38, 76), (30, 84), (20, 94)], [(43, 66), (42, 80), (46, 94), (43, 108), (48, 130)], 0x347, 0x236, 84, 108),
    ([(117, 69), (113, 81), (110, 84), (107, 97), (103, 101), (99, 113), (92, 121), (84, 128)], [(117, 69), (123, 78), (130, 85), (142, 96)], [(117, 69), (119, 83), (114, 97), (117, 110), (112, 130)], 0x347, 0x236, 87, 110),
    ([(19, 47), (24, 63), (27, 66), (31, 84), (36, 90), (40, 108), (47, 116), (54, 130), (62, 136)], [(19, 47), (13, 58), (8, 62), (0, 74)], [(19, 47), (18, 66), (23, 84), (18, 104), (26, 122), (22, 140)], 0x236, 0x124, 72, 106),
    ([(144, 58), (139, 70), (130, 73), (127, 89), (121, 95), (118, 110), (112, 118), (106, 130), (98, 136)], [(144, 58), (148, 66), (153, 63), (160, 72)], [(144, 58), (145, 72), (136, 88), (142, 106), (133, 124), (138, 140)], 0x236, 0x124, 76, 110)]
DEVANT = [(0, 88), (4, 97), (9, 96), (13, 112), (20, 114), (25, 126), (35, 126), (40, 132), (54, 131), (62, 135), (97, 135), (105, 132), (118, 132), (124, 125), (134, 124), (139, 111), (147, 110), (151, 94), (156, 95), (160, 86), (160, 152), (0, 152)]
MARTINET = ["..aa.......aa..", ".abbaa...aabba.", "ab..abbabba..ba", "a.....bcb.....a", "......aba......", ".......a......."]
ETOILES = [(8, 7), (24, 4), (39, 3), (64, 49), (92, 55), (121, 3), (139, 5), (152, 9), (152, 30), (5, 33), (73, 2), (105, 48), (52, 56), (10, 20), (155, 47)]


def bord(pts, y):
    for (a, b), (c, d) in zip(pts, pts[1:]):
        if b <= y <= d: return a + (c - a) * (y - b) / (d - b)


def peindre(etat=0, sprites=True, texte=True):
    im = Image.new('I', (W, H)); d = ImageDraw.Draw(im)
    for (a, c), (b, _) in zip(CIEL, CIEL[1:] + [(HZ, 0)]): d.rectangle((0, a, W, b - 1), fill=c)
    p = im.load()
    for k, (a, c) in enumerate(CIEL[1:]):           # passage d'une teinte a l'autre : une ligne sur deux, un pixel sur deux
        if a < 90:
            for x in range(W):
                if x & 1: p[x, a - 1] = c
                if x % 4 == 0: p[x, a - 2] = c
    d.rectangle((0, HZ, W, H), fill=BRUME); d.polygon(LOIN + [(126, 104), (34, 104)], fill=BRUME2)
    for x in range(34, 126):                         # la menace : une ligne d'or au ras de la crete
        y = next(y for y in range(82, 110) if p[x, y] == BRUME2); p[x, y - 1] = OR1
    for bi, be, ar, cl, so, y0, y1 in MONTS:
        g = bi[0][0] < 80
        d.polygon(bi + [(bi[-1][0], H), (0 if g else W, H)] + be[::-1], fill=so)
        ym = min(ar[-1][1], bi[-1][1]); d.polygon(bi + [(bi[-1][0], H), (ar[-1][0], H)] + ar[::-1], fill=cl)
        fin = y0 + (y1 - y0) * etat / (NB_ETATS - 1)
        for y in range(bi[0][1], H):                # brume : elle mange le pied par paliers francs
            for x in range(W):
                if p[x, y] in (cl, so) and y > 113 + (x // 7 * 5 % 4) + (0 if cl == 0x347 else 11): p[x, y] = BRUME
        for y in range(bi[0][1], int(fin) + 1):
            xe = bord(bi, y)
            if xe is None: break
            t = (fin - y) / (fin - bi[0][1]); la = min(1 + (y - bi[0][1]) * .5, 1 + 4.2 * t ** .7)
            n = max(1, round(la)); av = bord(bi, y - 1); n = max(n, round(abs(xe - av)) + 1) if av is not None else n; xe = round(xe)
            for k in range(n):
                x = xe - k if g else xe + k
                if 0 <= x < W and p[x, y] in (cl, so, OR1, OR2): p[x, y] = OR1 if k < (n + 1) // 2 else OR2
    d.polygon(DEVANT, fill=PRES)
    q = [[p[x, y] for x in range(W)] for y in range(H)]
    if sprites:
        for i, (x, y) in enumerate(ETOILES): q[y][x] = 0xEFF if i % 3 == 0 else 0x79C
        for j, r in enumerate(MARTINET):
            for i, c in enumerate(r):
                if c != '.': q[107 + j][73 + i] = {'a': 0x113, 'b': 0x5BD, 'c': 0xBFF}[c]
    o = logo.rendu(); x0 = (W - len(o[0])) // 2
    for y, r in enumerate(o):
        for x, c in enumerate(r):
            if c is not None: q[7 + y][x0 + x] = c
    return q


def image(g):
    im = Image.new('RGB', (W, len(g))); im.putdata([tuple(17 * ((c >> s) & 15) for s in (8, 4, 0)) for r in g for c in r]); return im


if __name__ == '__main__':
    im = image(peindre()); im.save(I / 'titre_x1.png'); im.resize((W * 3, H * 3), 0).save(I / 'titre_x3.png')
    p = Image.new('RGB', (W * 5 + 180, H * 5)); p.paste(im.resize((W * 5, H * 5), 0), (0, 0)); p.paste(im, (W * 5 + 10, 10))
    for i, e in enumerate((3, 7)): p.paste(image(peindre(e)), (W * 5 + 10, 180 + i * 165))
    p.save(I / 'titre_apercu.png')
    g = peindre(0, False); n = [len({g[y][x] for y in range(b, b + 8) for x in range(a, a + 8)}) for b in range(0, H, 8) for a in range(0, W, 8)]
    print('couleurs par case, max', max(n), '; cases > 7 :', sum(v > 7 for v in n), '; couleurs totales', len({c for r in g for c in r}))
