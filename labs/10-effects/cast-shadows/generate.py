"""cast-shadows. A torch whose light is STOPPED BY THE WALLS (cast shadows), recomputed every
frame, plus fixed braziers and a fog of war (cells already seen stay dimly visible), on a top-down dungeon.

Rendering costs no tile: every cell of the dungeon (plane 2) takes the palette of its LIGHT LEVEL (16 palettes =
16 levels: 0 black, 1 "remembered" cold grey, 2..15 the torch from faint to bright). Only the high byte of the
380 map words changes (written in the VBlank).

Shadows = field of view by a RAY TREE, precomputed here: every cell offset (dx, dy) within the torch radius has
two PARENTS, the cells just before it on two rays from the torch (the segment origin -> cell shifted by +/- 0.3
cell across). A cell is visible if one of its parents is visible AND not a wall. Offsets sorted by distance, so
the parents are always done first: ONE pass, two reads per cell, no ray to walk on the console.
Brightness: per sub-cell position of the light (8 x 8) and per flicker state (2), a table of levels per offset.
This file also is the EXACT model (measure.py): same tables, same order, same rules.
"""
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
MW, MH = 20, 19                    # the dungeon = the screen, in cells
OFF = 9                            # padding around the map in the work buffers (walls)
PW, PH = MW + 2 * OFF, MH + 2 * OFF
R_CELLS = 8                        # radius of the offset table (cells)
R_PX = (66, 60)                    # torch radius in pixels, two flicker states
NFL = 2
FONT_BASE = 448
SPRITE_TILE = 32

DUNGEON = [
    "####################",
    "#......#...........#",
    "#.o..o.#..o.....o..#",
    "#..B...#...........#",
    "#.o..o.....######..#",
    "#......#...#....#..#",
    "####.###...#.B..#..#",
    "#......#...#.......#",
    "#.o....#...######.##",
    "#......#...........#",
    "#..#####..o..o..o..#",
    "#..#...............#",
    "#..#..######.#######",
    "#.....#....#.......#",
    "#.o...#.B..#...o...#",
    "#.....#....#.......#",
    "#.....#..........B.#",
    "#..o..######...o...#",
    "####################",
]
assert len(DUNGEON) == MH and all(len(r) == MW for r in DUNGEON)
OPAQUE = set('#o')
BRAZIERS = [(x, y) for y, r in enumerate(DUNGEON) for x, c in enumerate(r) if c == 'B']


# ------------------------------------------------------------------ the ray tree
def cell_of(x, y):
    return (math.floor(x + 0.5), math.floor(y + 0.5))      # cell centres at integers


def parent(dx, dy, side):
    """the cell just before (dx, dy) on the segment (0,0)->(dx,dy) shifted by side * 0.3 across."""
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * 0.3 * side, dx / L * 0.3 * side
    steps = int(L * 40) + 1
    for i in range(steps, -1, -1):
        t = i / steps
        c = cell_of(dx * t + nx * min(1, t * 3), dy * t + ny * min(1, t * 3))
        if c != (dx, dy):
            return c
    return (0, 0)


def ray_tree():
    offs = [(dx, dy) for dy in range(-R_CELLS - 1, R_CELLS + 2) for dx in range(-R_CELLS - 1, R_CELLS + 2)
            if (dx, dy) != (0, 0) and math.hypot(dx, dy) <= R_CELLS + 0.75]
    offs.sort(key=lambda o: (math.hypot(*o), math.atan2(o[1], o[0])))
    order = {(0, 0): -1}
    ents = []
    for i, (dx, dy) in enumerate(offs):
        p1, p2 = parent(dx, dy, 1), parent(dx, dy, -1)
        for p in (p1, p2):
            assert p in order, ((dx, dy), p)
        order[(dx, dy)] = i
        ents.append(((dx, dy), p1, p2))
    return ents


ENTRIES = ray_tree()


def lin(o):
    return o[1] * PW + o[0]


def level(dist, r):
    if dist >= r:
        return 0
    return 2 + int(round(13 * (1 - dist / r) ** 0.8))


def shade_tables():
    """for each flicker state and sub-cell position (sx, sy) of the light: level of the origin then of each entry."""
    out = []
    for f in range(NFL):
        for sy in range(8):
            for sx in range(8):
                lx, ly = sx + 0.5 - 4, sy + 0.5 - 4                    # light, relative to its cell centre (px)
                t = [level(math.hypot(-lx, -ly), R_PX[f])]
                for (dx, dy), _, _ in ENTRIES:
                    t.append(level(math.hypot(dx * 8 - lx, dy * 8 - ly), R_PX[f]))
                out.append(t)
    return out


