"""Scenery objects placed on the islands: trees, houses, sailing boats. Writes build/decor.bin (address 0x2E6000):
2 x 2048 octets : 256 cases de 16 x 16 texels, 2 places : u, v, hauteur, genre (0xFF = rien) ;
2048 octets : 32 caps x 4 quarts de case, les cases en vue, de la plus proche a la plus lointaine : (dv + 8) << 4 | (du + 8), fin 0xFF ;
8 genres x 4 tailles x 32 octets : sprites (mot tuile + attributs, dx, dy, palette, dernier, 0, 0)."""
import math; import numpy as np; import epreuves as E
W = E.W; Z1, Z2 = 13, 46; SAPIN, ROND, MAISON, VOILE, PALMIER, PHARE, ROCHER = range(7); DENSE = 11
T = dict(haut=22, bas=23, sapin=24, rond=25, petit=26, toit=27, mur=28, maison=35, voile=511, palmier=496, phare1=497, phare2=498, phare=499)
def poses(w, e, n):
    r = np.random.default_rng(70 + n); hm, m = w['hm'], w['near']; cases = {}; phares = []
    pu, pv, _ = e['piste']; tu, tv, _ = e['cible']; pris = [o[:2] for k in ('JET', 'DELTA') for o in e[k]['obj']]
    libre = lambda u, v: not (abs(W(u - pu)) < 10 and abs(W(v - pv)) < 46) and math.hypot(W(u - tu), W(v - tv)) > 11
    def pose(u, v, g):
        u, v = u % 256, v % 256; c = cases.setdefault((v >> 4) << 4 | u >> 4, []); h = int(hm[v, u])
        i, j = u >> 4, v >> 4          # never more than DENSE objects in a square of 3 x 3 cells: this bounds the computing time
        if any(sum(len(cases.get(((j + b + q) & 15) << 4 | (i + a + p) & 15, ())) for p in (-1, 0, 1) for q in (-1, 0, 1)) >= DENSE for a in (-1, 0, 1) for b in (-1, 0, 1)): return 0
        if len(c) > 1 or not libre(u, v) or any(math.hypot(W(u - a), W(v - b)) < 4.5 for a, b, *_ in c): return 0
        if g == VOILE:
            if hm[np.ix_([(v + j) % 256 for j in range(-4, 5)], [(u + i) % 256 for i in range(-4, 5)])].any(): return 0
        elif g == PALMIER:
            if m[v, u] != 3 or h < 1 or h > 9: return 0
        elif g == PHARE:
            eau = (hm[np.ix_([(v + j) % 256 for j in range(-7, 8)], [(u + i) % 256 for i in range(-7, 8)])] == 0).mean()
            if m[v, u] not in (2, 3) or not 1 < h < 20 or not .2 < eau < .85 or any(math.hypot(W(u - a), W(v - b)) < 58 for a, b in phares): return 0
            phares.append((u, v))
        elif g == ROCHER:
            if not (m[v, u] == 3 and 1 <= h < 9 or m[v, u] in (5, 6) and h < 60): return 0
        elif h < 4 or m[v, u] in (0, 3, 7) or h > 46 or (g == MAISON and (h > 16 or np.ptp(hm[np.ix_([(v + j) % 256 for j in (-2, 0, 2)], [(u + i) % 256 for i in (-2, 0, 2)])]) > 3)): return 0
        elif m[v, u] > 4 and r.random() < .7: return 0
        c.append((u, v, h, g)); return 1
    for _ in range(3000): pose(*(int(q) for q in r.integers(0, 256, 2)), PHARE)
    vil = 0                                       # hamlets in the fields, then the woods, then the boats
    for _ in range(4000):
        u, v = (int(q) for q in r.integers(0, 256, 2))
        if vil < 9 and pose(u, v, MAISON): vil += 1; [pose(u + int(r.integers(-13, 14)), v + int(r.integers(-13, 14)), MAISON if q < 9 else ROND) for q in range(14)]
    for _ in range(6000):
        u, v = (int(q) for q in r.integers(0, 256, 2)); h = int(hm[v, u]); bois = m[v, u] == 1
        if bois or r.random() < .25: pose(u, v, SAPIN if h > 15 or (n and r.random() < .5) else ROND)
    for _ in range(1500): u, v = (int(q) for q in r.integers(0, 256, 2)); pose(u, v, PALMIER if m[v, u] == 3 and r.random() < .62 else ROCHER)
    for _ in range(260): pose(*(int(q) for q in r.integers(0, 256, 2)), VOILE)
    out = np.full((256, 2, 4), 255, np.uint8)
    for c, L in cases.items():
        for i, o in enumerate(L): out[c, i] = o
    return out
