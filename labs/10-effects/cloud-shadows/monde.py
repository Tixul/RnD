# -*- coding: utf-8 -*-
"""DIORAMA_GEANT (after VOXEL_AVION): the world, F x 1024 px a side (F = 2: 4 times the area; environment
variable MONDE_F). Old header:
VOXEL_DIORAMA: the world. Terraced relief 1024 x 2438 texels (torus), rendered ONCE on the PC in 3/4 view
(line = y * 0.64 - height): sun, cast shadows, occlusion, outlines, drawn trees placed with their depth.
The image is 1024 x 1024 px and wraps: cut into 8x8 cells (backdrop + 3 colours, 16 palettes).
For the game, in SCREEN coordinates (X, G) where G = line of the ground at height 0:
  haut.bin  256 x 256 bytes: ground height in px per 4 x 4 square (v8 plane: 0..255, relief x1.4, no more bit 7);
  occ.bin   256 bands x 1056 columns (the first 32 repeated): for an actor whose ground is at line G = 4 * band, how many lines
            ABOVE G the scenery that is IN FRONT of it begins (0 = none): it is hidden from there.
    python -B monde.py            -> build/*.bin, build/monde_console.png, src/monde.h
"""
import math, json, os, sys, time
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image
from numba import njit

ICI = Path(__file__).resolve().parent
import d1_vues as d  # noqa: E402

# DIORAMA_TOURNE: a SQUARE and ISOTROPIC ground of N x N texels (MONDE_N, default 2048), seen from 4 angles (quarter turns);
# camera 0.25 (a power of 2: the image is N x N/4 px and wraps through masks)
N = int(os.environ.get("MONDE_N", "2048")); A = 0.25
NX = NY = N; L_ = N; LY = int(N * A); N4 = L_ // 4; N4Y = LY // 4
FX = N // 1024; FY = 1
SURF = NX * NY / (1024 * 3012)          # ground area / that of VOXEL_AVION (houses, crystals at the same density)   # L_, N4: in x; LY, N4Y: in y     # v9: camera tilted more (0.34): 3012 texels = 1024 lines; v8: 2438 (0.42); old view: 1600 / 0.64
NY0 = NY                         # reference depth of the shapes (noise, trees): the relief keeps the shape studied in D3
B = ICI / 'build'
K = (2, 2, 4)                                   # outline and deepest shade: the BACKDROP colour of every cell
G3 = [(3, 7, 3), (6, 10, 3), (10, 13, 4)]
C3 = [(6, 4, 4), (9, 7, 5), (12, 10, 7)]          # cliff: K + 2 tones + rim
R3 = [(6, 6, 8), (9, 9, 10), (12, 12, 13)]        # grey rock of the summits
S3 = [(10, 8, 5), (13, 11, 7), (15, 14, 10)]
W3 = [(1, 4, 10), (2, 6, 13), (7, 11, 15)]
N3 = [(9, 10, 13), (12, 13, 15), (15, 15, 15)]
r3 = lambda t: [t[0], t[0], t[1], t[2]]
d.RAMPE = {'eau': r3(W3), 'herbe': r3(G3), 'prairie': [G3[0], G3[1], G3[2], G3[2]], 'sable': r3(S3), 'roche': [K, R3[0], R3[1], R3[2]],
           'chemin': [S3[0], S3[1], S3[2], S3[2]], 'neige': r3(N3), 'falaise': [K, C3[0], C3[1], C3[2]]}
d.MAT.append('terre'); d.RAMPE['terre'] = [K, C3[0], C3[1], C3[2]]
d.ARBRE = [(K, G3[0], G3[1], G3[2], C3[1]), (K, G3[0], G3[0], G3[1], C3[0]), (K, G3[0], G3[1], G3[2], C3[1]), (K, S3[0], S3[1], S3[2], C3[1])]   # v4: + the house
d.STRATE = False


def maison():
    """v4: wooden house with a thatched roof, 3/4 view, 15 x 14. 1 outline, 2 thatch in shade, 3 thatch, 4 thatch in the sun,
    5 wooden wall (door and window in outline colour)."""
    w, h = 15, 14; s = np.zeros((h, w), np.int32)
    for j in range(8):                                     # the roof: one slope towards us, wider at the bottom
        a = 3 - j * .45; b = 11 + j * .45
        for i in range(w):
            if a - .5 <= i <= b + .5 and 0 <= i < w: s[j, i] = 4 if j < 2 else (2 if i > (a + b) / 2 + 2 else 3)
    for j in range(1, 8, 2): s[j, 1:14] = np.where(s[j, 1:14] == 3, 2, s[j, 1:14])     # the rows of thatch
    s[8:13, 2:13] = 5; s[9:13, 6:9] = 1; s[9:11, 3:5] = 1; s[9:11, 10:12] = 1      # wall, door, windows
    o = s.copy()
    for j in range(h):
        for i in range(w):
            if s[j, i] == 0 and any(0 <= i + di < w and 0 <= j + dj < h and s[j + dj, i + di] for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))): o[j, i] = 1
    return o
NIV, PAS = 5.0, 12.0
ECH = 1.4 * 0.25 / (1024 / 3012)          # TOURNE: camera 0.25 instead of 0.34 -> relief x 0.74 for the same look; v8 (plane): relief 1.4 times higher, so that it reads; heights on 8 bits (0..255)


