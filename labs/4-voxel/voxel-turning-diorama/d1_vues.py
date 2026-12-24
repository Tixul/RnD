# -*- coding: utf-8 -*-
"""STUDY D1 (voxel_diorama, 22/12/2026), the toolbox of monde.py: a terraced relief rendered OFFLINE in a 3/4 view, lit
(sun, cast shadows, occlusion), outlines, hand-drawn objects placed with their depth; then the NGPC constraint (8x8 cells,
16 palettes of 3 colours + backdrop). Run alone, it compares several settings on one sheet.
    python -B d1_vues.py [N=512]
Output: build/d1_*.png
"""
import math, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
from numba import njit

ICI = Path(__file__).resolve().parent
B = ICI / 'build'


def bruit(rng, p, x, y, n):
    an = rng.random((p, p)) * 2 * math.pi; gx, gy = np.cos(an), np.sin(an); fx, fy = x * p / n, y * p / n
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - x0, fy - y0
    s = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    g = lambda i, j: gx[(y0 + j) % p, (x0 + i) % p] * (tx - i) + gy[(y0 + j) % p, (x0 + i) % p] * (ty - j)
    a = g(0, 0) + (g(1, 0) - g(0, 0)) * s(tx); b = g(0, 1) + (g(1, 1) - g(0, 1)) * s(tx); return a + (b - a) * s(ty)


def lisse(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)


def flou(a, r):
    o = a.copy(); k = 0
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            o = o + np.roll(np.roll(a, i, 0), j, 1); k += 1
    return (o - a) / k


NIV, PAS, STRATE = 7.0, 9.0, True
MAT = ['eau', 'herbe', 'prairie', 'sable', 'roche', 'chemin', 'neige', 'falaise']
# ramps of 4 tones (deep shade, shade, light, highlight) in RGB 0..15 (NGPC colours)
RAMPE = {
    'eau': [(1, 4, 9), (2, 6, 11), (3, 8, 13), (8, 12, 15)],
    'herbe': [(2, 5, 3), (4, 8, 3), (7, 11, 3), (10, 13, 5)],
    'prairie': [(4, 6, 2), (7, 9, 2), (10, 12, 4), (13, 14, 7)],
    'sable': [(9, 7, 4), (12, 10, 6), (14, 13, 9), (15, 15, 12)],
    'roche': [(4, 4, 5), (7, 6, 6), (10, 9, 8), (13, 12, 11)],
    'chemin': [(8, 6, 4), (11, 9, 6), (13, 11, 8), (15, 14, 11)],
    'neige': [(8, 9, 12), (11, 12, 14), (14, 14, 15), (15, 15, 15)],
    'falaise': [(3, 2, 3), (6, 4, 4), (9, 7, 5), (12, 10, 7)],
}


def monde(n=512, graine=11):
    rng = np.random.default_rng(graine); y, x = np.mgrid[0:n, 0:n].astype(float); nz = lambda p, a=x, b=y: bruit(rng, p, a, b, n)
    wx, wy = x + 18 * nz(6), y + 18 * nz(6)
    f = nz(3, wx, wy) + .5 * nz(6, wx, wy) + .25 * nz(12, wx, wy) + .1 * nz(32, wx, wy)
    f = (f - f.min()) / (f.max() - f.min()); mer = .40; e = np.clip((f - mer) / (1 - mer), 0, 1)
    # terraces: steps of 9 units, steep rim; where the ramps are (noise), the step softens
    lv = e * NIV; L = np.floor(lv); fr = lv - L
    rampe = lisse(nz(9), .05, .25)
    raide = lisse(fr, .86, 1.0); doux = lisse(fr, .35, 1.0)
    hter = (L + raide * (1 - rampe) + doux * rampe) * PAS
    crete = (1 - np.abs(nz(10, wx, wy)) * 2.2).clip(0) ** 2
    mont = lisse(e, .62, .95)
    h = np.where(e > 0, 2 + hter + mont * crete * 34, 0.0)
    # river
    rv = np.abs(nz(4, wx, wy)); lit = (rv < .018) & (e > 0) & (e < .5); h = np.where(lit, 0, h)
    h = np.where(h > 0, np.maximum(h, 1.0), 0)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5; g = np.hypot(gx, gy)
    m = np.full((n, n), MAT.index('herbe'), np.int32)
    m[(nz(7) > .12) & (g < .6)] = MAT.index('prairie')
    terre = h > 0
    plage = terre & (flou((~terre).astype(float), 4) > .02) & (h < 6); m[plage] = MAT.index('sable')
    m[(g > .9) & terre] = MAT.index('roche')
    m[(h > 58) & (g < 1.4)] = MAT.index('neige')
    chem = (np.abs(nz(5)) < .010) & terre & (g < .9); m[chem] = MAT.index('chemin')
    m[~terre] = MAT.index('eau')
    # trees: points, on flat grass, in dense woods
    bois = (nz(8) > .08) & terre & (g < .5) & (h > 4) & (h < 50) & ~chem & ~plage
    arbres = []
    for cy in range(0, n, 6):
        for cx in range(0, n, 6):
            i, j = cx + int(rng.integers(0, 5)), cy + int(rng.integers(0, 5))
            if i < n and j < n and bois[j, i] and rng.random() < .8:
                arbres.append((i, j, int(rng.integers(0, 3))))
            elif i < n and j < n and terre[j, i] and g[j, i] < .4 and not chem[j, i] and rng.random() < .015 and h[j, i] > 4:
                arbres.append((i, j, int(rng.integers(0, 3))))
    return h, m, arbres


