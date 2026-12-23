"""z80-infinite-world: the world function (Python twin), 4 biomes.

An infinite (65536 x 65536 tiles, torus) top-down world, computed on demand from integers only,
with EXACTLY the arithmetic of the Z80 program (generate.py) and of the C version (main.c).

VERTICES. Everything lives on tile CORNERS: vertex (x, y) = top-left corner of tile (x, y).
  hash(gx, gy, salt) = 4 lookups in a 256-byte permutation P:
      a = P[(gx_lo + salt) & 255]; a = P[(a + gx_hi) & 255]; a = P[a ^ gy_lo]; h = P[(a + gy_hi) & 255]
  values: V16 = (h >> 1) + (h >> 2) (0..191), V4 = h >> 2 (0..63), VC = h >> 4 (0..15)
  N_k = EXACT bilinear numerator (no rounding) of the values on the grid of 2^k tiles:
      sum of v * (S-fx or fx) * (S-fy or fy)           N16 <= 48896, N4 <= 1008, N64 <= 61440
  height  = (N16 + (N4 << 4)) >> 8      (0..254)
  climate = N64 >> 8                     (0..240), salt SALTC
  CT[climate] = biome << 6 | cap ; biome 0 volcano, 1 desert, 2 temperate, 3 tundra (thresholds
      BIOME_TOP) ; cap = RIVER[distance to the nearest threshold] (63 = none): when cap < 63 the height
      is lowered to min(height, cap << 2). Every biome border becomes a RIVER of deep water: the
      climate moves by at most 4 per tile, so the corners on both sides of a border are <= 4 away
      from it -> height <= 44 -> deep water, whose tiles are the same in every biome. The change
      of biome is invisible (checked by check_borders()).
  class = CLASS[height]: 0 deep water, 1 water, 2 sand (same 3 everywhere), 3, 4, 5, 6 = the
      biome's own materials (see tiles.py)
  The grid coordinates wrap (g & (0xFFFF >> k)): a seamless torus.

TILES ("marching squares" on the classes of the 4 corners):
  L = min of the 4 corner classes; mask bit i set when corner i (0 top-left, 1 top-right,
  2 bottom-left, 3 bottom-right) is ABOVE L. code = L*16 + mask (mask 0..14).
  Full tile (mask 0): code L*16 + 15 = decoration when hash(x, y, SALT_DECO) < DENSITY[biome][L].
  The tile's biome = the biome of its TOP-LEFT corner.

STRIPS (what the Z80 delivers): a COLUMN strip = tile column X, rows Y0..Y0+STRIP-1 (vertex
columns X and X+1, rows Y0..Y0+STRIP); a ROW strip = tile row Y, columns X0..X0+STRIP-1.
STRIP codes + STRIP biomes. STRIP = the window kept in the plane (26 of its 32 tiles).
"""
import random

SEED = 23
SALT16, SALT4, SALTC, SALT_DECO = 0x00, 0x5A, 0x96, 0xC3
CLASS_TOP = (56, 84, 96, 132, 168, 200)       # height < CLASS_TOP[c] -> class c ; else 6
BIOME_TOP = (84, 120, 156)                     # climate < BIOME_TOP[b] -> biome b ; else 3
BIOME_NAMES = ('VOLCAN', 'DESERT', 'TEMPERE', 'TOUNDRA')
DENSITY = ((2, 6, 12, 30, 60, 40, 50),         # volcano: pebbles, dead trees, cracks, lava bubbles
           (2, 6, 12, 40, 50, 30, 20),         # desert: ripples, cacti, boulders, cracks
           (2, 6, 12, 22, 150, 30, 26),        # temperate: flowers, trees, boulders, stones
           (2, 6, 12, 30, 140, 30, 26))        # tundra: pebbles, pines, boulders, stones
NCLASS = 7
STRIP = 26                                     # tiles per strip = window size
NBIOME = 4


def make_perm(seed=SEED):
    p = list(range(256))
    random.Random(seed).shuffle(p)
    return bytes(p)


