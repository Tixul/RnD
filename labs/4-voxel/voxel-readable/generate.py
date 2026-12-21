# -*- coding: utf-8 -*-
"""VOXEL_LISIBLE: tables + exact Python twin of the engine (src/vox.asm).
World: 256 x 256 torus. 64 KB pages: height 0..127 | near material | far material (majority of the neighbourhood).
Matiere = teinte (0 eau, 1 sombre, 2 moyen, 3 clair) | famille << 2 (0 vegetation, 1 mineral).
Rayon : NZ echantillons, pas 2, 4 puis 8. Une tuile de 8 x 8 prend UNE palette = famille + distance, lue a son milieu."""
import math, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import outils_relief as M
N = 256; H, COLS, HOR, TOPL = 88, 40, 72, 24; FOCAL, HS, Z0 = 128, 4, 6
SEGS = [(10, 2), (6, 4), (7, 12)]; NZ = sum(n for n, _ in SEGS); FARK = 16
Zs = []; _z = Z0
for _n, _s in SEGS:
    for _ in range(_n): _z += _s; Zs.append(_z)
BANDS = 8; ROWS = 0x4400; SETA, SETB = 36, 256
noise, grid, unit, ease, ROLL = M.noise, M.grid, M.unit, M.ease, M.ROLL
def major(c, r):
    v = np.stack([sum(ROLL(c == t, i, j).astype(int) for i in range(-r, r + 1) for j in range(-r, r + 1)) + (c == t) for t in range(8)]); return v.argmax(0)
