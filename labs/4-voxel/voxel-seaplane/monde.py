# -*- coding: utf-8 -*-
"""VOXEL_DIORAMA: the world. Terraced relief of 1024 x 2438 texels (torus), rendered ONCE on the PC in a 3/4 view
(line = y * 0.64 - height): sun, cast shadows, occlusion, outlines, hand-drawn trees placed with their depth.
The picture is 1024 x 1024 px and wraps around: cut into 8x8 cells (backdrop + 3 colours, 16 palettes).
For the game, in SCREEN coordinates (X, G) where G = line of the ground at height 0:
  haut.bin  256 x 256 bytes: ground height in px per 4 x 4 square (0..255: relief x1.4, no wall bit);
  occ.bin   256 bands x 1056 columns (the first 32 repeated): for an actor whose ground is at line G = 4 * band, how many lines
            ABOVE G the scenery that stands IN FRONT of it begins (0 = nothing): it is hidden from there up.
    python -B monde.py            -> build/*.bin, build/monde_console.png, src/monde.h
"""
import math, json, sys, time
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image
from numba import njit

ICI = Path(__file__).resolve().parent
import d1_vues as d  # noqa: E402

NX, NY = 1024, 3012; A = 1024 / NY     # tilted camera (0.34): 3012 texels of depth = 1024 lines; before: 2438 (0.42); former view: 1600 / 0.64
NY0 = 1600                             # reference depth of the shapes (noise, trees): the relief keeps the shape studied in step D3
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
ECH = 1.4                                  # the relief 1.4 times higher, so that it reads; heights on 8 bits (0..255)


def bruit(rng, p, x, y):
    """PERIODIC gradient noise over NX x NY (p cells each way)."""
    q = max(1, round(p * NY / NY0)); an = rng.random((q, p)) * 2 * math.pi; gx, gy = np.cos(an), np.sin(an); fx, fy = x * p / NX, y * q / NY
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
    for _ in range(4000):
        if len(maisons) >= 40: break
        cx, cy = int(rv.integers(0, NX)), int(rv.integers(0, NY))
        if not ok[cy, cx] or any(min(abs(cx - a) % NX, NX - abs(cx - a) % NX) < 160 and min(abs(cy - b) % NY, NY - abs(cy - b) % NY) < 300 for a, b, _ in maisons): continue
        n0 = len(maisons); nv = int(rv.integers(3, 7))
        for _ in range(80):
            if len(maisons) - n0 >= nv: break
            i, j = (cx + int(rv.integers(-30, 31))) % NX, (cy + int(rv.integers(-60, 61))) % NY
            if ok[j, i] and abs(h[j, i] - h[cy, cx]) < 4 and all(abs(i - a) > 17 or abs(j - b) > 30 for a, b, _ in maisons[n0:]): maisons.append((i, j, 3))
    arbres = [t for t in arbres if all(abs(t[0] - a) > 10 or abs(t[1] - b) > 22 for a, b, _ in maisons)] + maisons
    print('houses', len(maisons))
    return h * ECH, m, arbres          # the relief raised AFTER the materials are chosen (same meadows, rocks, snow)


@njit(cache=True)
def projeter(H, a, b, dec, haut):
    """Two turns of the torus (the first one provides what is behind), from nearest to farthest."""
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
    """occ[band, x]: for an actor standing at G = 4*band, number of lines above G where what is in front begins."""
    o = np.zeros((256, 1024), np.uint8)
    for bd in range(256):
        g = bd * 4
        for x in range(1024):
            v = 0
            for k in range(255, 0, -1):          # from 255 lines above down to G
                r = (g - k) % 1024
                df = (G[r, x] - g) % 1024
                if df > 512: df -= 1024
                if df > 3:
                    v = k; break
            o[bd, x] = v
    return o


