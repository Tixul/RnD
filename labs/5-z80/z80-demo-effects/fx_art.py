"""z80-demo-effects - the two pictures of the demo, as NGPC tiles (256 x 256 planes, built from one
128 x 128 quarter by H / V flips: at most 256 distinct tiles each).
  PLASMA: a smooth field quantised to 18 levels; palette p of a tile holds levels p, p+1, p+2
          (p = lowest level in the tile), so the colours of all 16 palettes = one ramp of 18
          entries that the Z80 rotates every frame (colour cycling).
  TUNNEL: rings at depth 600 / r and 4 sectors per quadrant, pixel = (ring + sector) mod 3;
          palette = distance band (dark centre, bright edge); rotating the 3 entries of every
          palette moves the rings towards the viewer."""
import math

N = 128      # quarter size


def quarter_plasma():
    q = [[0.0] * N for _ in range(N)]
    for y in range(N):
        for x in range(N):
            dx, dy = 127.5 - x, 127.5 - y          # distance to the plane centre (mirror axes)
            r = math.hypot(dx, dy)
            q[y][x] = (math.cos(2 * math.pi * dx / 256 * 3) + math.cos(2 * math.pi * dy / 256 * 2)
                       + math.cos(math.hypot(dx, dy + 40) / 14.0) + 0.7 * math.cos(2 * math.pi * (dx - dy) / 256 * 4))
    lo = min(min(r) for r in q); hi = max(max(r) for r in q)
    return [[min(17, int((v - lo) / (hi - lo) * 18)) for v in row] for row in q]


def quarter_tunnel():
    q = [[None] * N for _ in range(N)]
    for y in range(N):
        for x in range(N):
            dx, dy = 127.5 - x, 127.5 - y
            r = math.hypot(dx, dy)
            if r < 14:
                continue                            # the far end: transparent (backdrop)
            ring = int(700.0 / r)
            a = math.atan2(abs(dy), abs(dx))        # folded into the first quadrant
            sector = int(a / (math.pi / 2) * 4) % 4
            q[y][x] = (ring + sector) % 3
    return q


def tiles_of(q, pal_of, idx_of):
    """Quarter -> tiles + 16 x 16 quarter map (tile, pal); idx_of(level, pal) = 0..3."""
    empty = tuple(tuple([0] * 8) for _ in range(8))  # tile 0 stays EMPTY: plane 1 (all tile 0) lies in front
    tiles, index, qmap = [empty], {empty: 0}, []
    for tr in range(16):
        for tc in range(16):
            px = [q[tr * 8 + y][tc * 8:tc * 8 + 8] for y in range(8)]
            p = pal_of(px, tr, tc)
            ind = tuple(tuple(idx_of(v, p) for v in row) for row in px)
            if ind not in index:
                index[ind] = len(tiles); tiles.append(ind)
            qmap.append((index[ind], p))
    return tiles, qmap


def plasma():
    q = quarter_plasma()
    clamped = [0]
    def pal_of(px, tr, tc):
        vals = [v for row in px for v in row]
        best = min(range(16), key=lambda p: (sum(not p <= v <= p + 2 for v in vals), p))
        clamped[0] += sum(not best <= v <= best + 2 for v in vals)
        return best
    res = tiles_of(q, pal_of, lambda v, p: min(2, max(0, v - p)) + 1)
    plasma.clamped = clamped[0]                     # pixels moved to the nearest level of their tile
    return q, res


def tunnel():
    q = quarter_tunnel()
    def pal_of(px, tr, tc):
        r = math.hypot(127.5 - (tc * 8 + 3.5), 127.5 - (tr * 8 + 3.5))
        return min(15, int(r / 8))
    return q, tiles_of(q, pal_of, lambda v, p: 0 if v is None else v + 1)


def full_map(qmap):
    """The 32 x 32 map words: quarter = top-left; the others mirrored (H flip bit 15, V bit 14)."""
    words = [0] * 1024
    for tr in range(32):
        for tc in range(32):
            hf, vf = tc >= 16, tr >= 16
            qr = 31 - tr if vf else tr
            qc = 31 - tc if hf else tc
            t, p = qmap[qr * 16 + qc]
            words[tr * 32 + tc] = t | (p << 9) | (hf << 15) | (vf << 14)
    return words


if __name__ == '__main__':
    for name, f in (('plasma', plasma), ('tunnel', tunnel)):
        q, (tiles, qmap) = f()
        print(name, 'tiles', len(tiles), getattr(f, 'clamped', ''))


# ---------------------------------------------------------------- colours (r, g, b) 0..15
def _lerp(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def _cycle(stops, n):
    out = []
    for k in range(n):
        f = k / n * len(stops)
        i = int(f)
        out.append(_lerp(stops[i], stops[(i + 1) % len(stops)], f - i))
    return out


# plasma: 48 colours on a loop; level L at step t = HUE48[(2 L + t) mod 48]
HUE48 = _cycle([(1, 1, 6), (0, 8, 13), (10, 15, 15), (15, 13, 4), (14, 3, 2), (8, 0, 9)], 48)
# tunnel: 3 ring colours, darkened towards the centre (band 0) -> SHADE[band][c]
TRI = [(15, 4, 12), (3, 12, 15), (2, 1, 5)]
SHADE = [[_lerp((0, 0, 1), c, min(1.0, 0.05 + 0.95 * (p / 12) ** 1.5)) for c in TRI] for p in range(16)]


def plasma_pal(t):
    """16 palettes x 3 colours at step t."""
    return [[HUE48[(2 * (p + j) + t) % 48] for j in range(3)] for p in range(16)]


def tunnel_pal(t):
    return [[SHADE[p][(j + t) % 3] for j in range(3)] for p in range(16)]
