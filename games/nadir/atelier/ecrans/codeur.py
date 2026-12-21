"""Encodeur exact 2 plans pour les ecrans, avec des CASES DE TEXTE : la, le decor tient sur le plan 2 seul (3 couleurs) et le plan 1 est libre.
coder(g, texte, fond, n1) -> (P2, P1, tuiles, carte2, carte1), relu pixel a pixel. n1 = palettes permises au plan 1 (les dernieres sont au texte)."""
import random
from itertools import combinations
C = 20
H = lambda m: tuple(l[::-1] for l in m)


def coder(g, texte, fond, n2=16, n1=12, essais=300):
    R = len(g) // 8; K = [tuple(tuple(g[r * 8 + y][c * 8 + x] for x in range(8)) for y in range(8)) for r in range(R) for c in range(C)]
    S = [frozenset(v for l in k for v in l) - {fond} for k in K]; T = [(i // C, i % C) in texte for i in range(R * C)]
    err = [(i // C, i % C, len(s)) for i, s in enumerate(S) if len(s) > (3 if T[i] else 6)]
    assert not err, ('cases trop colorees (rangee, colonne, couleurs)', err)
    U = {(s, t) for s, t in zip(S, T) if s}; best = None
    for e in range(essais):
        rnd = random.Random(e); P = ([], []); ok = True
        for s, t in sorted(U, key=lambda u: (-u[1] * 2 - len(u[0]) + rnd.random() * 1.5, sorted(u[0]))):
            m = None
            for n in ([len(s)] if t else range(max(0, len(s) - 3), min(3, len(s)) + 1)):
                for a in combinations(sorted(s), n):
                    a = frozenset(a); cout, pose = 0, []
                    for pl, q, mx in ((0, a, n2), (1, s - a, n1)):
                        o = [(len(q - p), k) for k, p in enumerate(P[pl]) if len(p | q) <= 3] + ([(3.2, -1)] if len(P[pl]) < mx else [])
                        if not q: o = [(0, None)]
                        if not o: break
                        z = min(o); cout += z[0]; pose.append(z[1])
                    if len(pose) == 2 and (m is None or cout + rnd.random() * .5 < m[0]): m = (cout, a, s - a, pose)
            if m is None: ok = False; break
            for pl, q, k in ((0, m[1], m[3][0]), (1, m[2], m[3][1])):
                if k == -1: P[pl].append(set(q))
                elif k is not None: P[pl][k] |= q
        if ok and (best is None or sum(map(len, P)) < sum(map(len, best))): best = P
    assert best, 'pas assez de palettes'
    res = None
    for e in range(12):
        rnd = random.Random(e); P2, P1 = ([rnd.sample(sorted(p), len(p)) for p in q] for q in best); D = {}; c2, c1 = [], []
        def trouve(m):
            if not any(map(any, m)): return 0
            for t, b in ((m, 0), (H(m), 0x8000), (m[::-1], 0x4000), (H(m[::-1]), 0xC000)):
                if t in D: return D[t] | b
            return None
        def ajoute(m):
            v = trouve(m)
            if v is None: D[m] = len(D) + 1; v = D[m]
            return v
        for i, k in enumerate(K):
            b = None
            for a, p in enumerate(P2 or [[]]):
                for z, q in enumerate([[]] if T[i] else P1 or [[]]):
                    if S[i] <= set(p) | set(q):
                        t2 = tuple(tuple(p.index(v) + 1 if v in p else 0 for v in l) for l in k); t1 = tuple(tuple(q.index(v) + 1 if v in q and v not in p else 0 for v in l) for l in k)
                        n = (trouve(t2) is None) + (trouve(t1) is None)
                        if b is None or n < b[0]: b = (n, a, z, t2, t1)
            w = ajoute(b[3]); c2.append(w | b[1] << 9 if w else 0); w = ajoute(b[4]); c1.append(w | b[2] << 9 if w else 0)
        if res is None or len(D) < len(res[2]): res = (P2, P1, D, c2, c1)
    assert len(res[2]) <= 511, ('trop de tuiles', len(res[2]))
    inv = {n: t for t, n in res[2].items()}
    for i, k in enumerate(K):                                                    # relecture
        for y in range(8):
            for x in range(8):
                v = fond
                for w, P in ((res[3][i], res[0]), (res[4][i], res[1])):
                    if w & 511:
                        z = inv[w & 511][7 - y if w & 0x4000 else y][7 - x if w & 0x8000 else x]; v = P[w >> 9 & 15][z - 1] if z else v
                assert v == k[y][x], (i, x, y)
        assert not (T[i] and res[4][i])
    return res