def bruit(rng, p, x, y):
    """PERIODIC gradient noise on NX x NY (p cells per 1024 px: the size of the shapes does not change with F)."""
    q = max(1, round(p * NY / 1024)); p = max(1, round(p * NX / 1024)); an = rng.random((q, p)) * 2 * math.pi; gx, gy = np.cos(an), np.sin(an); fx, fy = x * p / NX, y * q / NY
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - x0, fy - y0
    s = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    g = lambda i, j: gx[(y0 + j) % q, (x0 + i) % p] * (tx - i) + gy[(y0 + j) % q, (x0 + i) % p] * (ty - j)
    a = g(0, 0) + (g(1, 0) - g(0, 0)) * s(tx); b = g(0, 1) + (g(1, 1) - g(0, 1)) * s(tx); return a + (b - a) * s(ty)


def monde(graine=11):
    rng = np.random.default_rng(graine); y, x = np.mgrid[0:NY, 0:NX].astype(float); nz = lambda p, a=x, b=y: bruit(rng, p, a, b)
    wx, wy = x + 26 * nz(6), y + 26 * nz(6)
    f = nz(4, wx, wy) + .5 * nz(8, wx, wy) + .25 * nz(16, wx, wy) + .1 * nz(40, wx, wy)
    f = (f - f.min()) / (f.max() - f.min()); mer = .40; e = np.clip((f - mer) / (1 - mer), 0, 1)
    lv = e * NIV; L = np.floor(lv); fr = lv - L
    rampe = d.lisse(nz(12), .05, .25)
    raide = d.lisse(fr, .86, 1.0); doux = d.lisse(fr, .35, 1.0)
    hter = (L + raide * (1 - rampe) + doux * rampe) * PAS
    crete = (1 - np.abs(nz(14, wx, wy)) * 2.2).clip(0) ** 2
    mont = d.lisse(e, .62, .95)
    massif = d.lisse(nz(3), .12, .36) * d.lisse(e, .08, .30)                 # v3: REAL massifs, rare, with ridges
    arete = (1 - np.abs(nz(9, wx, wy)) * 2).clip(0) ** 1.4
    fin = (1 - np.abs(nz(40, wx, wy)) * 2).clip(0) * .65 + (1 - np.abs(nz(90)) * 2).clip(0) * .35   # fine relief: the light draws the rock
    h = np.where(e > 0, 2 + hter + mont * crete * 34 + massif * (12 + arete * 52) + (massif + mont) * fin * 9, 0.0)
    rv = np.abs(nz(5, wx, wy)); lit = (rv < .016) & (e > 0) & (e < .5); h = np.where(lit, 0, h)
    h = np.where(h > 0, np.maximum(h, 1.0), 0)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5; g = np.hypot(gx, gy)
    M = d.MAT.index
    m = np.full((NY, NX), M('herbe'), np.int32)
    m[(nz(10) > .12) & (g < .6)] = M('prairie')
    terre = h > 0
    plage = terre & (d.flou((~terre).astype(float), 4) > .02) & (h < 6); m[plage] = M('sable')
    m[(g > 1.25) & terre] = M('terre'); m[(g > .9) & terre & (h > 40)] = M('roche')      # v3: earth only on the very steep
    m[(h > 66 + 14 * nz(20)) & (g < 1.1)] = M('neige')        # irregular snow line
    chem = (np.abs(nz(7)) < .010) & terre & (g < .9); m[chem] = M('chemin')
    m[~terre] = M('eau')
    bois = (nz(11) > .08) & terre & (g < .5) & (h > 4) & (h < 50) & ~chem & ~plage
    arbres = []
    sy = round(6 * NY / NY0)
    for cy in range(0, NY, sy):
        for cx in range(0, NX, 6):
            i, j = cx + int(rng.integers(0, 5)), cy + int(rng.integers(0, sy - 1))
            if i >= NX or j >= NY: continue
            if bois[j, i] and rng.random() < .8: arbres.append((i, j, int(rng.integers(0, 3))))
            elif terre[j, i] and g[j, i] < .4 and not chem[j, i] and rng.random() < .015 and h[j, i] > 4:
                arbres.append((i, j, int(rng.integers(0, 3))))
    # v4: villages: 3 to 6 houses on a grassy ledge, the trees make room
    ok = terre & (g < .35) & (h > 6) & (h < 40) & (m != M('chemin')) & (d.flou((~terre).astype(float), 6) == 0)
    maisons = []; rv = np.random.default_rng(31)
    for _ in range(int(4000 * SURF)):
        if len(maisons) >= int(40 * SURF): break
        cx, cy = int(rv.integers(0, NX)), int(rv.integers(0, NY))
        if not ok[cy, cx] or any(min(abs(cx - a) % NX, NX - abs(cx - a) % NX) < 160 and min(abs(cy - b) % NY, NY - abs(cy - b) % NY) < 160 for a, b, _ in maisons): continue
        n0 = len(maisons); nv = int(rv.integers(3, 7))
        for _ in range(80):
            if len(maisons) - n0 >= nv: break
            i, j = (cx + int(rv.integers(-30, 31))) % NX, (cy + int(rv.integers(-30, 31))) % NY
            if ok[j, i] and abs(h[j, i] - h[cy, cx]) < 4 and all(abs(i - a) > 17 or abs(j - b) > 17 for a, b, _ in maisons[n0:]): maisons.append((i, j, 3))
    arbres = [t for t in arbres if all(abs(t[0] - a) > 10 or abs(t[1] - b) > 10 for a, b, _ in maisons)] + maisons
    print('maisons', len(maisons))
    return h * ECH, m, arbres          # the relief raised AFTER the materials are chosen (same meadows, rocks, snow)


