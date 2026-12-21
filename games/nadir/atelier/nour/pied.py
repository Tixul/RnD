"""NOUR en pied, 56x96 (7x12 cases), d'apres 2b g3 ; capuche, peau et meches du portrait accepte. Deux etats : LAMPE eteinte, allumee (lueur froide au sol).
    py -3.11 -B pied.py -> pied.h, pied_planche.png"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent; sys.path[:0] = [str(I), str(I.parent / 'ecrans')]; import codeur
FOND, N, M0, M1, M2, LIS = 0x113, 0x012, 0x124, 0x236, 0x347, 0x37B
P1, P2, CYAN, CUIR, CUIRC, BOTTE, LUEUR = 0xA76, 0x855, 0x5CC, 0x532, 0x753, 0x235, 0xBEE; BLANC = 0xBCE
W, H = 56, 96


def nour(lampe):
    im = Image.new('I', (W, H), FOND); d = ImageDraw.Draw(im); P = lambda c, *p: d.polygon(p, fill=c); L = lambda c, *p: d.line(p, fill=c); X = lambda c, *p: [im.putpixel(q, c) for q in p]
    if lampe: P(0x135, (45, 60), (48, 60), (55, 91), (38, 91)); P(0x37B, (46, 62), (47, 62), (51, 90), (43, 90)); d.ellipse((37, 89, 55, 93), fill=0x37B); d.ellipse((40, 90, 53, 92), fill=LUEUR)
    # jambes : elle marche. Jambe arriere (gauche de l'ecran, dans l'ombre), jambe avant (droite)
    P(N, (17, 62), (27, 62), (25, 74), (22, 84), (21, 92), (10, 92), (10, 88), (14, 86), (15, 76)); P(M0, (18, 62), (26, 62), (24, 73), (16, 74)); P(M0, (16, 76), (23, 75), (20, 85), (20, 90), (12, 90), (12, 89), (15, 87)); L(BOTTE, (16, 76), (15, 86)); L(BOTTE, (16, 75), (23, 74))
    P(N, (27, 62), (38, 62), (39, 74), (39, 88), (44, 91), (44, 95), (30, 95), (30, 76)); P(M0, (28, 62), (37, 62), (38, 73), (31, 73)); P(BOTTE, (31, 76), (38, 76), (38, 89), (43, 92), (43, 94), (31, 94)); L(M2, (31, 75), (38, 75)); L(M2, (32, 77), (32, 93)); L(M1, (33, 94), (42, 94))
    # manteau : epaule gauche plus haute et plus proche, pans qui suivent le pas
    P(N, (18, 20), (33, 20), (39, 25), (41, 40), (43, 66), (35, 68), (13, 66), (14, 40), (12, 26)); P(M1, (18, 21), (32, 21), (38, 26), (40, 41), (42, 65), (34, 67), (15, 65), (16, 40), (14, 27))
    P(M0, (30, 21), (33, 21), (38, 26), (40, 41), (42, 65), (35, 66), (32, 44)); L(M0, (26, 24), (27, 44), (28, 66)); L(M2, (17, 40), (16, 64)); P(M0, (15, 65), (16, 58), (22, 66)); L(M0, (31, 53), (38, 53)); L(M0, (18, 53), (24, 53)); L(N, (28, 58), (29, 67))
    X(CYAN, (28, 30), (28, 37), (29, 44), (29, 51)); L(CYAN, (18, 30), (24, 30)); L(CYAN, (30, 30), (37, 30))
    # bras droit et lampe
    P(N, (35, 23), (41, 28), (46, 48), (47, 54), (41, 55), (37, 38)); P(M0, (36, 25), (40, 29), (44, 47), (41, 49), (38, 37)); L(CYAN, (41, 48), (45, 47)); P(P2, (42, 50), (45, 49), (46, 53), (43, 54))
    P(N, (43, 54), (47, 53), (49, 60), (45, 61)); L(M2, (45, 55), (46, 59)); X(LUEUR if lampe else M2, (46, 60), (47, 60))
    # sangle et sacoche
    L(N, (33, 21), (16, 45)); L(CUIRC, (32, 21), (15, 45)); L(CUIR, (33, 22), (16, 46))
    P(N, (2, 45), (15, 43), (17, 60), (4, 63)); P(CUIR, (3, 46), (14, 44), (16, 59), (5, 61)); P(CUIRC, (3, 46), (14, 44), (15, 51), (4, 53)); L(N, (4, 54), (15, 52)); X(CYAN, (10, 53), (10, 54), (9, 54))
    # bras gauche replie
    P(N, (16, 21), (10, 27), (6, 37), (10, 43), (18, 46), (20, 41), (14, 37), (18, 28)); P(M1, (16, 22), (11, 28), (8, 37), (11, 41), (17, 44), (18, 42), (12, 37), (16, 28)); L(M2, (11, 28), (8, 36)); P(P1, (17, 41), (21, 40), (22, 43), (18, 44))
    # capuche (22 x 20) et visage
    P(N, (24, 1), (30, 1), (35, 5), (37, 11), (35, 18), (34, 22), (17, 22), (16, 17), (17, 9), (20, 4)); P(M1, (24, 2), (30, 2), (34, 6), (35, 11), (33, 17), (32, 20), (18, 20), (18, 16), (19, 9), (21, 5))
    P(M2, (24, 2), (27, 2), (22, 6), (20, 11), (19, 17), (18, 17), (19, 9), (21, 5)); L(LIS, (24, 1), (20, 4), (17, 9), (16, 17)); P(M0, (30, 2), (34, 6), (35, 11), (33, 17), (32, 20), (31, 20), (33, 11), (31, 6))
    P(N, (26, 5), (31, 6), (33, 11), (32, 17), (28, 20), (24, 18), (22, 13), (23, 8)); P(P1, (26, 9), (30, 9), (31, 12), (30, 16), (28, 18), (26, 16), (24, 13), (24, 11)); P(P2, (30, 10), (31, 12), (30, 16), (29, 17), (30, 13))
    L(N, (24, 8), (31, 8)); X(N, (24, 9), (25, 9), (24, 10), (31, 9)); X(N, (25, 12), (27, 12), (29, 12)); X(BLANC, (26, 12), (30, 12)); X(P2, (28, 14), (27, 16), (28, 16)); L(CYAN, (23, 12), (24, 15)); P(M0, (18, 21), (24, 19), (31, 19), (33, 21))
    for y in range(40, 48):                                          # case (5, 3) : 7 couleurs ; le cuir clair de la sangle y rejoint le cuir
        for x in range(24, 32):
            if im.getpixel((x, y)) == CUIRC: im.putpixel((x, y), CUIR)
    return [[im.getpixel((x, y)) for x in range(W)] for y in range(H)]


rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))
if __name__ == '__main__':
    codeur.C = W // 8; E = {'ETEINTE': nour(False), 'ALLUMEE': nour(True)}; pl = Image.new('RGB', (1130, 620), (40, 40, 48))
    for k, g in enumerate(E.values()):
        im = Image.new('RGB', (W, H)); im.putdata([rgb(c) for l in g for c in l]); pl.paste(im.resize((W * 6, H * 6), 0), (10 + 346 * k, 10)); pl.paste(im, (1000 + 60 * k, 10)); pl.paste(im.resize((168, 288), 0), (1000, 120) if k else (1000, 1200))
    pl.save(I / 'pied_planche.png')
    S = [len({v for y in range(r * 8, r * 8 + 8) for v in g[y][c * 8:c * 8 + 8]} - {FOND}) for g in E.values() for r in range(12) for c in range(7)]; print('couleurs par case, max', max(S), [(i % 84 // 7, i % 7, v) for i, v in enumerate(S) if v > 6])
    # encodage : les deux etats cote a cote, une seule banque de tuiles et de palettes
    codeur.C = 2 * W // 8; g = [a + b for a, b in zip(*E.values())]; P2, P1, D, c2, c1 = codeur.coder(g, set(), FOND, 8, 8); bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; n = W // 8
    tab = lambda m, d, k: f'static const unsigned short __far {m}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'; pal = lambda P: [v for p in P for v in ([0] + [bgr(c) for c in p] + [0] * 3)[:4]]
    o = f'/* Genere par nadir/atelier/nour/pied.py - ne pas editer. 7 x 12 cases, 2 plans, plan 1 devant, fond NOUR_FOND. Mots : tuile | palette << 9 | miroirs. Etats : lampe ETEINTE, ALLUMEE. */\n#define NPIED_NT {len(D)}\n#define NPIED_NP2 {len(P2)}\n#define NPIED_NP1 {len(P1)}\n'
    o += tab('NPIED_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for t in D for l in t], 8) + tab('NPIED_PAL2', pal(P2), 4) + tab('NPIED_PAL1', pal(P1), 4)
    for k, e in enumerate(E): o += ''.join(tab(f'NPIED_{e}{z}', [c[r * 2 * n + k * n + x] for r in range(12) for x in range(n)], n) for z, c in ((2, c2), (1, c1)))
    (I / 'pied.h').write_text(o, encoding='ascii'); print('tuiles', len(D), 'palettes', len(P2), '+', len(P1), '; relu sans ecart')
