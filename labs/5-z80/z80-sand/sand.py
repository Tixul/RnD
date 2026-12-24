"""z80-sand - the Python twin of the sand simulation (exact: same bytes as the Z80 and the C).

Grid W x H = 64 x 40 cells of 2 x 2 pixels, one byte per cell, cell (x, y) at y * 64 + x.
A cell value is its colour v (0 empty, 1 wall, 2 sand A, 3 sand B) already placed as a NGPC 2bpp
nibble for its 2 pixels: v * 0x50 if x is even, v * 0x05 if x is odd. So the byte of tile pixels
0-3 is cell[x] | cell[x+1] (x even): the renderer only ORs. Sand test: value & 0xAA != 0.
A diagonal move changes the parity of x: the nibbles are swapped.

One PASS (inputs: up to 3 spouts, colour, dig, flip):
  1. flip: rows 1..38 reversed (gravity turned over), every chunk active and changed;
  2. spouts: a grain at (x, 1) if empty; dig: the 4 x 4 sand cells around (dx, dy) removed;
  3. rows 38 down to 1, only the ACTIVE chunks (8 cells, one bit of ACTC[y]); a sand grain falls
     down if empty, else diagonally (first side by (pass + y) & 1) if the diagonal AND the side
     cell are empty (no leak through a diagonal wall); every move marks the next pass's active
     chunks (destination; the 3 cells above the source) and the changed chunks (CHG, for the
     renderer);
  4. ACTC = ACTN, ACTN = 0.
"""
W, H = 64, 40
EMPTY, WALL, SANDA, SANDB = 0, 1, 2, 3
BIT = [1 << (x >> 3) for x in range(W)]
MSK3 = [0] * W
for _x in range(W):
    for _d in (-1, 0, 1):
        if 0 <= _x + _d < W:
            MSK3[_x] |= BIT[_x + _d]


def enc(v, x):
    return v * 0x50 if not x & 1 else v * 0x05


def swapn(v):
    return ((v << 4) | (v >> 4)) & 0xFF


def colour(b):
    return (b >> 4 if b > 15 else b) // 5


def scene():
    """The box, a 45-degree funnel (sand slides on it) and 3 pegs."""
    g = bytearray(W * H)

    def wall(x, y):
        g[y * W + x] = enc(WALL, x)
    for x in range(W):
        wall(x, 0); wall(x, H - 1)
    for y in range(H):
        wall(0, y); wall(W - 1, y)
    for y in range(5, 20):              # funnel: left wall x = y + 8, y + 9 ; mirror on the right
        for x in (y + 8, y + 9):
            wall(x, y); wall(W - 1 - x, y)
    for px, py in ((15, 29), (31, 33), (47, 29)):
        for dx in range(2):
            for dy in range(2):
                wall(px + dx, py + dy)
    return g


class Sim:
    def __init__(self):
        self.g = scene()
        self.actc = [0] + [0xFF] * (H - 2) + [0]
        self.actn = [0] * H
        self.chg = [0] * H
        self.npass = 0
        self.grains = 0
        self.moved = 0

    def step(self, inp):
        """inp = (s0, s1, s2, colour, digx, digy, flip): one pass."""
        g, W_ = self.g, W
        s0, s1, s2, col, dx, dy, flip = inp
        if flip:
            for y in range(1, H // 2):
                a, b = y * W_, (H - 1 - y) * W_
                g[a:a + W_], g[b:b + W_] = g[b:b + W_], g[a:a + W_]
            for y in range(1, H - 1):
                self.actc[y] = 0xFF
            for y in range(H):
                self.chg[y] = 0xFF
        for sx in (s0, s1, s2):
            if sx and not g[W_ + sx]:
                g[W_ + sx] = enc(col, sx)
                self.grains += 1
                self.actc[1] |= BIT[sx]
                self.chg[1] |= BIT[sx]
        if dx:
            for y in range(dy - 2, dy + 2):
                for x in range(dx - 2, dx + 2):
                    if g[y * W_ + x] & 0xAA:
                        g[y * W_ + x] = 0
                        self.grains -= 1
            for y in range(dy - 3, dy + 2):
                self.actc[y] = 0xFF
            for y in range(dy - 2, dy + 2):
                self.chg[y] = 0xFF
        moved = 0
        for y in range(H - 2, 0, -1):
            m = self.actc[y]
            if not m:
                continue
            right_first = (self.npass + y) & 1
            dn = cy = up = 0
            row, below = y * W_, (y + 1) * W_
            for c in range(8):
                if not m >> c & 1:
                    continue
                for x in range(c * 8, c * 8 + 8):
                    v = g[row + x]
                    if not v & 0xAA:
                        continue
                    if not g[below + x]:
                        g[below + x] = v; g[row + x] = 0; xd = x
                    else:
                        xd = -1
                        for d in ((1, -1) if right_first else (-1, 1)):
                            if not g[below + x + d] and not g[row + x + d]:
                                g[below + x + d] = swapn(v); g[row + x] = 0; xd = x + d
                                break
                        if xd < 0:
                            continue
                    moved += 1
                    dn |= BIT[xd]; cy |= BIT[x]; up |= MSK3[x]
            self.actn[y + 1] |= dn; self.chg[y + 1] |= dn
            self.chg[y] |= cy; self.actn[y - 1] |= up
        self.actc = self.actn
        self.actn = [0] * H
        self.npass = (self.npass + 1) & 0xFFFF
        self.moved = moved


P_TOTAL = 1500


def tri(p, n):
    p %= 2 * n
    return p if p < n else 2 * n - p


def script():
    """P_TOTAL passes of inputs (7 bytes each), the same for the Z80 and the TLCS-900."""
    out = []
    for p in range(P_TOTAL):
        col = SANDA if (p // 90) & 1 == 0 else SANDB
        s = [0, 0, 0]
        dx = dy = flip = 0
        if p < 450:
            s[0] = 20 + tri(p, 24)
        elif p < 800:
            s[0] = 4 + tri(p, 18); s[1] = 23 + tri(p * 2, 17); s[2] = 59 - tri(p, 18)
        elif p < 950:
            if p % 25 == 0:
                k = (p - 800) // 25
                dx, dy = (12, 22, 33, 44, 52, 28)[k], 36
        elif p in (1000, 1250):
            flip = 1
        out.append((s[0], s[1], s[2], col, dx, dy, flip))
    return out


def render_rgb(g, pal):
    """160 x 152 image of the field (cells 2 x 2 px) at (16, 8), for previews."""
    img = [[pal[0]] * 160 for _ in range(152)]
    for y in range(H):
        for x in range(W):
            c = pal[colour(g[y * W + x])] if g[y * W + x] else pal[0]
            for yy in range(2):
                for xx in range(2):
                    img[8 + 2 * y + yy][16 + 2 * x + xx] = c
    return img


if __name__ == '__main__':
    import time
    s, sc = Sim(), script()
    t0 = time.time(); mx = 0
    for p, inp in enumerate(sc):
        s.step(inp)
        mx = max(mx, s.moved)
        if p % 100 == 99 or inp[6]:
            act = sum(bin(v).count('1') for v in s.actc)
            print(f'pass {p + 1:5d} grains {s.grains:5d} moved {s.moved:5d} active chunks {act:3d}')
    print('max moved', mx, f'{time.time() - t0:.1f} s')
