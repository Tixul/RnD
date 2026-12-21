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


def blur(a, n):
    for _ in range(n): a = (a * 2 + ROLL(a, 1, 0) + ROLL(a, -1, 0) + ROLL(a, 0, 1) + ROLL(a, 0, -1)) / 6
    return a


def tidy(q, n=2, r=2):
    """Majority of the neighbourhood, n times: no lonely speck of shade (= no noise on screen)."""
    for _ in range(n):
        votes = [sum(ROLL((q == t).astype(int), i, j) for i in range(-r, r + 1) for j in range(-r, r + 1)) + (q == t) for t in (1, 2, 3)]
        q = np.argmax(votes, 0) + 1
    return q


def faces(h, flat, steep, reach, sun=2, dark=1):
    """One plain shade per MATTER. flat = shade of the level ground ; walls (steeper than `steep` a texel) take `sun` or
    `dark`. A ray walks 4 texels at a time near, 8 far away: it often jumps over a wall and lands on the plateau behind,
    one column on the wall and the next on the plateau = a bar code. So the shade of a wall spreads over the HIGH ground
    behind it, as far as the ray jumps (reach)."""
    gx = (ROLL(h, -1, 0) - ROLL(h, 1, 0)) * .5; gy = (ROLL(h, 0, -1) - ROLL(h, 0, 1)) * .5; g = np.hypot(gx, gy); wall = g > steep
    side = blur(np.where(wall, -(gx * SUN[0] + gy * SUN[1]) / (g + .01), 0), 5) > 0
    own = np.where(wall, np.where(side, sun, dark), 0); out = own.copy(); best = np.where(wall, 0, 999)
    for j in range(-reach, reach + 1):
        for i in range(-reach, reach + 1):
            d = i * i + j * j
            if 0 < d <= reach * reach + 1:
                c = ROLL(own, i, j); ok = (c > 0) & (ROLL(h, i, j) < h + 1) & (d < best); out = np.where(ok, c, out); best = np.where(ok, d, best)
    return np.where(out > 0, out, flat)


def final(h, near, far):
    """Shades 1..3, always plain (no mixed pixels: they read as noise on the small screen)."""
    hm = np.where(h < WATER, WATER, np.clip(h, 0, 127)).astype(np.uint8); out = []
    for q in (near, far):
        s = np.array([0, 0x55, 0xAA, 0xFF], np.uint8)[np.clip(q, 1, 3).astype(int)]; s[hm <= WATER] = 0; out.append(s)
    return dict(hm=hm, near=out[0], far=out[1])


HZ = 62


def canyon():
    rng = np.random.default_rng(3); x, y = grid()
    wx, wy = x + 14 * noise(rng, 4, x, y), y + 14 * noise(rng, 4, x, y)
    f = unit(noise(rng, 4, wx, wy) + .35 * noise(rng, 8, wx, wy))
    h = 28 + 5 * noise(rng, 6, x, y)                          # the plain, then two storeys of mesas
    for lo, hi, up in ((.50, .535, 30), (.64, .675, 34)): h = h + up * ease(f, lo, hi)
    riv = np.abs(noise(rng, 3, wx, wy)); h = np.where(f < .50, h - 14 * (1 - ease(riv, .02, .09)), h)
    for cx, cy, r, top in ((196, 60, 8, 96), (60, 150, 9, 92), (120, 30, 7, 100), (30, 220, 8, 98), (150, 190, 7, 102), (236, 150, 6, 100)):
        d, a = around(cx, cy); h = np.maximum(h, np.where(d < r, top, 0)); h = np.maximum(h, 28 + 20 * np.clip(1 - (d - r) / (r * 1.4), 0, 1) * (d >= r))
    h = erode(h, 12, 4)
    dune = noise(rng, 9, x + 10 * noise(rng, 5, x, y), y); flat = np.where(h > 50, 3, np.where(dune > .2, 3, 2)); flat = tidy(flat)
    w = final(h, faces(h, flat, 3.5, 4), tidy(faces(h, flat, 3.5, 7), 2, 4))
    w.update(name='CANYON', HUD=(0x324, 0x79C), DUST=0xADF, START=(60, 205, 0), FOE=(0x413, 0xD4A, 0xFEF), GLINT=(.9, 1, .8), SKY=[(0, (3, 6, 12)), (26, (6, 10, 14)), (48, (12, 13, 13)), (HZ - 1, (15, 13, 10))],
             SEA=[(HZ, (12, 12, 11)), (HZ + 10, (5, 11, 11)), (HZ + 30, (2, 9, 10)), (HZ + 48, (1, 7, 9))],
             MID=[(HZ - 30, (12, 7, 5)), (HZ - 4, (12, 8, 6)), (HZ + 14, (12, 6, 3)), (HZ + 58, (11, 5, 2))],
             LIT=0x5BF, TOWN=0,
             DARK=[(HZ - 30, (9, 6, 8)), (HZ, (9, 6, 7)), (HZ + 14, (6, 3, 5)), (HZ + 58, (4, 1, 3))], HAZY=(0x9AD, 0xCDF, 0xFFF))
    return w


