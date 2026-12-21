"""NOUR, portrait 64x64 de briefing, redessine d'apres 2d g2. Etats : NEUTRE, CLIN (yeux fermes), PARLE (bouche ouverte).
    py -3.11 -B portrait.py -> portrait_x1.png, portrait_planche.png"""
from pathlib import Path
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent
FOND, CAP, CAPO, CAPC, LIS, NOIR, CHEV = 0x113, 0x236, 0x124, 0x347, 0x37B, 0x012, 0x223
P1, P2, P3, LEV, CYAN, BLANC, ECLAT = 0xA76, 0x855, 0x534, 0xB66, 0x5CC, 0xBCE, 0xFFF
C = {'.': None, 'n': NOIR, 'b': BLANC, 'e': ECLAT, '1': P1, '2': P2, '3': P3, 'l': LEV, 'h': CHEV, 'c': CYAN}
OEIL = ["...22222..", "..3333333.", ".nnnnnnnn.", "nnbnennbn.", ".3bbnnb3..", "...2222..."]      # oeil gauche ; le droit = miroir, sauf l'eclat
CLIN = ["..........", "...22222..", ".22222222.", "nn2222222.", "..nnnnnnn.", "...3333..."]
SOURCIL = ["....nnnn...", "..nnnnnnn..", ".nn....nnn."]
NEZ = ["..2..", "..22.", "...2.", "...22", "1..22", "11.22", "1n2n3", ".333."]
BOUCHE = ["...22.22...", "..lllllll..", "nnn2nnn2nnn", ".lll11lll..", "..2llll2...", "....33....."]
PARLE = ["...ll.ll...", "..lllllll..", ".nnbbbbbnn.", ".nnnnnnnnn.", "..nnlllnn..", "..lnnnnnl..", "...lllll...", "....333...."]


def pose(im, m, x, y, miroir=False):
    for j, r in enumerate(m):
        for i, c in enumerate(r[::-1] if miroir else r):
            if C[c] is not None: im.putpixel((x + i, y + j), C[c])


def nour(etat='NEUTRE'):
    im = Image.new('I', (64, 64), FOND); d = ImageDraw.Draw(im); P = lambda c, *p: d.polygon(p, fill=c); L = lambda c, *p: d.line(p, fill=c)
    ext = [(22, 0), (17, 3), (13, 8), (11, 15), (9, 24), (6, 33), (3, 42), (2, 46), (4, 51), (8, 56), (3, 57), (0, 59), (0, 63), (63, 63), (63, 59), (60, 57), (57, 56), (61, 51), (62, 46), (60, 39), (57, 30), (55, 20), (52, 9), (47, 3), (43, 0)]
    P(CAP, *ext); P(CAPO, (43, 0), (47, 3), (52, 9), (55, 20), (57, 30), (60, 39), (62, 46), (61, 51), (57, 56), (54, 53), (57, 46), (54, 34), (51, 22), (46, 10), (38, 4))   # cote droit a l'ombre
    P(CAPO, (13, 55), (24, 60), (40, 61), (52, 55), (63, 60), (63, 63), (0, 63)); P(CAP, (2, 60), (9, 57), (20, 61), (24, 63), (0, 63))
    P(CAPC, (20, 6), (16, 14), (13, 26), (10, 37), (12, 38), (16, 25), (20, 14), (27, 5), (34, 2), (27, 2)); P(CAPC, (6, 46), (8, 51), (14, 55), (12, 51), (9, 45))
    L(LIS, *ext[:10]); L(LIS, *ext[10:13])
    P(NOIR, (30, 5), (37, 5), (43, 8), (47, 14), (51, 24), (54, 37), (57, 47), (53, 53), (45, 57), (20, 57), (13, 53), (8, 47), (11, 37), (14, 26), (18, 15), (24, 8))
    P(P2, (24, 45), (43, 45), (43, 57), (38, 59), (31, 59), (24, 57)); P(P3, (25, 48), (30, 54), (36, 54), (43, 48), (43, 57), (40, 58), (34, 57), (27, 53))
    P(P1, (30, 13), (38, 12), (43, 15), (46, 22), (47, 30), (47, 39), (44, 46), (36, 53), (30, 53), (24, 48), (20, 41), (18, 33), (19, 27))
    P(P2, (40, 13), (43, 15), (46, 22), (47, 30), (47, 39), (44, 46), (36, 53), (33, 53), (40, 46), (43, 39), (44, 31), (43, 22)); P(P2, (48, 27), (51, 28), (50, 35), (48, 38))
    P(NOIR, (22, 9), (37, 8), (43, 11), (42, 14), (36, 12), (31, 14), (28, 19), (25, 23), (19, 28), (17, 36), (15, 30), (17, 18)); L(NOIR, (28, 17), (29, 22)); L(NOIR, (41, 12), (46, 19))
    P(CHEV, (24, 12), (29, 11), (24, 17), (19, 25), (18, 22), (20, 16)); L(CHEV, (13, 40), (14, 47), (18, 52))
    L(CYAN, (18, 33), (20, 41), (24, 48), (30, 53)); L(CYAN, (19, 35), (21, 42), (24, 47)); L(CYAN, (24, 50), (24, 55))
    o = CLIN if etat == 'CLIN' else OEIL
    pose(im, SOURCIL, 20, 23); pose(im, SOURCIL, 36, 23, True); pose(im, o, 20, 26); pose(im, o, 37, 26, True)
    if o is OEIL: im.putpixel((42, 29), NOIR); im.putpixel((41, 29), ECLAT)
   
    pose(im, NEZ, 31, 32); pose(im, PARLE if etat == 'PARLE' else BOUCHE, 28, 42 if etat == 'PARLE' else 43)
    return [[im.getpixel((x, y)) for x in range(64)] for y in range(64)]


def rgb(g):
    im = Image.new('RGB', (64, 64)); im.putdata([tuple(17 * ((c >> s) & 15) for s in (8, 4, 0)) for r in g for c in r]); return im


if __name__ == '__main__':
    e = {n: nour(n) for n in ('NEUTRE', 'CLIN', 'PARLE')}; pl = Image.new('RGB', (1290, 660), (40, 40, 48))
    for i, g in enumerate(e.values()): pl.paste(rgb(g), (520 + 74 * i, 10)); pl.paste(rgb(g).resize((192, 192), 0), (520 + 200 * i, 90))
    rgb(e['NEUTRE']).save(I / 'portrait_x1.png'); pl.paste(rgb(e['NEUTRE']).resize((512, 512), 0), (0, 0))
    pl.save(I / 'portrait_planche.png')
    n = [len({c for g in e.values() for y in range(b, b + 8) for c in g[y][a:a + 8]} - {FOND}) for b in range(0, 64, 8) for a in range(0, 64, 8)]; print('couleurs par case, max', max(n), '(6 permises) ; cases en trop', [(i // 8, i % 8, v) for i, v in enumerate(n) if v > 6])