def hauteurs(h, m, arbres):
    """Ground in screen coordinates: square (cx, cy) of 4 x 4 px -> point of the world (x = 4cx+2, y = (4cy+2) / A)."""
    cy, cx = np.mgrid[0:256, 0:256]; wx = cx * 4 + 2; wy = np.round((cy * 4 + 2) / A).astype(int) % NY
    hh = np.zeros((256, 256), np.int32)
    for dy in range(-int(2 / A), int(2 / A) + 1, 2):        # the whole cell (4 lines = 4 / A texels)
        for dx in (-1, 0, 1):
            hh = np.maximum(hh, np.round(h[(wy + dy) % NY, (wx + dx) % NX]).astype(np.int32))
    hh = hh.clip(0, 255); bloc = m[wy, wx] == d.MAT.index('eau')
    mont = np.zeros((256, 256), bool)                         # v3: rock and snow = walls (you walk around the massifs)
    for dy in range(-int(2 / A), int(2 / A) + 1, 2):
        for dx in (-1, 0, 1): mm = m[(wy + dy) % NY, (wx + dx) % NX]; mont |= (mm == d.MAT.index('roche')) | (mm == d.MAT.index('neige'))
    bloc |= mont
    for (i, j, k) in arbres:
        if k == 2: continue                     # bushes can be walked through
        for di in ((-1, 0, 1) if k == 3 else (0,)): bloc[int(round(j * A)) // 4 % 256, (i // 4 + di) % 256] = True
    return hh, bloc


def accessibles(hh, bloc, depart, saut=14):
    """Cells reachable on foot: climb 3 px walking, one terrace (saut) jumping; going down always works."""
    vu = np.zeros_like(bloc); q = deque([depart]); vu[depart[1], depart[0]] = True
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            u, v = (x + dx) % 256, (y + dy) % 256
            if vu[v, u] or bloc[v, u]: continue
            if hh[v, u] - hh[y, x] <= saut: vu[v, u] = True; q.append((u, v))
    return vu


@njit(cache=True)
def chemin(hh, bloc, cx, cy, saut):
    """Map of the directions towards (cx, cy): for each cell, 0..7 = where to go (E, SE, S, SW, W, NW, N, NE), 255 = no path.
    Breadth-first search run BACKWARDS: one goes from a to b if b is not blocked and h[b] - h[a] <= saut; diagonally if both
    sides are passable too."""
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


def main():
    t0 = time.time(); h, m, arbres = monde(); print('world', round(time.time() - t0, 1), 's, trees', len(arbres), 'hmax', round(h.max()), flush=True)
    img, G, sh = rendre(h, m, arbres); print('render', round(time.time() - t0, 1), 's', flush=True)
    d.png(img, 'monde_ideal.png') if False else Image.fromarray((img * 17).astype(np.uint8)).save(B / 'monde_ideal.png')
    q, nt, pals, bg, pick, pat = d.ngpc(img, fond=K); print('NGPC cells', round(time.time() - t0, 1), 's, unique tiles', nt, flush=True)
    Image.fromarray((q * 17).astype(np.uint8)).save(B / 'monde_console.png')
    seen = {}; idx = np.zeros(len(pat), int); tl = bytearray()
    for t, p in enumerate(pat):
        k = p.tobytes()
        if k not in seen:
            seen[k] = len(seen)
            for r in range(8):
                v = sum(int(p[r * 8 + c]) << (14 - 2 * c) for c in range(8)); tl += bytes((v & 255, v >> 8))
        idx[t] = seen[k]
    occ = occultation(G); print('occlusion', round(time.time() - t0, 1), 's', flush=True)
    hh, bloc = hauteurs(h, m, arbres)
    # start: a flat cell, in the middle of a large reachable area
    rng = np.random.default_rng(4); best = None
    for _ in range(60):
        x, y = (int(v) for v in rng.integers(0, 256, 2))
        if bloc[y, x] or hh[y, x] < 6: continue
        acc = accessibles(hh, bloc, (x, y)); n = int(acc.sum())
        if best is None or n > best[0]: best = (n, x, y, acc)
    n, sx0, sy0, acc = best; print('start', sx0 * 4, sy0 * 4, 'reachable cells', n, '/ 65536', flush=True)
    # crystals: on reachable terraces, at varied heights, far from one another
    cand = np.argwhere(acc & ~bloc & (hh > 8)); rng.shuffle(cand); cri = []
    def cache(cx, cy):
        """share of a crystal (8 x 16, placed 18 px above the ground) hidden by the scenery in front of it"""
        X, Gl, z = cx * 4 + 2, cy * 4 + 2, int(hh[cy, cx]); b = ((Gl + 2) >> 2) & 255; base = z + 18; n = 0
        for c in range(8):
            o = int(occ[b, (X - 4 + c) % 1024])
            if o: n += min(16, max(0, 16 - max(0, base - o)))
        return n / 128
    loin = lambda cx, cy: all(min(abs(cx - a) % 256, 256 - abs(cx - a) % 256) + min(abs(cy - b) % 256, 256 - abs(cy - b) % 256) > 34 for a, b, _ in cri)
    for (cy, cx) in cand:                                       # 5 hiding places: half behind a relief
        if len(cri) == 5: break
        if .35 < cache(cx, cy) < .8 and loin(cx, cy): cri.append((int(cx), int(cy), int(hh[cy, cx])))
    for (cy, cx) in cand:
        if len(cri) == 12: break
        if loin(cx, cy) and sum(1 for _, _, z in cri if z // 17 == hh[cy, cx] // 17) < 3:
            cri.append((int(cx), int(cy), int(hh[cy, cx])))
    print('hiding places', [round(cache(x, y), 2) for x, y, _ in cri[:5]])
    print('crystals', len(cri), 'levels', [z for *_, z in cri])
    haut = hh.astype(np.uint8)                    # 8 bits of height, no wall bit (the plane does not walk)
    ch = np.zeros((12, 256, 256), np.uint8) + 255
    for i, (cx, cy, _) in enumerate(cri): ch[i] = chemin(hh, bloc, cx, cy, 14)
    print('paths: cells linked per crystal', [int((ch[i] < 8).sum()) for i in range(len(cri))])
    (B / 'chemins.bin').write_bytes(ch.tobytes())
    (B / 'tuiles.bin').write_bytes(tl); (B / 'carte.bin').write_bytes(idx.astype('<u2').tobytes())
    (B / 'pal.bin').write_bytes(pick.astype(np.uint8).tobytes()); (B / 'haut.bin').write_bytes(haut.tobytes())
    (B / 'occ.bin').write_bytes(np.concatenate([occ, occ[:, :32]], 1).tobytes())     # rows of 1056: no wrapping in the kernel; np.save(B / 'G.npy', G)
    word = lambda c: int(c[2]) << 8 | int(c[1]) << 4 | int(c[0])
    eau = [(p, k) for p, P in enumerate(pals) for k, c in enumerate(P) if tuple(int(v) for v in c) == tuple(W3[2])]
    fum = [(i, int(round(j * A)) & 1023, int(round(h[j, i]))) for n, (i, j, k) in enumerate(t for t in arbres if t[2] == 3) if n % 2 == 0]
    (ICI / 'src/monde.h').write_text(
        '/* monde.py */\nstatic const u16 __far PALS[64] = {' + ','.join('0x%03X' % v for p in pals for v in [0] + [word(c) for c in p]) + '};\n'
        '#define FOND 0x%03X\n#define DEP_X %d\n#define DEP_Y %d\n#define NCRI %d\n' % (word(bg), sx0 * 4 + 2, sy0 * 4 + 2, len(cri)) +
        'static const u16 __far CRI[NCRI * 3] = {' + ','.join('%d,%d,%d' % (x * 4 + 2, y * 4 + 2, z) for x, y, z in cri) + '};\n' +
        # v6: the smoking houses (one in two): column, ground line, ground height; the ridge of the roof is 14 px above
        '#define NMAI %d\nstatic const u16 __far MAI[NMAI * 4] = {' % len(fum) + ','.join('%d,%d,%d,%d' % (x, (g - z) & 1023, z, n * 17 % 96) for n, (x, g, z) in enumerate(fum)) + '};  /* column, line of the foot, height, phase */\n'
        # v7: where the colour of the ripples and the foam sits in the palettes: it breathes (src/main.c, VBlank)
        '#define NEAU %d\nstatic const u16 __far EAU[NEAU] = {' % len(eau) + ','.join('0x%X' % (0x8300 + (p * 4 + 1 + k) * 2) for p, k in eau) + '};\n' +
        'static const u32 __far MAO[NMAI] = {' + ','.join('%d' % ((((g + 2) >> 2) & 255) * 1056 + x) for x, g, z in fum) + '};  /* its column in the OCC table */\n', encoding='ascii')
    print('tiles', len(seen), 'bytes', len(tl), 'done', round(time.time() - t0, 1), 's')


if __name__ == '__main__':
    main()