def moon():
    rng = np.random.default_rng(8); x, y = grid()
    h = 60 + 46 * noise(rng, 4, x, y)
    for k in range(52):
        r = (30, 26, 22, 20)[k] if k < 4 else 7 + 9 * rng.random(); cx, cy = rng.random(2) * N; d, a = around(cx, cy); d = d / r
        deep = r * 1.3; h = h + np.where(d < 1, np.maximum(-deep, (d ** 4) * deep * 1.45 - deep), deep * .45 * np.exp(-((d - 1) * 4)))
        if k < 4: h = h + np.clip(1 - d / .25, 0, 1) * deep * .8
    h = np.clip(blur(h, 2), WATER + 2, 122)
    gx = (ROLL(h, -2, 0) - ROLL(h, 2, 0)) * .25; gy = (ROLL(h, 0, -2) - ROLL(h, 0, 2)) * .25; s = -(gx * SUN[0] + gy * SUN[1])
    q = tidy(np.where(s > 1.0, 3, np.where(s < -.55, 1, 2)))
    for cx, cy in ((150, 120), (40, 200)):                     # two bases: a levelled pad, blocks, masts
        d, a = around(cx, cy); g = float(np.median(h[d < 14])); f = ease(-d, -22, -13); h = h * (1 - f) + g * f; q = np.where(d < 14, 2, q); q = np.where((d > 11.5) & (d < 14.5), 3, q)
        for dx, dy, wx, wy, up, t in ((-9, -8, 7, 5, 14, 3), (2, -8, 5, 7, 22, 1), (-8, 2, 10, 5, 11, 1), (5, 3, 4, 4, 34, 3)):
            X, Y = cx + dx, cy + dy; h[Y:Y + wy, X:X + wx] = g + up; q[Y:Y + wy, X:X + wx] = t
    w = final(h, q, tidy(q, 2, 4))
    w.update(name='LUNE', HUD=(0x322, 0x987), DUST=0xEEE, START=(150, 178, 0), FOE=(0x013, 0x24E, 0xAEF), GLINT=(0, 0, 0), SKY=[(0, (0, 0, 1)), (HZ - 1, (0, 0, 2))], SEA=[(HZ, (0, 0, 2)), (HZ + 48, (0, 0, 1))],
             MID=[(HZ - 30, (8, 8, 10)), (HZ, (7, 7, 9)), (HZ + 58, (6, 6, 8))],
             LIT=0xDCC, TOWN=0, DARK=[(HZ - 30, (3, 3, 6)), (HZ, (3, 3, 5)), (HZ + 14, (2, 2, 4)), (HZ + 58, (1, 1, 3))], HAZY=(0x555, 0xC63, 0xFFF))
    return w


def volcano():
    rng = np.random.default_rng(21); x, y = grid()
    wx, wy = x + 16 * noise(rng, 5, x, y), y + 16 * noise(rng, 5, x, y)
    land = unit(noise(rng, 4, wx, wy) + .3 * noise(rng, 8, wx, wy)); rid = (1 - np.abs(noise(rng, 6, wx, wy)) * 2.2) ** 2
    riv = np.abs(noise(rng, 4, wx, wy))
    h = 24 + 22 * land + 46 * ease(land, .45, .85) * rid; h = h - 24 * (1 - ease(riv, .02, .10)) * (1 - ease(land, .55, .7))
    cones = ((178, 150, 46, 124), (60, 60, 36, 110)); flow = np.zeros((N, N))
    for cx, cy, r, top in cones:
        d, a = around(cx, cy); h = np.maximum(h, top - (d / r) ** .72 * (top - 24))
        for k, a0 in enumerate((.6, 2.9, 4.9)):
            b = (a - a0 - .3 * np.sin(d / 9 + k * 2) + math.pi) % (2 * math.pi) - math.pi; flow = np.maximum(flow, (np.abs(b) * np.maximum(d, 3) < 3.2) * (d < r))
        flow = np.where(d < 8, 1, flow)
    h = blur(erode(h, 8, 8), 2)
    for cx, cy, r, top in cones: d, a = around(cx, cy); h = np.where(d < 6, h - 12, h)
    gx = (ROLL(h, -2, 0) - ROLL(h, 2, 0)) * .25; gy = (ROLL(h, 0, -2) - ROLL(h, 0, 2)) * .25; s = -(gx * SUN[0] + gy * SUN[1])
    q = tidy(np.where(blur(s, 2) > .15, 2, 1), 3, 4); q = np.where(flow > 0, 3, q)
    w = final(h, q, tidy(q, 2, 4))
    w.update(name='VOLCAN', HUD=(0x213, 0x46A), DUST=0x4BF, START=(178, 222, 0), FOE=(0x410, 0xDA2, 0xFFC), GLINT=(.6, 1.7, .4), SKY=[(0, (2, 1, 4)), (30, (5, 1, 5)), (50, (10, 3, 3)), (HZ - 1, (15, 7, 2))],
             SEA=[(HZ, (13, 6, 2)), (HZ + 12, (14, 6, 0)), (HZ + 48, (15, 9, 1))],
             MID=[(HZ - 30, (6, 4, 6)), (HZ, (7, 4, 5)), (HZ + 58, (6, 4, 6))],
             LIT=0x16F, TOWN=0, DARK=[(HZ - 30, (5, 2, 5)), (HZ, (5, 2, 4)), (HZ + 14, (3, 1, 3)), (HZ + 58, (2, 1, 3))], HAZY=(0x314, 0x426, 0x16F))
    return w


