"""water-reflection - the panorama (256 x 80, wraps horizontally) drawn procedurally, then cut into
NGPC tiles: at most 3 colours + transparent per 8x8 tile, at most 16 palettes of 3 colours.
A sunset: sky = backdrop gradient (transparent pixels), sun, cloud streaks, two mountain ranges,
a dark shore of pines with a lit castle. Everything is periodic over 256 columns."""
import math
import random

W, HOR = 256, 80


def rgb(r, g, b):
    return (b << 8) | (g << 4) | r


def c12(t):
    return rgb(*t)


# colours (r, g, b) 0..15
SUN = (15, 14, 9)
SUN_RIM = (15, 11, 6)
CLOUD = (15, 9, 9)
CLOUD_D = (9, 5, 10)
FAR = (8, 5, 11)
FAR_L = (11, 7, 12)            # lit side of the far range
NEAR = (4, 2, 7)
SHORE = (1, 1, 3)
WINDOW = (15, 12, 4)
SKY = [(2, 2, 8), (6, 4, 11), (12, 6, 10), (15, 9, 7), (15, 12, 8)]   # top .. horizon


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def sky_line(y):
    """Backdrop colour of scene row y (0..HOR-1)."""
    f = y / (HOR - 1) * (len(SKY) - 1)
    k = min(len(SKY) - 2, int(f))
    return mix(SKY[k], SKY[k + 1], f - k)


def ridge(seed, base, amps):
    rnd = random.Random(seed)
    waves = [(a, p, rnd.uniform(0, 2 * math.pi)) for a, p in amps]
    return [base + sum(a * math.sin(2 * math.pi * p * x / W + ph) for a, p, ph in waves) for x in range(W)]


def draw():
    img = [[None] * W for _ in range(HOR)]
    # sun (behind everything but the sky)
    sx, sy, sr = 170, 50, 12
    for y in range(HOR):
        for x in range(W):
            d = math.hypot(x - sx, y - sy)
            if d <= sr - 1.2:
                img[y][x] = SUN
            elif d <= sr:
                img[y][x] = SUN_RIM
    # cloud streaks: thin ellipses, pink with purple undersides
    rnd = random.Random(7)
    for _ in range(9):
        cx, cy = rnd.uniform(0, W), rnd.uniform(9, 33)
        if abs(cx - sx) < 26 and cy > 30:
            continue
        lw, lh = rnd.uniform(18, 40), rnd.uniform(1.4, 2.6)
        for y in range(int(cy - 4), int(cy + 4)):
            for dx in range(-45, 46):
                x = int(cx + dx) % W
                e = (dx / lw) ** 2 + ((y - cy) / lh) ** 2
                if e <= 1 and 0 <= y < HOR:
                    img[y][x] = CLOUD_D if y > cy + 0.4 else CLOUD
    far = ridge(11, 46, [(7, 1), (4, 3), (2, 7), (1, 13)])
    near = ridge(23, 60, [(4, 2), (3, 5), (1.5, 9), (0.8, 17)])
    for x in range(W):
        top = int(round(far[x]))
        lit = far[(x + 1) % W] < far[x - 1]           # slope facing the sun side
        for y in range(max(0, top), HOR):
            img[y][x] = FAR_L if (lit and y < top + 3) else FAR
        for y in range(max(0, int(round(near[x]))), HOR):
            img[y][x] = NEAR
    # shore: low band + pines + castle, one silhouette colour
    shore = [72 + 1.5 * math.sin(2 * math.pi * 3 * x / W) + math.sin(2 * math.pi * 7 * x / W + 1) for x in range(W)]
    for x in range(W):
        for y in range(int(round(shore[x])), HOR):
            img[y][x] = SHORE
    rnd = random.Random(5)
    pines = []
    x = 0.0
    while x < W:
        if not (88 <= x <= 128):                     # leave room for the castle
            pines.append((x, rnd.uniform(9, 17)))
        x += rnd.uniform(3, 9)
    for px, h in pines:
        base = 74
        for y in range(int(base - h), base + 1):
            half = (y - (base - h)) / h * 3.2 + 0.3
            for dx in range(-4, 5):
                if abs(dx) <= half:
                    img[y][int(px + dx) % W] = SHORE
    # castle on the shore: keep, two towers, battlements, lit windows
    def rect(x0, y0, x1, y1, col):
        for y in range(y0, y1):
            for x in range(x0, x1):
                img[y][x % W] = col
    rect(94, 58, 122, 76, SHORE)                     # wall
    rect(90, 48, 98, 76, SHORE)                      # left tower
    rect(118, 44, 126, 76, SHORE)                    # right tower
    rect(103, 38, 113, 60, SHORE)                    # keep
    for bx in range(90, 98, 2):
        rect(bx, 46, bx + 1, 48, SHORE)
    for bx in range(118, 126, 2):
        rect(bx, 42, bx + 1, 44, SHORE)
    for bx in range(103, 113, 2):
        rect(bx, 36, bx + 1, 38, SHORE)
    rect(107, 30, 108, 36, SHORE)                    # flag pole
    rect(108, 30, 111, 32, CLOUD)                    # flag
    for wx, wy in ((92, 52), (95, 52), (120, 48), (123, 48), (106, 42), (109, 42), (105, 49),
                   (110, 49), (99, 63), (103, 63), (113, 63), (117, 63)):
        rect(wx, wy, wx + 1, wy + 2, WINDOW)
    return img


def dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def cut(img):
    """-> tiles (list of 8 rows of 8 indices 0..3), map (32 x 10 of (tile, pal, hflip)),
    palettes (list of 3 colours), report."""
    sets = []
    tile_pix = []
    reduced = 0
    for tr in range(HOR // 8):
        for tc in range(32):
            px = [img[tr * 8 + y][tc * 8:tc * 8 + 8] for y in range(8)]
            count = {}
            for row in px:
                for c in row:
                    if c is not None:
                        count[c] = count.get(c, 0) + 1
            keep = sorted(count, key=lambda c: -count[c])[:3]
            if len(count) > 3:
                reduced += 1
                px = [[None if c is None else min(keep, key=lambda k: dist(k, c)) for c in row] for row in px]
            tile_pix.append(px)
            sets.append(frozenset(keep))
    pals = []
    for s in sorted(set(sets), key=lambda s: -len(s)):
        for p in pals:
            if s <= set(p):
                break
        else:
            for p in pals:
                if len(set(p) | s) <= 3:
                    p.extend(sorted(s - set(p)))
                    break
            else:
                pals.append(sorted(s))
    assert len(pals) <= 16, len(pals)
    tiles, index, tmap = [[[0] * 8 for _ in range(8)]], {}, []
    index[tuple(tuple(r) for r in tiles[0])] = 0
    for k, px in enumerate(tile_pix):
        s = sets[k]
        pi = next(i for i, p in enumerate(pals) if s <= set(p))
        pal = pals[pi]
        ind = [[0 if c is None else pal.index(c) + 1 for c in row] for row in px]
        if not s:
            pi = 0
        key = tuple(tuple(r) for r in ind)
        flip = tuple(tuple(reversed(r)) for r in ind)
        if key in index:
            t, hf = index[key], 0
        elif flip in index:
            t, hf = index[flip], 1
        else:
            t, hf = len(tiles), 0
            index[key] = t
            tiles.append([list(r) for r in ind])
        tmap.append((t, pi, hf))
    return tiles, tmap, pals, dict(tiles=len(tiles), palettes=len(pals), tiles_reduced=reduced)


def water(c):
    """Reflection tint: darker and bluer."""
    r, g, b = c
    return (round(r * 0.72), round(g * 0.62), round(min(15, b * 0.75 + 2.5)))


def shown(tiles, tmap, pals):
    """Scene as drawn by the tiles: HOR rows of 256 colours (None = transparent)."""
    out = [[None] * W for _ in range(HOR)]
    for k, (t, pi, hf) in enumerate(tmap):
        tr, tc = divmod(k, 32)
        for y in range(8):
            row = tiles[t][y][::-1] if hf else tiles[t][y]
            for x in range(8):
                v = row[x]
                out[tr * 8 + y][tc * 8 + x] = None if v == 0 else pals[pi][v - 1]
    return out
