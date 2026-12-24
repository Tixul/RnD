"""palette-lighting. The scene, its lighting and the light zones.

A tile pixel does not hold a COLOUR but an ORIENTATION of the relief:
  0 = groove (mortar, transparent: the backdrop shows through),
  1 = slope facing UP-LEFT, 2 = flat face, 3 = slope facing DOWN-RIGHT.
The 16 palettes of a plane are 16 LIGHT ZONES: palette z gives each orientation the colour
it takes under the light of zone z. Zones = k-means of the lighting triple (slope UL, face,
slope DR) over every offset cell -> light: ZLUT[offset] = zone. Each frame the TLCS-900 only
rewrites the palette bits of the map words (zone of the cell for the light's position) and
copies the 128 colours of the current light level from ROM.
"""
import math
import numpy as np

W, H = 160, 152
CW, CH = 20, 19
LH = 22.0            # light height in front of the wall (pixels)
LR = 36.0            # falloff radius
AMB = 0.05
SLOPE = 1.0          # bevel normals: (-1, -1, SLOPE) and (1, 1, SLOPE), normalised
NZ = 16

N1 = np.array([-1.0, -1.0, SLOPE]); N1 /= np.linalg.norm(N1)
N3 = np.array([1.0, 1.0, SLOPE]); N3 /= np.linalg.norm(N3)
N2 = np.array([0.0, 0.0, 1.0])
NORMALS = (N1, N2, N3)


# ------------------------------------------------------------------ height maps
def _noise(rng, shape, scale):
    """Smooth value noise in 0..1."""
    h, w = shape
    gh, gw = h // scale + 2, w // scale + 2
    g = rng.random((gh, gw))
    ys, xs = np.mgrid[0:h, 0:w]
    fy, fx = ys / scale, xs / scale
    y0, x0 = fy.astype(int), fx.astype(int)
    ty, tx = fy - y0, fx - x0
    ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
    a = g[y0, x0] * (1 - tx) + g[y0, x0 + 1] * tx
    b = g[y0 + 1, x0] * (1 - tx) + g[y0 + 1, x0 + 1] * tx
    return a * (1 - ty) + b * ty


RUNES = [  # 7 x 7 strokes, carved into some bricks
    ['0011100', '0100010', '0001000', '0011100', '0001000', '0001000', '0001000'],
    ['1000001', '0100010', '0010100', '0001000', '0010100', '0100010', '1000001'],
    ['0001000', '0011100', '0101010', '1001001', '0001000', '0001000', '0001000'],
    ['1111111', '1000000', '1000000', '1111100', '1000000', '1000000', '1111111'],
    ['0001000', '0010100', '0100010', '1000001', '0100010', '0010100', '0001000'],
]


def wall():
    """Plane 2: stone wall. -> (height float array, groove mask)."""
    rng = np.random.default_rng(7)
    h = np.zeros((H, W))
    groove = np.zeros((H, W), bool)
    rough = _noise(rng, (H, W), 3) * 0.10 + _noise(rng, (H, W), 9) * 0.12
    y = 0
    row = 0
    while y < H:
        bh = 14 if row % 3 else 12
        x = -((row * 13) % 22)
        while x < W:
            bw = int(rng.integers(20, 30))
            x0, x1, y0, y1 = max(0, x + 1), min(W, x + bw - 1), y + 1, min(H, y + bh - 1)
            if x1 - x0 > 2 and y1 - y0 > 2:
                yy, xx = np.mgrid[y0:y1, x0:x1]
                d = np.minimum.reduce([xx - x + 0.0, x + bw - 1 - xx, yy - y + 0.0, y + bh - 1 - yy])
                top = 1.0 + rng.normal(0, 0.06)
                hb = np.minimum(top, 0.25 + d / 2.2)
                h[y0:y1, x0:x1] = hb
                if rng.random() < 0.16 and bw >= 22 and bh >= 12:      # a carved rune
                    r = RUNES[int(rng.integers(len(RUNES)))]
                    cx, cy = x + bw // 2 - 3, y + bh // 2 - 3
                    for j in range(7):
                        for i in range(7):
                            if r[j][i] == '1' and 0 <= cy + j < H and 0 <= cx + i < W:
                                h[cy + j, cx + i] -= 0.55
            x += bw
        groove[y, :] = True
        y += bh
        row += 1
    # vertical joints: where the height stayed 0 inside the rows
    groove |= h <= 0.0
    h = h + rough * (h > 0)
    # cracks: random walks, grooves
    for _ in range(6):
        cx, cy = float(rng.integers(10, W - 10)), float(rng.integers(10, H - 10))
        ang = rng.random() * 6.28
        for _k in range(int(rng.integers(18, 40))):
            ix, iy = int(cx), int(cy)
            if 0 <= ix < W and 0 <= iy < H:
                h[iy, ix] -= 0.5
            ang += rng.normal(0, 0.5)
            cx += math.cos(ang); cy += math.sin(ang)
    # a round carved medallion (sun) high in the middle
    mx, my, R = 80, 34, 20
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.hypot(xx - mx, yy - my)
    disc = rr < R
    h[disc] = 1.3 - 0.9 * (rr[disc] / R) ** 2 * 0.4
    ring = (rr > R - 4) & (rr < R - 2)
    h[ring] -= 0.45
    groove[disc] = False
    ang = np.arctan2(yy - my, xx - mx)
    rays = disc & (rr > 6) & (rr < R - 6) & (np.cos(ang * 8) > 0.6)
    h[rays] += 0.35
    h[disc & (rr < 5)] += 0.5 - (rr[disc & (rr < 5)] / 5) * 0.3
    groove[(rr >= R) & (rr < R + 1.5)] = True
    # a stone ledge along the bottom
    led = (yy >= 136) & (yy < 146)
    h[led] = 1.25 - np.abs(yy[led] - 140.5) * 0.08
    groove[led] = False
    groove[(yy == 135) | (yy == 146)] = True
    return h, groove