def box(h, q, far, X, Y, wx, wy, top):
    """A building: two walls in the light, two in the shade, a pale roof ; far away the walls are thicker than the ray's jump."""
    h[Y:Y + wy, X:X + wx] = top; j, i = np.mgrid[0:wy, 0:wx]; e = np.minimum(np.minimum(i, wx - 1 - i), np.minimum(j, wy - 1 - j)); lit = np.minimum(i, j) < np.minimum(wx - 1 - i, wy - 1 - j)
    for m, r in ((q, 3), (far, 6)): m[Y:Y + wy, X:X + wx] = np.where(e >= r, 3, np.where(lit, 2, 1))


def city():
    rng = np.random.default_rng(4); h = np.full((N, N), WATER + 3.); q = np.full((N, N), 1); x, y = grid(); far = q.copy()
    dens = unit(noise(rng, 4, x, y)); B = 32
    for by in range(0, N, B):
        for bx in range(0, N, B):
            for sx, sy, wx, wy in (((3, 3, 24, 24),) if rng.random() < .25 else ((3, 3, 11, 24), (17, 3, 11, 24)) if rng.random() < .4 else ((3, 3, 11, 11), (17, 3, 11, 11), (3, 17, 11, 11), (17, 17, 11, 11))):
                d = dens[by + 16, bx + 16]; top = min(112, 32 + 74 * max(0, d - .2) * rng.random() ** .7 + 16 * rng.random()); X, Y = bx + sx, by + sy
                box(h, q, far, X, Y, wx, wy, top)
                if wx > 20: box(h, q, far, X + 6, Y + 6, 12, 12, min(124, top + 24))
    canal = np.abs(((y - 128 - 34 * np.sin(x * 2 * math.pi / N) + 128) % N) - 128) < 9; h[canal] = WATER
    bank = np.zeros((N, N), bool)
    for d in (1, 2, 3, -1, -2, -3): bank |= ROLL(canal, 0, d) & ~canal
    h[bank] = WATER + 3; q[bank] = far[bank] = 2                # lit quays
    for cx, cy, up in ((64, 48, 122), (190, 60, 110), (120, 214, 116)):      # stepped pyramids
        for r, k in ((20, .34), (14, .62), (8, 1)): box(h, q, far, cx - r, cy - r, 2 * r, 2 * r, WATER + (up - WATER) * k)
    w = final(h, q, far)
    w.update(name='CITE', HUD=(0x412, 0xC64), DUST=0xFC8, START=(64, 112, 0), FOE=(0x130, 0x4D4, 0xCFC), GLINT=(.8, 1.2, .8), SKY=[(0, (1, 1, 4)), (30, (3, 2, 7)), (50, (8, 3, 8)), (HZ - 1, (14, 6, 8))],
             SEA=[(HZ, (13, 6, 8)), (HZ + 10, (9, 4, 9)), (HZ + 48, (4, 8, 13))],
             MID=[(HZ - 30, (5, 5, 9)), (HZ, (6, 5, 9)), (HZ + 58, (3, 5, 9))],
             LIT=0x9BF, TOWN=1, DARK=[(HZ - 30, (5, 3, 8)), (HZ, (5, 3, 8)), (HZ + 14, (2, 2, 6)), (HZ + 58, (1, 1, 4))], HAZY=(0x524, 0x86F, 0x6CF))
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
