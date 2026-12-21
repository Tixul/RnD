"""Encodeur EXACT 2 plans du titre : chaque case = fond + 3 couleurs (plan 2) + 3 couleurs (plan 1, dessus). 16 palettes plan 2, 15 plan 1
(la 15 reste au texte). Les NB_ETATS etats de l'or partagent les palettes ; seules des tuiles changent.   py -3.11 -B encoder.py -> titre.h, controle"""
import random
from itertools import combinations
from pathlib import Path
import titre as T
I = Path(__file__).resolve().parent; R, C = 19, 20; N2, N1 = 16, 15
E = [T.peindre(e, False) for e in range(T.NB_ETATS)]


def cases(g): return [tuple(tuple(g[r * 8 + y][c * 8 + x] for x in range(8)) for y in range(8)) for r in range(R) for c in range(C)]


K = [cases(g) for g in E]


def ranger(fond, essais=400):
    S = [frozenset(v for k in K for l in k[i] for v in l) - {fond} for i in range(R * C)]
    if max(map(len, S)) > 6: print(hex(fond), 'cases a plus de 6 couleurs :', [(i // C, i % C, len(s)) for i, s in enumerate(S) if len(s) > 6]); return
    U = sorted({s for s in S if s and not any(s < t for t in S)}, key=lambda s: -len(s)); best = None
    for g in range(essais):
        rnd = random.Random(g); P = ([], []); ordre = sorted(U, key=lambda s: -len(s) + rnd.random() * 1.5); ok = True
        for s in ordre:
            m = None
            for n in range(max(0, len(s) - 3), min(3, len(s)) + 1):
                for a in combinations(sorted(s), n):
                    a = frozenset(a); b = s - a; cout = 0; pose = []
                    for pl, q, mx in ((0, a, N2), (1, b, N1)):
                        o = [(len(q - p), k) for k, p in enumerate(P[pl]) if len(p | q) <= 3]
                        if len(P[pl]) < mx: o.append((3.2 if q else 0, -1))
                        if not q: o = [(0, None)]
                        if not o: break
                        z = min(o); cout += z[0]; pose.append(z[1])
                    if len(pose) == 2 and (m is None or cout + rnd.random() * .5 < m[0]): m = (cout, a, b, pose)
            if m is None: ok = False; break
            for pl, q, k in ((0, m[1], m[3][0]), (1, m[2], m[3][1])):
                if k == -1: P[pl].append(set(q))
                elif k is not None: P[pl][k] |= q
        if ok and (best is None or len(P[0]) + len(P[1]) < len(best[0]) + len(best[1])): best = P
    return S, best


def coder(fond, r, g):
    S, (P2, P1) = r; rnd = random.Random(g); P2 = [rnd.sample(sorted(p), len(p)) for p in P2]; P1 = [rnd.sample(sorted(p), len(p)) for p in P1]; T_ = {}; cartes = []
    def tuile(m):
        if not any(map(any, m)): return 0, 0
        f = [(m, 0), (tuple(l[::-1] for l in m), 0x8000), (m[::-1], 0x4000), (tuple(l[::-1] for l in m[::-1]), 0xC000)]
        for t, b in f:
            if t in T_: return T_[t], b
        T_[m] = len(T_) + 1; return T_[m], 0
    for k in K:
        c2, c1 = [], []
        for i in range(R * C):
            m = None                                  # palettes qui couvrent la case ; prefere le moins de tuiles neuves
            for a, p in enumerate(P2 or [[]]):
                for b, q in enumerate(P1 or [[]]):
                    if S[i] <= set(p) | set(q):
                        t2 = tuple(tuple(p.index(v) + 1 if v in p else 0 for v in l) for l in k[i])
                        t1 = tuple(tuple(q.index(v) + 1 if v in q and v not in p else 0 for v in l) for l in k[i])
                        n = len(T_); s = dict(T_); x2, x1 = tuile(t2), tuile(t1); neuf = len(T_) - n; T_.clear(); T_.update(s)
                        if m is None or neuf < m[0]: m = (neuf, a, b, t2, t1)
                        if neuf == 0: break
                if m and m[0] == 0: break
            assert m, i
            n, f = tuile(m[3]); c2.append(n | f | m[1] << 9); n, f = tuile(m[4]); c1.append(n | f | m[2] << 9 if n else 0)
        cartes.append((c2, c1))
    return fond, P2, P1, T_, cartes


def relire(fond, P2, P1, T_, carte):
    inv = {n: t for t, n in T_.items()}; g = [[fond] * 160 for _ in range(152)]
    for P, c in ((P2, carte[0]), (P1, carte[1])):
        for i, w in enumerate(c):
            if not w & 0x1FF: continue
            t = inv[w & 0x1FF]; p = P[w >> 9 & 15]
            for y in range(8):
                for x in range(8):
                    v = t[7 - y if w & 0x4000 else y][7 - x if w & 0x8000 else x]
                    if v: g[i // C * 8 + y][i % C * 8 + x] = p[v - 1]
    return g


if __name__ == '__main__':
    r = ranger(0x113); s = min((coder(0x113, r, g) for g in range(40)), key=lambda s: len(s[3])); fond, P2, P1, T_, cartes = s
    print('fond', hex(fond), '; palettes', len(P2), '+', len(P1), '; tuiles', len(T_), '; ecarts de pixels', [sum(a != b for l, m in zip(relire(fond, P2, P1, T_, c), g) for a, b in zip(l, m)) for c, g in zip(cartes, E)])
    print('cases qui changent par etat', [sum((a, b) != (c, d) for a, b, c, d in zip(*x, *y)) for x, y in zip(cartes, cartes[1:])])
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8
    def tab(n, d): return f'static const u16 __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' for v in d[i:i + 20]) for i in range(0, len(d), 20)) + '\n};\n'
    pal = lambda P: [v for k in range(16) for v in ([0] + [bgr(c) for c in (P[k] if k < len(P) else [])] + [0] * 3)[:4]]
    o = f'/* Genere par nadir/atelier/titre/encoder.py - ne pas editer. 2 plans, 160x152. Mots de carte : tuile (1..{len(T_)}), palette << 9, miroirs 0x8000 g-d, 0x4000 h-b ; tuile 0 = vide. Plan 1 devant. */\n#define TITRE_NT {len(T_)}\n#define TITRE_FOND 0x{bgr(fond):04X}\n#define TITRE_ETATS {T.NB_ETATS}\n'
    o += tab('TITRE_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for t in T_ for l in t]) + tab('TITRE_PAL2', pal(P2)) + tab('TITRE_PAL1', pal(P1)) + tab('TITRE_CARTE2', cartes[0][0]) + tab('TITRE_CARTE1', cartes[0][1])
    ch, deb = [], [0]
    for x, y in zip(cartes, cartes[1:]):
        for i in range(R * C):
            if (x[0][i], x[1][i]) != (y[0][i], y[1][i]): ch += [i // C << 8 | i % C, y[0][i], y[1][i]]
        deb.append(len(ch) // 3)
    o += '/* or qui descend : pour passer de l\'etat e a e+1, poser les changements DEBUT[e]..DEBUT[e+1]-1 : (rangee << 8 | colonne), mot plan 2, mot plan 1 */\n' + tab('TITRE_OR_DEBUT', deb) + tab('TITRE_OR', ch)
    (I / 'titre.h').write_text(o, encoding='ascii'); print('titre.h', len(o))