def world(seed=5, amp=66):
    rng = np.random.default_rng(seed); x, y = grid(); nz = lambda p, a=x, b=y: noise(rng, p, a, b)
    wx, wy = x + 7 * nz(6), y + 7 * nz(6); f = unit(nz(4, wx, wy) + .5 * nz(8, wx, wy) + .08 * nz(18, wx, wy)); l = np.clip((f - .36) / .64, 0, 1)
    rid = (1 - np.abs(nz(9, wx, wy)) * 1.8) ** 2; mt = ease(l, .45, .85); h = np.where(l > 0, 2 + 7 * ease(l, .02, .4) + amp * mt * (.45 + .7 * rid), 0)
    for _ in range(2): h = np.where(h > 0, (h * 4 + ROLL(h, 1, 0) + ROLL(h, -1, 0) + ROLL(h, 0, 1) + ROLL(h, 0, -1)) / 8, 0)
    b = M.blur(h, 3); gx = (ROLL(b, -1, 0) - ROLL(b, 1, 0)) * .5; gy = (ROLL(b, 0, -1) - ROLL(b, 0, 1)) * .5; s = gx * .8 + gy * .6; g = np.hypot(gx, gy); land = h > 0
    c = np.where(s > .5, 3, np.where(s < -.5, 1, 2)); flat = land & (g < .8) & (h > 3) & (h < 20)
    cx, cy = (x // 20).astype(int), (y // 14).astype(int); k = (cx * 7 + cy * 13 + (cx * cy) % 5) % 6; field = flat & (nz(6) > -.05)
    c = np.where(field, np.where(k < 2, 3, 2), c); c[field & (k == 4)] = 7
    X = h.copy(); wood = land & (nz(9) > .12) & (g < 1.7) & (h > 3) & (h < 40) & ~field; wood = M.blur(wood.astype(float), 2) > .5; wood &= land; X[wood] += 5; c[wood] = 1
    beach = land & (h < 3.4) & (g < 1.4) & ~wood; c[beach] = 7
    rock = land & ((g > 1.9) | (h > 34)) & ~wood; c[rock] = np.where(s > .1, 6, 5)[rock]; snow = h > 50; c[snow] = np.where(s < -.8, 6, 7)[snow]
    road = land & (np.abs(nz(4)) < .024) & (h < 26); c[road] = 7; X[road] = h[road]
    sd = np.zeros((N, N), bool)
    for q in range(1, 18): sd |= ROLL(X, int(round(.8 * q)), int(round(.6 * q))) > X + q * 1.9 + 1
    c = np.where(sd & land, np.where(c > 3, 5, 1), c); c = np.where(land, c, 0)
    near = np.where(road | ~land, c, major(major(c, 2), 1)); far = np.where(~land, 0, major(major(np.where(road, 2, c), 3), 2)); near[land & (near == 0)] = 7; far[land & (far == 0)] = 7
    return dict(hm=np.clip(np.rint(X), 0, 127).astype(np.uint8), near=near.astype(np.uint8), far=far.astype(np.uint8))
def tables(HOR=HOR):
    proj = np.zeros((256, NZ), int); rows = np.zeros((H + 1, 32), np.uint8)
    for i in range(256):
        for k, z in enumerate(Zs): proj[i, k] = min(max(HOR + math.floor((i - 128) * FOCAL / HS / z + .5), 0), H)
    for t in range(H + 1):
        for k in range(NZ): rows[t, k] = max(int((proj[:, k] <= (min(t + 1, H - 1) if k >= 10 and t < H else t)).sum()) - 1, 0)   # far away: at least 2 lines
        rows[t, 29] = t
    page = np.zeros((256, 256), np.uint8)
    for k in range(NZ): a = ROWS + 32 * proj[:, k] + k + 1; page[:, 2 * k] = a & 255; page[:, 2 * k + 1] = a >> 8
    rays = np.zeros((256, COLS), np.uint32)
    for a in range(256):
        t = a * 2 * math.pi / 256; fx, fy = math.sin(t), -math.cos(t)
        for c in range(COLS): q = (c - 19.5) * 4 / FOCAL; rays[a, c] = ((round(256 * (fy + math.sin(t) * q)) << 16) + round(256 * (fx + math.cos(t) * q))) & 0xFFFFFFFF
    page[:, 96:256] = np.frombuffer(rays.astype('<u4').tobytes(), np.uint8).reshape(256, 160)
    return dict(proj=proj, rows=rows, page=page, rays=rays)
T = tables(); HOR2 = 118; T2 = tables(HOR2)   # the parachute looks down: the horizon is above the picture
VAGUE, PHASES, NIV = 8, 16, [24 + 6 * i for i in range(18)]   # one wave = 8 texels, 16 phases; camera heights 24..126
BAND = [min(BANDS - 1, int(math.sqrt((z - Zs[0]) / (Zs[-1] - Zs[0])) * BANDS)) for z in Zs]
def kflat(r, cam, HOR=HOR):                            # sample that hits flat ground (height 8) in the middle of row r
    line = H - 1 - (8 * r + 4); return NZ - 1 if line >= HOR - 1 else next((k for k, z in enumerate(Zs) if HOR - max(cam - 8, 6) * 32 / z >= line), NZ - 1)
KFLAT = [[kflat(r, cam) for r in range(11)] for cam in range(129)]; KFLAT2 = [[kflat(r, cam, HOR2) for r in range(11)] for cam in range(129)]
LIM = 48
def render(w, u, v, ang, cam, plonge=0, lim=LIM):
    T, KFLAT = (globals()['T2'], KFLAT2) if plonge else (globals()['T'], globals()['KFLAT'])
    """-> pixels (H x 160, 0..3), palettes (11 x 20), sommets (40)."""
    px = np.zeros((H, 160), np.uint8); att = np.zeros((11, 20), np.uint8); tops = []; st = [0, 0, 0]; bord = {}
    for c in range(COLS):
        d = int(T['rays'][ang & 255, c]); p = ((v << 16) + u + d * Z0) & 0xFFFFFFFF; top = 0; e = 0; runs = []; k = 0
        for j, (n, s) in enumerate(SEGS):
            if j == 1:                            # the near segment is cast once for two columns
                if c & 1: top, e, runs = mark[0], mark[1], list(mark[2]); p = ((v << 16) + u + d * 26) & 0xFFFFFFFF; k = 10
                else: mark = (top, e, list(runs))
            for _ in range(n if j or not c & 1 else 0):
                p = (p + d * s) & 0xFFFFFFFF; uu, vv = p >> 8 & 255, p >> 24; b = (int(w['hm'][vv, uu]) - cam + 128) & 255; st[0] += 1
                if b > T['rows'][top, k]:
                    a = int((w['far'] if k >= FARK else w['near'])[vv, uu]); st[1] += 1
                    if a != e: runs.append((top, k + 1, e)); e = a; st[2] += 1
                    top = int(T['proj'][b, k])
                k += 1
        runs.append((top, NZ, e)); lo = 0; ks = 0; haut = top
        up = H; biseau = []
        for i in range(len(runs) - 1, -1, -1):      # the sloped edges, from top to bottom
            t, _, b = runs[i]; crete = i == len(runs) - 1; a = 0 if crete else runs[i + 1][2]; bas = runs[i - 1][0] if i else 0; plein = t
            if (crete and b and (isinstance(lim, int) or lim[c >> 2] != 1)) or (not crete and t < (lim if isinstance(lim, int) else lim[c >> 2]) and t and not (c & 1 and runs[i][1] <= SEGS[0][0])):
                t0, c0 = bord.get((a, b), (0, -9)); bord[a, b] = (t, c); d = abs(t0 - t)
                if c0 >= c - 2 and 2 <= d <= 15 and (t0 <= up if t0 > t else bas <= t0):
                    biseau.append((min(t, t0), d, t0 > t, a & 3, b & 3))
                    if t0 > t and crete: haut = t0
                    if t0 < t: plein = t0
            up = plein
        for t, ke, q in runs:
            px[H - t:H - lo, c * 4:c * 4 + 4] = q & 3
            if c & 1:
                for r in range(11):             # the highest pass spills over the tile of the crest
                    if lo <= H - 1 - (8 * r + 4) and (H - 1 - (8 * r + 4) < t or t == top and r >= max(0, min(10, (H - max(haut, tops[-1])) >> 3))): kk = min(KFLAT[cam][r], ke - 1); att[r, c >> 1] = BAND[kk] | (q >> 2) << 3
            lo, ks = t, ke if t else 0
        for y0, d, gauche, a, b in biseau:
            for i in range(d):
                k = sum((2 * x + 1) * d < 8 * d - 4 * (2 * i + 1) for x in range(4))
                for x in range(4): px[H - 1 - y0 - i, c * 4 + x] = b if (x < k if gauche else 3 - x < k) else a
        tops.append(haut)
    return px, att, tops, st
SOIR = dict(veg=((2, 6, 4), (7, 9, 3), (15, 12, 7)), mn=((8, 5, 7), (12, 8, 8), (15, 14, 14)), haze=(15, 11, 10)); CIEL2 = dict(sky=(6, 6, 12), haze=(15, 11, 10), sea=((14, 10, 11), (3, 4, 9)))
VEG = ((1, 6, 4), (5, 11, 4), (15, 14, 9)); MIN = ((7, 6, 7), (11, 10, 9), (15, 15, 15)); HAZE = (11, 13, 14)   # foret, herbe, sable ; roche, roche claire, blanc
mix = lambda a, b, t: tuple(a[i] + (b[i] - a[i]) * t for i in range(3)); word = lambda c: sum(min(15, max(0, int(v + .5))) << 4 * i for i, v in enumerate(c))
def palettes(veg=VEG, mn=MIN, haze=HAZE): return [[0] + [word(mix(c, haze, max(0, b - .5) / BANDS * .86)) for c in F] for F in (veg, mn) for b in range(BANDS)]
def backdrop(sky=(5, 9, 15), haze=HAZE, sea=((9, 12, 14), (1, 5, 10)), HOR=HOR, h=0, phase=0.):
    # h > 0: waves in perspective, one every VAGUE texels, seen from height h; they fade out as they get closer together
    hz = TOPL + H - HOR
    if h:
        o = backdrop(sky, haze, sea, HOR)
        for y in range(max(hz + 6, 0), 112):
            d = y - hz + .5; z = h * FOCAL / HS / d; ecart = VAGUE * d * d / (h * FOCAL / HS); f = min(1, max(0, (ecart - 4) / 8)); c = mix(*sea, min(1, (y - hz) / 45) ** .55)
            x = ((z + phase) / VAGUE) % 1; a = max(0, math.cos(2 * math.pi * x)) ** 5 * .34 - max(0, math.cos(2 * math.pi * (x - .28))) ** 3 * .12
            o[y] = word(mix(c, (15, 15, 15), a * f) if a > 0 else mix(c, (0, 0, 0), -a * f))
        return o
    return [word(mix(sky, haze, (y / hz) ** 1.4)) if y < hz else word(mix(*sea, min(1, (y - hz) / 45) ** .55)) for y in range(152)]
rgb = lambda w: [(w & 15) * 17, (w >> 4 & 15) * 17, (w >> 8 & 15) * 17]
def picture(px, att, pal, bd):
    o = np.zeros((TOPL + H, 160, 3), np.uint8)
    for y in range(TOPL + H): o[y] = rgb(bd[y])
    P = np.array([[rgb(c) for c in p] for p in pal]); A = np.repeat(np.repeat(att, 8, 0), 8, 1); m = px > 0; o[TOPL:][m] = P[A[m], px[m]]; return o
if __name__ == '__main__':
    from PIL import Image
    w = world(); lut = np.array([(2, 7, 12), *VEG, (2, 7, 12), *MIN]); im = Image.new('RGB', (1030, 512)); [im.paste(Image.fromarray((lut[w[n]] * 17).astype(np.uint8)).resize((512, 512), 0), (i * 516, 0)) for i, n in enumerate(('near', 'far'))]; im.save('build/carte.png')
    out = Image.new('RGB', (4 * 324, 4 * 228)); P = palettes(); B = backdrop(); rng = np.random.default_rng(3); S = []
    for i in range(16):
        u, v, a = (int(t) for t in rng.integers(0, 256, 3)); cam = max(int(w['hm'][v, u]) + 24, 40); px, att, tops, st = render(w, u << 8, v << 8, a, cam); S.append(st)
        out.paste(Image.fromarray(picture(px, att, P, B)).resize((320, 224), 0), (i % 4 * 324, i // 4 * 228))
    out.save('build/etude.png'); print('par colonne : echantillons, visibles, changements', np.mean(S, 0) / 40, 'max', np.max(S, 0) / 40, 'BAND', BAND)
