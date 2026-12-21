"""Logo NADIR, dessine a la taille native (116 x 34) : lettres taillees comme les Dents, chaque trait = une face claire (L, a gauche)
et une face d'ombre (D, a droite) ; seules les pointes attrapent l'or. rendu() -> tableau [y][x] de 0xRGB ou None."""
import math
S = lambda x: [('L', [(x, 30), (x, 5), (x + 3, 0), (x + 3, 30)]), ('D', [(x + 3, 0), (x + 7, 6), (x + 7, 30), (x + 3, 30)])]
LETTRES = [
    (22, S(0) + [('D', [(3, 0), (8, 5), (18, 24), (18, 30), (14, 30), (5, 12)]), ('L', [(15, 30), (15, 7), (19, 1), (19, 30)]), ('D', [(19, 1), (22, 6), (22, 30), (19, 30)])]),
    (27, [('L', [(0, 30), (13, -4), (13, 8), (7, 30)]), ('D', [(13, -4), (27, 30), (19, 30), (13, 8)]), ('D', [(8, 21), (18, 21), (19, 25), (7, 25)])]),
    (22, S(0) + [('L', [(3, 0), (14, 4), (22, 12), (16, 14), (12, 10), (6, 9)]), ('D', [(22, 12), (22, 20), (13, 30), (7, 30), (7, 25), (11, 25), (16, 19), (16, 14)])]),
    (8, [('L', [(0, 30), (0, 6), (4, -3), (4, 30)]), ('D', [(4, -3), (8, 5), (8, 30), (4, 30)])]),
    (23, S(0) + [('L', [(3, 0), (15, 3), (21, 9), (15, 10), (12, 8), (6, 8)]), ('D', [(21, 9), (20, 14), (14, 19), (7, 19), (7, 14), (12, 14), (15, 11), (15, 10)]), ('D', [(10, 18), (16, 17), (23, 30), (16, 30)])])]
OR = {'L': (0xFFC, 0xFD6), 'D': (0xEA4, 0xB73)}
CORPS = {'L': (0xBDF, 0x8AD, 0x57B, 0x348), 'D': (0x57A, 0x358, 0x236, 0x124)}


def dedans(P, x, y):
    k = False
    for (a, b), (c, d) in zip(P, P[1:] + P[:1]):
        if (b > y) != (d > y) and x < a + (y - b) / (d - b) * (c - a): k = not k
    return k


def rendu():
    W = sum(l for l, _ in LETTRES) + 4 * 4; o = [[None] * (W + 2) for _ in range(37)]; x0 = 1
    for l, tr in LETTRES:
        for x in range(l):
            for y in range(-5, 31):
                n = {'L': 0, 'D': 0}
                for i in range(16):
                    px, py = x + (i % 4 + .5) / 4, y + (i // 4 + .5) / 4; f = None
                    for t, P in tr:
                        if dedans(P, px, py): f = t
                    if f: n[f] += 1
                if n['L'] + n['D'] < 8: continue
                t = 'L' if n['L'] >= n['D'] else 'D'
                lim = 4 + (x * 5 + l) % 3 + (0 if t == 'L' else -2)
                c = OR[t][0 if y < lim - 3 else 1] if y < lim else CORPS[t][min(3, int((y - lim) / (31 - lim) * 4))]
                o[y + 6][x0 + x] = c
        x0 += l + 4
    v = lambda x, y: 0 <= x < W + 2 and 0 <= y < 37 and o[y][x] is not None
    return [[c if c is not None else 0x001 if any(v(x + a, y + b) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) else None for x, c in enumerate(r)] for y, r in enumerate(o)]


if __name__ == '__main__':
    from pathlib import Path
    from PIL import Image
    o = rendu(); im = Image.new('RGB', (160, 48), (17, 17, 68)); x0 = (160 - len(o[0])) // 2
    for y, r in enumerate(o):
        for x, c in enumerate(r):
            if c is not None: im.putpixel((x0 + x, 5 + y), tuple(17 * ((c >> s) & 15) for s in (8, 4, 0)))
    p = Image.new('RGB', (960 + 170, 288)); p.paste(im.resize((960, 288), 0), (0, 0)); p.paste(im, (965, 10)); p.save(Path(__file__).resolve().parent / 'logo_apercu.png')
