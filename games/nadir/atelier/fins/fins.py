"""FINS : image commune, puis la meme vue de toit en A (Nour est restee) et en B (elle est partie : sac, lampe allumee, hublot eclaire).
    py -3.11 -B fins.py -> fins.h, attendu_FIN*_x1.png, fins_planche.png       d'apres 10a g3, 10b g3, 10c g1 (flamme froide, aucune coque rouge)"""
import math, random, sys
from pathlib import Path
from PIL import Image
I = Path(__file__).resolve().parent; sys.path[:0] = [str(I.parent / 'ecrans')]
import ecrans as E, codeur, police
FOND, N, M0, M1, M2, LIS = 0x113, 0x012, 0x124, 0x236, 0x347, 0x58B
CADRE, VIF, GIVRE = 0xACE, 0x7EE, 0xDFF
CIEL = ((0, FOND), (24, 0x225), (40, 0x437), (48, 0x747), (56, 0xB55), (64, 0xE85), (72, 0xFB6))       # la nuit s'en va par le haut


def ciel(e, graine):
    for k, (y, c) in enumerate(CIEL):
        e.R(c, 0, y, 160, 152 - y)
        if k:                                                    # bord en longs nuages plats, periode 80 px : peu de tuiles
            r = random.Random(graine + k)
            for j in range(2):
                a = r.randrange(80); w = r.randrange(22, 40) - 8 * j
                for x in range(a, a + w):
                    for q in (0, 80): e.R(c, (x + q) % 160, y - 3 - 2 * j, 1, 1 + (j == 0) * 1)
    for x, y in ((9, 7), (31, 17), (52, 5), (70, 13), (92, 19), (146, 9), (151, 21), (18, 27)): e.X(CADRE if x % 2 else LIS, x, y)


def tours(e, base, L, c, bord, fen=None):
    """silhouettes ; le jour est derriere : seul un lisere"""
    for x, w, h in L:
        e.R(c, x, base - h, w, h)
        if bord: e.R(bord, x, base - h, w, 1)
        if fen:
            for y in range(base - h + 4, base - 3, 5):
                for a in range(x + 2, x + w - 3, 4):
                    if (a * 7 + y * 3) % 11 < 4: e.R(fen, a, y, 2, 1)


def arche(e, x, y, hublot, g=True):
    """x = axe, y = pointe ; 19 x 42 (grande) ou 11 x 27"""
    if g:
        e.P(N, (x, y - 1), (x + 7, y + 11), (x + 7, y + 25), (x + 11, y + 34), (x + 11, y + 40), (x - 11, y + 40), (x - 11, y + 34), (x - 7, y + 25), (x - 7, y + 11))
        e.P(LIS, (x - 6, y + 26), (x - 10, y + 34), (x - 10, y + 39), (x - 5, y + 36)); e.P(M2, (x + 6, y + 26), (x + 10, y + 34), (x + 10, y + 39), (x + 5, y + 36))
        e.P(CADRE, (x, y + 1), (x - 6, y + 12), (x - 6, y + 36), (x + 6, y + 36), (x + 6, y + 12)); e.P(LIS, (x + 1, y + 2), (x + 6, y + 12), (x + 6, y + 36), (x + 2, y + 36), (x + 2, y + 12)); e.R(M2, x - 5, y + 27, 11, 1); e.R(N, x - 4, y + 37, 9, 3)
        e.d.ellipse((x - 5, y + 12, x + 5, y + 22), fill=N); e.d.ellipse((x - 4, y + 13, x + 4, y + 21), fill=GIVRE if hublot else M1)
        if hublot: e.R(M1, x - 1, y + 16, 3, 3); e.R(M1, x - 2, y + 19, 5, 2)       # une silhouette a capuche
    else:
        e.P(N, (x, y - 1), (x + 4, y + 7), (x + 4, y + 17), (x + 7, y + 24), (x + 7, y + 27), (x - 7, y + 27), (x - 7, y + 24), (x - 4, y + 17), (x - 4, y + 7))
        e.P(LIS, (x - 3, y + 18), (x - 6, y + 24), (x - 6, y + 26), (x - 3, y + 24)); e.P(M2, (x + 3, y + 18), (x + 6, y + 24), (x + 6, y + 26), (x + 3, y + 24)); e.P(CADRE, (x, y + 1), (x - 3, y + 8), (x - 3, y + 24), (x + 3, y + 24), (x + 3, y + 8)); e.R(LIS, x + 1, y + 6, 3, 19); e.R(N, x - 1, y + 9, 3, 3)


