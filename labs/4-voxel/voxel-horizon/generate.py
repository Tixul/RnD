# -*- coding: utf-8 -*-
"""VOXEL_TEXTURE: tables + exact Python twin of the engine (src/vox.asm).
World: 256 x 256 torus (height, family, far colour) + 512 x 512 texture, see peinture.py. Sea on the seams u, v = 0 and 128.
Ray: steps of 4, 8 then 12 (SEGS). An 8 x 8 tile takes ONE palette = family + distance."""
import math, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import outils_relief as M
N = 256; H, COLS, HOR, TOPL = 88, 40, 50, 24;      # VOXEL_HORIZON: horizon at line 62 (VOLTIGE: 40), a walker sees far
FOCAL, HS, Z0 = 128, 4, 6
SEGS = [(5, 4), (3, 8), (7, 12)]; NZ = sum(n for n, _ in SEGS); FARK = 16
SEUIL, MT = 4, 20                                       # a tile takes the palette of the ground that reaches its 3rd line; beyond MT lines the step per line is computed
KD = 3                                                 # samples 0..KD-1, right in front: one texel read for two lines
MOITIE = 243                                           # half of the picture later than that: the right half is drawn cheaper
MINFS = [0] * 5 + [20, 16, 14, 12, 10, 9, 8, 7, 6, 5, 4]   # the brake, kt = 5..15: far runs shorter than that stay plain, tall faces keep their relief
HAUT = 25                                              # samples 5..7 braked: runs that tall still read the fine texture
MINF = 4                                               # shorter far runs stay plain
MF = 30                                                # far runs up to MF lines take their step from the same tables
PENTE = 24                                             # a crest step of 2..PENTE-1 lines becomes a slope
KT = 8                                                 # samples 0..KT-1 read the fine texture, the others the plain distant map
Zs = []; _z = Z0
for _n, _s in SEGS:
    for _ in range(_n): _z += _s; Zs.append(_z)
BANDS = 8; ROWS = 0x4400; SETA, SETB = 36, 256
noise, grid, unit, ease, ROLL = M.noise, M.grid, M.unit, M.ease, M.ROLL
def major(c, r):
    v = np.stack([sum(ROLL(c == t, i, j).astype(int) for i in range(-r, r + 1) for j in range(-r, r + 1)) + (c == t) for t in range(8)]); return v.argmax(0)
def world(seed=5, amp=66):
    rng = np.random.default_rng(seed); x, y = grid(); nz = lambda p, a=x, b=y: noise(rng, p, a, b)
    wx, wy = x + 7 * nz(6), y + 7 * nz(6); f = unit(nz(4, wx, wy) + .5 * nz(8, wx, wy) + .08 * nz(18, wx, wy)); cou = np.minimum(np.abs((x + 64) % 128 - 64), np.abs((y + 64) % 128 - 64)); f = f + .10 - .9 * np.exp(-(np.maximum(cou - 4, 0) / (6 + 4 * nz(7))) ** 2); l = np.clip((f - .36) / .64, 0, 1)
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
J = [*range(1, 17), *range(18, 25, 2), 28, 32, 36, 40]  # step per line = 16 d / j: j = 2 m for steps of 4 texels, m for those of 8; else the nearest
JN = {j: min(range(len(J)), key=lambda i: abs(1 / J[i] - 1 / j)) for j in range(1, 2 * MT + 1)}
def pas_table():
    o = np.zeros((256, 20, len(J)), np.uint32)
    for a in range(256):
        t = a * 2 * math.pi / 256; fx, fy = math.sin(t), -math.cos(t)
        for c in range(20):
            q = (2 * c - 19) * 4 / FOCAL
            for i, j in enumerate(J): o[a, c, i] = ((round(4096 * (fy + fx * q) / j) << 16) + round(4096 * (fx - fy * q) / j)) & 0xFFFFFFFF
    return o
