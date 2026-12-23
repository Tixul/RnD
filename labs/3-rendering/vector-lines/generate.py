"""VECTEURS - wireframe vector lines drawn by the TLCS-900 at 60 images/s (R&D, 23/12/2026).

Writes src/data.h (sine table, perspective reciprocal table, 3D models, vector font) and
build/generated.json. Also holds the PYTHON TWIN of the line rasteriser (raster()) used to check
the ROM image by image: it must give, pixel for pixel, what the asm kernel (src/vec.asm) and the C kernel
(main.c, mode C) draw.

Segment list format (4 bytes per record, in RAM):
  x0, y0, x1, y1            a segment, 0 <= x <= 159, 0 <= y <= 151 (both ends drawn)
  0xFF, c, 0, 0             colour record: the following segments use colour c (1..3)
The colour at the start of a list is 3. Pixels are ORed into the 2-bit tile pixels, so two
segments of colours 1 and 2 that cross give colour 3 at the crossing (vector-style glow).

Bresenham, exactly (the asm and C kernels do the same):
  dx = |x1 - x0|, dy = |y1 - y0|
  x-major (dx >= dy): if x0 > x1 swap the ends ; err = dx >> 1 ; plot (x0, y0) ;
      dx times: x += 1 ; err -= dy ; if err < 0: err += dx ; y += sign(y1 - y0) ; plot
  y-major (dy > dx):  if y0 > y1 swap the ends ; the same with x and y exchanged.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
W, H = 160, 152
DIST = 200                      # perspective: scale = DIST / (DIST + z), 1.0 at z = 0


def raster(records, start_color=3):
    """The twin: list of 4-byte records -> 152 rows of 160 two-bit pixels (bytearray)."""
    img = bytearray(W * H)
    c = start_color
    for x0, y0, x1, y1 in records:
        if x0 == 0xFF:
            c = y0
            continue
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        if dx >= dy:
            if x0 > x1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            sy = 1 if y1 >= y0 else -1
            err, x, y = dx >> 1, x0, y0
            img[y * W + x] |= c
            for _ in range(dx):
                x += 1
                err -= dy
                if err < 0:
                    err += dx
                    y += sy
                img[y * W + x] |= c
        else:
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            sx = 1 if x1 >= x0 else -1
            err, x, y = dy >> 1, x0, y0
            img[y * W + x] |= c
            for _ in range(dy):
                y += 1
                err -= dx
                if err < 0:
                    err += dy
                    x += sx
                img[y * W + x] |= c
    return img


def pixels(records):
    """Pixels plotted (with repeats), = sum of (major length + 1)."""
    return sum(max(abs(a - c), abs(b - d)) + 1 for a, b, c, d in records if a != 0xFF)


# ---------------------------------------------------------------- tables
SIN = [round(127 * math.sin(2 * math.pi * i / 256)) for i in range(256 + 64)]   # cos = SIN[i + 64]
RECIP = [round(256 * DIST / (DIST + z)) for z in range(-128, 128)]             # index z + 128


# ---------------------------------------------------------------- models
def model(name, verts, edges, color):
    r = max(math.sqrt(x * x + y * y + z * z) for x, y, z in verts)
    bound = math.ceil(r * 256 * DIST / (DIST - r) / 256) + 1      # worst projected radius, px
    assert r < 120 and all(abs(v) <= 127 for p in verts for v in p)
    return dict(name=name, verts=verts, edges=edges, color=color, radius=r, bound=bound)


def scaled(pts, s):
    return [tuple(round(v * s) for v in p) for p in pts]


def cube(s):
    v = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    e = [(i, j) for i in range(8) for j in range(i + 1, 8) if sum(a != b for a, b in zip(v[i], v[j])) == 1]
    return scaled(v, s), e


def octa(s):
    v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    e = [(i, j) for i in range(6) for j in range(i + 1, 6) if v[i] != tuple(-a for a in v[j])]
    return scaled(v, s), e


def icosa(s):
    p = (1 + math.sqrt(5)) / 2
    v = []
    for a in (-1, 1):
        for b in (-p, p):
            v += [(0, a, b), (a, b, 0), (b, 0, a)]
    e = [(i, j) for i in range(12) for j in range(i + 1, 12)
         if abs(math.dist(v[i], v[j]) - 2) < 1e-6]
    n = math.sqrt(1 + p * p)
    return scaled(v, s / n), e


def ship(s):
    """A small vector space ship (original): nose, wings, fin."""
    v = [(0, 0, 3), (-3, 0, -2), (3, 0, -2), (0, 0, -1), (0, -1.5, -2), (-1, 0.4, -2), (1, 0.4, -2)]
    e = [(0, 1), (0, 2), (1, 3), (2, 3), (0, 4), (4, 3), (1, 5), (5, 6), (6, 2), (0, 5), (0, 6)]
    return scaled(v, s), e


def star(s):
    """A 3D star: 6 spikes (octahedron points) joined to a small inner cube."""
    inner = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    spikes = [(3, 0, 0), (-3, 0, 0), (0, 3, 0), (0, -3, 0), (0, 0, 3), (0, 0, -3)]
    v = inner + spikes
    e = []
    for k, sp in enumerate(spikes):
        for i, p in enumerate(inner):
            if sum(a * b for a, b in zip(sp, p)) > 0:
                e.append((8 + k, i))
    return scaled(v, s), e


MODELS = [
    model('icosa_big', *icosa(44), 3),
    model('cube', *cube(15), 1),
    model('octa', *octa(24), 2),
    model('icosa', *icosa(22), 3),
    model('ship', *ship(7), 2),
    model('star', *star(8), 1),
    model('cube_big', *cube(30), 1),
]
MODEL_ID = {m['name']: i for i, m in enumerate(MODELS)}

# ---------------------------------------------------------------- vector font (5 x 7, original)
FONT = {
    '0': [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)], [(4, 0), (0, 6)]],
    '1': [[(1, 1), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    '2': [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (0, 6), (4, 6)]],
    '3': [[(0, 0), (4, 0), (4, 6), (0, 6)], [(1, 3), (4, 3)]],
    '4': [[(3, 6), (3, 0), (0, 4), (4, 4)]],
    '5': [[(4, 0), (0, 0), (0, 3), (4, 3), (4, 6), (0, 6)]],
    '6': [[(4, 0), (0, 0), (0, 6), (4, 6), (4, 3), (0, 3)]],
    '7': [[(0, 0), (4, 0), (1, 6)]],
    '8': [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)], [(0, 3), (4, 3)]],
    '9': [[(4, 3), (0, 3), (0, 0), (4, 0), (4, 6), (0, 6)]],
    'A': [[(0, 6), (0, 2), (2, 0), (4, 2), (4, 6)], [(0, 4), (4, 4)]],
    'B': [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)], [(3, 3), (4, 4), (4, 5), (3, 6), (0, 6)]],
    'C': [[(4, 0), (0, 0), (0, 6), (4, 6)]],
    'D': [[(0, 0), (3, 0), (4, 1), (4, 5), (3, 6), (0, 6), (0, 0)]],
    'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    'F': [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    'G': [[(4, 0), (0, 0), (0, 6), (4, 6), (4, 3), (2, 3)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(1, 0), (3, 0)], [(2, 0), (2, 6)], [(1, 6), (3, 6)]],
    'J': [[(4, 0), (4, 6), (0, 6), (0, 4)]],
    'K': [[(0, 0), (0, 6)], [(4, 0), (0, 3), (4, 6)]],
    'L': [[(0, 0), (0, 6), (4, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)]],
    'P': [[(0, 6), (0, 0), (4, 0), (4, 3), (0, 3)]],
    'R': [[(0, 6), (0, 0), (4, 0), (4, 3), (0, 3), (4, 6)]],
    'S': [[(4, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (0, 6)]],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 6), (4, 6), (4, 0)]],
    'V': [[(0, 0), (2, 6), (4, 0)]],
    'W': [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    'X': [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    'Y': [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    'Z': [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    '/': [[(0, 6), (4, 0)]],
    '-': [[(0, 3), (4, 3)]],
    '.': [[(2, 6), (2, 6)]],
    ':': [[(2, 1), (2, 1)], [(2, 5), (2, 5)]],
    '+': [[(0, 3), (4, 3)], [(2, 1), (2, 5)]],
    ' ': [],
}


def glyph_segments(ch):
    out = []
    for poly in FONT[ch]:
        if len(poly) == 1:
            poly = poly * 2
        for a, b in zip(poly, poly[1:]):
            out.append((a[0], a[1], b[0], b[1]))
    return out


def c_array(ctype, name, values, per=16):
    rows = [', '.join(str(v) for v in values[i:i + per]) for i in range(0, len(values), per)]
    return f'static const {ctype} {name}[{len(values)}] = {{\n    ' + ',\n    '.join(rows) + '\n};\n'


def main():
    out = ['/* generated by generate.py - do not edit */\n']
    out.append(c_array('signed char', 'SIN', SIN))
    out.append(c_array('u16', 'RECIP', RECIP))
    # models: one byte blob, header nv, ne, color, bound ; verts (s8 x y z) ; edges (a b)
    blob, offs = [], []
    for m in MODELS:
        offs.append(len(blob))
        blob += [len(m['verts']), len(m['edges']), m['color'], m['bound']]
        for p in m['verts']:
            blob += [v & 0xFF for v in p]
        for a, b in m['edges']:
            blob += [2 * a, 2 * b]             # x2: byte offsets in the point table
    out.append(c_array('u8', 'MODELS', blob))
    out.append(c_array('u16', 'MODEL_OFS', offs))
    out.append('#define NMODELS %d\n' % len(MODELS))
    for i, m in enumerate(MODELS):
        out.append('#define M_%s %d\n' % (m['name'].upper(), i))
    # font: for codes 32..95, first record and count in GLYPH (x0 y0 x1 y1 per record)
    gl, first, count = [], [], []
    for code in range(32, 96):
        ch = chr(code)
        segs = glyph_segments(ch) if ch in FONT else []
        first.append(len(gl) // 4); count.append(len(segs))
        for s in segs:
            gl += list(s)
    out.append(c_array('u8', 'GLYPH', gl))
    out.append(c_array('u16', 'GLYPH_FIRST', first))
    out.append(c_array('u8', 'GLYPH_COUNT', count))
    text = ''.join(out)
    (HERE / 'src/data.h').write_bytes(text.replace('\r\n', '\n').replace('\n', '\r\n').encode('ascii'))
    gen = dict(models=[dict(name=m['name'], nv=len(m['verts']), ne=len(m['edges']), bound=m['bound'],
                            radius=round(m['radius'], 1)) for m in MODELS],
               glyph_records=len(gl) // 4)
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'build/generated.json').write_text(json.dumps(gen, indent=1), encoding='utf-8')
    print(json.dumps(gen['models']))


if __name__ == '__main__':
    main()
