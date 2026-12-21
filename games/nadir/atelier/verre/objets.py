"""MER DE VERRE, objets d'apres 8e g1 (lame), 8d g1 (epave), 8c g3 (mat, conteneur). Six tailles redessinees (pas reduites), 3 couleurs, jour venant de la GAUCHE et de l'arriere.
    py -3.11 -B objets.py -> verre_objets.h, objets_planche.png
Aucune ombre au sol ici (le jeu la dessine) : seulement un contact sombre au pied. Pas de rouge ni d'or : ces objets abritent."""
from pathlib import Path
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent
S = [1, .76, .57, .42, .3, .2]                       # tailles 0 (pres) a 5 (loin)
O = {'MAT': (1, 4), 'CONTENEUR': (3, 2), 'EPAVE': (3, 2), 'LAME': (2, 3)}          # grille de sprites 8x8 (colonnes, rangees)
PAL = {'MAT': (0x013, 0x47A, 0xCEF), 'CONTENEUR': (0x013, 0x269, 0x6CD), 'EPAVE': (0x013, 0x358, 0x8DD), 'LAME': (0x013, 0x27A, 0xBFF)}


def dessin(n, k):
    """indices 0..3 ; le pied est sur la derniere ligne de la grille, au centre"""
    s = S[k]; W, H = O[n][0] * 8, O[n][1] * 8; im = Image.new('L', (W, H)); d = ImageDraw.Draw(im); cx = W / 2 - .5
    q = lambda p: [(round(cx + (x - (W / 2 - .5)) * s), round(H - 1 + (y - H + 1) * s)) for x, y in p]
    P = lambda c, *p: d.polygon(q(p), fill=c); L = lambda c, *p: d.line(q(p), fill=c); R = lambda c, a, b, e, f: d.rectangle([v for z in q(((a, b), (e, f))) for v in z], fill=c)
    if n == 'MAT':
        P(1, (3, 0), (4, 0), (6, 4), (6, 20), (1, 20), (1, 4)); P(2, (3, 1), (4, 1), (5, 4), (5, 19), (2, 19), (2, 4)); P(3, (3, 1), (3, 19), (2, 19), (2, 4))
        R(1, 2, 20, 5, 27); R(2, 3, 21, 4, 27); R(1, 0, 27, 7, 31); R(2, 1, 28, 6, 30); L(3, (1, 28), (4, 28))
        if k < 3: L(1, (2, 9), (5, 9)); L(1, (2, 14), (5, 14))
        if k > 3: d.line(q(((4, 1), (4, 30))), fill=2); d.line(q(((3, 1), (3, 14))), fill=3)
    elif n == 'CONTENEUR':                             # de trois quarts, un coin enfonce dans le verre
        P(1, (0, 5), (15, 1), (23, 4), (23, 13), (15, 15), (2, 15), (0, 13)); P(3, (1, 6), (15, 2), (15, 14), (3, 14), (1, 12)); P(2, (16, 2), (22, 5), (22, 12), (16, 14))
        if k < 4:
            for x in range(3, 15, 3): L(2, (x, 6 - x // 4), (x, 13))
        if k < 2: L(1, (9, 7), (11, 5), (12, 8), (14, 7)); L(1, (19, 4), (19, 12))
        L(1, (15, 2), (15, 14)); P(1, (1, 12), (5, 15), (1, 15))
    elif n == 'EPAVE':                                 # fuselage casse : nez plante dans le verre a gauche, bout arrache et ouvert a droite
        P(1, (0, 15), (0, 11), (3, 8), (15, 1), (20, 0), (23, 3), (23, 8), (20, 12), (9, 15)); P(2, (1, 13), (1, 11), (4, 8), (15, 2), (19, 2), (19, 10), (8, 14)); P(3, (1, 11), (4, 8), (15, 2), (18, 2), (17, 5), (5, 11))
        P(2, (18, 2), (20, 1), (22, 4), (22, 8), (20, 11), (18, 10)); P(1, (19, 4), (20, 3), (21, 5), (21, 8), (20, 9), (19, 8))
        if k < 4: L(1, (7, 6), (9, 13)); L(1, (13, 3), (15, 11))
        if k < 2: L(1, (9, 8), (11, 7)); L(1, (4, 10), (5, 9))
        if k < 3: P(1, (6, 6), (4, 1), (6, 1), (10, 4)); L(3, (5, 2), (8, 5))
        P(1, (0, 15), (0, 13), (3, 14), (6, 13), (9, 15))
    else:                                              # trois eclats
        for a in (((0, 9), (2, 6), (4, 8), (8, 23), (4, 23)), ((15, 12), (13, 9), (11, 12), (9, 23), (13, 23)), ((4, 5), (7, 0), (8, 0), (11, 5), (11, 23), (4, 23))): P(1, *a)
        P(2, (1, 9), (2, 7), (3, 9), (6, 22), (5, 22)); P(3, (1, 9), (2, 7), (2, 11)); P(2, (14, 12), (13, 10), (12, 12), (10, 22), (12, 22)); P(3, (12, 12), (13, 10), (12, 15))
        P(2, (5, 6), (7, 1), (10, 6), (10, 22), (5, 22)); P(3, (5, 6), (7, 1), (7, 6), (6, 21), (5, 21)); 
        if k < 4: P(1, (9, 7), (10, 6), (10, 22), (8, 22)); P(1, (1, 23), (3, 20), (6, 22), (9, 20), (12, 22), (14, 20), (15, 23))
    return [[im.getpixel((x, y)) for x in range(W)] for y in range(H)]


rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))
if __name__ == '__main__':
    T, cartes = {}, {}
    for n, (w, h) in O.items():
        for k in range(6):
            g = dessin(n, k); l = []
            for r in range(h):
                for c in range(w):
                    t = tuple(tuple(q[c * 8:c * 8 + 8]) for q in g[r * 8:r * 8 + 8]); l.append(0 if not any(map(any, t)) else T.setdefault(t, len(T) + 1))
            cartes[n, k] = l
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8
    o = f'/* Genere par nadir/atelier/verre/objets.py - ne pas editer. Sprites 8x8. Par objet : 6 tailles (0 = pres), grille COLONNES x RANGEES rangee par rangee, pied au milieu du bas ; tuile 0 = ne rien poser. */\n#define VO_NT {len(T)}\n'
    o += f'static const unsigned short __far VO_TUILES[{8 * len(T)}] = {{\n' + ',\n'.join(','.join(f'0x{sum(v << 14 - 2 * x for x, v in enumerate(l)):04X}' for l in t) for t in T) + '\n};\n'
    for n, (w, h) in O.items(): o += f'#define VO_{n}_W {w}\n#define VO_{n}_H {h}\nstatic const unsigned short __far VO_{n}_PAL[4] = {{0,' + ','.join(f'0x{bgr(c):04X}' for c in PAL[n]) + f'}};\nstatic const unsigned char __far VO_{n}[6][{w * h}] = {{' + ','.join('{' + ','.join(map(str, cartes[n, k])) + '}' for k in range(6)) + '};\n'
    (I / 'verre_objets.h').write_text(o, encoding='ascii'); print('tuiles des objets', len(T), 'sprites par objet', {n: w * h for n, (w, h) in O.items()})
    pl = Image.new('RGB', (1200, 620), (26, 80, 136)); y = 6
    for n, (w, h) in O.items():
        x = 6
        for k in range(6):
            g = dessin(n, k); im = Image.new('RGB', (w * 8, h * 8), (17, 68, 136)); [im.putpixel((a, b), rgb(PAL[n][v - 1])) for b, l in enumerate(g) for a, v in enumerate(l) if v]
            pl.paste(im.resize((w * 32, h * 32), 0) if k < 2 else im.resize((w * 24, h * 24), 0), (x, y)); pl.paste(im, (1000 + k * 26 if k else 1000, y)); x += w * (32 if k < 2 else 24) + 8
        y += h * 32 + 8 if n != 'LAME' else 0
    pl.save(I / 'objets_planche.png')
