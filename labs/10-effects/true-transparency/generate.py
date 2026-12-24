"""true-transparency. TRUE translucency, to the pixel, on hardware that has no blending.

Plane 2 (SCR2) = the scenery, 4 palettes (k = 0..3), pixels 1..3 only (no hole), scrolling 1 px a frame.
Plane 1 (SCR1, in front) = the translucent shapes. Under a shape, plane 1 shows THE SCENERY'S OWN PIXELS
(same colour index) with a TINTED palette (tint t, scenery palette k -> plane 1 palette 4 t + k: 4 tints x
4 palettes = the 16 palettes of plane 1). So each pixel under a shape shows tint(its own colour):
  - a cell INSIDE the shape: plane 1 uses the scenery's tile itself with the tinted palette (no new tile);
  - a cell on the EDGE: a tile is composed = the scenery's tile rows AND the shape's coverage (2 bits a
    pixel, EXP table) -> index 0 (transparent) where the shape does not cover.
Edge tiles: two pools (double buffer), composed during the display into the pool NOT shown; the map of
plane 1 is written in the VBlank. 4 shapes, each in its own band of cell rows (a cell has ONE palette, so
two shapes never share a cell): LUMIERE (disc), VITRAIL (rounded rectangle, red glass), BULLE (disc, blue
water), OMBRE (ellipse, under a walking sprite).
"""
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
W, H = 64, 152                         # one period of the scenery (8 cells) x the screen height
PERIOD_COLS = 8
FONT_BASE = 448
BG_BASE = 1                            # tile 0 = empty (transparent)

# ------------------------------------------------------------------ scenery palettes (4-bit RGB)
BG_PAL = [
    [(0, 0, 0), (6, 10, 15), (3, 6, 13), (15, 15, 15)],      # 0 sky: light blue, deep blue, cloud
    [(0, 0, 0), (6, 13, 4), (2, 7, 3), (15, 14, 4)],         # 1 hills: grass, dark grass, flowers
    [(0, 0, 0), (12, 5, 3), (5, 2, 2), (15, 10, 5)],         # 2 wall: brick, mortar, light brick
    [(0, 0, 0), (9, 9, 10), (4, 4, 5), (13, 13, 14)],        # 3 floor: stone, dark, light
]
BAND_PAL = [0] * 6 + [2] * 5 + [1] * 5 + [3] * 3             # palette of each cell row (19 rows)


def tint(t, c):
    r, g, b = c
    if t == 0:                                                # LUMIERE: warm light
        r, g, b = r + (15 - r) * 0.6, g + (15 - g) * 0.5, b + (15 - b) * 0.15
    elif t == 1:                                              # VITRAIL: red glass
        r, g, b = min(15, r * 0.9 + 5), g * 0.3, b * 0.3
    elif t == 2:                                              # BULLE: blue water
        r, g, b = r * 0.35, g * 0.55 + 2, min(15, b * 0.55 + 7)
    else:                                                     # OMBRE: shadow
        r, g, b = r * 0.4, g * 0.4, b * 0.45
    return tuple(int(round(max(0, min(15, v)))) for v in (r, g, b))


def rgb12(c):
    return c[0] | (c[1] << 4) | (c[2] << 8)


