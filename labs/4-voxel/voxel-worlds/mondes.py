"""VOXEL_MONDES - the worlds. One material per world: the engine recolours SCREEN LINES, not matters, so a
canyon, a moon, a volcano suit it better than meadows + rock + snow. Each world: height map (0..127, WATER =
transparent = the backdrop), shades near and far (one byte = 4 pixels), palettes by line, plane 2 picture."""
import math
import numpy as np
WATER = 22
N = 256
ROLL = lambda a, dx, dy: np.roll(np.roll(a, dy, 0), dx, 1)


def noise(rng, p, x, y):
    """Gradient noise, period p cells around the torus."""
    an = rng.random((p, p)) * 2 * math.pi; gx, gy = np.cos(an), np.sin(an)
    fx, fy = x * p / N, y * p / N; x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - x0, fy - y0
    s = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    g = lambda i, j: gx[(y0 + j) % p, (x0 + i) % p] * (tx - i) + gy[(y0 + j) % p, (x0 + i) % p] * (ty - j)
    a = g(0, 0) + (g(1, 0) - g(0, 0)) * s(tx); b = g(0, 1) + (g(1, 1) - g(0, 1)) * s(tx)
    return a + (b - a) * s(ty)


def grid():
    y, x = np.mgrid[0:N, 0:N].astype(float); return x, y


