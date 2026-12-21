"""Cherche les hauteurs des 17 pates de VESPER. usage : ville_cherche.py <graine> <essais>  -> build/ville_<graine>.json
Pour chaque avenue : meilleur trajet (cherche les ombres, virages possibles) et trajet droit au milieu, vol au ras, difficulte normale."""
import sys, json, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from vesper import *
LAT = np.arange(-7, 8)                      # voies possibles autour de l'axe
def axe(d, k0, n):
    """points (longueur, voies) le long d'une avenue : d = 1 montante, 2 vers le soleil ; k0 = pate de depart, texels"""
    u, w = (U1, np.array([-U1[1], U1[0]])) if d == 1 else (U2, np.array([-U2[1], U2[0]])); s = np.arange(n)[:, None]; l = LAT[None]
    o = np.array(k0, float)
    return np.floor(o[0] + s * u[0] + l * w[0]).astype(int) % 256, np.floor(o[1] + s * u[1] + l * w[1]).astype(int) % 256
def expo(sun, v=.625, dep=0):
    e = dep; T = []
    for q in np.arange(0, len(sun), v): e = max(0, e - 60) if not sun[int(q)] else e + 36; T.append(e / 64); e = e if e < 6400 else 3200
    return np.array(T)
def meilleur(S, pas=3):
    """moins de soleil possible ; une voie au plus tous les `pas` texels"""
    n = len(S); c = np.zeros((n, len(LAT))); fr = np.zeros((n, len(LAT)), int); c[0] = S[0]
    for s in range(1, n):
        best = c[s - 1].copy(); f = np.arange(len(LAT))
        if s % pas == 0:
            for d in (-1, 1):
                z = np.full(len(LAT), 1e9); z[max(0, -d):len(LAT) - max(0, d)] = c[s - 1][max(0, d):len(LAT) - max(0, -d)] + .15
                ok = z < best; best[ok] = z[ok]; f[ok] += d
        c[s] = best + S[s]; fr[s] = f
    k = int(c[-1].argmin()); v = [k]
    for s in range(n - 1, 0, -1): k = fr[s][k]; v.append(int(k))
    return np.array(v[::-1])
DEP1 = (0., 0.)                             # croisement de depart de l'avenue montante
L1 = round(11.5 * MAILLE); C = TOURNANT
L2 = round(17 * MAILLE)
A1, A2 = axe(1, DEP1, L1), axe(2, C, L2)
def note(hq):
    hm = relief(hq); pl = soleil.plafond(hm, RAYON); r = {}
    for nom, (u, v) in (('monte', A1), ('soleil', A2)):
        S = ~(SOL + 11 < pl[v, u]); b = meilleur(S); e = expo(S[np.arange(len(S)), b]); d = expo(S[:, 7]); pire = max(np.diff(np.flatnonzero(np.r_[True, ~S[np.arange(len(S)), b], True])))
        r[nom] = (float(e.max()), float(e.mean()), float(S[:, 7].mean()), int(((d[1:] < d[:-1] - 20)).sum()), int(pire), float(S[np.arange(len(S)), b].mean()))
    return r
if __name__ == '__main__':
    R = np.random.default_rng(int(sys.argv[1])); CH = np.array([14, 26, 50, 74, 94]); best = None
    hq = R.choice(CH, (NC, 4), p=[.15, .2, .2, .2, .25])
    for (a, b), h in FIXE.items(): hq[a, b] = h
    def cout(hq):
        r = note(hq); c = 0
        for m, a, s, p, x, z in r.values(): c += abs(m - 48) * 1.0 + max(0, .70 - s) * 250 + max(0, 3 - p) * 12 + max(0, x - 40) * 1.5 + max(0, a - 25)
        return c + abs(float((np.asarray(hq) >= 74).mean()) - .40) * 40, r
    c, r = cout(hq)
    for n in range(int(sys.argv[2])):
        h2 = hq.copy()
        for _ in range(R.integers(1, 4)): h2[R.integers(NC), R.integers(4)] = R.choice(CH)
        for (a, b), h in FIXE.items(): h2[a, b] = h
        c2, r2 = cout(h2)
        if c2 <= c: hq, c, r = h2, c2, r2
    print(sys.argv[1], round(c, 1), {k: [round(q, 2) for q in v] for k, v in r.items()}); json.dump(dict(hq=hq.tolist(), c=c), open(D / f'build/ville_{sys.argv[1]}.json', 'w'))
