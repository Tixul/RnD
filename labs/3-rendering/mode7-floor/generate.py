"""MODE7_SOL - R&D 20/12/2026. A rotating PERSPECTIVE FLOOR ("mode 7", racing game / world map)
on a console that has no hardware for it. Suite of ../../3-rendering/sprite-rotation (same trick).

Floor = screen lines 88..151 (64 lines), drawn in 2x2-pixel blocks: 32 sample rows x 80 samples,
into 160 tiles (20 x 8) of plane 1; the VBlank copies them into character RAM (2560 bytes).
THE TRICK: the track is a 256 x 256 texture, one byte per texel, in ROM at 0x230000 (one 64 KiB
bank). Texel address = 0x23 : (v >> 8) : (u >> 8) - and since u and v are 16-bit 8.8 numbers, the
texture WRAPS by itself in both directions: an endless track, no test, no multiplication.
Texels are stored "doubled" (colour c -> c * 5 = two identical 2-bit pixels) so a sample gives
the 2 pixels of its block at once.
Perspective: horizon at line 80, camera height 24 texels, focal 80. Sample row j (lines 88 + 2j,
89 + 2j), centre line yc = 89 + 2j, depth z = 24 * 80 / (yc - 80); sample k centre x = 2k + 1 - 80.
For heading a (256 steps per turn), dir = (cos, sin), right = (-sin, cos):
  u(k) = CU + z cos + x (z / 80)(-sin),   v(k) = CV + z sin + x (z / 80) cos
  -> per (a, j): U0 = z cos - 79 (z/80)(-sin), V0 = z sin - 79 (z/80) cos,
     DU = 2 (z/80)(-sin), DV = 2 (z/80) cos       (8.8, 16-bit wrap)
ROWS table in ROM at 0x240000: 256 angles x 32 rows x (U0, V0, DU, DV) = 64 KiB, 256 bytes per
angle. At run time u = CU + U0 then + DU per sample (16-bit), same for v: the Python twin
render() does exactly that.
Writes src/image.h, build/tex.bin, build/rows.bin and build/generated.json.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
NA, NROWS, NSAMP = 256, 32, 80
HORIZON, HEIGHT, FOCAL = 80, 24, 80
TEX_OFS, ROWS_OFS = 0x30000, 0x40000
FLOOR_BASE = 256                    # tiles 256..415
NTILES = 160


def track():
    """256 x 256: grass checker (0 / 1), a closed road (2) with white borders (3), start line."""
    t = [[0] * 256 for _ in range(256)]
    for y in range(256):
        for x in range(256):
            t[y][x] = 1 if ((x >> 4) + (y >> 4)) & 1 else 0
    for y in range(256):
        for x in range(256):
            # rounded-rectangle loop, centre (128, 128), wraps nicely inside the 256 square
            dx, dy = abs(x - 128), abs(y - 128)
            qx, qy = max(dx - 60, 0), max(dy - 40, 0)
            d = math.hypot(qx, qy) + min(max(dx - 60, dy - 40), 0)
            if 30 <= d < 52:
                t[y][x] = 2
                if d < 32 or d >= 50:
                    t[y][x] = 3
                elif abs(d - 41) < 1 and (x + y) // 6 % 2 == 0:
                    t[y][x] = 3                       # centre dashes
    for y in range(196, 224):                         # chequered start line across the bottom straight
        for x in range(124, 132):
            if t[y][x] in (2, 3):
                t[y][x] = 3 if ((x >> 2) + (y >> 2)) & 1 else 2
    return t


def texture():
    t = track()
    return bytes(t[y][x] * 5 for y in range(256) for x in range(256))


def rows():
    out = []
    for a in range(NA):
        ang = 2 * math.pi * a / NA
        c, s = math.cos(ang), math.sin(ang)
        for j in range(NROWS):
            yc = 89 + 2 * j
            z = HEIGHT * FOCAL / (yc - HORIZON)
            q = z / FOCAL
            u0 = z * c - 79 * q * (-s)
            v0 = z * s - 79 * q * c
            out.append(tuple(round(v * 256) & 0xFFFF for v in (u0, v0, 2 * q * (-s), 2 * q * c)))
    return out


ROWS = rows()


def render(tex, a, cu, cv):
    """The 2560 bytes of the 160 floor tiles (tile = trow * 20 + tcol), as m7.asm writes them."""
    out = bytearray(NTILES * 16)
    for j in range(NROWS):
        u0, v0, du, dv = ROWS[a * NROWS + j]
        u, v = (cu + u0) & 0xFFFF, (cv + v0) & 0xFFFF
        line = (j & 3) * 4
        for g in range(20):
            sm = []
            for _ in range(4):
                sm.append(tex[(v >> 8) * 256 + (u >> 8)])
                u = (u + du) & 0xFFFF; v = (v + dv) & 0xFFFF
            hi = (sm[0] << 4) | sm[1]                  # pixels 0..3 -> odd byte
            lo = (sm[2] << 4) | sm[3]                  # pixels 4..7 -> even byte
            base = ((j >> 2) * 20 + g) * 16 + line
            out[base] = lo; out[base + 1] = hi
            out[base + 2] = lo; out[base + 3] = hi     # the second line of the block
    return bytes(out)


def path():
    """Closed centre line of the road (rounded rectangle, offset 41 from the inner rectangle
    68..188 x 88..168), resampled every SPEED texels: (heading, U, V) per image, 8.8."""
    R, x0, x1, y0, y1 = 41, 68, 188, 88, 168
    poly = []
    def arc(cx, cy, a0, a1, n=200):
        for i in range(n):
            t = a0 + (a1 - a0) * i / n
            poly.append((cx + R * math.cos(t), cy + R * math.sin(t)))
    def seg(p, q, n=200):
        for i in range(n):
            poly.append((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n))
    seg((x0, y1 + R), (x1, y1 + R)); arc(x1, y1, math.pi / 2, 0)
    seg((x1 + R, y1), (x1 + R, y0)); arc(x1, y0, 0, -math.pi / 2)
    seg((x1, y0 - R), (x0, y0 - R)); arc(x0, y0, -math.pi / 2, -math.pi)
    seg((x0 - R, y0), (x0 - R, y1)); arc(x0, y1, math.pi, math.pi / 2)
    poly.append(poly[0])
    total = sum(math.dist(poly[i], poly[i + 1]) for i in range(len(poly) - 1))
    n = round(total / SPEED)
    step = total / n
    out, acc, i = [], 0.0, 0
    for k in range(n):
        target = k * step
        while acc + math.dist(poly[i], poly[i + 1]) < target:
            acc += math.dist(poly[i], poly[i + 1]); i += 1
        f = (target - acc) / math.dist(poly[i], poly[i + 1])
        x = poly[i][0] + (poly[i + 1][0] - poly[i][0]) * f
        y = poly[i][1] + (poly[i + 1][1] - poly[i][1]) * f
        q = poly[min(i + 6, len(poly) - 1)]
        h = math.atan2(q[1] - y, q[0] - x)
        out.append((round(h * NA / (2 * math.pi)) & 255, round(x * 256) & 0xFFFF, round(y * 256) & 0xFFFF))
    return out


SPEED = 2.0
PATH = path()


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def sky_tiles():
    """Tile 1 = sky, tile 2 = mountain top (left half), tile 3 = mountain top (right half),
    tile 4 = mountain body. 2bpp rows, leftmost pixel in the high bits."""
    def tile(rows_):
        out = []
        for r in rows_:
            v = 0
            for ch in r:
                v = (v << 2) | int(ch)
            out.append(v)
        return out
    sky = tile(['11111111'] * 8)
    left = tile(['11111112', '11111122', '11111222', '11112222', '11122222', '11222222', '12222222', '22222222'])
    right = tile(['21111111', '22111111', '22211111', '22221111', '22222111', '22222211', '22222221', '22222222'])
    body = tile(['22222222', '22232222', '22222222', '22222232', '22222222', '23222222', '22222222', '22222222'])
    return sky + left + right + body


def main():
    tex = texture()
    rb = bytearray()
    for r in ROWS:
        for v in r:
            rb += v.to_bytes(2, 'little')
    assert len(rb) == 0x10000
    (HERE / 'build/tex.bin').write_bytes(tex)
    (HERE / 'build/rows.bin').write_bytes(bytes(rb))
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define FLOOR_BASE {FLOOR_BASE}', f'#define NTILES {NTILES}', '#define FONT_BASE 128',
           f'#define TEX_ADDR 0x{0x200000 + TEX_OFS:06X}UL', f'#define ROWS_ADDR 0x{0x200000 + ROWS_OFS:06X}UL']
    out.append(f'#define NPATH {len(PATH)}')
    out.append(c_array('PATH_A', 'u8', [p[0] for p in PATH]))
    out.append(c_array('PATH_U', 'u16', [p[1] for p in PATH]))
    out.append(c_array('PATH_V', 'u16', [p[2] for p in PATH]))
    out.append(c_array('SKY', 'u16', sky_tiles()))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build/generated.json').write_text(json.dumps({'tex_ofs': TEX_OFS, 'rows_ofs': ROWS_OFS}, indent=1), encoding='ascii')
    print('texture 64 KiB, rows 64 KiB')


if __name__ == '__main__':
    main()