SHADES = shade_tables()
NENT = len(ENTRIES) + 1                     # + the origin


def clr_map():
    """1 = light goes through (padded PW x PH, outside the map = wall)."""
    c = [0] * (PW * PH)
    for y in range(MH):
        for x in range(MW):
            c[(y + OFF) * PW + x + OFF] = 0 if DUNGEON[y][x] in OPAQUE else 1
    return c


CLR = clr_map()


def fov(cx, cy, shade):
    """the console's pass: dynamic level of each padded cell (dict index -> level) for a light in cell (cx, cy)."""
    b = (cy + OFF) * PW + cx + OFF
    pas = {b: 1}
    dyn = {b: shade[0]}
    for i, (o, p1, p2) in enumerate(ENTRIES):
        v = pas.get(b + lin(p1), 0) | pas.get(b + lin(p2), 0)
        d = b + lin(o)
        if v:
            dyn[d] = shade[i + 1]
            pas[d] = CLR[d]
        else:
            pas[d] = 0
    return dyn


def static_light():
    """fixed braziers, same tree, radius ~4 cells, at most level 8 (dimmer than the torch), precomputed."""
    st = [0] * (MW * MH)
    for bx, by in BRAZIERS:
        def bl(d):
            v = min(8, level(d, 30) - 5)
            return v if v >= 2 else 0                  # never 1 (= the 'remembered' palette)
        sh = [bl(0)] + [bl(math.hypot(dx * 8, dy * 8)) for (dx, dy), _, _ in ENTRIES]
        for d, lv in fov(bx, by, sh).items():
            y, x = divmod(d, PW)
            x, y = x - OFF, y - OFF
            if 0 <= x < MW and 0 <= y < MH:
                st[y * MW + x] = max(st[y * MW + x], lv)
    return st


STATIC = static_light()


# ------------------------------------------------------------------ the demo walk (1 px a frame, cell-centred turns)
WAYPOINTS = [(4, 1), (1, 3), (5, 5), (4, 7), (1, 9), (9, 9), (9, 1), (18, 1), (18, 7), (14, 6), (13, 7),
             (18, 9), (10, 11), (12, 13), (17, 14), (13, 16), (9, 14), (7, 16), (8, 11), (4, 11), (1, 16),
             (4, 14), (1, 10), (2, 7), (4, 1)]


def route(a, b):
    """shortest 4-way path of floor cells from a to b (BFS)."""
    prev, q = {a: None}, [a]
    for c in q:
        if c == b: break
        x, y = c
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in prev and DUNGEON[n[1]][n[0]] not in OPAQUE:
                prev[n] = c; q.append(n)
    cells, c = [], b
    while c is not None:
        cells.append(c); c = prev[c]
    return cells[::-1]


