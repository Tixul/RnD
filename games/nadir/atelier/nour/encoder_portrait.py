"""Portrait de Nour -> portrait.h : 2 plans, 8x8 cases, fond 0x113, meme encodeur exact que le titre.   py -3.11 -B encoder_portrait.py"""
import sys
from pathlib import Path
I = Path(__file__).resolve().parent; sys.path[:0] = [str(I), str(I.parent / 'titre')]
import encoder as X
import portrait as P
X.R, X.C = 8, 8; ETATS = ('NEUTRE', 'CLIN', 'PARLE'); X.E = [P.nour(e) for e in ETATS]
X.K = [[tuple(tuple(g[r * 8 + y][c * 8 + x] for x in range(8)) for y in range(8)) for r in range(8) for c in range(8)] for g in X.E]
r = X.ranger(P.FOND, 1500); _, P2, P1, T, cartes = min((X.coder(P.FOND, r, g) for g in range(60)), key=lambda s: len(s[3]))
inv = {n: t for t, n in T.items()}
for (a, b), g in zip(cartes, X.E):                         # relecture independante de l'encodeur
    for i in range(64):
        for y in range(8):
            for x in range(8):
                v = P.FOND
                for w, pal in ((a[i], P2), (b[i], P1)):
                    if w & 511:
                        k = inv[w & 511][7 - y if w & 0x4000 else y][7 - x if w & 0x8000 else x]; v = pal[w >> 9 & 15][k - 1] if k else v
                assert v == g[i // 8 * 8 + y][i % 8 * 8 + x], (i, x, y)
bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; pal = lambda Q: [v for p in Q for v in ([0] + [bgr(c) for c in p] + [0] * 3)[:4]]
tab = lambda n, d, k=8: f'static const u16 __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
o = f'/* Genere par nadir/atelier/nour/encoder_portrait.py - ne pas editer. 64x64, 2 plans, plan 1 devant. Mots : tuile 1..{len(T)}, palette << 9, miroirs 0x8000 / 0x4000. Etats : NEUTRE, CLIN, PARLE. */\n#define NOUR_NT {len(T)}\n#define NOUR_FOND 0x{bgr(P.FOND):04X}\n'
o += tab('NOUR_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for t in T for l in t]) + tab('NOUR_PAL2', pal(P2), 4) + tab('NOUR_PAL1', pal(P1), 4)
for n, (a, b) in zip(ETATS, cartes): o += tab(f'NOUR_{n}2', a) + tab(f'NOUR_{n}1', b)
(I / 'portrait.h').write_text(o, encoding='ascii'); print('tuiles', len(T), 'palettes', len(P2), '+', len(P1), '; 0 ecart sur 3 etats')
