"""VOXEL_CHASSE - tables + exact Python twin of the voxel terrain renderer (src/vox.asm).

World: 256 x 256 torus. HEIGHT 0..127, shade = one byte of 4 pixels (2 bpp) ready to be stored.
View: 40 columns of 4 px, H = 88 lines. Per column a ray walks away from the camera (steps of 1,
then 2, then 4 texels); PROJ[(h - cam + 128) << 8 | step] = line reached, counted from the bottom.
A step that rises above the lines already drawn fills the gap with its shade. No multiplication.
"""
import math, struct
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
H, COLS = 88, 40
HOR = 58                     # horizon, lines from the bottom of the view
TOPL = 32                    # screen line of the first line of the view
FOCAL, HSCALE = 128, 4       # px ; height units per texel
Z0 = 8
SEGS = [(8, 2), (3, 4), (5, 4), (5, 4), (4, 8), (4, 8)]  # (samples, texels per sample) ; segment 0: by PAIRS of columns
FARZ = 58                                   # from this distance on: the hazy shades, and
RISE = (3, 3)                               # smallest rise drawn, in lines: near, far
NZ = sum(n for n, _ in SEGS)
Zs = []
_z = Z0
for _n, _s in SEGS:
    for _ in range(_n):
        _z += _s; Zs.append(_z)
WATER = 22
KER, ROWS, ENT, ENT2, OUT = 0x5A80, 0x4400, 62, 58, 48
REC = 0x6A00       # RAM: kernel ; 97 rows of 64 bytes ; entry address in a row