def unit(a): return (a - a.min()) / (a.max() - a.min())
def ease(a, lo, hi): t = np.clip((a - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)


def erode(h, talus, rounds):
    for _ in range(rounds):
        for ax in (0, 1):
            for d in (1, -1):
                mv = np.clip(h - np.roll(h, d, ax) - talus, 0, None) * .24; h = h - mv + np.roll(mv, -d, ax)
    return h


def around(cx, cy):
    """Distance and angle to a point of the torus."""
    x, y = grid(); dx, dy = (x - cx + 128) % N - 128, (y - cy + 128) % N - 128
    return np.hypot(dx, dy), np.arctan2(dy, dx)


SUN = (-.80, -.60)                          # towards the sun, on the map


def light(h, up=10., low=.55, reach=60):
    """(lambert 0..1, cast shadow 0..1 : 1 = in the shadow of something towards the sun)."""
    h = h.astype(float); gx = (ROLL(h, -1, 0) - ROLL(h, 1, 0)) * .5; gy = (ROLL(h, 0, -1) - ROLL(h, 0, 1)) * .5
    n = np.sqrt(gx ** 2 + gy ** 2 + up * up); lam = np.clip((-gx * SUN[0] - gy * SUN[1]) * .85 / n + up / n * .5, 0, 1)
    x, y = grid(); sh = np.zeros((N, N))
    for d in range(1, reach):
        xx = np.rint(x + SUN[0] * d).astype(int) % N; yy = np.rint(y + SUN[1] * d).astype(int) % N
        sh = np.maximum(sh, h[yy, xx] - h - d * low * 4)
    return lam, np.clip(sh / 3, 0, 1)


def code(q):
    """Tones 0..4 : colour 1, 1-2 mixed, 2, 2-3 mixed, 3 (odd lines: one pixel further = a fine checker)."""
    T = np.array([0x55, 0x66, 0xAA, 0xBB, 0xFF, 0x75, 0x65, 0x95], np.uint8)     # 5..7: lit windows, sparse mid
    return T[np.where(q >= 15, np.clip(q - 10, 0, 7), np.clip(np.rint(q), 0, 4)).astype(int)]


def final(h, near, far):
    hm = np.where(h < WATER, WATER, np.clip(h, 0, 127)).astype(np.uint8); out = []
    for q in (near, far):
        s = code(q); s[hm <= WATER] = 0; out.append(s)
    return dict(hm=hm, near=out[0], far=out[1])


HZ = 62


def canyon():
    rng = np.random.default_rng(3); x, y = grid()
    wx, wy = x + 16 * noise(rng, 5, x, y), y + 16 * noise(rng, 5, x, y)
    f = unit(noise(rng, 5, wx, wy) + .45 * noise(rng, 10, wx, wy) + .16 * noise(rng, 22, x, y))
    h = 26 + 7 * noise(rng, 14, x, y)                         # the floor, then three storeys of cliffs
    for lo, hi, up in ((.45, .49, 24), (.56, .60, 30), (.68, .715, 26)): h = h + up * ease(f, lo, hi)
    riv = np.abs(noise(rng, 3, wx, wy)); h = np.where(f < .47, h - 14 * (1 - ease(riv, .0, .07)), h)
    low = ease(-f, -.50, -.40)                                # buttes and needles stand in the open valleys
    for cx, cy, r, top in ((196, 60, 7, 96), (212, 74, 4, 104), (188, 82, 5, 84), (60, 150, 8, 92), (74, 164, 4, 108), (120, 30, 6, 100), (30, 220, 7, 98), (44, 208, 3.4, 90), (150, 190, 6, 102), (236, 150, 5, 100)):
        d, a = around(cx, cy); d = d + .8 * np.sin(a * 3 + cx); h = np.maximum(h, np.where(d < r, top - 2 * (d > r * .6), 0)); h = np.maximum(h, 26 + 24 * np.clip(1 - (d - r) / (r * 1.6), 0, 1) * (d >= r) - 0)
    h = erode(h, 6.5, 6); needles = h.copy(); h = np.maximum(erode(h, 6.5, 16), needles - 6); lam, sh = light(h, 11, .62)
    strata = np.array([0, .9, -.5, .5, -.9, .4, 1.0, -.6, .1])[(np.clip(h + 2.2 * noise(rng, 20, x, y), 0, 127) / 5.2).astype(int) % 9]
    gx = np.maximum(np.abs(h - ROLL(h, 1, 0)), np.abs(h - ROLL(h, 0, 1))); cliff = ease(gx, 2, 5)
    q = (lam - .5) * 4.4 + 2.5; q = q + strata * cliff * 1.6 - sh * 1.25
    q = q + (rng.random((N, N)) - .5) * .5
    w = final(h, q, 1.0 + q * .75)
    w.update(name='CANYON', HUD=(0x324, 0x79C), DUST=0xADF, START=(60, 205, 0), FOE=(0x413, 0xD4A, 0xFEF), GLINT=(.9, 1, .8), SKY=[(0, (3, 6, 12)), (26, (6, 10, 14)), (48, (12, 13, 13)), (HZ - 1, (15, 13, 10))],
             SEA=[(HZ, (12, 12, 11)), (HZ + 10, (5, 11, 11)), (HZ + 30, (2, 9, 10)), (HZ + 48, (1, 7, 9))],
             MID=[(HZ - 30, (12, 7, 5)), (HZ - 4, (12, 8, 6)), (HZ + 14, (12, 6, 3)), (HZ + 58, (11, 5, 2))],
             LIT=0x5BF, RMAX=14,
             DARK=[(HZ - 30, (9, 6, 8)), (HZ, (9, 6, 7)), (HZ + 14, (6, 3, 5)), (HZ + 58, (4, 1, 3))], HAZY=(0x9AD, 0xCDF, 0xFFF))
    return w


def moon():
    rng = np.random.default_rng(8); x, y = grid()
    h = 62 + 60 * noise(rng, 4, x, y) + 16 * noise(rng, 9, x, y)
    for k in range(150):
        r = min(38, 3.6 / (rng.random() ** .7 + .05)); cx, cy = rng.random(2) * N
        d = np.hypot((x - cx + N / 2) % N - N / 2, (y - cy + N / 2) % N - N / 2) / r
        deep = min(34, r * 1.5); bowl = np.where(d < 1, (d ** 2.4) * deep * 1.35 - deep, deep * .35 * np.exp(-((d - 1) * 3.2)))
        h = h + bowl + (np.where(d < .22, (1 - d / .22) * deep * .5, 0) if r > 16 else 0)
    h = np.clip(h, WATER + 2, 122); h = erode(h, 9, 4); lam, sh = light(h, 12, .5)
    q = (lam - .48) * 6 + 1.95 - sh * 2.7 + (rng.random((N, N)) - .5) * .5
    for cx, cy, r in ((70, 90, 60), (190, 210, 48)):           # bright rays thrown by young craters
        d, a = around(cx, cy); ray = ease(np.sin(a * 7 + cx) + .6 * np.sin(a * 11 + 2), .7, 1.3) * (d < r) * np.clip(1 - d / r, 0, 1) ** .5; q = np.where(sh < .3, q + ray * 1.8, q)
    for cx, cy in ((150, 120), (40, 200)):                     # two bases: a levelled pad, blocks, masts, lit windows
        d, a = around(cx, cy); g = float(np.median(h[d < 14])); f = ease(-d, -22, -13); h = h * (1 - f) + g * f; q = np.where(d < 14, 2, q); q = np.where((d > 12.5) & (d < 14), 4, q)
        for dx, dy, wx, wy, up in ((-8, -7, 6, 4, 12), (1, -8, 4, 7, 20), (-7, 1, 9, 3, 9), (5, 2, 3, 3, 34), (-1, 6, 6, 3, 14)):
            X, Y = cx + dx, cy + dy; h[Y:Y + wy, X:X + wx] = g + up; q[Y:Y + wy, X:X + wx] = 3; q[Y:Y + wy, X] = 4; q[Y + wy - 1, X:X + wx] = 15; q[Y:Y + wy, X + wx - 1] = 15; q[Y, X:X + wx] = 0
    w = final(h, q, q)
    w.update(name='LUNE', HUD=(0x322, 0x987), DUST=0xEEE, START=(150, 178, 0), FOE=(0x013, 0x24E, 0xAEF), GLINT=(0, 0, 0), SKY=[(0, (0, 0, 1)), (HZ - 1, (0, 0, 2))], SEA=[(HZ, (0, 0, 2)), (HZ + 48, (0, 0, 1))],
             MID=[(HZ - 30, (8, 8, 10)), (HZ, (7, 7, 9)), (HZ + 58, (6, 6, 8))],
             LIT=0xEEE, RMAX=14, DARK=[(HZ - 30, (3, 3, 6)), (HZ, (3, 3, 5)), (HZ + 14, (2, 2, 4)), (HZ + 58, (1, 1, 3))], HAZY=(0x555, 0xC63, 0xFFF))
    return w


def volcano():
    rng = np.random.default_rng(21); x, y = grid()
    wx, wy = x + 18 * noise(rng, 6, x, y), y + 18 * noise(rng, 6, x, y)
    land = unit(noise(rng, 4, wx, wy) + .5 * noise(rng, 8, wx, wy))
    rid = sum(w * (1 - np.abs(noise(rng, p, wx, wy)) * 2.4) ** 2 for p, w in ((8, .6), (16, .3), (32, .12)))
    riv = np.minimum(np.abs(noise(rng, 5, wx, wy)), 1.3 * np.abs(noise(rng, 7, wx, wy)))
    h = 20 + 26 * land + 80 * ease(land, .42, .85) * rid; h = h - 22 * (1 - ease(riv, .0, .10)) * (1 - ease(land, .55, .7))
    cones = ((178, 150, 44, 124), (60, 60, 32, 108)); flow = np.zeros((N, N))
    for cx, cy, r, top in cones:
        d, a = around(cx, cy); d = d * (1 + .10 * np.sin(a * 5 + cx) + .05 * np.sin(a * 9)); h = np.maximum(h, top - (d / r) ** .72 * (top - 24))
        for k, (a0, w, far) in enumerate(((.4, .16, 1.0), (2.3, .12, .8), (3.9, .18, 1.1), (5.3, .10, .7))):
            b = (a - a0 - .35 * np.sin(d / 7 + k * 2) + math.pi) % (2 * math.pi) - math.pi; flow = np.maximum(flow, (np.abs(b) * np.maximum(d, 3) < 1.0 + w * 5) * (d < r * far))
        flow = np.where(d < 6.5, 1, flow)
    h = erode(h, 7, 14)
    for cx, cy, r, top in cones: d, a = around(cx, cy); h = np.where(d < 6, h - 12, h)
    h = h - 2 * flow; lam, sh = light(h, 10, .5); pool = h < WATER
    glow = np.zeros((N, N)); soft = pool.astype(float)
    for r in range(7): soft = (soft + ROLL(soft, 1, 0) + ROLL(soft, -1, 0) + ROLL(soft, 0, 1) + ROLL(soft, 0, -1)) / 5
    glow = np.clip(soft * 3.2, 0, 1) * ease(-h, -44, -26)
    q = np.clip((lam - .45) * 4 + 1.0 - sh, 0, 2) + glow * 2.6 + (rng.random((N, N)) - .5) * .5
    near = flow.astype(float); halo = sum(ROLL(near, i, j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    q = np.where(flow > 0, 4, np.where(halo > 0, np.maximum(q, 2.6 + .4 * halo.clip(0, 1)), q))
    w = final(h, q, q)
    w.update(name='VOLCAN', HUD=(0x213, 0x46A), DUST=0x4BF, START=(178, 222, 0), FOE=(0x410, 0xDA2, 0xFFC), GLINT=(.6, 1.7, .4), SKY=[(0, (2, 1, 4)), (30, (5, 1, 5)), (50, (10, 3, 3)), (HZ - 1, (15, 7, 2))],
             SEA=[(HZ, (13, 6, 2)), (HZ + 12, (14, 6, 0)), (HZ + 48, (15, 9, 1))],
             MID=[(HZ - 30, (6, 4, 6)), (HZ, (7, 4, 5)), (HZ + 58, (6, 4, 6))],
             LIT=0x16F, RMAX=14, DARK=[(HZ - 30, (5, 2, 5)), (HZ, (5, 2, 4)), (HZ + 14, (3, 1, 3)), (HZ + 58, (2, 1, 3))], HAZY=(0x314, 0x426, 0x16F))
    return w


def city():
    rng = np.random.default_rng(4); h = np.full((N, N), float(WATER)); q = np.zeros((N, N)); x, y = grid()
    dens = unit(noise(rng, 4, x, y)); B = 16
    for by in range(0, N, B):
        for bx in range(0, N, B):
            for sx, sy, wx, wy in (((1, 1, 13, 13),) if rng.random() < .3 else ((1, 1, 6, 6), (8, 1, 6, 6), (1, 8, 6, 6), (8, 8, 6, 6))):
                d = dens[by + 8, bx + 8]; top = 26 + 78 * max(0, d - .25) * rng.random() ** .8 + 16 * rng.random(); top = min(118, top)
                X, Y = bx + sx, by + sy; t = 0 if rng.random() < .5 else 1
                h[Y:Y + wy, X:X + wx] = top; q[Y:Y + wy, X:X + wx] = rng.choice([0, 0, 1, 2])
                a, b = rng.choice([15, 15, 3, 0, 16]), rng.choice([15, 1, 16, 2]); q[Y:Y + wy, X] = a; q[Y:Y + wy, X + wx - 1] = b; q[Y, X:X + wx] = b; q[Y + wy - 1, X:X + wx] = a
                if wx > 10 and top > 60: h[Y + 4:Y + 9, X + 4:X + 9] = min(126, top + 18); q[Y + 4:Y + 9, X + 4:X + 9] = 15
    canal = np.abs(((y - 128 - 34 * np.sin(x * 2 * math.pi / N) + 128) % N) - 128) < 6; h[canal] = WATER; q[canal] = 0
    bank = np.zeros((N, N), bool)
    for d in (1, -1): bank |= ROLL(canal, 0, d) & ~canal
    h[bank] = WATER + 3; q[bank] = 4                            # lit quays
    for cx, cy, up in ((64, 48, 122), (190, 60, 110), (120, 214, 116), (228, 200, 104)):      # stepped pyramids
        for r, k in ((15, .34), (12, .5), (9, .66), (6, .82), (3, 1)):
            Y0, X0, n = cy - r, cx - r, 2 * r; h[Y0:Y0 + n, X0:X0 + n] = WATER + (up - WATER) * k; q[Y0:Y0 + n, X0:X0 + n] = 1
            q[Y0:Y0 + n, X0] = 15; q[Y0 + n - 1, X0:X0 + n] = 15; q[Y0:Y0 + n, X0 + n - 1] = 16; q[Y0, X0:X0 + n] = 16
        h[cy - 1:cy + 1, cx - 1:cx + 1] = min(126, up + 14); q[cy - 1:cy + 1, cx - 1:cx + 1] = 4
    w = final(h, q, q)
    w.update(name='CITE', HUD=(0x412, 0xC64), DUST=0xFC8, START=(64, 112, 0), FOE=(0x130, 0x4D4, 0xCFC), GLINT=(.8, 1.2, .8), SKY=[(0, (1, 1, 4)), (30, (3, 2, 7)), (50, (8, 3, 8)), (HZ - 1, (14, 6, 8))],
             SEA=[(HZ, (13, 6, 8)), (HZ + 10, (9, 4, 9)), (HZ + 48, (4, 8, 13))],
             MID=[(HZ - 30, (5, 5, 9)), (HZ, (6, 5, 9)), (HZ + 58, (3, 5, 9))],
             LIT=0x6DF, RMAX=4, DARK=[(HZ - 30, (5, 3, 8)), (HZ, (5, 3, 8)), (HZ + 14, (2, 2, 6)), (HZ + 58, (1, 1, 4))], HAZY=(0x524, 0x86F, 0x6CF))
    return w


# --- plane 2, 256 x 64 px, colours 1..3 of HAZY ; feet of the range on the horizon line -----------
def put(p, img, x, y):
    for j, row in enumerate(img):
        for i, c in enumerate(row):
            if c and 0 <= y + j < 64: p[y + j, (x + i) % 256] = c


def skyline(f):
    p = np.zeros((64, 256), np.uint8)
    for x in range(256):
        t = int(f(x % 64)); p[HZ - max(1, min(16, t)):HZ, x] = 1
    return p


def disc(r, col, cut=None, bite=None):
    d = np.zeros((2 * r, 2 * r), np.uint8)
    for y in range(2 * r):
        for x in range(2 * r):
            if math.hypot(x + .5 - r, y + .5 - r) < r: d[y, x] = cut(x, y) if cut else col
            if bite and d[y, x] and math.hypot(x + .5 - r - bite, y + .5 - r - bite * .4) > r: d[y, x] = 0
    return d


def far_canyon(clouds):
    m = [5, 5, 6, 8, 12, 13, 13, 13, 13, 13, 13, 12, 8, 6, 5, 5, 4, 4, 3, 3, 3, 4, 4, 5] + [5] * 16 + [5, 6, 6, 9, 9, 9, 9, 9, 9, 9, 9, 6, 6, 5, 4, 4, 3, 3, 3, 3, 4, 4, 5, 5]; m[24:40] = [4, 4, 4, 4, 5, 9, 14, 14, 14, 9, 5, 4, 4, 4, 4, 4]
    p = skyline(lambda x: m[x])
    for c, r, w in ((1, 0, 0), (12, 2, 0), (22, 1, 0)): put(p, clouds[w], c * 8, r * 8)
    return p


def far_moon(clouds):
    p = skyline(lambda x: min(6, 3.6 + 2.4 * math.sin(x * math.pi / 16) + 1.3 * math.sin(x * math.pi / 16 * 3 + 1) + .3))
    def earth(x, y): return 3 if min(math.hypot(x - a, (y - b) * 1.5) - c for a, b, c in ((6, 5, 4), (11, 8, 3), (15, 13, 5), (6, 17, 3), (10, 22, 4))) < 0 else 2
    put(p, disc(12, 2, earth, None), 96, 8)
    rng = np.random.default_rng(2); st = np.zeros((16, 32), np.uint8)        # stars: 2 patterns of 4 tiles, repeated
    for sx, sy in ((3, 2), (6, 13), (12, 6), (17, 11), (28, 3), (21, 14)): st[sy, sx] = 3
    for cy in range(0, 48, 16):
        for cx in range(0, 256, 32):
            if not (cx in (96,) and cy < 32): put(p, st, cx + (cy // 16 % 2) * 16, cy)
    return p


def far_volcano(clouds):
    m = lambda x: max(16 - abs(x - 20) * .75 if abs(x - 20) > 3 else 13, 9 - abs(x - 46) * .5, 3 + math.sin(x * math.pi / 8))
    p = skyline(m)
    for c, r, w in ((1, 0, 0), (9, 2, 0), (20, 1, 0), (27, 3, 0)): put(p, np.minimum(clouds[w], 2), c * 8, r * 8)
    for k in range(4): p[HZ - 13:HZ - 11, k * 64 + 18:k * 64 + 23] = 3
    return p


def far_city(clouds):
    rng = np.random.default_rng(9); m = np.repeat(rng.integers(3, 15, 16), 4); p = np.zeros((64, 256), np.uint8)
    put(p, disc(16, 3, lambda x, y: 0 if y > 14 and (y - 14) % 4 == 0 else 3 if y < 16 else 2), 96, 28)
    s = skyline(lambda x: m[x % 48 if x < 48 else x - 48]); return np.where(s > 0, s, p)


for _f, _g in ((canyon, far_canyon), (moon, far_moon), (volcano, far_volcano), (city, far_city)): _f.far = _g
WORLDS = (canyon, moon, volcano, city)

# --- the same four reliefs in another light: colours only, so not one cycle more -------------------
OTHER = (
    dict(name='NUIT', HUD=(0x421, 0xA75), DUST=0xFDB, FOE=(0x013, 0x25E, 0xAEF), GLINT=(1.6, 2, 2), HAZY=(0x632, 0x964, 0xEC9), LIT=0xFDB,
         SKY=[(0, (1, 1, 4)), (30, (1, 3, 7)), (HZ - 1, (4, 7, 10))], SEA=[(HZ, (4, 7, 9)), (HZ + 10, (2, 5, 8)), (HZ + 48, (1, 2, 6))],
         MID=[(HZ - 30, (5, 6, 10)), (HZ + 14, (5, 5, 9)), (HZ + 58, (4, 3, 8))],
         DARK=[(HZ - 30, (3, 4, 8)), (HZ, (3, 3, 7)), (HZ + 14, (2, 2, 5)), (HZ + 58, (1, 0, 3))]),
    dict(name='MARS', HUD=(0x113, 0x46A), DUST=0x8BF, FOE=(0x331, 0xDD5, 0xFFE), HAZY=(0x459, 0x67B, 0x8AE), LIT=0x8BF,
         SKY=[(0, (3, 1, 2)), (30, (8, 4, 3)), (HZ - 1, (14, 9, 6))], SEA=[(HZ, (12, 7, 5)), (HZ + 48, (8, 3, 2))],
         MID=[(HZ - 30, (11, 6, 5)), (HZ, (11, 5, 4)), (HZ + 58, (9, 3, 2))],
         DARK=[(HZ - 30, (8, 4, 4)), (HZ, (7, 3, 3)), (HZ + 14, (5, 2, 2)), (HZ + 58, (3, 0, 1))]),
    dict(name='GLACIER', HUD=(0x421, 0xCA7), DUST=0xFFF, FOE=(0x013, 0x24D, 0x9DF), GLINT=(1.2, 1.2, .8), HAZY=(0xDA7, 0xFED, 0xFFF), LIT=0xFFF,
         SKY=[(0, (2, 4, 8)), (30, (5, 8, 12)), (HZ - 1, (13, 14, 15))], SEA=[(HZ, (9, 13, 14)), (HZ + 12, (4, 9, 12)), (HZ + 48, (2, 5, 10))],
         MID=[(HZ - 30, (9, 11, 14)), (HZ, (8, 10, 13)), (HZ + 58, (6, 8, 12))],
         DARK=[(HZ - 30, (6, 8, 12)), (HZ, (5, 7, 11)), (HZ + 14, (3, 5, 9)), (HZ + 58, (1, 2, 6))]),
    dict(name='AUBE', HUD=(0x423, 0xB98), DUST=0xFFF, FOE=(0x130, 0x0A3, 0x9F9), HAZY=(0xB9A, 0x9BF, 0xCFF), LIT=0xADF,
         SKY=[(0, (5, 8, 13)), (30, (9, 11, 14)), (50, (15, 12, 12)), (HZ - 1, (15, 13, 10))], SEA=[(HZ, (14, 11, 10)), (HZ + 10, (9, 10, 12)), (HZ + 48, (5, 8, 11))],
         MID=[(HZ - 30, (11, 9, 11)), (HZ, (10, 8, 10)), (HZ + 58, (8, 6, 9))],
         DARK=[(HZ - 30, (8, 7, 11)), (HZ, (7, 6, 10)), (HZ + 14, (5, 4, 8)), (HZ + 58, (3, 2, 6))]))