@njit(cache=True)
def ombre_portee(H, sx, sy, sz):
    n = H.shape[0]; o = np.zeros((n, n), np.bool_)
    for y in range(n):
        for x in range(n):
            z = H[y, x]; px, py = float(x), float(y)
            for k in range(1, 60):
                px += sx; py += sy; z += sz
                ix, iy = int(px), int(py)
                if ix < 0 or iy < 0 or ix >= n or iy >= n: break
                if H[iy, ix] > z + .5:
                    o[y, x] = True; break
                if z > 120: break
    return o


@njit(cache=True)
def projeter(H, a, b, haut):
    """Oblique view towards the north: line = y*a - H*b + offset. For each pixel: y of the ground seen (depth), and 'mur'
    (wall: vertical face turned towards us) or 'dessus' (top), and height of the point seen."""
    n = H.shape[0]; dec = int(math.ceil(H.max() * b)) + 2
    py = np.full((haut, n), -1, np.int32); mur = np.zeros((haut, n), np.bool_); hz = np.zeros((haut, n), np.float32)
    for x in range(n):
        lo = haut
        for y in range(n - 1, -1, -1):
            top = y * a - H[y, x] * b + dec
            t = int(math.floor(top))
            if t < 0: t = 0
            if t < lo:
                for s in range(t, lo):
                    py[s, x] = y
                    d = s - top
                    if d > a + .5:
                        mur[s, x] = True; hz[s, x] = H[y, x] - d / b
                    else:
                        hz[s, x] = H[y, x]
                lo = t
    return py, mur, hz, dec


def arbre_sprite(kind):
    """Small hand-drawn trees (pixel art): 0 round broadleaf 11x13, 1 fir 9x14, 2 bush 7x6. Values: 0 empty,
    1 outline, 2 shade, 3 middle, 4 light, 5 trunk."""
    if kind == 0:
        w, h = 11, 13; s = np.zeros((h, w), np.int32); cx, cy, r = 5, 4.6, 4.8
        for j in range(h):
            for i in range(w):
                d = math.hypot(i - cx, (j - cy) * 1.1)
                if d < r:
                    l = (i - cx + 1.5) * -.5 + (j - cy + 1.5) * -.6
                    s[j, i] = 4 if l > 1.2 else (3 if l > -1.3 else 2)
        s[10:13, 4:7] = 5
        s[9, 4:7] = np.where(s[9, 4:7] == 0, 5, s[9, 4:7])
    elif kind == 1:
        w, h = 9, 14; s = np.zeros((h, w), np.int32)
        for j in range(12):
            half = (j % 4 + j / 2.6) * .9
            for i in range(w):
                if abs(i - 4) <= half * .62:
                    s[j, i] = 4 if i < 4 - half * .2 else (3 if i <= 4 + half * .2 else 2)
        s[12:14, 4] = 5
    else:
        w, h = 7, 6; s = np.zeros((h, w), np.int32)
        for j in range(h):
            for i in range(w):
                if ((i - 3) / 3.4) ** 2 + ((j - 3.2) / 2.8) ** 2 < 1:
                    s[j, i] = 4 if i + j < 4 else (3 if i + j < 7 else 2)
    # outline: around the solid pixels
    o = s.copy()
    for j in range(h):
        for i in range(w):
            if s[j, i] == 0:
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ii, jj = i + di, j + dj
                    if 0 <= ii < w and 0 <= jj < h and s[jj, ii] not in (0,):
                        o[j, i] = 1
    return o