@njit(cache=True)
def projeter(H, a, b, dec, haut):
    """Two turns of the torus (the first supplies what is behind), nearest to farthest."""
    ny, nx = H.shape
    py = np.full((haut, nx), -1, np.int32); mur = np.zeros((haut, nx), np.bool_); hz = np.zeros((haut, nx), np.float32)
    for x in range(nx):
        lo = haut
        for y in range(2 * ny + int(H.max() / a) + 4, -1, -1):
            yy = y % ny
            top = y * a - H[yy, x] * b + dec
            t = int(math.floor(top))
            if t < 0: t = 0
            if t < lo:
                for s in range(t, lo):
                    if s >= haut: continue
                    py[s, x] = y
                    dd = s - top
                    if dd > a + .5:
                        mur[s, x] = True; hz[s, x] = H[yy, x] - dd / b
                    else:
                        hz[s, x] = H[yy, x]
                lo = t
    return py, mur, hz


def rendre(h, m, arbres):
    ny, nx = h.shape; b = 1.0; dec = int(math.ceil(h.max())) + 2; haut = int(2 * ny * A) + dec + 2
    py, mur, hz = projeter(h.astype(np.float64), A, b, dec, haut)
    hs = d.flou(h, 1)
    gx = (np.roll(hs, -1, 1) - np.roll(hs, 1, 1)) * .5; gy = (np.roll(hs, -1, 0) - np.roll(hs, 1, 0)) * .5
    L = np.array([-.55, -.45, .70]); L /= np.linalg.norm(L)
    # v3: fine relief for the LIGHT only, on rock and snow: their grain
    rb = np.random.default_rng(22); yb, xb = np.mgrid[0:ny, 0:nx].astype(float)
    bosse = (1 - np.abs(bruit(rb, 110, xb, yb)) * 2).clip(0) * 2.6 + bruit(rb, 230, xb, yb) * 1.2
    mine = ((m == d.MAT.index('roche')) | (m == d.MAT.index('neige')) | (m == d.MAT.index('terre'))).astype(float); hb = hs + d.flou(mine, 2) * bosse * np.where(m == d.MAT.index('neige'), .5, 1)
    bx = (np.roll(hb, -1, 1) - np.roll(hb, 1, 1)) * .5; by = (np.roll(hb, -1, 0) - np.roll(hb, 1, 0)) * .5
    nrm = np.stack([-bx, -by, np.ones_like(bx)], -1); nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    sh = ombre_tore(h.astype(np.float64), .55 / .7, .45 / .7, .70 / math.hypot(.55, .45) * .9)
    ao = np.clip((h - d.flou(h, 4)) * .08, -.5, .3)
    rng_r = np.random.default_rng(21); yy, xx = np.mgrid[0:ny, 0:nx].astype(float)
    nuance = bruit(rng_r, 9, xx, yy) * .9 + bruit(rng_r, 23, xx, yy) * .5        # v3: large-scale meadow shades
    strate = (np.sin(h * .9 + bruit(rng_r, 14, xx, yy) * 6) > .55)                # v3: rock strata
    roc = (m == d.MAT.index('roche')) | (m == d.MAT.index('terre'))
    lum = nrm @ L + ao + (np.clip(h, 0, 126) / 126 - .4) * .45 + np.where(roc, 0, nuance * .16) - np.where(roc & strate, .14, 0)   # + altitude: higher = lighter
    tone = np.where((m == d.MAT.index('roche')) | (m == d.MAT.index('terre')), np.digitize(lum, [-.32, .22, .68]), np.digitize(lum, [.55, .78, .93]))   # rock: 4 tints, black in the hollows
    tone = np.where(sh & (h > 0), np.where(mine > 0, np.array([0, 1, 1, 2])[tone], np.minimum(tone, 0)), tone)   # v3: the rock keeps its grain in the shade
    eau = m == d.MAT.index('eau'); dcote = d.flou((h > 0).astype(float), 3)
    tone = np.where(eau, np.where(dcote > .25, 2, np.where(sh, 0, 1)), tone)
    xs = np.arange(nx)[None, :].repeat(haut, 0); valide = py >= 0; Y = np.where(valide, py, 0) % ny
    ramp = np.array([d.RAMPE[k] for k in d.MAT]); T = tone[Y, xs]; Mm = m[Y, xs]; top = ramp[Mm, T]
    MI = d.MAT.index
    prof = h[Y, xs] - hz                                    # depth below the rim, for a wall pixel
    chute = h - np.minimum(np.roll(h, -1, 0), np.roll(h, -2, 0))   # how far the ground drops in front of this texel
    vraie = mur & (chute[Y, xs] >= 4)                       # CLIFF: a real step; otherwise a slope seen from the front
    # cliff: light rim (1 px), body in 2 tones depending on the facing (facing west = in the sun), vertical cracks, foot K
    cote = gx[Y, xs]                                       # > 0: the ground rises eastwards, the face looks west
    corps = np.where(cote > .25, 2, 1)
    fis = ((xs * 7 + (np.floor(hz / 5).astype(int)) * 3) % 11 == 0) | ((xs * 13 + 5) % 17 == 0) & (prof > 3)
    wt = np.where(prof < 1.2, 3, np.where(fis, corps - 1, corps))
    wt = np.where(sh[Y, xs] & (prof >= 1.2), np.minimum(wt, 1), wt)
    roche = (Mm == MI('roche')) | (Mm == MI('neige'))           # at the top: grey rock; at the bottom: earth
    cf = np.where(roche[..., None], ramp[MI('roche'), np.clip(wt, 0, 3)], ramp[MI('falaise'), wt])
    c = np.where(vraie[..., None], cf, top)
    pente = mur & ~vraie & (Mm != MI('eau'))
    # v3: the slope seen from the front, lit like a cliff (sunny side lighter) with horizontal strata
    st_p = np.sin(hz * 1.1 + (xs * .07)) > .6
    gr_p = bosse[Y, (xs + (hz * 3).astype(int)) % nx] > 1.3                     # grain: the fine relief, shifted along the face
    tp = np.clip(np.where(cote > .25, 2, 1) - st_p + gr_p, 0, 3); tp = np.where(sh[Y, xs], np.minimum(tp, 1), tp)
    c = np.where(pente[..., None], ramp[Mm, tp], c)
    # v3: pebbles and gravel on earth and rock (dark pixel + highlight), not on the walls
    sol_t = ((Mm == MI('terre')) | (Mm == MI('roche'))) & ~mur & valide
    cai = sol_t & (np.random.default_rng(11).random(sol_t.shape) < .05)
    c = np.where(cai[..., None], ramp[Mm, np.maximum(T - 1, 0)], c)
    c = np.where((np.roll(cai, 1, 1) & sol_t)[..., None], ramp[Mm, np.minimum(T + 1, 3)], c)
    # water: foam along the shore, sparse ripples
    eau_px = (Mm == MI('eau')) & ~mur
    terre_v = np.zeros_like(eau_px)
    hy = h[Y, xs] > 0
    for dy_, dx_ in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        terre_v |= np.roll(np.roll(hy & ~mur | mur, dy_, 0), dx_, 1)
    ecume = eau_px & terre_v
    alea = np.random.default_rng(9).random(eau_px.shape)
    gr = eau_px & (alea < .004) & (d.flou(hy.astype(float), 2) == 0)     # seeds, away from the shore; 3 px stroke
    vag = gr | np.roll(gr, 1, 1) | np.roll(gr, 2, 1)
    vag &= eau_px & ~ecume
    c = np.where(ecume[..., None], np.array(W3[2]), c)
    c = np.where(vag[..., None], np.array(W3[2]), c)
    # grass tufts: a small light stroke above a dark pixel, rare, on the ledges
    herbe = ((Mm == MI('herbe')) | (Mm == MI('prairie'))) & ~mur
    tf = herbe & (np.random.default_rng(10).random(herbe.shape) < .012)
    c = np.where(tf[..., None], np.array(G3[0]), c)
    c = np.where((np.roll(tf, -1, 0) & herbe)[..., None], np.array(G3[2]), c)
    c = np.where(valide[..., None], c, 0).astype(np.int32)
    depth = np.where(valide, py, -1).astype(np.int32)
    sprs = [d.arbre_sprite(k) for k in range(3)] + [maison()]
    for (i, j0, k) in sorted(arbres, key=lambda t: t[1]):
        if m[j0, i] == d.MAT.index('eau'): continue
        for j in (j0, j0 + ny, j0 + 2 * ny):
            spr = sprs[k]; hh, ww = spr.shape; sx0 = i - ww // 2; sy0 = int(round(j * A - h[j0, i] + dec)) - hh + 1
            pal = d.ARBRE[k]; dark = sh[j0, i]
            for jj in range(hh):
                for ii in range(ww):
                    v = spr[jj, ii]
                    if v == 0: continue
                    X, Yp = (sx0 + ii) % nx, sy0 + jj
                    if 0 <= Yp < haut and depth[Yp, X] <= j + 1:
                        vv = v - 1 if dark and v in (3, 4) else v
                        c[Yp, X] = pal[vv - 1]; depth[Yp, X] = j
    up = np.roll(depth, 1, 0); jump = (depth - up) > 5
    rim = jump & ~mur & (Mm != d.MAT.index('eau')) & ((Mm == d.MAT.index('herbe')) | (Mm == d.MAT.index('prairie')))
    c = np.where(rim[..., None], ramp[Mm, np.minimum(T + 1, 3)], c)
    pied = (~mur) & np.roll(vraie, 1, 0) & valide                 # foot of the cliffs: the outline colour
    c = np.where(pied[..., None], np.array(K), c)
    L = int(round(ny * A)); r0 = L + dec       # final line 0 = line r0 of the band of the two turns (L = 1024 in production)
    img = c[r0:r0 + L]; dep = depth[r0:r0 + L]
    G = (np.round(dep * A).astype(np.int32) - L) % L      # ground line (height 0) of the point seen
    return img, G, sh


