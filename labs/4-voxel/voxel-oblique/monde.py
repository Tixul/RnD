# -*- coding: utf-8 -*-
"""VOXEL_OBLIQUE: the world. A 1024 x 1024 height map (torus) is projected ONCE on the PC, obliquely:
screen line = ground y - height. The nearest point hides what is behind it (voxel algorithm, column by
column), then the picture is cut into 8x8 tiles of 3 colours + backdrop, 16 palettes for the whole world.
Sorties : build/tuiles.bin, carte.bin (numero de tuile), pal.bin (palette), haut.bin (hauteur / 4x4), src/monde.h."""
import math, sys, json
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent; N = 1024
R = lambda a, dx, dy: np.roll(np.roll(a, dy, 0), dx, 1)
def noise(rng, p, x, y):
    an = rng.random((p, p)) * 2 * math.pi; gx, gy = np.cos(an), np.sin(an); fx, fy = x * p / N, y * p / N
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - x0, fy - y0; s = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    g = lambda i, j: gx[(y0 + j) % p, (x0 + i) % p] * (tx - i) + gy[(y0 + j) % p, (x0 + i) % p] * (ty - j)
    a = g(0, 0) + (g(1, 0) - g(0, 0)) * s(tx); b = g(0, 1) + (g(1, 1) - g(0, 1)) * s(tx); return a + (b - a) * s(ty)