ARBRE = [((1, 2, 2), (2, 5, 2), (3, 8, 2), (6, 11, 3), (6, 4, 2)), ((1, 2, 2), (1, 4, 3), (2, 6, 3), (4, 8, 4), (5, 3, 2)),
         ((1, 2, 1), (3, 6, 2), (5, 9, 2), (8, 12, 3), (5, 3, 2))]


def rendre(h, m, arbres, a=.6, b=1.0, contour=True, eclat=True, tons=4):
    n = h.shape[0]; haut = int(n * a + h.max() * b) + 4
    py, mur, hz, dec = projeter(h.astype(np.float64), a, b, haut)
    # normal and light
    hs = flou(h, 1)
    gx = (np.roll(hs, -1, 1) - np.roll(hs, 1, 1)) * .5; gy = (np.roll(hs, -1, 0) - np.roll(hs, 1, 0)) * .5
    L = np.array([-.55, -.45, .70]); L /= np.linalg.norm(L)
    nrm = np.stack([-gx, -gy, np.ones_like(gx)], -1); nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    lam = nrm @ L
    sh = ombre_portee(h.astype(np.float64), .55 / .7 * 1.0, .45 / .7 * 1.0, .70 / math.hypot(.55, .45) * .9)
    ao = np.clip((h - flou(h, 4)) * .08, -.5, .3)
    lum = lam + ao
    tone = np.digitize(lum, [.55, .78, .93])          # 0..3
    tone = np.where(sh & (h > 0), np.minimum(tone, 0 if tons == 4 else 1), tone)
    eau = m == MAT.index('eau')
    # water: depth (distance to the shore) and shade
    dcote = flou((h > 0).astype(float), 3)
    tone = np.where(eau, np.where(dcote > .25, 2, np.where(sh, 0, 1)), tone)
    xs = np.arange(n)[None, :].repeat(haut, 0)
    valide = py >= 0; Y = np.where(valide, py, 0)
    col = np.zeros((haut, n, 3), np.int32)
    T = tone[Y, xs]; M = m[Y, xs]
    ramp = np.array([RAMPE[k] for k in MAT])
    top = ramp[M, T]
    # walls: cliff, lit by the local facing (south face = towards us), darker at the bottom, strata
    face = np.clip(-gy[Y, xs] * .0 + gx[Y, xs] * -.15 + .55, 0, 1)
    hb = hz
    prof = (h[Y, xs] - hz)                              # depth below the rim
    wt = np.where(prof < 1.5, 2, np.where(prof < 7, 1, 0))
    wt = np.where(shadow_mur(sh, Y, xs), np.minimum(wt, 1) - (prof > 7), wt).clip(0, 3)
    if STRATE: strate = ((np.floor(hz / 3).astype(int) % 3) == 0) & (prof > 2)
    else:
        hx = (xs * 2654435761 % 977) % 7; strate = ((hx == 0) | (hx == 3) & (prof > 4)) & (prof > 2)
    wt = np.where(strate & (wt > 0), wt - 1, wt)
    wallc = ramp[MAT.index('falaise'), wt]
    murs_herbe = mur & (prof < 1.0) & (M != MAT.index('roche')) & (M != MAT.index('eau'))
    c = np.where(mur[..., None], wallc, top)
    c = np.where(murs_herbe[..., None], ramp[M, np.maximum(T - 1, 0)], c)
    c = np.where(valide[..., None], c, 0)
    depth = np.where(valide, py, -1).astype(np.int32)
    # hand-drawn objects (trees) placed with depth: sorted from far to near
    for (i, j, k) in sorted(arbres, key=lambda t: t[1]):
        if m[j, i] == MAT.index('eau'): continue
        spr = arbre_sprite(k); hh, ww = spr.shape
        sx0 = i - ww // 2; sy0 = int(round(j * a - h[j, i] * b + dec)) - hh + 1
        pal = ARBRE[k]
        dark = sh[j, i]
        for jj in range(hh):
            for ii in range(ww):
                v = spr[jj, ii]
                if v == 0: continue
                X, Yp = sx0 + ii, sy0 + jj
                if 0 <= X < n and 0 <= Yp < haut and depth[Yp, X] <= j + 1:
                    vv = v
                    if dark and v in (3, 4): vv = v - 1
                    c[Yp, X] = pal[vv - 1]; depth[Yp, X] = j
    # outlines: where the pixel above is much farther (silhouette), darken the pixel or light the rim
    up = np.roll(depth, 1, 0); jump = (depth - up) > 5
    if eclat:
        rim = jump & ~mur & (M != MAT.index('eau'))
        rc = ramp[M, np.minimum(T + 1, 3)]
        c = np.where(rim[..., None], rc, c)
    if contour:
        # dark outline: lower edge of the cliffs (foot) = top pixel just below a wall
        pied = (~mur) & np.roll(mur, 1, 0) & valide
        c = np.where(pied[..., None], (c * .55).astype(np.int32), c)
    return c.astype(np.int32), depth, dec