def door():
    """Plane 1: an arched wooden door with iron bands and rivets, at the bottom centre.
    -> (height, mask of the door pixels)."""
    rng = np.random.default_rng(3)
    h = np.zeros((H, W))
    yy, xx = np.mgrid[0:H, 0:W]
    cx, top, bot, half = 80, 64, 136, 22
    inside = (np.abs(xx - cx) <= half) & (yy < bot) & (
        (yy >= top + half) | (np.hypot(xx - cx, yy - (top + half)) <= half))
    frame = (np.abs(xx - cx) <= half + 4) & (yy < bot) & (
        (yy >= top + half) | (np.hypot(xx - cx, yy - (top + half)) <= half + 4)) & ~inside
    # stone frame of the arch: voussoirs
    h[frame] = 1.2
    ang = np.arctan2(yy - (top + half), xx - cx)
    joint = frame & (yy < top + half) & (np.abs(np.sin(ang * 6)) < 0.12)
    h[joint] = 0.3
    # planks: vertical grooves every 9 px, wood grain
    grain = _noise(rng, (H, W * 4), 2)[:, ::4] * 0.25
    plank = ((xx - (cx - half)) % 9)
    h[inside] = 0.8 + grain[inside] - 0.45 * (plank[inside] == 0)
    # iron bands with rivets
    for by in (top + 26, top + 50):
        band = inside & (yy >= by) & (yy < by + 5)
        h[band] = 1.15 - np.abs(yy[band] - by - 2) * 0.12
        for rx in range(cx - half + 4, cx + half - 2, 9):
            riv = np.hypot(xx - rx, yy - by - 2) < 1.8
            h[riv & inside] = 1.5
    # ring handle
    hr = np.hypot(xx - (cx + 12), yy - 104)
    h[inside & (hr > 2.5) & (hr < 4.2)] = 1.45
    return h, inside, frame


def planes():
    """-> (orientation classes of plane 2 = stone wall + arch frame, of plane 1 = wooden door)."""
    hw, gw = wall()
    hd, inside, frame = door()
    hw = hw.copy(); keep = ~gw
    hw[frame] = hd[frame]
    keep[frame] = hd[frame] > 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    keep[inside] = False                       # hidden behind the door: empty
    hw[inside] = 0.0
    return classes(hw, keep), classes(np.where(inside, hd, 0.0), inside)


def classes(h, keep):
    """Orientation per pixel: 1 slope up-left, 2 face, 3 slope down-right; 0 outside keep."""
    gx = np.zeros_like(h); gy = np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / 2
    gy[1:-1, :] = (h[2:, :] - h[:-2, :]) / 2
    gd = gx + gy                    # rising towards down-right = the slope faces up-left
    c = np.full(h.shape, 2, np.uint8)
    c[gd > 0.11] = 1
    c[gd < -0.11] = 3
    c[~keep] = 0
    return c


# ------------------------------------------------------------------ lighting
def light_triple(dx, dy):
    """Brightness of the 3 orientations for a light at (dx, dy) pixels from the surface point
    (dx = light x - point x), height LH. Arrays in, (3, ...) out, 0..~1."""
    d = np.sqrt(dx * dx + dy * dy + LH * LH)
    lx, ly, lz = dx / d, dy / d, LH / d
    att = 1.0 / (1.0 + (d / LR) ** 2) * 2.4
    out = []
    for n in NORMALS:
        out.append(np.maximum(0.0, n[0] * lx + n[1] * ly + n[2] * lz) * att)
    return np.array(out)


def zone_table():
    """ZLUT[r][c] for the offset cell - light = (2c - 160, 2r - 152): the zone 0..15,
    and the 16 zone triples (brightness of slope UL, face, slope DR), zones sorted by face."""
    from sklearn.cluster import KMeans
    r, c = np.mgrid[0:152, 0:160]
    dx, dy = 2.0 * c - 160, 2.0 * r - 152        # point - light
    t = light_triple(-dx, -dy).reshape(3, -1).T   # light - point
    f = np.sqrt(t)                                # perceptual
    w = 0.3 + f[:, 1]                             # near the light matters more
    km = KMeans(NZ, n_init=4, random_state=1).fit(f, sample_weight=w)
    cen = km.cluster_centers_ ** 2
    order = np.argsort(cen[:, 1] + 0.3 * (cen[:, 0] + cen[:, 2]))
    rank = np.empty(NZ, int); rank[order] = np.arange(NZ)
    zl = rank[km.labels_].reshape(152, 160).astype(np.uint8)
    return zl, cen[order]


def zone_of_cell(zl, cx, cy, lx, ly):
    """The zone the console gives cell (cx, cy) for an EVEN light position (lx, ly)."""
    return zl[(156 - ly) // 2 + 4 * cy, (164 - lx) // 2 + 4 * cx]