def scenery():
    """64 x 152 colour indices 1..3 (one period, repeated 4 times around the 256-pixel map)."""
    rng = np.random.default_rng(7)
    img = np.ones((H, W), np.uint8)
    for y in range(H):
        row = y // 8
        for x in range(W):
            if row < 6:                                       # sky + clouds
                v = 1 if y < 20 + 6 * math.sin(x / 64 * 2 * math.pi) else 2
                cx = [(14, 12, 9, 5), (46, 30, 11, 4)]
                for (ax, ay, rx, ry) in cx:
                    dx = min(abs(x - ax), W - abs(x - ax))
                    if (dx / rx) ** 2 + ((y - ay) / ry) ** 2 < 1:
                        v = 3
                img[y, x] = v
            elif row < 11:                                    # brick wall
                yy = y - 48
                bx = (x + (8 if (yy // 8) % 2 else 0)) % 16
                if yy % 8 == 7 or bx == 15:
                    v = 2
                elif yy % 8 == 0 or bx == 0:
                    v = 3
                else:
                    v = 1
                img[y, x] = v
            elif row < 16:                                    # hills with flowers
                hgt = 96 + 8 * math.sin(x / 64 * 4 * math.pi)
                v = 1 if y < hgt else 2
                if rng.random() < 0.06:
                    v = 3
                img[y, x] = v
            else:                                             # stone floor
                yy = y - 128
                bx = (x + (16 if (yy // 12) % 2 else 0)) % 32
                v = 2 if (yy % 12 == 11 or bx == 31) else (3 if (yy % 12 == 0 or bx == 0) else 1)
                img[y, x] = v
    return img


def tile_words(t):
    return [sum(int(t[r, c]) << (14 - 2 * c) for c in range(8)) for r in range(8)]


def build_bg():
    img = scenery()
    tiles, index, bgmap = [], {}, [0] * (32 * 19)
    for cy in range(19):
        for cx in range(PERIOD_COLS):
            words = tuple(tile_words(img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]))
            if words not in index:
                index[words] = BG_BASE + len(tiles); tiles.append(words)
            for rep in range(4):
                bgmap[cy * 32 + cx + rep * PERIOD_COLS] = index[words] | (BAND_PAL[cy] << 9)
    return img, tiles, bgmap


# ------------------------------------------------------------------ shapes: per row [xl, xr) from the shape's x0
def disc(r):
    rows = []
    for dy in range(2 * r):
        yc = dy + 0.5 - r
        w = math.sqrt(max(0.0, r * r - yc * yc))
        rows.append((int(round(r - w)), int(round(r + w))))
    return rows


def ellipse(rx, ry):
    rows = []
    for dy in range(2 * ry):
        yc = (dy + 0.5 - ry) / ry
        w = rx * math.sqrt(max(0.0, 1 - yc * yc))
        rows.append((int(round(rx - w)), int(round(rx + w))))
    return rows


def rounded(wd, ht, rad):
    rows = []
    for dy in range(ht):
        e = 0
        d = min(dy, ht - 1 - dy)
        if d < rad:
            yc = rad - d - 0.5
            e = int(round(rad - math.sqrt(max(0.0, rad * rad - yc * yc))))
        rows.append((e, wd - e))
    return rows


# name, tint, rows, y0 (fixed: its band), x motion (centre amplitude), speed
SHAPES = [
    ('LUMIERE', 0, disc(22), 2, 54, 1),
    ('VITRAIL', 1, rounded(44, 30, 7), 53, 50, 2),
    ('BULLE', 2, disc(14), 94, 58, 3),
    ('OMBRE', 3, ellipse(18, 5), 142, 56, 1),
]
NF = 256                                # the motion repeats every 256 frames (scroll: 256 px)


def motion():
    """x0[s][f], y0[s][f] for the 4 shapes, and the walker sprite's x (its shadow's centre)."""
    xs, ys = [], []
    for s, (_n, _t, rows, y0, amp, spd) in enumerate(SHAPES):
        w = max(b for _a, b in rows)
        xs.append([int(round(80 + amp * math.sin(2 * math.pi * spd * f / NF + s))) - w // 2 for f in range(NF)])
        ys.append([y0 + (int(round(3 * math.sin(2 * math.pi * 4 * f / NF))) if s == 2 else 0) for f in range(NF)])
    for s, (_n, _t, rows, _y0, _a, _sp) in enumerate(SHAPES):
        w = max(b for _a, b in rows)
        assert min(xs[s]) >= 0 and max(xs[s]) + w <= 160, (s, min(xs[s]), max(xs[s]) + w)
        band = [r for r, p in enumerate(BAND_PAL)]
        _ = band
    return xs, ys


def check_bands():
    """No two shapes may touch the same cell row (one palette per cell)."""
    xs, ys = motion()
    rows_of = []
    for s, (_n, _t, rows, _y0, _a, _sp) in enumerate(SHAPES):
        cr = set()
        for f in range(NF):
            cr |= set(range(ys[s][f] // 8, (ys[s][f] + len(rows) - 1) // 8 + 1))
        rows_of.append(cr)
    for i in range(4):
        for j in range(i + 1, 4):
            assert not rows_of[i] & rows_of[j], (i, j, rows_of[i] & rows_of[j])
    return rows_of


# ------------------------------------------------------------------ the exact picture the ROM must show
def expected(f, img=None):
    """160 x 152 RGB12 of frame f (sprites excluded): scenery scrolled by sx = f, shapes tinted."""
    if img is None:
        img = scenery()
    xs, ys = motion()
    sx = f & 255
    k = f % NF
    out = np.zeros((152, 160), np.int32)
    pal = np.array(BAND_PAL)
    for y in range(152):
        p = pal[y // 8]
        for x in range(160):
            out[y, x] = rgb12(BG_PAL[p][img[y, (x + sx) % 64]])
    for s, (_n, t, rows, _y0, _a, _sp) in enumerate(SHAPES):
        x0, y0 = xs[s][k], ys[s][k]
        for dy, (a, b) in enumerate(rows):
            y = y0 + dy
            p = pal[y // 8]
            for x in range(x0 + a, x0 + b):
                out[y, x] = rgb12(tint(t, BG_PAL[p][img[y, (x + sx) % 64]]))
    return out


def walker():
    """A 16 x 16 walker, 2 frames, sprite palette 0 (1 skin, 2 dark blue, 3 red)."""
    frames = []
    for step in range(2):
        t = np.zeros((16, 16), np.uint8)
        for y in range(16):
            for x in range(16):
                if 5 <= x <= 10 and 1 <= y <= 5:
                    t[y, x] = 1                               # head
                if 4 <= x <= 11 and 6 <= y <= 10:
                    t[y, x] = 3                               # body
                if 10 < y <= 15:
                    lx = 5 + (step * 2 if y > 12 else 0)
                    rx = 10 - (step * 2 if y > 12 else 0)
                    if x in (lx, lx + 1) or x in (rx - 1, rx):
                        t[y, x] = 2                           # legs
        t[3, 6] = 2; t[3, 9] = 2                              # eyes
        frames.append(t)
    return frames


def phase_tables():
    """For each shape and each phase (px = (x0 + sx) & 7, py = y0 & 7): its cells, relative to the cell of
    (x0 + sx, y0): (dcx, dcy x 32 (word), mask index or 0xFFFF = full). Mask = 8 rows of 2-bit-per-pixel coverage."""
    xs, ys = motion()
    masks, mindex = [], {}
    off, cnt, cells = [], [], []
    maxcells = []
    for s, (_n, _t, rows, _y0, _a, _sp) in enumerate(SHAPES):
        pys = sorted({y & 7 for y in ys[s]})
        mc = 0
        for py in range(8):
            for px in range(8):
                off.append(len(cells) // 5)
                if py not in pys:
                    cnt.append(0); continue
                cov = {}
                for dy, (a, b) in enumerate(rows):
                    y = py + dy
                    for x in range(px + a, px + b):
                        cov.setdefault((x >> 3, y >> 3), [0] * 8)[y & 7] |= 0x80 >> (x & 7)
                n = 0
                for (cx, cy) in sorted(cov, key=lambda c: (c[1], c[0])):
                    m = cov[(cx, cy)]
                    if all(v == 0xFF for v in m):
                        mi = 0xFFFF
                    else:
                        w = tuple(sum(3 << (14 - 2 * i) for i in range(8) if v & (0x80 >> i)) for v in m)
                        if w not in mindex:
                            mindex[w] = len(masks); masks.append(w)
                        mi = mindex[w]
                    cells += [cx, (cy * 32) & 255, (cy * 32) >> 8, mi & 255, mi >> 8]; n += 1
                cnt.append(n)
                mc = max(mc, n)
        maxcells.append(mc)
    return off, cnt, cells, masks, maxcells


def arr(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ in ('u8', 's8') else (lambda v: f'0x{v:04X}')
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    img, tiles, bgmap = build_bg()
    check_bands()
    xs, ys = motion()
    wk = walker()
    sprite_base = BG_BASE + len(tiles)
    spr_tiles = []
    for fr in wk:
        for (ty, tx) in ((0, 0), (0, 1), (1, 0), (1, 1)):
            spr_tiles.append(tile_words(fr[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]))
    pool0 = sprite_base + len(spr_tiles)
    pool_n = (FONT_BASE - pool0) // 2
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define NBGTILE {len(tiles)}', f'#define SPRITE_BASE {sprite_base}', f'#define POOL0 {pool0}',
           f'#define POOL_N {pool_n}', f'#define NF {NF}', f'#define NSHAPE {len(SHAPES)}']
    out.append(arr('BGTILES', 'u16', [w for t in tiles for w in t]))
    out.append(arr('SPRTILES', 'u16', [w for t in spr_tiles for w in t]))
    out.append(arr('BGMAP', 'u16', bgmap))
    out.append(arr('BGPAL', 'u16', [rgb12(c) for p in BG_PAL for c in p]))
    out.append(arr('OVPAL', 'u16', [rgb12(tint(t, c)) if i else 0 for t in range(4) for p in BG_PAL for i, c in enumerate(p)]))
    poff, pcnt, pcells, pmasks, pmax = phase_tables()
    out.append(arr('POFF', 'u16', poff))
    out.append(arr('PCNT', 'u8', pcnt))
    out.append(arr('PCELL', 'u8', pcells))
    out.append(arr('PMASK', 'u16', [w for m in pmasks for w in m]))
    hs, offs, flat = [], [], []
    for _n, t, rows, _y0, _a, _sp in SHAPES:
        offs.append(len(flat) // 2); hs.append(len(rows))
        for a, b in rows:
            flat += [a, b]
    out.append(arr('SROWS', 'u8', flat))
    out.append(arr('SOFF', 'u16', offs))
    out.append(arr('SH', 'u8', hs))
    out.append(arr('STINT', 'u8', [t for _n, t, *_r in SHAPES]))
    out.append(arr('SX', 'u8', [v for s in range(4) for v in xs[s]]))
    out.append(arr('SY', 'u8', [v for s in range(4) for v in ys[s]]))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    print(f'scenery tiles {len(tiles)}, sprite tiles {len(spr_tiles)}, pools 2 x {pool_n} from {pool0}, '
          f'shape heights {hs}, cells per shape max {pmax} (total {sum(pmax)}), masks {len(pmasks)}')
    assert sum(pmax) <= 240


if __name__ == '__main__':
    main()