def shadow_mur(sh, Y, xs):
    return sh[Y, xs]


W = np.array([3., 4., 2.])


def ngpc(img, P=16, graine=3, fond=None):
    """NGPC constraint: each 8x8 cell = shared backdrop + 3 colours of one palette out of 16."""
    hh, ww = img.shape[:2]; hh8, ww8 = hh // 8 * 8, ww // 8 * 8; img = img[:hh8, :ww8]
    T = img.reshape(hh8 // 8, 8, ww8 // 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 64, 3)
    col, inv = np.unique(T.reshape(-1, 3), axis=0, return_inverse=True); inv = inv.reshape(-1, 64); nc = len(col)
    cnt = np.zeros((len(T), nc)); np.add.at(cnt, (np.repeat(np.arange(len(T)), 64), inv.ravel()), 1)
    D = (((col[:, None] - col[None]) ** 2) * W).sum(-1)
    rng = np.random.default_rng(graine); sets = {}
    for c in cnt:
        k = tuple(np.sort(np.argsort(-c)[:4][np.sort(c)[::-1][:4] > 0])); sets[k] = sets.get(k, 0) + 1
    bg = int(np.argmax(cnt.sum(0))) if fond is None else int(np.nonzero((col == np.array(fond)).all(1))[0][0]); uniq, w = np.unique(cnt, axis=0, return_counts=True); w = w.astype(float)
    order = sorted(sets, key=lambda k: -sets[k]); pals = [[c for c in k if c != bg][:3] for k in order[:P]]
    pals = [(p + [int(rng.integers(nc)) for _ in range(3)])[:3] for p in pals]
    while len(pals) < P: pals.append([int(rng.integers(nc)) for _ in range(3)])
    cost = lambda p: uniq @ D[:, [bg] + p].min(1)
    C = np.array([cost(p) for p in pals])
    for it in range(10):
        moved = 0
        for p in rng.permutation(P):
            rest = np.delete(C, p, 0).min(0); best = (np.minimum(rest, C[p]) * w).sum()
            for s in range(3):
                for c in range(nc):
                    q = list(pals[p]); q[s] = c; e = (np.minimum(rest, cost(q)) * w).sum()
                    if e < best - 1e-6: best = e; pals[p] = q; C[p] = cost(q); moved += 1
        if not moved: break
    full = np.array([cnt @ D[:, [bg] + p].min(1) for p in pals]); pick = full.argmin(0); out = np.zeros_like(T)
    pat = np.zeros((len(T), 64), np.uint8)
    for t in range(len(T)):
        k = np.array([bg] + pals[pick[t]]); q = D[inv[t]][:, k].argmin(1); pat[t] = q; out[t] = col[k][q]
    o = out.reshape(hh8 // 8, ww8 // 8, 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(hh8, ww8, 3)
    uniq_t = len({p.tobytes() for p in pat})
    return o, uniq_t, [[col[c] for c in p] for p in pals], col[bg], pick, pat


def png(a, nom, z=1):
    im = Image.fromarray((np.clip(a, 0, 15) * 17).astype(np.uint8))
    if z > 1: im = im.resize((im.width * z, im.height * z), Image.NEAREST)
    im.save(B / nom); return im


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 512
    t0 = time.time(); h, m, arbres = monde(n); print('world', round(time.time() - t0, 1), 's; trees', len(arbres), 'hmax', h.max())
    variantes = [('A_45', 1.0, 1.0), ('B_35', .6, 1.0), ('C_30', .5, 1.0)]
    for nom, a, b in variantes:
        t0 = time.time(); c, depth, dec = rendre(h, m, arbres, a, b)
        png(c, f'd1_{nom}_ideal.png')
        q, nt, pals, bg, pick, pat = ngpc(c)
        png(q, f'd1_{nom}_ngpc.png')
        print(nom, 'picture', c.shape[1], 'x', c.shape[0], 'unique tiles', nt, 'cells', (c.shape[0] // 8) * (c.shape[1] // 8), round(time.time() - t0, 1), 's')
        np.save(B / f'd1_{nom}_depth.npy', depth)


if __name__ == '__main__':
    main()