P = make_perm()
V16 = bytes((v >> 1) + (v >> 2) for v in P)
V4 = bytes(v >> 2 for v in P)
VC = bytes(v >> 4 for v in P)
CLASS = bytes(next((c for c, t in enumerate(CLASS_TOP) if h < t), 6) for h in range(256))


def ct_entry(c):
    b = next((i for i, t in enumerate(BIOME_TOP) if c < t), 3)
    d = min(abs(c - t) for t in BIOME_TOP)
    return b << 6 | RIVER[min(d, len(RIVER) - 1)]


RIVER = (0, 3, 6, 9, 12, 17, 21, 25, 30, 38, 48, 63)   # cap (x4) by distance to a border: deep up to 4


CT = bytes(ct_entry(c) for c in range(256))


def hsh(gx, gy, salt, table=P):
    gx &= 0xFFFF; gy &= 0xFFFF
    a = P[(gx + salt) & 255]
    a = P[(a + (gx >> 8)) & 255]
    a = P[a ^ (gy & 255)]
    return table[(a + (gy >> 8)) & 255]


def numer(x, y, k, salt, table):
    """Exact bilinear numerator of octave k at vertex (x, y)."""
    s, m = 1 << k, 0xFFFF >> k
    gx, fx, gy, fy = x >> k, x & (s - 1), y >> k, y & (s - 1)
    g1x, g1y = (gx + 1) & m, (gy + 1) & m
    return (hsh(gx, gy, salt, table) * (s - fx) * (s - fy) + hsh(g1x, gy, salt, table) * fx * (s - fy)
            + hsh(gx, g1y, salt, table) * (s - fx) * fy + hsh(g1x, g1y, salt, table) * fx * fy)


def climate(x, y):
    return numer(x & 0xFFFF, y & 0xFFFF, 6, SALTC, VC) >> 8


def raw_height(x, y):
    x &= 0xFFFF; y &= 0xFFFF
    return (numer(x, y, 4, SALT16, V16) + (numer(x, y, 2, SALT4, V4) << 4)) >> 8


def vertex(x, y):
    """-> (class, biome) of vertex (x, y)."""
    h, ct = raw_height(x, y), CT[climate(x, y)]
    cap = ct & 63
    if cap != 63 and h > cap << 2:
        h = cap << 2
    return CLASS[h], ct >> 6


def code_from(c0, c1, c2, c3, x, y, biome):
    lo = min(c0, c1, c2, c3)
    mask = (c0 > lo) | (c1 > lo) << 1 | (c2 > lo) << 2 | (c3 > lo) << 3
    if mask == 0 and hsh(x, y, SALT_DECO) < DENSITY[biome][lo]:
        mask = 15
    return lo * 16 + mask


def cell(x, y):
    """-> (code, biome) of tile (x, y)."""
    (c0, b), (c1, _), (c2, _), (c3, _) = vertex(x, y), vertex(x + 1, y), vertex(x, y + 1), vertex(x + 1, y + 1)
    return code_from(c0, c1, c2, c3, x & 0xFFFF, y & 0xFFFF, b), b


# ---- incremental version = the Z80 / C algorithm (checked against the direct one) ----
def grid_octave(fix, alo, k, salt, table, column, npts):
    """e values of the 2 vertex lines (fix, fix+1) at npts grid points from alo >> k.
    One hash pair per grid point serves both lines: e1 = e0 + (hb - ha), or hb << k past the cell."""
    s, m = 1 << k, 0xFFFF >> k
    fw, gw = fix & (s - 1), (fix & 0xFFFF) >> k
    gw1 = (gw + 1) & m
    ga = (alo & 0xFFFF) >> k
    e0s, e1s = [], []
    for i in range(npts):
        g = (ga + i) & m
        ha, hb = ((hsh(gw, g, salt, table), hsh(gw1, g, salt, table)) if column
                  else (hsh(g, gw, salt, table), hsh(g, gw1, salt, table)))
        d = hb - ha
        e0 = (ha << k) + d * fw
        e1 = (hb << k) if fw == s - 1 else e0 + d
        e0s.append(e0); e1s.append(e1)
    return e0s, e1s