unit = lambda a: (a - a.min()) / (a.max() - a.min())
def ease(a, lo, hi): t = np.clip((a - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)
def spread(m, r):
    o = m.copy()
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            if i * i + j * j <= r * r + 1: o |= R(m, i, j)
    return o
# ramps: [shade, middle, light] in 0..15; few colours, clear ones
RAMP = dict(herbe=((3, 7, 3), (5, 10, 3), (8, 12, 4)), sable=((10, 8, 5), (13, 11, 6), (15, 13, 8)), roche=((4, 4, 6), (8, 7, 7), (11, 10, 9)),
            neige=((8, 10, 13), (12, 13, 15), (15, 15, 15)), foret=((1, 4, 3), (2, 6, 3), (4, 9, 3)), ble=((9, 8, 3), (12, 11, 3), (14, 13, 5)),
            terre=((6, 4, 3), (9, 6, 4), (11, 8, 5)), route=((8, 7, 6), (11, 10, 8), (13, 12, 10)), toit=((8, 2, 2), (12, 3, 2), (15, 6, 4)), mur=((8, 8, 9), (12, 12, 12), (15, 15, 14)),
            eau=((1, 5, 10), (2, 7, 12), (4, 9, 13)), bord=((6, 11, 13), (6, 11, 13), (6, 11, 13)))
NAMES = list(RAMP)
def world(seed=7):
    rng = np.random.default_rng(seed); y, x = np.mgrid[0:N, 0:N].astype(float); nz = lambda p, a=x, b=y: noise(rng, p, a, b)
    wx, wy = x + 26 * nz(7), y + 26 * nz(7); f = unit(nz(4, wx, wy) + .55 * nz(8, wx, wy) + .12 * nz(24, wx, wy)); sea = .36; l = np.clip((f - sea) / (1 - sea), 0, 1)
    rid = (1 - np.abs(nz(13, wx, wy)) * 2) ** 2; mount = ease(l, .42, .85); h = np.where(l > 0, 1.5 + 12 * ease(l, .03, .45) + 62 * mount * (.45 + .75 * rid), 0)
    river = np.abs(nz(5, wx, wy)) ; riv = (river < .022) & (l > .0) & (mount < .10); h = np.where(river < .06, h * (1 - .8 * ease(-river, -.06, -.02) * (mount < .3)), h); h = np.where(riv, 0, h)
    for _ in range(2): h = np.where(h > 0, (h * 4 + R(h, 1, 0) + R(h, -1, 0) + R(h, 0, 1) + R(h, 0, -1)) / 8, 0)
    gx = (R(h, -1, 0) - R(h, 1, 0)) * .5; gy = (R(h, 0, -1) - R(h, 0, 1)) * .5; g = np.hypot(gx, gy)
    m = np.full((N, N), NAMES.index('herbe')); put = lambda c, n: m.__setitem__(c, NAMES.index(n)); land = h > 0
    flat = land & (g < .30) & (h > 3) & (h < 22); zone = nz(9) > .03
    cx, cy = (x // 40).astype(int), (y // 28).astype(int); kind = (cx * 7 + cy * 13 + (cx * cy) % 5) % 7
    fld = flat & zone; put(fld & (kind < 2), 'ble'); put(fld & (kind == 3), 'terre')
    furrow = fld & (kind == 3) & (y % 4 < 1)
    hedge = fld & ((x % 40 < 2) | (y % 28 < 2))
    beach = land & spread(~land, 5) & (g < .8) & ~spread(riv, 5); put(beach, 'sable')
    put((g > .62) & (h > 6), 'roche'); put((h > 44) & (g < 1.5), 'neige')
    road = (np.abs(nz(6)) < .013) & (land | spread(land, 3)) & (mount < .35); put(road, 'route'); h = np.where(road & (h < 3), 3, h)
    put(h <= 0, 'eau'); put((h <= 0) & spread(h > 0, 2), 'bord')
    H = h.copy(); jit = np.zeros((N, N)); jit[hedge & ~road] = -.5; put(hedge & ~road & (m != NAMES.index('sable')), 'foret'); jit[furrow] = -1
    wood = (nz(14) > .10) & (g < .75) & land & (h > 3) & (h < 42) & ~fld & ~spread(road, 3) & ~beach
    lone = land & (h > 3) & (h < 30) & (g < .5) & ~spread(road, 4) & ~beach
    trees = 0; ball = [(i, j, 1 - (i * i + j * j) / 13) for i in range(-3, 4) for j in range(-3, 4) if i * i + j * j < 13]
    for cy0 in range(0, N, 7):
        for cx0 in range(0, N, 7):
            i, j = (cx0 + int(rng.integers(0, 4))) % N, (cy0 + int(rng.integers(0, 4))) % N
            if (wood[j, i] and rng.random() < .9) or (lone[j, i] and rng.random() < .03):
                b = h[j, i]; top = 7 + rng.random() * 2; trees += 1
                for a, c, k in ball:
                    q, r = (j + c) % N, (i + a) % N; z = b + 3 + (top - 3) * k ** .5
                    if z > H[q, r]: H[q, r] = z; m[q, r] = NAMES.index('foret'); jit[q, r] = (-a - c) * .28
    homes = []; near = spread(road, 17) & ~spread(road, 2) & flat & ~spread(~land, 4)
    for _ in range(9000):
        i, j = rng.integers(8, N - 24, 2)
        if near[j:j + 10, i:i + 13].all() and (H[j:j + 10, i:i + 13] - h[j:j + 10, i:i + 13]).max() < 1 and not hedge[j:j + 9, i:i + 11].any():
            b = h[j, i]
            for r in range(8):
                for q in range(11): H[j + r, i + q] = b + 6 + min(r, 7 - r) * .9; m[j + r, i + q] = NAMES.index('toit'); jit[j + r, i + q] = 1 if r < 4 else 0
            H[j + 8, i:i + 11] = b + 6; m[j + 8, i:i + 11] = NAMES.index('mur'); near[max(0, j - 14):j + 24, max(0, i - 16):i + 28] = False; homes.append((int(i + 5), int(j + 5)))
            if len(homes) > 70: break
    sun = np.array((-.8, -.6)); sh = np.zeros((N, N), bool)
    for k in range(1, 34): sh |= R(H, int(round(.8 * k)), int(round(.6 * k))) > H + k * .8 + .6
    tuft = (m == NAMES.index('herbe')) & (nz(30) > .26) & (((x * 5 + y * 3) % 11) == 0) & (y % 3 == 0); jit[tuft] = 1
    s = -(gx * sun[0] + gy * sun[1]); tone = np.where(s > .28, 2, np.where(s < -.30, 0, 1)); wat = m == NAMES.index('eau')
    tone = np.where(wat, 1, tone); tone = np.where((jit < -.4) | (sh & ~wat), 0, np.where(jit > .4, 2, tone)); tone = np.where(wat & sh, 0, tone)
    deep = wat & ~spread(h > 0, 14); tone = np.where(deep & (nz(40) > .24), 2, tone); print('arbres', trees, 'maisons', len(homes))
    return H, m, tone, homes, h
def project(H, m, tone):
    """Column by column, from the nearest (bottom) to the farthest: a line already taken stays taken. The world wraps (computed over 2 turns)."""
    ramp = np.array([RAMP[n] for n in NAMES]); col = ramp[m, tone]; out = np.zeros((2 * N, N, 3)); front = np.zeros((2 * N, N), np.int16); top = np.full(N, 2 * N); xs = np.arange(N); wall = ramp[NAMES.index('mur')]
    for y in range(2 * N - 1, -1, -1):
        yy = y % N; ys = np.maximum(np.floor(y - H[yy] + .5).astype(int), 0); lo = np.minimum(top, 2 * N); k = 0; house = m[yy] == NAMES.index('mur')
        while True:
            a = ys + k < lo
            if not a.any(): break
            c = np.where((house & (k > 0))[:, None], wall[1], col[yy]); q = ys + k; out[q[a], xs[a]] = c[a]; front[q[a], xs[a]] = yy; k += 1
        top = np.minimum(top, ys)
    return out[:N], front[:N]
W = np.array([3., 4., 2.])
def encode(img, P=16, seed=3):
    T = img.reshape(N // 8, 8, N // 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 64, 3); col, inv = np.unique(T.reshape(-1, 3), axis=0, return_inverse=True); inv = inv.reshape(-1, 64); nc = len(col)
    cnt = np.zeros((len(T), nc)); np.add.at(cnt, (np.repeat(np.arange(len(T)), 64), inv.ravel()), 1); D = (((col[:, None] - col[None]) ** 2) * W).sum(-1)      # palettes picked AMONG the colours of the world
    rng = np.random.default_rng(seed); sets = {}
    for c in cnt: k = tuple(np.sort(np.argsort(-c)[:4][np.sort(c)[::-1][:4] > 0])); sets[k] = sets.get(k, 0) + 1
    bg = int(np.argmax(cnt.sum(0))); uniq, w = np.unique(cnt, axis=0, return_counts=True); w = w.astype(float)
    order = sorted(sets, key=lambda k: -sets[k]); pals = [[c for c in k if c != bg][:3] for k in order[:P]]; pals = [(p + [int(rng.integers(nc)) for _ in range(3)])[:3] for p in pals]
    cost = lambda p: uniq @ D[:, [bg] + p].min(1)
    C = np.array([cost(p) for p in pals])
    for it in range(14):                                       # each palette: try every colour in every slot
        moved = 0
        for p in rng.permutation(P):
            rest = np.delete(C, p, 0).min(0); best = (np.minimum(rest, C[p]) * w).sum()
            for s in range(3):
                for c in range(nc):
                    q = list(pals[p]); q[s] = c; e = (np.minimum(rest, cost(q)) * w).sum()
                    if e < best - 1e-6: best = e; pals[p] = q; C[p] = cost(q); moved += 1
        print('tour', it, 'erreur', round(best / N / N, 3), flush=True)
        if not moved: break
    full = np.array([cnt @ D[:, [bg] + p].min(1) for p in pals]); pick = full.argmin(0); pat = np.zeros((len(T), 64), np.uint8); out = np.zeros_like(T)
    for t in range(len(T)): k = np.array([bg] + pals[pick[t]]); q = D[inv[t]][:, k].argmin(1); pat[t] = q; out[t] = col[k][q]
    return pat, pick, [[col[c] for c in p] for p in pals], col[bg], out.reshape(N // 8, N // 8, 8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(N, N, 3), float((((T - out) ** 2).mean()))
word = lambda c: int(c[2]) << 8 | int(c[1]) << 4 | int(c[0])
def main():
    H, m, tone, homes, ground = world(); img, front = project(H, m, tone); Image.fromarray((img * 17).astype(np.uint8)).save(HERE / 'build/monde_ideal.png')
    pat, pick, pals, bg, out, mse = encode(img); Image.fromarray((out * 17).astype(np.uint8)).save(HERE / 'build/monde_console.png'); print('PSNR', round(10 * math.log10(225 / mse), 1))
    seen = {}; idx = np.zeros(len(pat), int); tl = bytearray()
    for t, p in enumerate(pat):
        k = p.tobytes()
        if k not in seen:
            seen[k] = len(seen)
            for r in range(8): v = sum(int(p[r * 8 + c]) << (14 - 2 * c) for c in range(8)); tl += bytes((v & 255, v >> 8))
        idx[t] = seen[k]
    rng = np.random.default_rng(5); foes = []; road = m == NAMES.index('route')
    for _ in range(200000):
        x, y = rng.integers(8, N - 8, 2); g = ground[y, x]; ys = int(round(y - g))
        if g < 2 or ys < 12 or not road[y - 1:y + 2, x - 1:x + 2].any() or np.ptp(H[y - 8:y + 8, x - 8:x + 8]) > 5 or not (np.abs((front[ys - 6:ys + 1, x] + 0) - y) < 9).all(): continue
        if all(math.hypot((x - a + 512) % N - 512, (y - b + 512) % N - 512) > 150 for a, b, _ in foes): foes.append((int(x), int(y), int(round(g))))
        if len(foes) == 20: break
    print('cibles', len(foes)); json.dump(foes, open(HERE / 'build/cibles.json', 'w'))
    hm = np.rint(H).clip(0, 127).reshape(256, 4, 256, 4).max((1, 3)).astype(np.uint8); B = HERE / 'build'
    (B / 'tuiles.bin').write_bytes(tl); (B / 'carte.bin').write_bytes(idx.astype('<u2').tobytes()); (B / 'pal.bin').write_bytes(pick.astype(np.uint8).tobytes()); (B / 'haut.bin').write_bytes(hm.tobytes())
    np.savez_compressed(B / 'monde.npz', H=H, ground=ground, m=m, front=front, out=out); json.dump(homes, open(B / 'maisons.json', 'w')); print('tuiles', len(seen), len(tl), 'hauteur max', H.max())
    (HERE / 'src/monde.h').write_text('/* monde.py */\nstatic const u16 __far PALS[64] = {' + ','.join('0x%03X' % v for p in pals for v in [0] + [word(c) for c in p]) + '};\n#define FOND 0x%03X\n' % word(bg) + '#define NCIB %d\nstatic const u16 __far CIB[NCIB * 3] = {' % len(foes) + ','.join('%d,%d,%d' % f for f in foes) + '};\n', encoding='ascii')
if __name__ == '__main__': main()
