"""MER DE VERRE : MIROIR au sol (6 tailles), et les 4 objets de objets.py RECADRES sans changer un point, pour lui faire de la place.
    py -3.11 -B miroir_sol.py -> verre_fr.py (a importer par gen_verre.py), miroir_planche.png
FR[type * 6 + taille] = [(tuile, dx, dy)], ancre = centre au sol, types MAT CONTENEUR EPAVE LAME MIROIR. tuile = numero (1 = la premiere) | 0x8000 miroir
gauche-droite | 0x4000 haut-bas : dans `chaine`, t >> 8 met ces bits a leur place."""
from pathlib import Path
from PIL import Image
import objets as O
I = Path(__file__).resolve().parent
ARGENT = (0x236, 0x8AC, 0xFFF)                                   # au repos : l'argent des Miroirs des Dents ; il passe a CHAUD quand l'annonce part
CHAUD = (0x531, 0xFA2, 0xFFB)                                    # la palette chaude de gen_verre.py (rayon)
M = ['''
.....111111.....
...1122222211...
..122333333221..
.12333333333321.
.12333111133321.
1233311331133321
1233313333133321
1233313333133321
1233311331133321
.12333111133321.
.12333333333321.
..122333333221..
...1122222211...
.....112211.....
......1221......
....11111111....''', '''
...111111...
.1122222211.
.1233333321.
123331133321
123313313321
123313313321
123331133321
.1233333321.
.1122222211.
...112211...
....1221....
..11111111..''', '''
..1111..
.122221.
12333321
12311321
12311321
12333321
.122221.
..1111..
.111111.''', '''
.1111.
122221
123321
123321
122221
.1111.
.1111.''', '''
.11.
1221
1331
1221
.11.''', '''
121
232
121''']


def points(n, k):
    if n == 'MIROIR':
        g = M[k].split(); assert len({len(l) for l in g}) == 1; w, h = len(g[0]), len(g); return {(x - w // 2, y - h): int(v) for y, l in enumerate(g) for x, v in enumerate(l) if v != '.'}
    g = O.dessin(n, k); w, h = len(g[0]), len(g); return {(x - w // 2, y - h): v for y, l in enumerate(g) for x, v in enumerate(l) if v}


T = {}
Hf = lambda t: tuple(l[::-1] for l in t)
def cherche(t):
    for q, b in ((t, 0), (Hf(t), 0x8000), (t[::-1], 0x4000), (Hf(t[::-1]), 0xC000)):
        if q in T: return T[q] | b
def pave(p, ox, oy):
    r = {}
    for (x, y), v in p.items(): r.setdefault(((x - ox) // 8 * 8 + ox, (y - oy) // 8 * 8 + oy), {})[x, y] = v
    return [(dx, dy, tuple(tuple(q.get((dx + i, dy + j), 0) for i in range(8)) for j in range(8))) for (dx, dy), q in sorted(r.items(), key=lambda z: (z[0][1], z[0][0]))]


NOMS = ('MAT', 'CONTENEUR', 'EPAVE', 'LAME', 'MIROIR'); FR = {}
for n, k in sorted(((n, k) for n in NOMS for k in range(6)), key=lambda z: z[1]):
    p = points(n, k); best = None
    for ox in range(8):
        for oy in range(8):
            c = pave(p, ox, oy); neuf = []
            for _, _, t in c:
                if cherche(t) is None and not any(q in neuf for q in (t, Hf(t), t[::-1], Hf(t[::-1]))): neuf.append(t)
            if len(c) <= 6 and (best is None or (len(neuf), len(c)) < best[0]): best = ((len(neuf), len(c)), c)
    l = []
    for dx, dy, t in best[1]:
        if cherche(t) is None: T[t] = len(T) + 1
        l.append((cherche(t), dx, dy))
    FR[n, k] = l
inv = {v: t for t, v in T.items()}
for n, k in FR:                                                  # relecture point par point
    r = {}
    for t, dx, dy in FR[n, k]:
        for j in range(8):
            for i in range(8):
                v = inv[t & 511][7 - j if t & 0x4000 else j][7 - i if t & 0x8000 else i]
                if v: r[dx + i, dy + j] = v
    assert r == points(n, k), (n, k)

if __name__ == '__main__':
    mots = [sum(v << 14 - 2 * x for x, v in enumerate(l)) for t in T for l in t]; bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8
    (I / 'verre_fr.py').write_text(f'"""Genere par nadir/atelier/verre/miroir_sol.py - ne pas editer. {len(T)} tuiles. Explications en tete de miroir_sol.py."""\nNT = {len(T)}\nTYPES = {NOMS}\nTUILES = {mots}\nOPAL = {[v for n in NOMS[:4] for v in [0] + [bgr(c) for c in O.PAL[n]]]}\nMIROIR_ARGENT = {[0] + [bgr(c) for c in ARGENT]}\nMIROIR_OR = {[0] + [bgr(c) for c in CHAUD]}\nFR = [\n' + ''.join(f'    {FR[n, k]},   # {n} {k}\n' for n in NOMS for k in range(6)) + ']\n', encoding='ascii')
    print('tuiles', len(T), '(avant : 84 sans miroir)'); [print(f'{n:10} sprites', [len(FR[n, k]) for k in range(6)]) for n in NOMS]