PF = lambda m: JN[(4 * m + 1) // 3]                    # far runs: 12 map units over m lines, the table number
def poids(n): return 0 if n < 2 else min(32767, 65536 // n)
def ou_pas(i): return (0x2F0000 if i > 20 else 0x380000 + (i // 3 << 16)) + 80 * (i % 3)      # where make_data.py puts table i
def tables(HOR=HOR):
    proj = np.zeros((256, NZ), int); rows = np.zeros((H + 1, 32), np.uint8)
    for i in range(256):
        for k, z in enumerate(Zs): proj[i, k] = min(max(HOR + math.floor((i - 128) * FOCAL / HS / z + .5), 0), H)
    for t in range(H + 1):
        for k in range(NZ): rows[t, k] = max(int((proj[:, k] <= (min(t + 1, H - 1) if k >= 5 and t < H else t)).sum()) - 1, 0)   # far away: at least 2 lines
        rows[t, 28] = rows[t, KT:NZ].min(); rows[t, 29] = t; rows[t, 24] = poids(t) & 255; rows[t, 25] = poids(t) >> 8
        if 1 < t <= MF: rows[t, 16:20] = list(ou_pas(PF(t)).to_bytes(4, 'little'))
    page = np.zeros((256, 256), np.uint8)
    for k in range(NZ): a = ROWS + 32 * proj[:, k] + k + 1; page[:, 2 * k] = a & 255; page[:, 2 * k + 1] = a >> 8
    rays = np.zeros((256, COLS), np.uint32)
    for a in range(256):
        t = a * 2 * math.pi / 256; fx, fy = math.sin(t), -math.cos(t)
        for c in range(COLS): q = (c - 19.5) * 4 / FOCAL; rays[a, c] = ((round(256 * (fy + math.sin(t) * q)) << 16) + round(256 * (fx + math.cos(t) * q))) & 0xFFFFFFFF
    page[:, 96:256] = np.frombuffer(rays.astype('<u4').tobytes(), np.uint8).reshape(256, 160)
    return dict(proj=proj, rows=rows, page=page, rays=rays)
PAS = pas_table(); T = tables(); HOR2 = 118; T2 = tables(HOR2)   # the parachute looks down: the horizon is above the picture
VAGUE, PHASES, NIV = 8, 16, [24 + 6 * i for i in range(18)]   # one wave = 8 texels, 16 phases; camera heights 24..126
BAND = [min(BANDS - 1, int(math.sqrt((z - Zs[0]) / (Zs[-1] - Zs[0])) * BANDS)) for z in Zs]
def kflat(r, cam, HOR=HOR):                            # sample that hits flat ground (height 8) in the middle of row r
    line = H - 1 - (8 * r + 4); return NZ - 1 if line >= HOR - 1 else next((k for k, z in enumerate(Zs) if HOR - max(cam - 8, 6) * 32 / z >= line), NZ - 1)
KFLAT = [[kflat(r, cam) for r in range(11)] for cam in range(129)]; KFLAT2 = [[kflat(r, cam, HOR2) for r in range(11)] for cam in range(129)]
def render(w, u, v, ang, cam, plonge=0, KT=NZ, pente=1):
    demi = KT & 16; pente = pente and not KT & 32; KF = KT & 15; KT0 = 8; KT = min(KF, KT0)       # fine texture below KT, plain up to KT0, distant texture below KF
    """Exact twin of src/vox.asm. w: hm, far (byte = 4 pixels), fam (0 / 32), tex (512 x 512 bytes of 4 pixels).
    The ray gives the shape; each LINE between two samples reads its own point of the texture. -> pixels, palettes, summits, stats"""
    T = globals()['T2'] if plonge else globals()['T']; M32 = 0xFFFFFFFF; s16 = lambda a: (a & 0xFFFF) - ((a & 0x8000) << 1)
    px = np.zeros((H, 160), np.uint8); att = np.zeros((11, 20), np.uint8); tops = []; der = 0; st = [0, 0, 0, 0]; hm, tex = w['hm'], w['tex']
    def pose(l, c, b): px[H - 1 - l, c * 4:c * 4 + 4] = (b >> 6, b >> 4 & 3, b >> 2 & 3, b & 3)
    def lit(p): return int(tex[p >> 23 & 511, p >> 7 & 511])
    for c in range(COLS):
        d = int(T['rays'][ang & 255, c]); p = ((v << 16) + u + d * Z0) & M32; top = 0; k = 0; cen = 0; KT = 5 if demi and c >= COLS // 2 else KT
        for n, s in SEGS:
            pas = d * s & M32
            for _ in range(n):
                p = (p + pas) & M32; b = (int(hm[p >> 24, p >> 8 & 255]) - cam + 128) & 255; st[0] += 1
                if b > T['rows'][top, k]:
                    t = int(T['proj'][b, k]); m = t - top; st[1] += 1
                    if not hm[p >> 24, p >> 8 & 255]: top = t; k += 1; st[2] += m; continue        # the sea: the backdrop
                    if c & 1 and t >= 8 * cen + SEUIL: f = (p - d * (6 if k >= KT0 or k >= KT and m < HAUT else 2)) & M32; der = BAND[k] | int(w['fam'][f >> 24, f >> 8 & 255]) >> (3 if k >= KT0 else 2) & 8
                    while c & 1 and cen < 11 and t >= 8 * cen + SEUIL: att[10 - cen, c >> 1] = der; cen += 1
                    if k >= KT0 or k >= KT and m < HAUT:
                        # far away: the same line by line read, in the 256 x 256 map (position not doubled)
                        g = k >= KT0 and m >= (MINFS[5] if demi and c >= COLS // 2 else MINFS[KF]); f = poids(m); q = (p - pas) & M32 if g else p
                        e = 0 if not g else int(PAS[ang & 255, c >> 1, PF(m)]) if m <= MF else ((s16(pas >> 16) * f >> 16) & 0xFFFF) << 16 | (s16(pas) * f >> 16) & 0xFFFF
                        for l in range(top, t): q = (q + e) & M32; pose(l, c, int(w['loin'][q >> 24, q >> 8 & 255]))
                    else:
                        f = poids(m); e = int(PAS[ang & 255, c >> 1, JN[8 * m // s]]) if m <= MT else (((s16(pas >> 16) * f >> 16) & 0xFFFF) << 16 | (s16(pas) * f >> 16) & 0xFFFF) * 2 & M32; q = (p - pas) & M32; pg = (q >> 31) * 256, (q >> 15 & 1) * 256; q = q * 2 & M32; st[3] += 1
                        dbl = k < KD and m <= MT
                        for l in range(top, t):
                            if not dbl: q = (q + e) & M32
                            elif m == 1: q = (q + 2 * pas) & M32
                            elif (l - top) % 2 == 0 and l - top < m - 1: q = (q + 2 * e) & M32
                            pose(l, c, int(tex[pg[0] + (q >> 24), pg[1] + (q >> 8 & 255)]))
                    top = t
                k += 1
        tops.append(top)
        if c & 1:
            while cen < 11 and max(tops[-2:]) > 8 * cen: att[10 - cen, c >> 1] = der; cen += 1
    if pente: cretes(px, att, tops)
    return px, att, tops, st
def cretes(px, att, tops):
    """A step between two columns becomes a slope: the lower column receives a triangle cut out of the pixels of its neighbour."""
    t0 = list(tops)
    for c in range(COLS):
        t = t0[c]; a = t0[c - 1] - t if c else 0; b = t0[c + 1] - t if c < COLS - 1 else 0
        if a >= PENTE: a = 0
        if b >= PENTE: b = 0
        g = a >= b; D = a if g else b
        if D < 2: continue
        n = c - 1 if g else c + 1; mx = max(t0[c & ~1], t0[c | 1])
        for l in range(D):
            nb = ((D - l) * 8 // D + 1) // 2; y = H - 1 - t - l; nb = min(nb, 4)     # 4 pixels at the bottom, 1 at the top
            nb = max(nb, 1); i = slice(0, nb) if g else slice(4 - nb, 4); s = px[y, n * 4:n * 4 + 4][i]; px[y, c * 4:c * 4 + 4] = 0; px[y, c * 4:c * 4 + 4][i] = s
        if n >> 1 != c >> 1:
            for r in range((mx + 7) // 8, (t + D + 7) // 8): att[10 - r, c >> 1] = att[10 - r, n >> 1]
        tops[c] = t + D
SOIR = dict(veg=((2, 6, 4), (7, 9, 3), (15, 12, 7)), mn=((8, 5, 7), (12, 8, 8), (15, 14, 14)), haze=(15, 11, 10)); CIEL2 = dict(sky=(6, 6, 12), haze=(15, 11, 10), sea=((14, 10, 11), (3, 4, 9)))
VEG = ((1, 6, 4), (5, 11, 4), (15, 14, 9)); MIN = ((7, 6, 7), (11, 10, 9), (15, 15, 15)); HAZE = (11, 13, 14)   # forest, grass, sand; rock, light rock, white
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
