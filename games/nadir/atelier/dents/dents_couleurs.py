"""LES DENTS : couleurs par ligne + lointain (256x64, indices 0..3, avec et sans etoile).
    py -3.11 -B dents_couleurs.py  -> lointain_avec.png, lointain_sans.png"""
import math
from pathlib import Path
import numpy as np
from PIL import Image
I = Path(__file__).resolve().parent; N = I.parents[1]; HZ = 62
ANC = dict(SKY=[(0, (3, 1, 6)), (24, (8, 2, 6)), (46, (13, 5, 4)), (61, (15, 9, 4))], SEA=[(62, (13, 7, 5)), (76, (9, 4, 6)), (110, (5, 2, 6))],
           MID=[(32, (14, 8, 5)), (62, (14, 8, 4)), (120, (12, 6, 2))], DARK=[(32, (6, 4, 10)), (62, (5, 4, 10)), (76, (2, 2, 8)), (120, (1, 1, 5))],
           LIT=(15, 13, 8), HAZY=[(7, 3, 7), (15, 9, 2), (15, 15, 10)])
NEUF = dict(SKY=[(0, (1, 1, 4)), (20, (2, 2, 6)), (32, (3, 3, 8)), (41, (5, 5, 9)), (49, (9, 6, 8)), (55, (13, 7, 6)), (61, (15, 11, 5))],
            SEA=[(62, (11, 8, 9)), (72, (7, 6, 10)), (110, (4, 4, 9))],
            MID=[(32, (13, 7, 3)), (62, (13, 7, 2)), (120, (9, 4, 1))], DARK=[(32, (3, 3, 8)), (40, (4, 3, 10)), (62, (4, 3, 10)), (76, (2, 2, 8)), (120, (1, 1, 5))],
            LIT=(15, 12, 5), HAZY=[(5, 4, 9), (10, 6, 9), (12, 14, 15)], ASTRE=[(15, 6, 4), (15, 11, 3), (15, 15, 13)])   # ASTRE : palette a part ; la couronne bat entre (15,6,4) et (13,3,4)
# contour chaud SOMBRE : l'or clair disparait sur la roche doree
MART_ANC = [(0x013, 0x47C, 0x8FF), (0x642, 0x58B, 0xAFF), (0xB73, 0x97A, 0xDFE), (0xFC3, 0xD98, 0xFFD)]
MART = [(0x013, 0x47C, 0x8FF), (0x312, 0x77B, 0xBEF), (0x511, 0xC86, 0xFEC), (0x710, 0xFA3, 0xFFD)]


def rampe(p, y):
    for (y0, a), (y1, b) in zip(p, p[1:]):
        if y <= y1: break
    t = min(1, max(0, (y - y0) / (y1 - y0))); return tuple(min(15, max(0, math.floor(a[i] + (b[i] - a[i]) * t + .5))) for i in range(3))


g = lambda t: np.array([[0 if c == '.' else int(c) for c in l] for l in t.split()], np.uint8)
B1 = g("........ ...2.... ..222... 22222222 22122122 11111111 ........ ........")   # petites dents pales
B2 = g("....1... ...11... ..1111.. 22111122 21111112 11111111 ........ ........")   # dent moyenne
LA = g(".....111 ....1111 ...11111 22111111 21111111 11111111 ........ ........")   # pied de lame
PO = g(".......1 .......1 ......11 ......11 ......11 .....111 .....111 .....111")   # pointe de lame, au-dessus de LA
FA = g("1....... 11...... 11...2.. 11122222 11111221 11111111 ........ ........")   # falaise derriere la lame
MOTS = {'a': [(B1, 0, 0)], 'b': [(B1, 0, 1)], 'm': [(B2, 0, 0)], 'n': [(B2, 0, 1)], '>': [(LA, 1, 0), (FA, 0, 0)], '<': [(FA, 0, 1), (LA, 1, 1)], '^': [(LA, 1, 0), (LA, 1, 1)]}
SUITE = 'a>mb<a^nab>>am<bna^mb>ab'    # > lame penchee a droite, < a gauche, ^ grand pic


def astre(a, b):
    """un quart d'etoile 24x24 (a, b = distance au centre) : 3 large coeur blanc, 2 anneau d'or mince, 1 couronne corail a pointes courtes ;
    6 tuiles : rien ne depasse en diagonale dans les tuiles (2,1), (1,2), (2,2)"""
    d = math.hypot(a + .5, b + .5); t = math.atan2(b + .5, a + .5)
    if d < 12: return 3
    if d < 15.3: return 2
    if min(a, b) >= 8 and max(a, b) >= 16: return 0
    return int(d < 18.4 + 1.9 * math.cos(t * 10 + .5) + .8 * math.cos(t * 23))


def lointain():
    p = np.zeros((64, 256), np.uint8); x = 0
    for c in SUITE:
        for b, h, f in MOTS[c]:
            p[56:64, x:x + 8] = b[:, ::-1] if f else b
            if h: p[48:56, x:x + 8] = PO[:, ::-1] if f else PO
            x += 8
    assert x == 256, x
    et = np.zeros((8, 8), np.uint8); et[2, 5] = 3                                          # 13e tuile : une etoile froide ; 4 places par les miroirs
    for r, c, f in ((1, 1, 0), (2, 4, 3), (1, 7, 2), (3, 9, 1), (2, 11, 0), (1, 20, 1), (3, 21, 2), (2, 23, 3), (1, 26, 0), (3, 28, 1), (2, 30, 2)):
        t = et[:, ::-1] if f & 1 else et; p[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = t[::-1] if f & 2 else t
    s = p.copy()
    for y in range(48):
        for x in range(104, 152): s[y, x] = astre(int(abs(x + .5 - 128)), int(abs(y + .5 - 24)))
    return s, p


def tuiles(*ps):
    m = set()
    for p in ps:
        for y in range(0, 64, 8):
            for x in range(0, 256, 8):
                t = p[y:y + 8, x:x + 8]; m.add(min(v.tobytes() for v in (t, t[::-1], t[:, ::-1], t[::-1, ::-1])))
    return len(m)


def L(c):
    l = [v / 15 for v in c]; l = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in l]
    y = .2126 * l[0] + .7152 * l[1] + .0722 * l[2]; return 116 * y ** (1 / 3) - 16 if y > .008856 else 903.3 * y


h = lambda c: (c >> 8, c >> 4 & 15, c & 15)


if __name__ == '__main__':
    s, p = lointain(); print('tuiles differentes, vide compris :', tuiles(s, p))
    for nom, q in (('avec', s), ('sans', p)):
        im = Image.fromarray(q, 'P'); im.putpalette([0, 0, 0] + [17 * v for c in NEUF['HAZY'] for v in c]); im.save(I / f'lointain_{nom}.png')
        r = np.where((np.arange(64) < 48)[:, None] & (abs(np.arange(256) - 127.5) < 24)[None] & (q > 0), q + 3, q).astype(np.uint8); v = Image.fromarray(r, 'P'); v.putpalette([0, 0, 0] + [17 * v for c in NEUF['HAZY'] + NEUF['ASTRE'] for v in c]); v.save(I / f'vue_{nom}.png')