@njit(cache=True)
def ombre_tore(H, sx, sy, sz):
    ny, nx = H.shape; o = np.zeros((ny, nx), np.bool_)
    for y in range(ny):
        for x in range(nx):
            z = H[y, x]; px, py = float(x), float(y)
            for k in range(1, 70):
                px += sx; py += sy; z += sz
                ix, iy = int(px) % nx, int(py) % ny
                if H[iy, ix] > z + .5:
                    o[y, x] = True; break
                if z > 260: break
    return o


@njit(cache=True)
def occultation(G):
    """occ[band, x]: for an actor on the ground G = 4*band, number of lines above G where what is in front begins."""
    L, LX = G.shape; o = np.zeros((L // 4, LX), np.uint8)
    for bd in range(L // 4):
        g = bd * 4
        for x in range(LX):
            v = 0
            for k in range(255, 0, -1):          # from 255 lines above down to G
                r = (g - k) % L
                df = (G[r, x] - g) % L
                if df > L // 2: df -= L
                if df > 3:
                    v = k; break
            o[bd, x] = v
    return o


def hauteurs(h, m, arbres):
    """Ground in screen coordinates: square (cx, cy) of 4 x 4 px -> world point (x = 4cx+2, y = (4cy+2) / A)."""
    cy, cx = np.mgrid[0:N4Y, 0:N4]; wx = cx * 4 + 2; wy = np.round((cy * 4 + 2) / A).astype(int) % NY
    hh = np.zeros((N4Y, N4), np.int32)
    for dy in range(-int(2 / A), int(2 / A) + 1, 2):        # the whole cell (4 lines = 4 / A texels)
        for dx in (-1, 0, 1):
            hh = np.maximum(hh, np.round(h[(wy + dy) % NY, (wx + dx) % NX]).astype(np.int32))
    hh = hh.clip(0, 255); bloc = m[wy, wx] == d.MAT.index('eau')
    mont = np.zeros((N4Y, N4), bool)                         # v3: rock and snow = walls (the massifs are walked around)
    for dy in range(-int(2 / A), int(2 / A) + 1, 2):
        for dx in (-1, 0, 1): mm = m[(wy + dy) % NY, (wx + dx) % NX]; mont |= (mm == d.MAT.index('roche')) | (mm == d.MAT.index('neige'))
    bloc |= mont
    for (i, j, k) in arbres:
        if k == 2: continue                     # bushes can be walked through
        for di in ((-1, 0, 1) if k == 3 else (0,)): bloc[int(round(j * A)) // 4 % N4Y, (i // 4 + di) % N4] = True
    return hh, bloc


def accessibles(hh, bloc, depart, saut=14):
    """Cells reachable on foot: climb 3 px walking, one ledge (jump) jumping; always go down."""
    vu = np.zeros_like(bloc); q = deque([depart]); vu[depart[1], depart[0]] = True
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            u, v = (x + dx) % N4, (y + dy) % N4Y
            if vu[v, u] or bloc[v, u]: continue
            if hh[v, u] - hh[y, x] <= saut: vu[v, u] = True; q.append((u, v))
    return vu


@njit(cache=True)
def chemin(hh, bloc, cx, cy, saut):
    """Direction map towards (cx, cy): for each cell, 0..7 = where to go (E, SE, S, SW, W, NW, N, NE), 255 = no path.
    Breadth-first search IN REVERSE: one goes from a to b if b is not blocked and h[b] - h[a] <= jump; diagonal if both
    sides pass too."""
    DX = (1, 1, 0, -1, -1, -1, 0, 1); DY = (0, 1, 1, 1, 0, -1, -1, -1)
    d = np.full((256, 256), 255, np.uint8); qx = np.zeros(65536, np.int32); qy = np.zeros(65536, np.int32)
    seen = np.zeros((256, 256), np.bool_); seen[cy, cx] = True; d[cy, cx] = 6; qx[0] = cx; qy[0] = cy; n = 1; i = 0
    while i < n:
        bx, by = qx[i], qy[i]; i += 1
        for k in range(8):
            ax, ay = (bx - DX[k]) % 256, (by - DY[k]) % 256          # a -> b in direction k
            if seen[ay, ax] or bloc[ay, ax]: continue
            if hh[by, bx] - hh[ay, ax] > saut: continue
            if k & 1:
                ux, uy = (ax + DX[k]) % 256, ay; vx, vy = ax, (ay + DY[k]) % 256
                if bloc[uy, ux] or bloc[vy, vx] or hh[uy, ux] - hh[ay, ax] > saut or hh[vy, vx] - hh[ay, ax] > saut: continue
            seen[ay, ax] = True; d[ay, ax] = k; qx[n] = ax; qy[n] = ay; n += 1
    return d


# ------------------------------------------------------------------ v2: the COMPRESSED occlusion table
# Per band (row of L_ + 32 columns): CODES (2 bits per column, column c in byte c >> 2, bits 2 (c & 3):
# 0 = same value as the previous column, 1 = +1, 2 = -1, 3 = read a NIBBLE from the escape stream: delta -7..+7, or 8 =
# absolute value in the next 2 nibbles, low then high); then every 64 columns an ENTRY POINT of 3 bytes
# (value at column 64 k, index of the next nibble on 16 bits); then the nibble stream (low first).
# At the head: a table of longs = start of each band from the start of the table.
def occ_code(o):
    nb, w = o.shape; nchk = (w + 63) // 64; ncod = (w + 3) // 4
    bands = []
    for b in range(nb):
        row = o[b].astype(int); cod = bytearray(ncod); nib = []; chk = bytearray()
        for c in range(w):
            if c:
                dd = row[c] - row[c - 1]
                k = 0 if dd == 0 else 1 if dd == 1 else 2 if dd == -1 else 3
                cod[c >> 2] |= k << (2 * (c & 3))
                if k == 3:
                    if -7 <= dd <= 7: nib.append(dd & 15)
                    else: nib += [8, row[c] & 15, row[c] >> 4]
            if c % 64 == 0: chk += bytes((row[c], len(nib) & 255, len(nib) >> 8))   # AFTER the column: its nibble is already read
        if len(nib) & 1: nib.append(0)
        assert len(nib) < 65536
        bands.append(bytes(cod) + bytes(chk) + bytes(nib[i] | (nib[i + 1] << 4) for i in range(0, len(nib), 2)))
    tab = bytearray(); pos = 4 * nb
    for x in bands: tab += pos.to_bytes(4, 'little'); pos += len(x)
    return bytes(tab) + b''.join(bands), (nb, w, ncod)
def occ_lire(z, t, b, x0, n):
    """the decoder, as src/masque.asm (_occdec): n values from column x0 of band b"""
    nb, w, ncod = t; p = int.from_bytes(z[4 * b:4 * b + 4], 'little'); k = x0 >> 6; q = p + ncod + 3 * k
    v = z[q]; ni = z[q + 1] | z[q + 2] << 8; e = p + ncod + 3 * ((w + 63) // 64)
    nibl = lambda i: (z[e + (i >> 1)] >> (4 * (i & 1))) & 15
    out = []; c = k * 64
    if c >= x0: out.append(v)
    while len(out) < n:
        c += 1; code = (z[p + (c >> 2)] >> (2 * (c & 3))) & 3
        if code == 1: v += 1
        elif code == 2: v -= 1
        elif code == 3:
            a = nibl(ni); ni += 1
            if a == 8: v = nibl(ni) | nibl(ni + 1) << 4; ni += 2
            else: v += a - 16 if a > 8 else a
        v &= 255
        if c >= x0: out.append(v)
    return out
nom_cl = lambda k: k.startswith('CL')
def plan_rom(blocs):
    """Where each block goes in the 4 MiB ROM: chip 1 after the code (0x220000), chip 2 at 0x800000; never the
    last 64 KiB of a chip; the biggest first. Returns {macro: (file, address)}."""
    puces = [[0x220000, 0x3F0000], [0x800000, 0x9F0000]]; plan = {}
    for nom, f, n in sorted(blocs, key=lambda t: (not nom_cl(t[0]), -t[2])):
        for pu in puces:
            a = (pu[0] + 0xFFFF) & ~0xFFFF if nom_cl(nom) else pu[0]      # OMBRES (shadows): CL aligned on 64 KiB (ombres.asm: fixed upper half)
            if a + n <= pu[1]: plan[nom] = (f, a); pu[0] = (a + n + 0xFFF) & ~0xFFF; break
        else: raise SystemExit('ROM pleine : %s (%d octets)' % (nom, n))
    print('plan ROM', {k: hex(a) for k, (f, a) in plan.items()}, 'libre', [hex(b - a) for a, b in puces], flush=True)
    return plan

def tourner(h, m, arbres, r):
    """View r = the world turned by r quarter turns (np.rot90): texel (x, y) goes to (y, N - 1 - x), r times."""
    a = list(arbres)
    for _ in range(r): a = [(j, N - 1 - i, k) for i, j, k in a]
    return np.ascontiguousarray(np.rot90(h, r)), np.ascontiguousarray(np.rot90(m, r)), a
def rot(x, y, r):
    for _ in range(r): x, y = y, N - 1 - x
    return x, y
def vers_ecran(X, Y, r):
    """ground point of view 0 (texels) -> view r: (column, ground line) on screen"""
    x, y = rot(X, Y, r); return x % L_, int(round(y * A)) % LY


NIV1, NIV2 = .09, .15                              # OMBRES: cloud thresholds (25 % dither, 50 % dither)
def nuages(_c=[]):
    """OMBRES: the cloud field on the ground, in cells of 8 texels (N/8 x N/8), view 0: 0 nothing, 1 edge (25 %), 2 core (50 %)."""
    if not _c:
        n = N // 8; yy, xx = (np.mgrid[0:n, 0:n] * 8 + 4).astype(float); rng = np.random.default_rng(21)
        nu = bruit(rng, 4, xx, yy) + .4 * bruit(rng, 9, xx, yy)
        _c.append(np.where(nu > NIV2, 2, np.where(nu > NIV1, 1, 0)).astype(np.uint8))
    return _c[0]


def une_vue(r, h, m, arbres, t0):
    hr, mr, ar = tourner(h, m, arbres, r)
    img, G, sh = rendre(hr, mr, ar)
    Image.fromarray((img * 17).astype(np.uint8)).save(B / ('monde_ideal_%d.png' % r))
    q, nt, pals, bg, pick, pat = d.ngpc(img, fond=K)
    Image.fromarray((q * 17).astype(np.uint8)).save(B / ('monde_console_%d.png' % r))
    seen = {}; idx = np.zeros(len(pat), int); tl = bytearray()
    for t, p in enumerate(pat):
        k = p.tobytes()
        if k not in seen:
            seen[k] = len(seen)
            for rr in range(8):
                v = sum(int(p[rr * 8 + c]) << (14 - 2 * c) for c in range(8)); tl += bytes((v & 255, v >> 8))
        idx[t] = seen[k]
    assert len(seen) < 131072, len(seen)
    occ = occultation(G); hh, bloc = hauteurs(hr, mr, ar)
    gc = G[4::8, 4::8][:LY // 8, :L_ // 8]                       # OMBRES: the ground line seen at the centre of each cell (8 ground texels)
    (B / ('gt_%d.bin' % r)).write_bytes((np.round(gc / A).astype(np.int64) >> 3 & 255).astype(np.uint8).tobytes())
    (B / ('cl_%d.bin' % r)).write_bytes(np.ascontiguousarray(np.rot90(nuages(), r)).astype(np.uint8).tobytes())
    occp = np.concatenate([occ, occ[:, :32]], 1)                 # rows of L_ + 32: no wrapping in the kernel
    oz, ozt = occ_code(occp)
    assert all(occ_lire(oz, ozt, b, x, 1)[0] == occp[b, x] for b in range(0, occp.shape[0], 37) for x in range(0, occp.shape[1] - 1, 13))
    (B / ('tuiles_%d.bin' % r)).write_bytes(tl); (B / ('carte_%d.bin' % r)).write_bytes((idx & 0xFFFF).astype('<u2').tobytes())
    (B / ('pal_%d.bin' % r)).write_bytes((pick.astype(np.int64) | ((idx >> 16) << 4)).astype(np.uint8).tobytes())
    (B / ('haut_%d.bin' % r)).write_bytes(hh.clip(0, 255).astype(np.uint8).tobytes())
    (B / ('occ_%d.bin' % r)).write_bytes(occp.tobytes()); (B / ('occz_%d.bin' % r)).write_bytes(oz)   # raw occ: for the benches
    print('vue', r, 'tuiles', len(seen), 'occultation', len(oz), round(time.time() - t0, 1), 's', flush=True)
    return dict(tl=len(tl), oz=len(oz), pals=pals, bg=bg, hh=hh, bloc=bloc, occp=occp, hr=hr, ar=ar)


def main():
    t0 = time.time(); h, m, arbres = monde(); print('monde', round(time.time() - t0, 1), 's, arbres', len(arbres), 'hmax', round(h.max()), flush=True)
    V = [une_vue(r, h, m, arbres, t0) for r in range(4)]
    hh, bloc, occ = V[0]['hh'], V[0]['bloc'], V[0]['occp']
    # start: a flat cell, in the middle of a large reachable area
    rng = np.random.default_rng(4); best = None
    for _ in range(60):
        x, y = int(rng.integers(0, N4)), int(rng.integers(0, N4Y))
        if bloc[y, x] or hh[y, x] < 6: continue
        acc = accessibles(hh, bloc, (x, y)); n = int(acc.sum())
        if best is None or n > best[0]: best = (n, x, y, acc)
    n, sx0, sy0, acc = best; print('depart', sx0 * 4, sy0 * 4, 'cases accessibles', n, '/', N4 * N4Y, flush=True)
    # crystals: on reachable terraces, at varied heights, far from one another
    dxc = np.minimum(np.abs(np.arange(N4) - sx0) % N4, N4 - np.abs(np.arange(N4) - sx0) % N4)
    dyc = np.minimum(np.abs(np.arange(N4Y) - sy0) % N4Y, N4Y - np.abs(np.arange(N4Y) - sy0) % N4Y)
    pres = (dyc[:, None] < 64) & (dxc[None, :] < 128)
    cand = np.argwhere(acc & ~bloc & (hh > 8) & pres); rng.shuffle(cand); cri = []
    def cache(cx, cy):
        X, Gl, z = cx * 4 + 2, cy * 4 + 2, int(hh[cy, cx]); b = ((Gl + 2) >> 2) % N4Y; base = z + 18; n = 0
        for c in range(8):
            o = int(occ[b, (X - 4 + c) % L_])
            if o: n += min(16, max(0, 16 - max(0, base - o)))
        return n / 128
    loin = lambda cx, cy: all(min(abs(cx - a) % N4, N4 - abs(cx - a) % N4) + min(abs(cy - b) % N4Y, N4Y - abs(cy - b) % N4Y) * 4 > 34 for a, b, _ in cri)
    for (cy, cx) in cand:
        if len(cri) == 5: break
        if .35 < cache(cx, cy) < .8 and loin(cx, cy): cri.append((int(cx), int(cy), int(hh[cy, cx])))
    for (cy, cx) in cand:
        if len(cri) == 12: break
        if loin(cx, cy) and sum(1 for _, _, z in cri if z // 17 == hh[cy, cx] // 17) < 3: cri.append((int(cx), int(cy), int(hh[cy, cx])))
    print('cristaux', len(cri), 'niveaux', [z for *_, z in cri])
    sol = lambda cx, cy: (cx * 4 + 2, int(round((cy * 4 + 2) / A)))     # cell of view 0 -> ground point (texels)
    word = lambda c: int(c[2]) << 8 | int(c[1]) << 4 | int(c[0])
    NCX, NCY = L_ // 256, LY // 256
    dep, cris, mais, cels, moc, eaux = [], [], [], [], [], []
    for r, v in enumerate(V):
        x, g = vers_ecran(*sol(sx0, sy0), r); dep += [x, g]
        for cx, cy, z in cri:
            x, g = vers_ecran(*sol(cx, cy), r); cris.append((x, g, int(v['hh'][(g // 4) % N4Y, (x // 4) % N4])))
        hr = v['hr']; fum = [(i, int(round(j * A)) % LY, int(round(hr[j, i]))) for n, (i, j, k) in enumerate(t for t in v['ar'] if t[2] == 3) if n % 2 == 0]
        mai = sorted(((x, (g - z) % LY, z, n * 17 % 96, int(v['occp'][((g + 2) >> 2) % N4Y, x])) for n, (x, g, z) in enumerate(fum)),
                     key=lambda e: ((e[1] >> 8) * NCX + (e[0] >> 8), e[0]))
        cels += [len(mais) + sum(1 for e in mai if (e[1] >> 8) * NCX + (e[0] >> 8) < c) for c in range(NCX * NCY + 1)]
        mais += mai
        eaux.append([(p, k) for p, P in enumerate(v['pals']) for k, c in enumerate(P) if tuple(int(u) for u in c) == tuple(W3[2])])
    assert len(mais) < 256 and all(eaux)
    ne = max(len(e) for e in eaux); eaux = [(e * ne)[:ne] for e in eaux]       # same lengths: repeat (writing twice = nothing)
    blocs = []
    for r, v in enumerate(V): blocs += [('HAUT%d' % r, 'build/haut_%d.bin' % r, N4 * N4Y), ('CARTE%d' % r, 'build/carte_%d.bin' % r, 2 * (L_ // 8) * (LY // 8)),
                                        ('PAL%d' % r, 'build/pal_%d.bin' % r, (L_ // 8) * (LY // 8)), ('OCCZ%d' % r, 'build/occz_%d.bin' % r, v['oz']),
                                        ('GT%d' % r, 'build/gt_%d.bin' % r, (L_ // 8) * (LY // 8)), ('CL%d' % r, 'build/cl_%d.bin' % r, (N // 8) ** 2)]
    blocs += [('TUILES%d' % r, 'build/tuiles_%d.bin' % r, v['tl']) for r, v in enumerate(V)] + [('PERSO', 'build/perso.bin', 0x10000)]
    plan = plan_rom(blocs)
    L2 = lambda n: int(round(math.log2(n)))
    V4 = lambda k: 'static const u32 __far V%s[4] = {' % k + ','.join('0x%06XUL' % plan['%s%d' % (k, r)][1] for r in range(4)) + '};\n'
    (ICI / 'src/monde.h').write_text(
        '/* monde.py (DIORAMA_TOURNE) : the same world seen from 4 sides (quarter turns) */\n#define LXB %d\n#define LYB %d\n#define NSOL %d   /* the ground: NSOL x NSOL texels */\n' % (L2(L_), L2(LY), N) +
        '#define PERSO 0x%06XUL\n' % plan['PERSO'][1] + ''.join(V4(k) for k in ('HAUT', 'CARTE', 'PAL', 'OCCZ', 'TUILES', 'GT', 'CL')) +
        'static const u16 __far PALS[4 * 64] = {' + ','.join('0x%03X' % u for v in V for p in v['pals'] for u in [0] + [word(c) for c in p]) + '};\n'
        '#define FOND 0x%03X\nstatic const u16 __far DEPV[4 * 2] = {%s};\n#define NCRI %d\n' % (word(V[0]['bg']), ','.join(map(str, dep)), len(cri)) +
        'static const u16 __far CRIV[4 * NCRI * 3] = {' + ','.join('%d,%d,%d' % c for c in cris) + '};\n' +
        '#define NMAI %d\nstatic const u16 __far MAI[NMAI * 4] = {' % len(mais) + ','.join('%d,%d,%d,%d' % e[:4] for e in mais) + '};  /* column, line of the foot, height, phase (4 views) */\n'
        '#define NCX %d\n#define NCY %d\nstatic const u8 __far MCELV[4 * (NCX * NCY + 1)] = {' % (NCX, NCY) + ','.join(map(str, cels)) + '};  /* first house of every 256 px cell, per view */\n'
        '#define NEAU %d\nstatic const u16 __far EAUV[4 * NEAU] = {' % ne + ','.join('0x%X' % (0x8300 + (p * 4 + 1 + k) * 2) for e in eaux for p, k in e) + '};\n' +
        'static const u8 __far MOC[NMAI] = {' + ','.join('%d' % e[4] for e in mais) + '};  /* the OCC value in front of its foot */\n', encoding='ascii')
    (B / 'rom_plan.txt').write_text(''.join('%s 0x%06X\n' % (f, a - 0x200000 if a < 0x800000 else a - 0x800000 + 0x200000) for k, (f, a) in plan.items()), encoding='ascii')
    print('fini', round(time.time() - t0, 1), 's')


if __name__ == '__main__':
    main()
