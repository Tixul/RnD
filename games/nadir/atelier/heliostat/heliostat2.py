"""L'HELIOSTAT, suite : balle, trois debris-abris, faisceau vertical, eclat sur la lentille, ricochet sur le blindage.
    py -3.11 -B heliostat2.py -> heliostat2.h, heliostat2_planche.png
Chaud = danger (balle, faisceau), froid = nous ou l'abri (debris, eclat, ricochet)."""
import math
from pathlib import Path
from PIL import Image, ImageDraw
import heliostat as H
I = Path(__file__).resolve().parent; rgb = H.rgb
PAL = {'BALLE': (0x510, 0xFB2, 0xFFC), 'DEBRIS': (0x5EE, 0x124, 0x358), 'FROID': (0x025, 0x2BD, 0xDFF), 'FAISCEAU': (0xA31, 0xFB3, 0xFFD)}
g = lambda t: [[0 if c == '.' else int(c) for c in l] for l in t.split()]
BALLE = g('..1111.. .122221. 12233221 12333321 12333321 12233221 .122221. ..1111..')
ECLAT = g('3..2..3. .3.3.3.. ..333..2 23333332 ..33333. .3.33... 3..2.3.. ...2..3.')
RICOCHET = g('........ .2....2. ..2..2.. ...33... .11331.. ........ ........ ........')
# faisceau : bord gauche (le droit = miroir), coeur, pointille ; se repetent de haut en bas
BORD = g('...11223 ..111223 ...11223 ....1223 ...11223 ..111223 ...11223 ...11223')
COEUR = g('33333333 33333333 33333333 33333333 33333333 33333333 33333333 33333333')
POINTILLE = g('...22... ...22... ...22... ...22... ........ ........ ........ ........')


def debris(n):
    """un toit : acier sombre et lisere cyan sur le contour, comme les ombres de la mer de verre : ici, on est protege ; la forme et la nervure des miroirs de la couronne"""
    W = (24, 24, 16)[n]; im = Image.new('L', (W, 16)); d = ImageDraw.Draw(im); P = lambda c, *p: d.polygon(p, fill=c); L = lambda c, *p: d.line(p, fill=c)
    if n == 0:                                                   # plaque hexagonale entiere, vue de trois quarts : dessus clair, tranche epaisse
        P(1, (0, 5), (5, 0), (18, 0), (23, 5), (23, 9), (18, 14), (5, 14), (0, 9)); P(3, (1, 5), (5, 1), (18, 1), (22, 5), (18, 8), (5, 8)); P(2, (1, 6), (5, 9), (18, 9), (22, 6), (22, 9), (18, 12), (5, 12), (1, 9))
        L(2, (12, 1), (18, 7)); L(2, (13, 1), (19, 7)); L(2, (5, 9), (5, 12)); L(2, (18, 9), (18, 12)); L(2, (9, 1), (7, 4), (9, 6))
    elif n == 1:                                                 # la meme, cassee net a droite
        P(1, (0, 5), (5, 0), (14, 0), (17, 3), (15, 5), (21, 7), (18, 9), (23, 12), (17, 14), (5, 14), (0, 9)); P(3, (1, 5), (5, 1), (13, 1), (15, 3), (13, 5), (17, 7), (16, 8), (5, 8)); P(2, (1, 6), (5, 9), (16, 9), (20, 12), (16, 12), (5, 12), (1, 9))
        L(2, (8, 1), (13, 7)); L(2, (5, 9), (5, 12)); L(2, (12, 9), (13, 12))
    else:                                                        # un quartier
        P(1, (0, 6), (6, 1), (12, 2), (15, 6), (14, 11), (8, 14), (3, 13), (0, 9)); P(3, (1, 6), (6, 2), (12, 3), (14, 6), (8, 9), (3, 8)); P(2, (1, 7), (3, 9), (8, 10), (14, 7), (13, 10), (8, 12), (3, 12), (1, 9))
        L(2, (8, 2), (11, 7)); L(2, (8, 10), (8, 12))
    return [[im.getpixel((x, y)) for x in range(W)] for y in range(16)]


DEBRIS = [debris(n) for n in range(3)]
if __name__ == '__main__':
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; mots = lambda q: [sum(q[r + y][c + x] << 14 - 2 * x for x in range(8)) for r in range(0, len(q), 8) for c in range(0, len(q[0]), 8) for y in range(8)]
    o = '''/* Genere par nadir/atelier/heliostat/heliostat2.py - ne pas editer. u16 : type de la sequence. Tuiles 8x8, rangee par rangee.
   Sprites : HB_BALLE (HB_PAL_BALLE) ; HB_DEBRIS0, 1 (24x16, 6 tuiles), HB_DEBRIS2 (16x16, 4 tuiles), HB_PAL_DEBRIS ; HB_ECLAT, HB_RICOCHET (HB_PAL_FROID).
   Plan de fond : HB_FAISCEAU = bord gauche (droit = miroir 0x8000), coeur, pointille d annonce ; HB_PAL_FAISCEAU. */
'''
    tab = lambda n, d: f'static const u16 __far {n}[{len(d)}] = {{' + ',\n'.join(','.join(f'0x{v:04X}' for v in d[i:i + 8]) for i in range(0, len(d), 8)) + '};\n'
    o += tab('HB_BALLE', mots(BALLE)) + ''.join(tab(f'HB_DEBRIS{n}', mots(q)) for n, q in enumerate(DEBRIS)) + tab('HB_ECLAT', mots(ECLAT)) + tab('HB_RICOCHET', mots(RICOCHET)) + tab('HB_FAISCEAU', mots(BORD) + mots(COEUR) + mots(POINTILLE)) + ''.join(tab('HB_PAL_' + n, [0] + [bgr(c) for c in p]) for n, p in PAL.items())
    (I / 'heliostat2.h').write_text(o, encoding='ascii')
    def pose(im, q, p, x, y, flip=False):
        for b, l in enumerate(q):
            for a, v in enumerate(l[::-1] if flip else l):
                if v and 0 <= x + a < 160 and 0 <= y + b < 152: im.putpixel((x + a, y + b), rgb(PAL[p][v - 1]))
    def lum(c):
        l = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in [((c >> k) & 15) / 15 for k in (8, 4, 0)]]; y = .2126 * l[0] + .7152 * l[1] + .0722 * l[2]; return 116 * y ** (1 / 3) - 16 if y > .008856 else 903.3 * y
    D = PAL['DEBRIS']; print('clarte : lisere, tranche, dessus', [round(lum(c)) for c in D], '; balle', round(lum(0xFFC)), 'lentilles', [round(lum(q[2])) for q in H.COEUR.values()], '; ecart lisere / ciel', round(lum(D[0]) - lum(H.FOND)), '; lisere / bord de planete', [[round(lum(D[0]) - lum(c)) for c in q] for q in H.ASTRE], '; dessus / ciel', round(lum(D[2]) - lum(H.FOND)))