def flamme(e, x, y0, y1, w0, w1):
    for y in range(y0, y1):
        t = (y - y0) / (y1 - y0); w = w0 + (w1 - w0) * t + (y // 4 % 2) * .8
        for c, k in ((0x4BC, 1), (VIF, .66), (GIVRE, .3))[y < y0 + 8 or 64 <= y and w1 < 3:]:
            v = w * k; e.R(c, round(x - v), y, max(1, round(2 * v) + 1), 1)


def texte(e, L, r0=11):
    for k, t in enumerate(L): e.champ(f'LIGNE_{k + 1}', r0 + 2 * k, 2, 16, t, 'TEXTE')


def commune():
    e = E.Ecran(); ciel(e, 3)
    tours(e, 80, ((0, 14, 9), (18, 9, 15), (30, 12, 6), (45, 8, 12), (100, 10, 9), (113, 7, 17), (124, 14, 7), (142, 9, 13), (152, 8, 8)), 0x425, None)
    flamme(e, 80, 33, 80, 2, 8); arche(e, 80, 6, False, False)
    e.R(M0, 0, 80, 160, 72); tours(e, 84, ((0, 8, 13), (8, 10, 7), (22, 8, 10), (34, 10, 5), (50, 10, 8), (62, 8, 5), (94, 9, 6), (106, 8, 12), (118, 12, 6), (134, 8, 15), (146, 14, 8)), M0, None, M2)
    e.d.ellipse((60, 73, 100, 79), fill=0x4BC); e.d.ellipse((66, 74, 94, 78), fill=GIVRE); e.R(N, 0, 84, 160, 68)
    texte(e, FIN, 12); return e


def nour_dos(e, x, y):
    """de dos, trois quarts, 30 x 54, tete levee vers la droite ; (x, y) = coin haut gauche"""
    P = lambda c, *p: e.P(c, *[(x + a, y + b) for a, b in p]); L = lambda c, *p: e.L(c, *[(x + a, y + b) for a, b in p])
    P(N, (9, 36), (15, 36), (14, 53), (5, 53), (5, 50), (8, 48)); P(N, (15, 36), (21, 36), (21, 49), (25, 51), (25, 53), (15, 53)); e.R(M2, x + 10, y + 41, 1, 9); e.R(M2, x + 17, y + 41, 1, 10); L(M2, (18, 52), (23, 52)); L(M2, (7, 52), (12, 52))
    P(N, (10, 12), (19, 12), (23, 16), (24, 28), (25, 39), (5, 39), (7, 28), (7, 16)); P(M1, (11, 13), (18, 13), (22, 17), (23, 28), (24, 38), (6, 38), (8, 28), (8, 17)); P(M0, (18, 14), (22, 17), (23, 28), (24, 38), (18, 38), (17, 28)); L(M0, (14, 27), (14, 38)); L(M2, (9, 18), (8, 30), (7, 37))
    L(0x4BC, (9, 19), (16, 19)); L(0x4BC, (18, 19), (22, 19))
    P(N, (21, 16), (25, 20), (27, 30), (23, 32), (21, 26)); P(M0, (22, 18), (24, 21), (26, 29), (24, 30), (22, 26)); L(0x4BC, (23, 28), (26, 27)); P(0x855, (24, 30), (26, 29), (26, 32), (24, 32))
    L(N, (18, 13), (6, 28)); L(0x753, (17, 13), (6, 27))
    sac(e, x - 2, y + 26)
    P(N, (12, 0), (17, 0), (20, 3), (21, 7), (19, 12), (10, 13), (8, 9), (8, 4)); P(M1, (12, 1), (17, 1), (19, 4), (20, 7), (18, 11), (11, 12), (9, 9), (9, 4)); P(M2, (12, 1), (15, 1), (12, 4), (10, 9), (9, 9), (9, 4)); L(LIS, (20, 3), (17, 0), (12, 0), (8, 4), (8, 9), (10, 13)); P(M0, (16, 9), (19, 9), (17, 11), (14, 11)); P(0xA76, (19, 4), (21, 5), (20, 8), (19, 8))


def sac(e, x, y):
    """14 x 15"""
    P = lambda c, *p: e.P(c, *[(x + a, y + b) for a, b in p])
    P(N, (0, 1), (12, 0), (13, 13), (1, 14)); P(0x532, (1, 2), (11, 1), (12, 12), (2, 13)); P(0x753, (1, 2), (11, 1), (12, 7), (1, 8)); e.R(N, x + 2, y + 8, 10, 1); e.R(0x4BC, x + 6, y + 7, 2, 3)


def toit(b):
    e = E.Ecran(); ciel(e, 3); X, Y = 122, 4
    flamme(e, X, Y + 40, 74, 4, 2); arche(e, X, Y, b)
    tours(e, 80, ((0, 10, 22), (12, 8, 13), (66, 8, 11), (76, 12, 18), (92, 9, 9), (138, 12, 20), (150, 10, 12)), 0x425, None)
    e.R(M1, 0, 68, 160, 12); e.R(M2, 0, 67, 160, 1); [e.L(M0, (x, 68), (x - 8, 79)) for x in range(52, 176, 24)]; e.R(M0, 0, 80, 160, 72); e.R(LIS, 0, 80, 160, 1); e.R(N, 0, 82, 160, 2)
    if b:
        e.P(0x37B, (52, 74), (98, 69), (102, 79), (52, 77)); e.P(VIF, (52, 74), (76, 72), (78, 78), (52, 77))
        sac(e, 28, 62); e.L(N, (30, 62), (33, 57), (37, 57), (40, 62)); e.L(0x753, (31, 62), (33, 58), (37, 58), (39, 62)); e.R(N, 42, 73, 10, 5); e.R(M2, 43, 74, 6, 2); e.R(GIVRE, 50, 73, 2, 5)
    else:
        e.d.ellipse((26, 74, 56, 79), fill=M0); nour_dos(e, 28, 23)
    texte(e, FINB if b else FINA); return e


FIN = ('L\'ARCHE EST', 'PARTIE. DERRIÈRE', 'ELLE, LE JOUR.'); FINA = ('JE RESTE. IL Y A', 'ENCORE DU', 'COURRIER À', 'PORTER.'); FINB = ('TROIS LETTRES', 'N\'AVAIENT PLUS', 'PERSONNE. JE LES', 'EMPORTE.')


def monter(e):
    im = e.im.copy()
    for nom, r, c, k, t, p, _ in e.champs: E.ecrire(im, r, c, t, p)
    return im


if __name__ == '__main__':
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; pal = lambda P: [v for p in P for v in ([0] + [bgr(c) for c in p] + [0] * 3)[:4]] or [0]
    tab = lambda n, d, k=20: f'static const u16 __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
    F = {'FIN': commune(), 'FINA': toit(False), 'FINB': toit(True)}; pl = Image.new('RGB', (1470, 640), (40, 40, 48))
    for k, (n, e) in enumerate(F.items()): im = E.rgb(monter(e)); im.save(I / f'attendu_{n}_x1.png'); pl.paste(im.resize((480, 456), 0), (490 * k, 0)); pl.paste(im, (490 * k, 470))
    pl.save(I / 'fins_planche.png')
    o = '/* Genere par nadir/atelier/fins/fins.py - ne pas editer. Inclure ecrans.h d abord (police, palettes de texte). FINA et FINB partagent les tuiles et les palettes FINAB. */\n'; ko = False
    for n, L in (('FIN', ('FIN',)), ('FINAB', ('FINA', 'FINB'))):
        codeur.C = 20 * len(L); g = [sum(l, []) for l in zip(*(F[m].grille() for m in L))]; t = {(r, c + 20 * k) for k, m in enumerate(L) for r, c in F[m].t}
        S = [({g[r * 8 + y][c * 8 + x] for y in range(8) for x in range(8)} - {FOND}, r, c, (r, c) in t) for r in range(19) for c in range(codeur.C)]; print(n, 'cases >', [(r, c, [f'{v:03X}' for v in s]) for s, r, c, w in S if len(s) > (3 if w else 6)])
        try: P2, P1, D, c2, c1 = codeur.coder(g, t, FOND, 16, 11)
        except AssertionError as x: print(n, 'KO', str(x)[:200]); ko = True; continue
        print(n, 'tuiles', len(D), 'palettes', len(P2), '+', len(P1), 'avec police', len(D) + len(police.ORDRE))
        o += f'\n/* ---- {n} */\n#define {n}_NT {len(D)}\n#define {n}_NP2 {len(P2)}\n#define {n}_NP1 {len(P1)}\n' + tab(n + '_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for q in D for l in q], 8) + tab(n + '_PAL2', pal(P2), 4) + tab(n + '_PAL1', pal(P1), 4)
        for k, m in enumerate(L):
            for z, c in ((2, c2), (1, c1)): o += tab(f'{m}_CARTE{z}', [c[r * codeur.C + 20 * k + x] for r in range(19) for x in range(20)])
            for q, r, c, w, s, p, _ in F[m].champs: o += f'#define {m}_{q}_R {r}\n#define {m}_{q}_C {c}\n#define {m}_{q}_N {w}   /* TX_{p}, ex. "{s}" */\n'
    if not ko: (I / 'fins.h').write_bytes(__import__('unicodedata').normalize('NFD', o).encode('ascii', 'ignore')); print('fins.h ecrit')