def accumulate(e, alo, k, sh_start, sh_step, nv):
    """nv accumulator values along a line (the step changes at grid boundaries)."""
    s = 1 << k
    st = [((e[g + 1] - e[g]) << sh_step) & 0xFFFF for g in range(len(e) - 1)]
    a = ((e[0] << sh_start) + (alo & (s - 1)) * st[0]) & 0xFFFF
    i, c, out = 0, alo & 255, []
    for _ in range(nv):
        out.append(a)
        a = (a + st[i]) & 0xFFFF
        c = (c + 1) & 255
        if c & (s - 1) == 0:
            i = min(i + 1, len(st) - 1)
    return out


def npts(k, n=STRIP):
    """Grid points of octave k a strip of n tiles needs (its n + 1 vertices, any phase)."""
    s = 1 << k
    return (s - 1 + n) // s + 2


def line_vertices(e16, e4, ec, alo, n=STRIP):
    a16 = accumulate(e16, alo, 4, 4, 0, n + 1)
    a4 = accumulate(e4, alo, 2, 6, 4, n + 1)
    ac = accumulate(ec, alo, 6, 6, 0, n + 1)
    out = []
    for i in range(n + 1):
        h = ((a16[i] + a4[i]) & 0xFFFF) >> 8
        ct = CT[ac[i] >> 8]
        cap = ct & 63
        if cap != 63 and h > cap << 2:
            h = cap << 2
        out.append((CLASS[h], ct >> 6))
    return out


def strip(is_row, a, b, n=STRIP):
    """Column strip (is_row False): tile column a, rows b..b+n-1. Row strip: tile row a, cols b..b+n-1.
    -> (n codes, n biomes)"""
    col = not is_row
    e16 = grid_octave(a, b, 4, SALT16, V16, col, npts(4, n))
    e4 = grid_octave(a, b, 2, SALT4, V4, col, npts(2, n))
    ec = grid_octave(a, b, 6, SALTC, VC, col, npts(6, n))
    l0 = line_vertices(e16[0], e4[0], ec[0], b, n)
    l1 = line_vertices(e16[1], e4[1], ec[1], b, n)
    codes, biomes = [], []
    for j in range(n):
        if is_row:
            c = (l0[j][0], l0[j + 1][0], l1[j][0], l1[j + 1][0]); x, y = b + j, a
        else:
            c = (l0[j][0], l1[j][0], l0[j + 1][0], l1[j + 1][0]); x, y = a, b + j
        bio = l0[j][1]
        codes.append(code_from(*c, x & 0xFFFF, y & 0xFFFF, bio)); biomes.append(bio)
    return bytes(codes), bytes(biomes)


def check_borders(x0, y0, w, h):
    """Two neighbouring tiles of different biomes must both be deep-water tiles (level 0)."""
    bad = 0
    cells = {(x, y): cell(x0 + x, y0 + y) for y in range(h) for x in range(w)}
    for (x, y), (cd, b) in cells.items():
        for nx, ny in ((x + 1, y), (x, y + 1)):
            if (nx, ny) in cells:
                cd2, b2 = cells[(nx, ny)]
                if b != b2 and (cd >> 4 or cd2 >> 4):
                    bad += 1
    return bad


if __name__ == '__main__':
    rnd = random.Random(1)
    for t in range(300):
        a, b = rnd.randrange(65536), rnd.randrange(65536)
        if t < 20:
            a, b = (65535 - t % 3, 65520 + t) if t % 2 else (65520 + t, 65535 - t % 3)
        for is_row in (False, True):
            for n in (STRIP, 32):
                got = strip(is_row, a, b, n)
                cl = [cell((b + j) if is_row else a, a if is_row else (b + j)) for j in range(n)]
                want = (bytes(c for c, _ in cl), bytes(bb for _, bb in cl))
                assert got == want, (is_row, a, b, n)
    print(f'incremental == direct on 1200 strips ({STRIP} and 32 tiles)')