def walk():
    pts = []
    for a, b in zip(WAYPOINTS, WAYPOINTS[1:]):
        cells = route(a, b)
        for (x0, y0), (x1, y1) in zip(cells, cells[1:]):
            for t in range(1, 9):
                pts.append((x0 * 8 + (x1 - x0) * t, y0 * 8 + (y1 - y0) * t))
    for x, y in pts:                                   # the 8x8 hero never overlaps a wall cell
        for cx in {x // 8, (x + 7) // 8}:
            for cy in {y // 8, (y + 7) // 8}:
                assert DUNGEON[cy][cx] not in OPAQUE, (x, y)
    assert pts[-1] == (WAYPOINTS[0][0] * 8, WAYPOINTS[0][1] * 8)
    return pts


PATH = walk()
FLICK = [0, 0, 0, 1, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0]


def state(k):
    """state k: hero top-left (x, y) in pixels, flicker f. The light = the hero's centre."""
    x, y = PATH[k % len(PATH)]
    return x, y, FLICK[(k >> 2) & 31]


class Model:
    """levels of the 380 cells for the states 0, 1, 2 ... in order (the fog of war remembers)."""
    def __init__(self):
        self.k, self.expl = -1, [0] * (MW * MH)

    def advance(self):
        self.k += 1
        if self.k % len(PATH) == 0:
            self.expl = [0] * (MW * MH)
        x, y, f = state(self.k)
        lx, ly = x + 4, y + 4
        sh = SHADES[f * 64 + (ly & 7) * 8 + (lx & 7)]
        dyn = fov(lx >> 3, ly >> 3, sh)
        out = []
        for cy in range(MH):
            for cx in range(MW):
                a = dyn.get((cy + OFF) * PW + cx + OFF, 0)
                i = cy * MW + cx
                if a: self.expl[i] = 1
                lv = max(a, STATIC[i])
                out.append(lv if lv else self.expl[i])
        return out


# ------------------------------------------------------------------ tiles and palettes
TILES = {
    '.': ['11111112', '12111111', '11111211', '11211111', '11111111', '21111121', '11112111', '11111111'],
    '#': ['33233323', '22222222', '23332333', '22222222', '33233323', '22222222', '23332333', '11111111'],
    'o': ['11222211', '12333321', '23333332', '23333332', '23322332', '22333322', '12222221', '11111111'],
    'B': ['11131111', '11333111', '11323111', '13323311', '12333211', '22222222', '12111121', '11111111'],
}
TILE_ID = {'.': 1, '#': 2, 'o': 3, 'B': 4}
BASE = [(0, 0, 0), (7, 5, 3), (11, 8, 5), (15, 13, 9)]          # floor, mortar/stone, brick/light


def rgb12(c):
    return c[0] | (c[1] << 4) | (c[2] << 8)


def palette(lv):
    if lv == 0:
        return [(0, 0, 0)] * 4
    if lv == 1:                                                     # remembered: cold, dim
        return [(0, 0, 0), (1, 1, 2), (2, 2, 3), (3, 3, 4)]
    k = 0.2 + 0.8 * ((lv - 2) / 13) ** 1.3           # level 2 (edge of the light) not darker than 'remembered'
    out = [(0, 0, 0)]
    for r, g, b in BASE[1:]:
        out.append((min(15, round(r * k * 1.05 + 0.3)), max(0, min(15, round(g * k * 0.92 - 0.35))),   # green and blue pulled
                    max(0, min(15, round(b * k * 0.7 - 0.45)))))                                        # down: no olive at low light
    return out


PALS = [palette(lv) for lv in range(16)]
HERO = ['..1111..', '.122221.', '.123321.', '..1331..', '.322223.', '3.2222.3', '..2..2..', '.33..33.']


def tile_words(rows):
    return [sum(int(v) << (14 - 2 * i) for i, v in enumerate(r.replace('.', '0'))) for r in rows]


def main():
    o = ['/* Generated by generate.py (cast-shadows). */']
    for k, v in dict(MW=MW, MH=MH, OFF=OFF, PW=PW, PH=PH, NENT=NENT, NPATH=len(PATH), SPRITE_TILE=SPRITE_TILE).items():
        o.append(f'#define {k} {v}')

    def arr(t, name, vals, per=24):
        o.append(f'const {t} {name}[{len(vals)}] = {{')
        for i in range(0, len(vals), per):
            o.append('  ' + ', '.join(str(v) for v in vals[i:i + per]) + ',')
        o.append('};')
    ent = []
    for (dx, dy), p1, p2 in ENTRIES:
        for v in (lin(p1), lin(p2), lin((dx, dy))):
            ent.append(v & 0xFFFF)
    arr('u16', 'ENT', ent)
    arr('u8', 'SHADE', [v for t in SHADES for v in t])
    arr('u8', 'CLRMAP', CLR)                                 # bit 0 of the console's COMB buffer (bit 1 = lit this frame)
    sp = [0] * (PW * PH)                                     # the braziers, padded like the work buffers
    for i, v in enumerate(STATIC):
        sp[(i // MW + OFF) * PW + i % MW + OFF] = v
    arr('u8', 'STATICP', sp)
    arr('u8', 'PATHXY', [v for p in PATH for v in p])
    arr('u8', 'FLICK', FLICK)
    tw = []
    for ch in '.#oB':
        tw += tile_words(TILES[ch])
    arr('u16', 'TILEW', tw)
    arr('u16', 'TMAP', [TILE_ID[c] for r in DUNGEON for c in r])
    arr('u16', 'PALS', [rgb12(c) for p in PALS for c in p])
    arr('u16', 'HEROW', tile_words(HERO))
    o.append('')
    p = HERE / 'src/assets.h'
    p.with_suffix('.tmp').write_bytes('\r\n'.join(o).encode('ascii'))
    p.with_suffix('.tmp').replace(p)
    print(f'[generate] ray tree {len(ENTRIES)} cells, shade tables {len(SHADES)} x {NENT}, path {len(PATH)} frames, '
          f'braziers {len(BRAZIERS)}')


if __name__ == '__main__':
    main()
