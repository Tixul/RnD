"""POLYGONES_RASTER - table generator (src/tables.h) + Python twin of the frame computation.

Idea (R&D 20/12/2026): draw FILLED, SHADED 3D polygons WITHOUT writing a single pixel.
  - Plane 2 (back) map rows = pairs of solid colours (a | b) split at plane x = 128;
  - Plane 1 (front) map rows = (transparent | c), same split;
  - each line, micro-DMA ch0 writes S1X,S1Y,S2X,S2Y (0x8032, long): S?Y picks the colour pair,
    S?X slides the edge to any pixel;
  - each line, micro-DMA ch1 writes the WINDOW (0x8002, long): its left/right sides are the
    silhouette, the outside is one colour (0x83F0) = the background.
  => 4 edges per line: silhouette L, edge e1 (plane 2), edge e2 (plane 1), silhouette R:
     enough for a convex object showing up to 3 faces on a line (cube, pyramid, prism).
The CPU only computes, per frame, 152 entries x 8 bytes (projection + edge walk).
"""
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIN = [round(256 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
F = 100          # focal (pixels)
D = 200          # camera distance
ZMIN, ZMAX = 64, 400        # every reachable depth (cube corner: 200 +- 94)
RECIP = [0] * 512
for z in range(ZMIN, ZMAX + 1):
    RECIP[z] = round(F * 16384 / z)                     # sx = cx + (x * RECIP[z]) >> 14
INV = [0] + [min(32767, round(32768 / d)) for d in range(1, 160)]   # slope = (dx * INV[dy]) << 1
HUD = 136        # lines 136..151: text, window full, planes blank
CX0, CY0 = 80, 68

# path of the object (centre on screen) and angles per frame: 256-frame loops
PATHX = [round(CX0 + 18 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
PATHY = [round(CY0 + 8 * math.sin(4 * math.pi * i / 256)) for i in range(256)]

S = 54
CUBE_V = [(-S, -S, -S), (S, -S, -S), (S, S, -S), (-S, S, -S),
          (-S, -S, S), (S, -S, S), (S, S, S), (-S, S, S)]
# faces: 4 vertex indices, counter-clockwise seen from OUTSIDE, + base colour (r,g,b 0..15)
CUBE_F = [((0, 3, 2, 1), (15, 6, 2)), ((4, 5, 6, 7), (2, 9, 15)), ((0, 1, 5, 4), (15, 14, 3)),
          ((3, 7, 6, 2), (3, 14, 6)), ((0, 4, 7, 3), (12, 4, 15)), ((1, 2, 6, 5), (15, 15, 15))]
P = 60
PYR_V = [(-P, 40, -P), (P, 40, -P), (P, 40, P), (-P, 40, P), (0, -62, 0), (0, 40, 0), (0, 40, 0), (0, 40, 0)]
PYR_F = [((0, 1, 2, 3), (9, 6, 3)), ((0, 4, 1, 1), (15, 12, 4)), ((1, 4, 2, 2), (14, 7, 2)),
         ((2, 4, 3, 3), (15, 10, 3)), ((3, 4, 0, 0), (12, 5, 1)), ((5, 5, 5, 5), (0, 0, 0))]
# light (normalised, x right, y down, z away from the viewer): from upper-left-front
LX, LY, LZ = -0.45, -0.65, -0.62


def rot(v, a, b):
    """Same integer maths as main.c."""
    x, y, z = v
    ca, sa, cb, sb = SIN[(a + 64) & 255], SIN[a & 255], SIN[(b + 64) & 255], SIN[b & 255]
    x1 = (x * ca - z * sa) >> 8
    z1 = (x * sa + z * ca) >> 8
    y2 = (y * cb - z1 * sb) >> 8
    z2 = (y * sb + z1 * cb) >> 8
    return x1, y2, z2

LI = (round(LX * 64), round(LY * 64), round(LZ * 64))
NSLOT = 5        # face colours per frame: slot k -> palette (k-1)//3, colour (k-1)%3+1
R2BLANK = 25     # plane 2 rows 0..24 = pairs (a,b), 25 = blank ; plane 1 rows 0 = blank, 1..5 = (0|c)
DS, DW = 0, 1    # table entry of line y: scroll y+DS, window y+DW (measured by the bench)
MODELS = {0: (CUBE_V, CUBE_F), 1: (PYR_V, PYR_F), 2: (CUBE_V, CUBE_F)}


def normals(V, Fc):
    cx = sum(v[0] for v in V[:5]) / 5 if V is PYR_V else 0.0
    cy = sum(v[1] for v in V[:5]) / 5 if V is PYR_V else 0.0
    out = []
    for f, _ in Fc:
        u = []
        for i in f:
            if V[i] not in u:
                u.append(V[i])
        if len(u) < 3:
            out.append((0, 0, 0)); continue
        a = [u[1][k] - u[0][k] for k in range(3)]
        b = [u[2][k] - u[0][k] for k in range(3)]
        n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        m = math.sqrt(sum(c * c for c in n))
        n = [c / m for c in n]
        ctr = [sum(v[k] for v in u) / len(u) for k in range(3)]
        if (ctr[0] - cx) * n[0] + (ctr[1] - cy) * n[1] + ctr[2] * n[2] < 0:
            n = [-c for c in n]
        out.append(tuple(round(c * 64) for c in n))
    return out


NORM = {0: normals(CUBE_V, CUBE_F), 1: normals(PYR_V, PYR_F)}
NORM[2] = NORM[0]


def angles(mode, f):
    """Cube: free tumble. Pyramid: pitch kept in -34..-11 deg (seen from above, base hidden) (seen from above, steeper views let
    one line cross its 4 sides = 5 edges, one more than the 4 available)."""
    if mode == 1:
        return f & 255, ((SIN[(f * 2) & 255] >> 5) - 16) & 255
    return f & 255, (f + (f >> 1)) & 255


def compute(mode, f):
    """Python twin of compute() in main.c: (scroll table 608 o, window table 608 o, palette[5], info)."""
    V, Fc = MODELS[mode]
    N = NORM[mode]
    a, b = angles(mode, f)
    cx, cy = PATHX[f & 255], PATHY[f & 255]
    sx, sy, rv = [], [], []
    for v in V:
        x, y, z = rot(v, a, b)
        zz = z + D
        sx.append(cx + ((x * RECIP[zz] + 8192) >> 14))     # rounded to the nearest pixel
        sy.append(cy + ((y * RECIP[zz] + 8192) >> 14))
        rv.append((x, y, z))
    pal = [0] * NSLOT
    vis = []
    # the light in the object's frame (inverse rotation), computed once
    ca, sa, cb, sb = SIN[(a + 64) & 255], SIN[a], SIN[(b + 64) & 255], SIN[b]
    t = (cb * LI[2] - sb * LI[1]) >> 8
    lx = (ca * LI[0] + sa * t) >> 8
    ly = (cb * LI[1] + sb * LI[2]) >> 8
    lz = (ca * t - sa * LI[0]) >> 8
    for j, (fi, col) in enumerate(Fc):
        # visible = signed area of the PROJECTED polygon < 0 (exact, integer, consistent with
        # what is drawn; a normal-based test misses grazing faces: rounded normals)
        area = sum(sx[fi[k]] * sy[fi[(k + 1) & 3]] - sx[fi[(k + 1) & 3]] * sy[fi[k]] for k in range(4))
        if area > -128 or len(vis) == NSLOT:   # slivers (< 64 px2) dropped: a dotted edge
            continue
        kk = -(N[j][0] * lx + N[j][1] * ly + N[j][2] * lz) >> 8
        lvl = 6 + ((max(kk, 0) * 10) >> 4)
        c = [min(15, (col[k] * lvl) >> 4) for k in range(3)]
        pal[len(vis)] = c[0] | c[1] << 4 | c[2] << 8
        vis.append(j)
    # Between two consecutive vertex heights no edge starts or ends and visible faces do not
    # overlap: the left-to-right order of the faces is constant. Per such INTERVAL, 4 boundary
    # edges (L, E1, E2, R), each a straight line x8(y) = x8(ya) + slope * (y - ya) in 8.8 fixed
    # point: the RAM kernel only adds 4 slopes per line (kernel(), same maths).
    edges = {}           # per visible face: list of (is_left, ytop, ybot, xtop, slope8)
    for s, j in enumerate(vis):
        fi = Fc[j][0]
        el = []
        for k in range(4):
            p, q = fi[k], fi[(k + 1) & 3]
            if sy[p] == sy[q]:
                continue
            left = sy[p] < sy[q]          # front faces turn counter-clockwise on screen: a
            if not left:                  # DOWNWARD edge is the face's LEFT side
                p, q = q, p
            dy = sy[q] - sy[p]
            slope = ((sx[q] - sx[p]) * INV[dy]) >> 7
            el.append((left, sy[p], sy[q], sx[p], slope))
        edges[s] = el
    cuts = {0, HUD}
    for s, j in enumerate(vis):
        for i in Fc[j][0]:
            cuts.add(min(max(sy[i], 0), HUD))
    cuts = sorted(cuts)
    plan = []            # (ya, yb, k1, k2, [4 x (x8 at ya, slope8)], n)
    over = 0; width = 0
    for ya, yb in zip(cuts, cuts[1:]):
        if ya >= HUD:
            break
        act = []
        for s in range(len(vis)):
            lft = [e for e in edges[s] if e[0] and e[1] <= ya and e[2] >= yb]
            rgt = [e for e in edges[s] if not e[0] and e[1] <= ya and e[2] >= yb]
            if lft and rgt:
                act.append((s + 1, lft[0], rgt[0]))
        def at(e, y):
            return ((e[3] << 8) + (e[4] >> 1) + e[4] * (y - e[1])) & 0xFFFF
        ym = (ya + yb - 1) >> 1
        act.sort(key=lambda a: ((at(a[1], ym) >> 1) + (at(a[2], ym) >> 1), a[0]))   # by centre: faces do not overlap
        n = len(act)
        if n > 3:
            over += 1
            act = act[:3] + [act[-1]]
        if n == 0:
            b4 = [(0, 0), (0, 0), (0, 0), (160 << 8, 0)]
            k1, k2 = 4 - ya, 8 * R2BLANK + 4 - ya
        else:
            def be(e):
                return (at(e, ya), e[4])
            lastR = act[-1][2]
            c = [a[0] for a in act]
            e1 = act[0][2] if n >= 2 else lastR
            e2 = act[1][2] if n >= 3 else lastR
            b4 = [be(act[0][1]), be(e1), be(e2), be(lastR)]
            c1 = c[1] if n >= 2 else c[0]
            r2 = (c[0] - 1) * NSLOT + (c1 - 1)
            r1 = c[2] if n >= 3 else 0
            k1, k2 = 8 * r1 + 4 - ya, 8 * r2 + 4 - ya
        plan.append((ya, yb, k1 & 255, k2 & 255, b4, n))
    buf = bytearray(1216)
    prefill(buf)
    for ya, yb, k1, k2, b4, n in plan:
        kernel(buf, ya, yb - ya, k1, k2, b4)
        for y in (range(ya, yb) if n else ()):
            L = (b4[0][0] + b4[0][1] * (y - ya)) & 0xFFFF
            R = (b4[3][0] + b4[3][1] * (y - ya)) & 0xFFFF
            width = max(width, (R >> 8) - (L >> 8))
    buf[608:612] = buf[608 + 4 * DW:612 + 4 * DW]           # window entry 0 = line 0's
    scroll, win = bytes(buf[:608]), bytes(buf[608:])
    return scroll, win, pal, dict(vis=vis, over=over, width=width, sx=sx, sy=sy, plan=plan)


def prefill(buf):
    """Constant part of a buffer (done once at boot in main.c): HUD lines open, window V fields."""
    for y in range(152):
        buf[608 + 4 * y + 1] = 0; buf[608 + 4 * y + 3] = 152
    for y in range(HUD, 152):
        if y + DS < 152:
            buf[4 * (y + DS):4 * (y + DS) + 4] = bytes((128, (4 - y) & 255, 128, (8 * R2BLANK + 4 - y) & 255))
        if y + DW < 152:
            buf[608 + 4 * (y + DW)] = 0; buf[608 + 4 * (y + DW) + 2] = 160


def kernel(buf, ya, count, k1, k2, b4):
    """Twin of poly.asm: per line, scroll entry (S1X = 128 - E2, k1, S2X = 128 - E1, k2) at
    4*(y+DS) and window entry (L, -, max(R - L, 0), -) at 608 + 4*(y+DW); then +slopes, k-1."""
    (xl, sl), (x1, s1), (x2, s2), (xr, sr) = b4
    o = 4 * (ya + DS)
    for _ in range(count):
        buf[o] = (128 - (x2 >> 8)) & 255; buf[o + 1] = k1
        buf[o + 2] = (128 - (x1 >> 8)) & 255; buf[o + 3] = k2
        L, R = xl >> 8, xr >> 8
        buf[o + 608 + 4 * (DW - DS)] = L
        buf[o + 608 + 4 * (DW - DS) + 2] = R - L if R >= L else 0
        xl = (xl + sl) & 0xFFFF; x1 = (x1 + s1) & 0xFFFF; x2 = (x2 + s2) & 0xFFFF; xr = (xr + sr) & 0xFFFF
        k1 = (k1 - 1) & 255; k2 = (k2 - 1) & 255
        o += 4



def write_header():
    out = ['/* generated by convert.py - do not edit */']
    def arr(name, typ, vals, per=16):
        out.append(f'const {typ} {name}[{len(vals)}] = {{')
        for i in range(0, len(vals), per):
            out.append('  ' + ','.join(str(v) for v in vals[i:i + per]) + ',')
        out.append('};')
    arr('SIN', 'short', SIN)
    arr('RECIP', 'short', RECIP)
    arr('INV', 'short', INV)
    arr('PATHX', 'unsigned char', PATHX)
    arr('PATHY', 'unsigned char', PATHY)
    for nm, V, Fc in (('CUBE', CUBE_V, CUBE_F), ('PYR', PYR_V, PYR_F)):
        arr(nm + '_V', 'signed char', [c for v in V for c in v])
        arr(nm + '_F', 'unsigned char', [i for f, _ in Fc for i in f])
        arr(nm + '_C', 'unsigned char', [c for _, col in Fc for c in col])
    for nm, k in (('CUBE', 0), ('PYR', 1)):
        arr(nm + '_N', 'signed char', [c for n in NORM[k] for c in n])
    out += [f'#define HUD {HUD}', f'#define DCAM {D}', f'#define NSLOT {NSLOT}', f'#define R2BLANK {R2BLANK}',
            f'#define DS {DS}', f'#define DW {DW}', f'#define LIX {LI[0]}', f'#define LIY {LI[1]}', f'#define LIZ {LI[2]}']
    (HERE / 'src/tables.h').write_text('\n'.join(out) + '\n', encoding='ascii', newline='\r\n')


if __name__ == '__main__':
    write_header()
    worst = 0; wmax = 0
    for m in (0, 1):
        for f in range(0, 1024):
            _, _, _, info = compute(m, f)
            V = MODELS[m][0]
            assert all(ZMIN <= rot(v, *angles(m, f))[2] + D <= ZMAX for v in V), ('depth', m, f)
            worst = max(worst, info['over']); wmax = max(wmax, info['width'])
            assert all(0 <= x < 160 for x in info['sx']) and all(0 <= y < 136 for y in info['sy']), (m, f)
    print('tables.h written ; lines with >3 faces:', worst, '; max width', wmax)
    assert worst == 0 and wmax <= 128