def terrain(seed=11):
    """Gradient noise (periodic), warped, ridged on the heights only; then rain carves it a little."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:256, 0:256].astype(float)
    def noise(p, x, y):
        an = rng.random((p, p)) * 2 * math.pi; gx, gy = np.cos(an), np.sin(an)
        fx, fy = x * p / 256, y * p / 256; x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int); tx, ty = fx - x0, fy - y0
        s = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
        g = lambda i, j: gx[(y0 + j) % p, (x0 + i) % p] * (tx - i) + gy[(y0 + j) % p, (x0 + i) % p] * (ty - j)
        a = g(0, 0) + (g(1, 0) - g(0, 0)) * s(tx); b = g(0, 1) + (g(1, 1) - g(0, 1)) * s(tx)
        return a + (b - a) * s(ty)
    wx = x + 14 * noise(6, x, y); wy = y + 14 * noise(6, x, y)
    land = noise(3, wx, wy) + .55 * noise(6, wx, wy)
    land = (land - land.min()) / (land.max() - land.min())
    rid = sum(w * (1 - np.abs(noise(p, wx, wy)) * 2.6) ** 2 for p, w in ((7, .55), (14, .30), (28, .13)))
    hills = noise(12, wx, wy) * .5 + noise(24, x, y) * .22
    m = np.clip((land - .42) / .42, 0, 1); m = m * m * (3 - 2 * m)
    h = 8 + 46 * land + 13 * hills + 88 * m * rid
    for _ in range(60):                      # thermal erosion: what is steeper than the talus slides
        for ax in (0, 1):
            for d in (1, -1):
                df = h - np.roll(h, d, ax); mv = np.clip(df - 4.6, 0, None) * .24
                h = h - mv + np.roll(mv, -d, ax)
    h = np.clip(h, 0, 127)
    return np.where(h < WATER, WATER, h).astype(np.uint8)


def level(q):
    """Quarter tones 0..8 between colours 1-2-3, as 4 pixels; the odd lines show them 2 pixels on."""
    a, b = (1, 2) if q <= 4 else (2, 3); k = q if q <= 4 else q - 4
    px = [(a,) * 4, (a, a, a, b), (a, a, b, b), (a, b, b, b), (b,) * 4][k]
    return px[0] << 6 | px[1] << 4 | px[2] << 2 | px[3]


LEVELS = np.array([level(q) for q in range(9)], np.uint8)


def shades(hm):
    rng = np.random.default_rng(5); h = hm.astype(float)
    r = lambda a, dx, dy: np.roll(np.roll(a, dy, 0), dx, 1)
    gx = (r(h, -1, 0) - r(h, 1, 0)) * .7 + (r(h, -2, 0) - r(h, 2, 0)) * .15
    gy = (r(h, 0, -1) - r(h, 0, 1)) * .7 + (r(h, 0, -2) - r(h, 0, 2)) * .15
    n = np.sqrt(gx ** 2 + gy ** 2 + 100); lit = (-gx * .72 - gy * .30 + 10 * .62) / n      # 0..1
    slope = np.sqrt(gx ** 2 + gy ** 2)
    grain = rng.random((256, 256)) - .5; soft = sum(r(grain, i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 3
    clump = sum(r(grain, i, j) for i in range(-3, 4) for j in range(-3, 4)) / 7
    q = 3.6 + (lit - .62) * 7.5 + soft * 1.3 + clump * 2                    # meadows
    q = np.minimum(q, 5.6 + grain * 1.6)
    forest = (clump > .12) & (h > WATER + 4) & (h < 74) & (slope < 9); q = np.where(forest, q - 1.7 + grain * 1.6, q)
    rock = (h > 68 + clump * 10) | (slope > 9); q = np.where(rock, 3.2 + (lit - .6) * 8 + grain * 2, q)
    snow = h > 84 + clump * 16; qf = np.where(snow, 6.7 + (lit - .62) * 9 + grain * 1.8, q)   # white from afar
    q = np.where(snow, np.minimum(4.7 + (lit - .62) * 8 + grain * 3 + clump, 6.4), q)         # close by: bare grass, stones
    beach = (h > WATER) & (h <= WATER + 2); q = np.where(beach, 5.4 + grain * 2, q); qf = np.where(beach, 5.4 + grain * 2, qf)
    def dots(q):                             # the phase of the dots changes with the cell: no stripes
        b = LEVELS[np.clip(np.rint(q), 1, 8).astype(int)].astype(int); k = rng.integers(0, 4, b.shape) * 2
        return ((b << k | b >> (8 - k)) & 255).astype(np.uint8)
    near = dots(q); far = dots(3.0 + qf * .55)                                # the haze flattens the contrast
    for s in (near, far): s[hm <= WATER] = 0
    return near, far


def tables():
    hm = terrain(); near, far = shades(hm)
    proj = np.zeros((256, 256), np.uint8)
    for i in range(256):
        for k, z in enumerate(Zs):
            v = HOR + math.floor((i - 128) * FOCAL / HSCALE / z + .5)
            proj[i, k] = min(max(v, 0), H)
    rays = np.zeros((256, COLS), np.uint32)
    for a in range(256):
        t = a * 2 * math.pi / 256; fx, fy = math.sin(t), -math.cos(t); rx, ry = math.cos(t), math.sin(t)
        for c in range(COLS):
            k = (c - 19.5) * 4 / FOCAL
            du = round(256 * (fx + rx * k)); dv = round(256 * (fy + ry * k))
            rays[a, c] = ((dv << 16) + du) & 0xFFFFFFFF
    # one ROM page: NZ words = RAM address of the row of the projected line, then the rays (at 96)
    page = np.zeros((256, 256), np.uint8); adr = ROWS + 64 * proj[:, :NZ].astype(np.uint16)
    page[:, 0:2 * NZ:2] = adr & 255; page[:, 1:2 * NZ:2] = adr >> 8
    # rows[t][k] = highest h - cam + 128 whose line is <= t at sample k (proj grows with h)
    rows = np.zeros((H + 1, 64), np.uint8)
    for t in range(H + 1):
        for k in range(NZ):
            t2 = t + RISE[Zs[k] >= FARZ] - 1; n = int((proj[:, k] <= t2).sum()); assert (proj[:n, k] <= t2).all(); rows[t, k] = max(n - 1, 0)   # value 0 never occurs (cam <= 149, h >= 22)
    # rows[t][OUT + s] = lowest threshold left when segment s starts: nothing on the map above it?
    k0 = 0
    for s, (n, _) in enumerate(SEGS):
        rows[:, OUT + s] = rows[:, k0:NZ].min(1); k0 += n
    page[:, 96:256] = np.frombuffer(rays.astype('<u4').tobytes(), np.uint8).reshape(256, 160)
    return dict(hm=hm, near=near, far=far, proj=proj, rays=rays, page=page, rows=rows)


T = tables()


ROT = 4                                     # odd lines: the dots 2 pixels further (staggered)


def rot2(b):
    return ((b << ROT) | (b >> (8 - ROT))) & 255


def render(u, v, ang, cam, nseg=len(SEGS)):
    """nseg = segments walked (the view distance adapts to the load). Tile bytes of the 220 tiles, column-major (11 tiles per tile column) + sample statistics."""
    out = bytearray(COLS // 2 * H * 2)
    hm, proj = T['hm'], T['proj']
    tops = np.zeros((COLS, NZ + 1), int)      # [column][samples walked] = lines covered
    for c in range(COLS):
        d = int(T['rays'][ang & 255, c]); p = ((v << 16) + u + (d << 3)) & 0xFFFFFFFF
        base = (c >> 1) * 2 * H + (0 if c & 1 else 1)
        top = 0; k = 0
        for s, (n, st) in enumerate(SEGS[:nseg]):
            inc = (d * st) & 0xFFFFFFFF
            if s == 0:                       # the foreground: one ray for the two columns of a tile
                d2 = (int(T['rays'][ang & 255, c & ~1]) + int(T['rays'][ang & 255, c | 1])) & 0xFFFFFFFF
                q = ((v << 16) + u + (d2 << 2)) & 0xFFFFFFFF; p0 = p; inc0 = inc; p, inc = q, d2 * st // 2
            for _ in range(n):
                p = (p + inc) & 0xFFFFFFFF
                uu, vv = (p >> 8) & 255, p >> 24
                y = int(proj[int(hm[vv, uu]) - cam + 128, k]); sh = T['far'] if Zs[k] >= FARZ else T['near']; k += 1
                if y >= top + RISE[Zs[k - 1] >= FARZ]:
                    b = int(sh[vv, uu]); pass
                    for line in range(H - y, H - top):          # line 0 = top of the view
                        out[base + 2 * line] = rot2(b) if line & 1 else b
                    top = y
                tops[c, k] = top
            if s == 0: p = (p0 + n * inc0) & 0xFFFFFFFF; tops[c, :n] = 0     # (never hides an object)
        tops[c, k:] = top
    return bytes(out), tops


# --- the sprites cut out by the landscape -------------------------------------------------------
KINDS = ('drone', 'penche', 'boum1', 'boum2', 'tir')
SIZES = list(range(4, 17))                  # apparent size, px
Z8MIN, Z8MAX = 72, 1120                     # distances in 1/8 texel
INV = [0] * Z8MIN + [round(131072 / z) for z in range(Z8MIN, Z8MAX + 1)]
SIZE_OF = [min(12, max(0, round(2662 / (z * 8 + 4)) - 4)) for z in range(Z8MAX // 8 + 1)]
KOF = [sum(z < t for z in Zs) for t in range(Z8MAX // 8 + 2)]     # samples nearer than t texels


def shape(kind, x, y):
    """Colour 0..3 at (x, y) in -1..1 (y down)."""
    r = math.hypot(x, y); a = math.atan2(y, x)
    if kind in (0, 1):
        if kind: x, y = x * .85 + y * .53, -x * .53 + y * .85
        if math.hypot(x / .34, (y + .02) / .42) < 1: return 3 if math.hypot((x + .02) / .15, (y + .12) / .16) < 1 else 2
        if abs(x) < .98 and abs(y - .12 + abs(x) * .30) < .17 - abs(x) * .07: return 2 if y < .1 - abs(x) * .3 else 1
        if .60 < abs(x) < .80 and -.55 < y < .12: return 1
        return 0
    if kind == 2:
        r *= 1.1 + .28 * math.sin(a * 5 + 1); return 3 if r < .38 else 2 if r < .66 else 1 if r < .86 else 0
    if kind == 3:
        n = math.sin(a * 7 + 2) * .16 + math.sin(a * 3) * .1; r += n
        return 0 if r > .95 or r < .34 else 1 if r > .74 or r < .46 else 2
    r *= 2.2; return 3 if r < .45 else 2 if r < .75 else 1 if r < 1 else 0


def frame_rows(kind, size):
    """16 x 16 pixels, the picture centred."""
    out = np.zeros((16, 16), np.uint8); o = (16 - size) // 2
    for y in range(size):
        for x in range(size):
            c = [shape(kind, ((x + sx) / size) * 2 - 1, ((y + sy) / size) * 2 - 1) for sx in (.25, .75) for sy in (.25, .75)]
            nz = [v for v in c if v]
            if len(nz) >= 2: out[o + y, o + x] = max(set(nz), key=nz.count)
    return out


FRAMES = np.array([[frame_rows(k, s) for s in SIZES] for k in range(len(KINDS))])


def pack16(px):
    """16 x 16 pixels -> 4 tiles (top left, top right, bottom left, bottom right)."""
    out = b''
    for ty in (0, 8):
        for tx in (0, 8):
            for y in range(8):
                w = 0
                for x in range(8): w = w << 2 | int(px[ty + y, tx + x])
                out += struct.pack('<H', w)
    return out


def project(cam_u, cam_v, ang, cam, u, v, h):
    """Twin of project() in main.c: (z8, sx, sy, size) or None."""
    s = SINT[ang & 255]; c = SINT[(ang + 64) & 255]; s16 = lambda x: (x + 32768 & 65535) - 32768
    ru, rv = s16(u - cam_u), s16(v - cam_v)
    z8 = (ru * s - rv * c) >> 13; x8 = (ru * c + rv * s) >> 13
    if not Z8MIN <= z8 <= Z8MAX: return None
    sx = 80 + (x8 * INV[z8] >> 10); sy = TOPL + H - HOR - ((h - cam) * INV[z8] >> 9)
    return z8, sx, sy, SIZE_OF[z8 >> 3]


SINT = [round(256 * math.sin(i * math.pi / 128)) for i in range(256)]


def cut(kind, z8, sx, sy, size, tops, nseg):
    """The picture of an object, minus the pixels behind the land nearer than it."""
    px = FRAMES[kind, size].copy()
    n = min(KOF[z8 >> 3], sum(m for m, _ in SEGS[:nseg]))
    for x in range(16):
        c = (sx - 8 + x) >> 2
        if 0 <= c < COLS:
            lim = max(0, TOPL + H - int(tops[c, n]) - (sy - 8)); px[lim:, x] = 0
    return px


HZ = TOPL + H - HOR                         # screen line of the horizon


def ramp(points, y):
    """Colour (0..15 floats) at y from [(y, (r, g, b))], and its 12-bit value dithered along y."""
    for (y0, c0), (y1, c1) in zip(points, points[1:]):
        if y <= y1: break
    t = min(1, max(0, (y - y0) / (y1 - y0))); return [c0[i] + (c1[i] - c0[i]) * t for i in range(3)]


def smooth(points, lines):
    out = []
    for y in lines:
        q = [min(15, max(0, math.floor(v + .5))) for v in ramp(points, y)]; out.append(q[0] | q[1] << 4 | q[2] << 8)
    return out


SKY = [(0, (2.6, 6, 11.6)), (22, (5, 8.6, 13)), (44, (9, 11.7, 14.2)), (HZ - 1, (14, 13.6, 13))]
SEA = [(HZ, (10, 12, 13)), (HZ + 9, (6, 9, 12)), (HZ + 28, (3, 6, 10)), (HZ + 48, (2, 4, 8))]
MID = [(HZ - 30, (7, 7, 8)), (HZ - 6, (7, 8, 8)), (HZ + 8, (6, 8, 6)), (HZ + 26, (5, 8, 3)), (HZ + 58, (4, 7, 2))]
LIT = [(HZ - 30, (14, 14, 15)), (HZ - 2, (13, 13, 13)), (HZ + 12, (12, 13, 10)), (HZ + 30, (11, 13, 7)), (HZ + 58, (11, 13, 6))]
DARK = 0x442                                # colour 1, the same everywhere: a blue-green shadow
HAZY = (0xCBA, 0xDCC, 0xDEE)                # far range (plane 2) ; clouds: 2 tones
BDLINES = 112                               # the backdrop stream stops there (plane 2 changes hands)


PHASES = 8


def backdrop(phase=0):
    """Sky, then sea with glints: lighter lines, closer together far away, coming towards us."""
    b = smooth(SKY, range(HZ))
    for y in range(HZ, BDLINES - 1):
        w = 1.7 * math.sin(2 * math.pi * (260 / (y - HZ + 5) + phase / PHASES)) ** 3 * min(1, (y - HZ) / 8)
        c = [min(15, max(0, math.floor(v + max(0, w) * k + .5))) for v, k in zip(ramp(SEA, y), (.9, 1, .8))]
        b.append(c[0] | c[1] << 4 | c[2] << 8)
    return b + [smooth(SEA, [BDLINES])[0]] * (152 - len(b))


def pal_lines():
    """Colours 2 and 3 of every screen line."""
    return list(zip(smooth(MID, range(152)), smooth(LIT, range(152))))


# --- plane 2: a far range on the horizon and clouds, 256 px around, turning with the heading -----
def horizon():
    """256 x 16 pixels: colour 1 = range (its feet on the horizon line)."""
    px = np.zeros((16, 64), np.uint8); base = HZ - 48
    for x in range(64):
        a = x * 2 * math.pi / 64
        t = 3.6 + 1.5 * math.sin(a + 1) + 1.1 * math.sin(3 * a) + .8 * math.sin(5 * a + 2) + .4 * math.sin(11 * a)
        px[max(0, base - round(max(1, t))):base, x] = 1
    return px


def clouds():
    """Two clouds of 32 x 16 px: colour 2 body, 3 lit top."""
    out = []
    for blobs in (((7, 11, 5), (14, 8, 7), (20.5, 10.5, 4)), ((12, 11.5, 3.6), (19, 9, 5), (26, 12, 4))):
        px = np.zeros((16, 32), np.uint8)
        for y in range(15):
            for x in range(32):
                d = min(math.hypot((x - bx) * .8, (y - by) * 1.25) - br * .8 for bx, by, br in blobs)
                if d < 0 and y < 13: px[y, x] = 3 if min(math.hypot((x - bx + 1.5) * .8, (y - by + 2) * 1.25) - br * .62 for bx, by, br in blobs) < 0 else 2
        out.append(px)
    return out


CLOUD_AT = [(1, 0, 0), (9, 2, 1), (15, 1, 0), (22, 0, 1), (27, 2, 0)]     # plane column, row, which


def far_plane():
    """The 256 x 64 upper part of plane 2 as pixels 0..3."""
    p = np.zeros((64, 256), np.uint8); p[48:64] = np.tile(horizon(), 4)
    for c, r, w in CLOUD_AT: p[r * 8:r * 8 + 16, c * 8:c * 8 + 32] = clouds()[w]
    return p


def picture(tiles, ang=0, phase=0):
    bd = backdrop(phase); fp = far_plane(); img = np.zeros((152, 160, 3), np.uint8)
    pls = pal_lines()
    rgb = lambda w: [(w & 15) * 17, (w >> 4 & 15) * 17, (w >> 8 & 15) * 17]
    for y in range(152):
        img[y, :] = rgb(bd[y])
    for y in range(64):
        for x in range(160):
            c = fp[y, (x + ang * 3) & 255]
            if c: img[y, x] = rgb(HAZY[c - 1])
    for y in range(H):
        for tc in range(20):
            o = tc * 2 * H + 2 * y; w = tiles[o] | tiles[o + 1] << 8
            for x in range(8):
                p = w >> (14 - 2 * x) & 3
                if p: img[TOPL + y, tc * 8 + x] = rgb(DARK if p == 1 else pls[TOPL + y][p - 2])
    return img


if __name__ == '__main__':
    from PIL import Image
    ims = []
    for u, v, a, cam in ((40, 40, 0, 80), (128, 200, 60, 95), (200, 90, 140, 70), (90, 150, 200, 110)):
        cam = max(cam, int(T['hm'][v, u]) + 12)
        t, f = render(u * 256, v * 256, a, cam)
        ims.append(picture(t, a))
    hm = T['hm']; m = np.repeat((hm * 2)[:, :, None], 3, 2)
    sheet = np.concatenate([np.concatenate(ims[:2], 1), np.concatenate(ims[2:], 1)], 0)
    Image.fromarray(sheet).resize((960, 912), 0).save(HERE / 'build/proto.png')
    Image.fromarray(m.astype(np.uint8)).save(HERE / 'build/carte.png')