def listes():
    r = np.random.default_rng(1); out = np.full((32, 4, 16), 255, np.uint8); nb = []
    for a in range(32):
        for q in range(4):
            k = 6000; t = (a * 8 + r.uniform(-4, 4, k)) * 2 * math.pi / 256; z = np.sqrt(r.uniform(Z1 ** 2, Z2 ** 2, k)); x = r.uniform(-.63, .63, k) * z
            cu, cv = 8 * (q & 1) + r.uniform(0, 8, k), 8 * (q >> 1) + r.uniform(0, 8, k); u = cu + z * np.sin(t) + x * np.cos(t); v = cv - z * np.cos(t) + x * np.sin(t); D = {}
            for i, j, d in zip((u // 16).astype(int), (v // 16).astype(int), z): D.setdefault((i, j), []).append(d)
            L = sorted((np.mean(d), c) for c, d in D.items() if len(d) > k * .015)[:15]; nb.append(len(L))
            for i, (_, (du, dv)) in enumerate(L): out[a, q, i] = (dv + 8) << 4 | (du + 8)
    print('cases par vue : moyenne', sum(nb) / len(nb), 'max', max(nb)); return out
F = 0x1800; MI = 0x8000
def fiches():
    t = T; S = {(SAPIN, 0): [(t['haut'], -4, -15, 8), (t['bas'], -4, -7, 8), (t['sapin'], -10, -6, 8), (t['sapin'], 3, -5, 8)], (SAPIN, 1): [(t['sapin'], -8, -6, 8), (t['sapin'], -2, -8, 8), (t['sapin'], 4, -6, 8)], (SAPIN, 2): [(t['sapin'], -6, -7, 9), (t['sapin'], 0, -6, 9)],
         (ROND, 0): [(t['rond'], -4, -9, 8), (t['rond'], -10, -6, 8), (t['rond'], 3, -5, 8), (t['petit'], -4, -3, 8)], (ROND, 1): [(t['rond'], -7, -6, 8), (t['rond'], 0, -8, 8), (t['petit'], 6, -5, 8)], (ROND, 2): [(t['petit'], -5, -5, 9), (t['petit'], 0, -6, 9)],
         (MAISON, 0): [(t['toit'], -8, -13, 10), (t['toit'] | MI, 0, -13, 10), (t['mur'], -8, -5, 11), (t['mur'] | MI, 0, -5, 12)], (MAISON, 1): [(t['maison'], -4, -6, 10), (t['petit'], 4, -5, 8)], (MAISON, 2): [(t['maison'], -4, -6, 13)],
         (VOILE, 0): [(t['voile'], -4, -7, 14)], (VOILE, 1): [(t['voile'], -4, -7, 14)], (VOILE, 2): [(t['voile'], -4, -7, 15)]}
    S.update({(PALMIER, 0): [(t['palmier'], -8, -9, 8), (t['palmier'] | MI, 0, -7, 8)], (PALMIER, 1): [(t['palmier'], -4, -7, 8)], (PALMIER, 2): [(t['petit'], -3, -5, 9)],
              (PHARE, 0): [(t['phare1'], -4, -15, 10), (t['phare2'], -4, -7, 10)], (PHARE, 1): [(t['phare1'], -4, -13, 10), (t['phare2'], -4, -7, 10)], (PHARE, 2): [(t['phare'], -4, -7, 13)],
              (ROCHER, 0): [(t['petit'], -5, -6, 4), (t['petit'] | MI, -1, -4, 4)], (ROCHER, 1): [(t['petit'], -3, -5, 4)], (ROCHER, 2): [(t['petit'], -3, -5, 4)]})
    o = bytearray(1024)
    for (g, s), L in S.items():
        for i, (tu, dx, dy, p) in enumerate(L): o[(g * 4 + s) * 32 + i * 8:(g * 4 + s) * 32 + i * 8 + 6] = (tu | F).to_bytes(2, 'little') + bytes((dx & 255, dy & 255, p, i == len(L) - 1))
    return bytes(o)
D = lambda s: [[int(c) for c in r] for r in s.split()]
TUILES = [D('00011000 00013100 00132100 00133210 01332210 00132100 01332210 01333221'), D('13332221 01332210 13332221 13333222 13332221 11222211 00011000 00011000'), D('00010000 00131000 00132100 01332100 01322210 13332210 11222110 00011000'),
          D('00111100 01333210 13333221 13332221 13322221 01222210 00111100 00011000'), D('00000000 00000000 00000000 00110000 01321000 13322100 12221000 01100000'),
          D('00000000 00000000 00000111 00011333 00133222 01332222 13322222 11111111'), D('12222222 12112233 12112211 12222211 11111111 00000000 00000000 00000000'),
          D('00000000 01111100 12222210 12222221 13313310 13313310 11111110 00000000'), D('00030000 00033000 00233000 00233300 02233300 02233330 00010000 01111110'),
          D('01101110 13313221 01332210 13213321 11011011 00010010 00010000 00011000'), D('00011000 00122100 01222210 00133100 01133110 00133100 00133100 00122100'), D('00122100 00133100 00133100 01222210 01222210 01333310 01333310 01111110'), D('00010000 00121000 00131000 00131000 00121000 00131000 01333100 01111100')]
PALS = [[(0x231, 0x382, 0x5D7), (0x463, 0x6A5, 0x9D9), (0x213, 0x34D, 0xDEF), (0x334, 0xCEF, 0x9BC), (0x323, 0x8AB, 0x678), (0x656, 0x89D, 0xDDD), (0x334, 0xCDE, 0xFFF), (0xA87, 0xDDC, 0xFFE)],
        [(0x123, 0x267, 0x4BD), (0x446, 0x57A, 0x8BD), (0x213, 0x33B, 0xACE), (0x324, 0xADF, 0x79C), (0x213, 0x68A, 0x457), (0x647, 0x88C, 0xBCD), (0x313, 0xACE, 0xCEF), (0x757, 0xABD, 0xCDE)]]
def ecrit(iles, p): b = b''.join(poses(w, e, n).tobytes() for n, (w, e) in enumerate(iles)) + listes().tobytes() + fiches(); p.write_bytes(b); print('decor', len(b), [int((np.frombuffer(b[i * 2048:i * 2048 + 2048], np.uint8).reshape(-1, 4)[:, 3] == g).sum()) for i in (0, 1) for g in range(7)])
if __name__ == '__main__':
    from pathlib import Path; ecrit([E.ile(0), E.ile(1)], Path('build/decor.bin'))
