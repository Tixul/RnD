"""VOXEL_MONDES - tables + exact Python twin of the voxel terrain renderer (src/vox.asm).

World: 256 x 256 torus. HEIGHT 0..127, shade = one byte of 4 pixels (2 bpp) ready to be stored.
View: 40 columns of 4 px, H = 88 lines. Per column a ray walks away from the camera (steps of 1,
then 2, then 4 texels); PROJ[(h - cam + 128) << 8 | step] = line reached, counted from the bottom.
A step that rises above the lines already drawn fills the gap with its shade. No multiplication.
"""
import os, math, struct
from pathlib import Path
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dents as mondes, vesper  # noqa: E402
MONDES = (mondes, vesper)
BASE = 0x2F0000                              # programme `vol`, voir socle/outils/plan.py
ADR = dict(PROJ=BASE + 0x10000, WORLD0=BASE + 0x20000, WEDGE=BASE + 0x80000, ROWS_ROM=BASE + 0x80800, LIGHT=BASE + 0x81000, FRAMES=BASE + 0x88000, BOSSF=BASE + 0x8C000, PCM=BASE + 0x90000)
HERE = Path(__file__).resolve().parent
H, COLS = 88, 40
HOR = 58                     # horizon, lines from the bottom of the view
TOPL = 32                    # screen line of the first line of the view
FOCAL, HSCALE = 128, 4       # px ; height units per texel
Z0 = 8
SEGS = [(5, 4), (2, 8), (2, 8), (2, 8)]  # (samples, texels per sample)
FARZ = 32                                   # from this distance on: the hazy shades, and
RISE = (3, 3)                               # smallest rise drawn, in lines: near, far
NZ = sum(n for n, _ in SEGS)
Zs = []
_z = Z0
for _n, _s in SEGS:
    for _ in range(_n):
        _z += _s; Zs.append(_z)
WATER = 22
KER, ROWS, OUT, LINE, STR = 0x51F0, 0x4400, 9, 13, 14
REC = 0x6A00       # RAM: kernel ; 97 rows of 64 bytes ; entry address in a row


def tables():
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
    page = np.zeros((256, 256), np.uint8); adr = ROWS + STR * proj[:, :NZ].astype(np.uint16)
    page[:, 0:2 * NZ:2] = adr & 255; page[:, 1:2 * NZ:2] = adr >> 8
    # rows[t][k] = highest h - cam + 128 whose line is <= t at sample k (proj grows with h)
    rows = np.zeros((H + 1, STR), np.uint8); assert NZ <= OUT + 2 and OUT + len(SEGS) <= LINE; rows[:, LINE] = range(H + 1)
    for t in range(H + 1):
        for k in range(NZ):
            t2 = t + RISE[Zs[k] >= FARZ] - 1; n = int((proj[:, k] <= t2).sum()); assert (proj[:n, k] <= t2).all(); rows[t, k] = max(n - 1, 0)   # value 0 never occurs (cam <= 149, h >= 22)
    # rows[t][OUT + s] = lowest threshold left when segment s starts: nothing on the map above it?
    k0 = 0
    for s, (n, _) in enumerate(SEGS):
        if s >= 2: rows[:, OUT + s] = rows[:, k0:NZ].min(1)
        k0 += n
    page[:, 96:256] = np.frombuffer(rays.astype('<u4').tobytes(), np.uint8).reshape(256, 160)
    return dict(proj=proj, rays=rays, page=page, rows=rows)


T = tables()
RMAX = 14
TOWN = 0


BIND = (16, 4)                               # two edges of neighbour columns are one line if at most that far apart: land, towns
TONE = (0, 0x55, 0xAA, 0xFF)


def wedge_table():
    """[falling << 10 | lines << 5 | line]: the 4 pixels of a slanted edge that are UNDER it (line 0 = the lowest)."""
    out = bytearray(2048)
    for f in (0, 1):
        for d in range(1, 32):
            for j in range(1, d + 1):
                m = sum(3 << (6 - 2 * x) for x in range(4) if j <= d * ((3.5 - x) if f else (x + .5)) / 4)
                out[f << 10 | d << 5 | j - 1] = m
    return bytes(out)


WEDGE = wedge_table()


def bind(a, b):
    """The edges [y, tone, left, right] of two neighbour columns: the same edge (same tones under and over it) meets halfway.
    The skyline always meets the skyline. A patch the neighbour does not have (two edges in a row left alone, same shade under and over) ends in a point."""
    i = j = 0; ta = [e[1] for e in a] + [0]; tb = [e[1] for e in b] + [0]; near = BIND[TOWN]; la = lb = -1
    while i < len(a) or j < len(b):
        ya = a[i][0] if i < len(a) else 255; yb = b[j][0] if j < len(b) else 255
        if ya < 255 and yb < 255 and (ta[i] == tb[j] and ta[i + 1] == tb[j + 1] or i == len(a) - 1 and j == len(b) - 1) and abs(ya - yb) <= near:
            a[i][3] = b[j][2] = (ya + yb) >> 1; i += 1; j += 1; la = lb = -1; continue
        if j == len(b) or i < len(a) - 1 and (j == len(b) - 1 or ya <= yb) or i == len(a) - 1 and j == len(b) - 1:
            if la == i - 1 >= 0 and ta[i - 1] == ta[i + 1] and ya - a[i - 1][0] <= near: a[i - 1][3] = a[i][3] = (ya + a[i - 1][0]) >> 1; la = -1
            else: la = i
            i += 1
        else:
            if lb == j - 1 >= 0 and tb[j - 1] == tb[j + 1] and yb - b[j - 1][0] <= near: b[j - 1][2] = b[j][2] = (yb + b[j - 1][0]) >> 1; lb = -1
            else: lb = j
            j += 1


PAIR, POST = 10, 76                           # lines: two columns at short range ; all that follows the kernel's columns


def render(u, v, ang, cam, nseg=len(SEGS), stop=COLS):
    """stop = column from which the kernel, short of time, dropped one more segment (2 at least). nseg = segments walked (the view distance
    adapts to the load). Every column is a LIST of edges (height, shade under it) ; equal shades are one ; then the edges of
    neighbour columns are joined by slopes. Tile bytes of the 220 tiles, column-major (11 tiles per tile column) + tops."""
    out = bytearray(COLS // 2 * H * 2)
    hm, proj = T['hm'], T['proj']
    tops = np.zeros((COLS, NZ + 1), int)      # [column][samples walked] = lines covered
    lists = []
    for c in range(COLS):
        d = int(T['rays'][ang & 255, c]); p = ((v << 16) + u + (d << 3)) & 0xFFFFFFFF
        top = 0; k = 0; li = []
        for s, (n, st) in enumerate(SEGS[:nseg if c < stop else max(nseg - 1, 2)]):
            inc = (d * st) & 0xFFFFFFFF
            for _ in range(n):
                p = (p + inc) & 0xFFFFFFFF
                uu, vv = (p >> 8) & 255, p >> 24
                y = int(proj[int(hm[vv, uu]) - cam + 128, k]); far = Zs[k] >= FARZ; k += 1
                if y >= top + RISE[far]:
                    b = int((T['far'] if far else T['near'])[vv, uu])
                    if li and li[-1][1] == b: li[-1] = [y, b, y, y]
                    else: li.append([y, b, y, y])
                    top = y
                tops[c, k] = top
        tops[c, k:] = top; tops[c, :SEGS[0][0]] = 0; lists.append(li)      # (segment 0 never hides an object)
    for a, b in zip(lists, lists[1:]): bind(a, b)
    for c, li in enumerate(lists):
        base = (c >> 1) * 2 * H + (0 if c & 1 else 1); prev = 0
        for i, (y, t, l, r) in enumerate(li):
            lo, hi = min(l, r), max(l, r); over = li[i + 1][1] if i + 1 < len(li) else 0
            for q in range(prev, lo): out[base + 2 * (H - 1 - q)] = t
            prev = max(prev, lo)
            for q in range(prev, hi): m = WEDGE[(l > r) << 10 | hi - lo << 5 | q - lo]; out[base + 2 * (H - 1 - q)] = t & m | over & ~m
            prev = max(prev, hi)
    return bytes(out), tops


# --- the sprites cut out by the landscape -------------------------------------------------------
KINDS = ('face', 'biais', 'tranche', 'face_eclat', 'biais_eclat', 'tranche_eclat', 'boum1', 'boum2', 'balise', 'memoire')
SIZES = list(range(4, 17))                  # apparent size, px
Z8MIN, Z8MAX = 72, 1120                     # distances in 1/8 texel
INV = [0] * Z8MIN + [round(131072 / z) for z in range(Z8MIN, Z8MAX + 1)]
SIZE_OF = [min(12, max(0, round(3500 / (z * 8 + 4)) - 4)) for z in range(Z8MAX // 8 + 1)]
KOF = [sum(z < t for z in Zs) for t in range(Z8MAX // 8 + 2)]     # samples nearer than t texels


def craft(world, bank, x, y):
    """The enemy of each world, seen from behind: colour 0..3 at (x, y) in -1..1."""
    if bank: x, y = x * .85 + y * .53, -x * .53 + y * .85
    a = abs(x); e = lambda cx, cy, rx, ry: math.hypot((x - cx) / rx, (y - cy) / ry) < 1
    if world == 1:                                                      # saucer: dome, rim, lights
        if e(0, -.18, .40, .42) and y < .05: return 3 if x < -.05 and y < -.2 else 2
        if e(0, .10, .98, .27): return 3 if y > .1 and int((x + 2) * 4) % 2 else 1 if y > .16 else 2
        return 0
    if world == 2:                                                      # winged beast
        if e(0, .02, .22, .42): return 3 if a > .06 and -.26 < y < -.12 else 2
        w = -.55 + 1.5 * abs(a - .55); lo = .30 - .55 * a + .16 * abs(math.sin(a * 9))
        return (1 if y > lo - .16 else 2) if a < .98 and w * .5 - .12 < y < lo else 0
    if world == 3:                                                      # hover car: cabin, body, two jets
        if a < .42 and -.46 < y < -.08: return 1 if a < .32 and y > -.38 else 2
        if a < .78 and -.10 < y < .26: return 3 if .5 < a and -.02 < y < .14 else 2
        return 3 if e(math.copysign(.62, x), .42, .2, .16) else 1 if a < .9 and .2 < y < .36 else 0
    return shape(bank, x * .85 + -y * .53 if bank else x, x * .53 + y * .85 if bank else y)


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
    if kind == 5:                                                       # the capsule: a ring, a cross in it
        if (abs(x) < .16 and abs(y) < .5) or (abs(y) < .16 and abs(x) < .5): return 3
        return 0 if r > .95 else 1 if r > .82 else 2 if r > .62 else 1
    r *= 2.2; return 3 if r < .45 else 2 if r < .75 else 1 if r < 1 else 0


def boss(world, pose, x, y):
    """The boss of each world, 48 x 16 px: colour at x in -3..3, y in -1..1. Two poses."""
    a = abs(x); e = lambda cx, cy, rx, ry: math.hypot((a - cx) / rx, (y - cy) / ry) < 1
    if world == 0:                                                      # flying fortress: hull, long wing, 4 engines, twin fins
        if e(0, -.22, .30, .34): return 3 if y < -.3 else 1
        if e(.95, .22, .24, .34) or e(1.85, .16, .21, .30): return 3 if y > .12 and (pose or y > .3) else 1
        if e(0, .10, .62, .72): return 1 if y > .45 else 3 if a > .3 and y < -.25 else 2
        if a < 2.95 and abs(y - .10 + a * .10) < .30 - a * .055: return 3 if a > 2.6 else 2 if y < .08 - a * .10 else 1
        return 2 if abs(a - 1.35) < .11 and -.9 < y < 0 else 0
    if world == 1:                                                      # mother ship: dome, wide rim, running lights, three jets
        if e(0, -.38, .85, .55) and y < -.12: return 3 if x < -.25 and y < -.5 else 2 if y > -.72 else 1
        if e(0, .08, 2.95, .40): return (3 if int(a * 2.6 + pose) % 2 else 1) if .02 < y < .22 else 2 if y < .02 else 1
        return 3 if (e(0, .55, .30, .3 + .12 * pose) or e(1.35, .48, .24, .26 + .12 * pose)) else 0
    if world == 2:                                                      # dragon: horned head, body, beating wings
        if e(0, -.30, .30, .34): return 3 if a > .08 and abs(y + .32) < .12 else 2
        if abs(a - .34 - (-.55 - y) * .5) < .09 and -.95 < y < -.45: return 3
        if e(0, .32, .42, .62): return 3 if a < .16 and int(y * 7 + 9) % 2 else 2
        up = (-.55 if pose else .10); w = up * math.sin(min(a, 2.9) * 1.05); lo = w + .42 - .10 * a + .13 * abs(math.sin(a * 5.2))
        return (2 if y < w - .10 else 1) if a < 2.95 and w - .22 < y < lo else 0
    if .9 < a and e(1.95, -.62, .98 if pose else .80, .13): return 3    # gunship: two rotors, a slab of a hull, rockets
    if abs(a - 1.95) < .10 and -.55 < y < .1: return 1
    if a < .55 and -.60 < y < -.05: return 1 if a < .42 and y > -.45 else 2
    if a < 1.0 and -.12 < y < .55: return 3 if .18 < y < .32 and int(a * 7) % 2 else 2
    if a < 2.3 and .0 < y < .26: return 2 if y < .13 else 1
    return (3 if y > .5 else 1) if e(1.55, .42, .30, .24) or e(2.15, .40, .16, .20) else 0


def boss_rows(world, pose, size):
    """48 x 16 pixels, centred ; size = height, 3 x size wide, the outline dark."""
    out = np.zeros((16, 48), np.uint8); oy, ox = (16 - size) // 2, (48 - 3 * size) // 2
    for y in range(size):
        for x in range(3 * size):
            c = [boss(world, pose, (x + i) / size * 2 - 3, (y + j) / size * 2 - 1) for i in (.25, .75) for j in (.25, .75)]; nz = [v for v in c if v]
            if len(nz) >= 2: out[oy + y, ox + x] = max(set(nz), key=nz.count)
    return out


def dessins(nom, n, f='veilleurs.h'):
    """[pose][taille 16, 12, 8, 5] : 16 x 16 pixels, dessins de l'artiste (art/veilleurs.h)."""
    import re
    x = re.search(nom + r'\[\d+\] = \{(.*?)\};', (HERE / 'art' / f).read_text(encoding='utf-8'), re.S)[1]
    v = np.array([int(q, 0) for q in x.split(',') if q.strip()]).reshape(n, 4, 4, 8); px = np.array([(v >> 14 - 2 * c) & 3 for c in range(8)]).transpose(1, 2, 3, 4, 0)
    return np.concatenate([np.concatenate([px[:, :, 0], px[:, :, 1]], -1), np.concatenate([px[:, :, 2], px[:, :, 3]], -1)], 2).astype(np.uint8)


MIROIRS = np.concatenate([dessins('MIROIR_TUILES', 6), dessins('BALISE_TUILES', 1), dessins('MEMOIRE_TUILES', 1, 'veilleurs2.h')])


def frame_rows(world, kind, size):
    if kind in (6, 7): return frame_calcule(world, kind - 4, size)
    return MIROIRS[kind if kind < 6 else kind - 2, 0 if size > 14 else 1 if size > 10 else 2 if size > 6 else 3]


def frame_calcule(world, kind, size):
    """16 x 16 pixels, the picture centred."""
    out = np.zeros((16, 16), np.uint8); o = (16 - size) // 2
    for y in range(size):
        for x in range(size):
            c = [(craft(world, kind, *p) if kind < 2 else shape(kind, *p)) for p in ((((x + sx) / size) * 2 - 1, ((y + sy) / size) * 2 - 1) for sx in (.25, .75) for sy in (.25, .75))]
            nz = [v for v in c if v]
            if len(nz) >= 2: out[o + y, o + x] = max(set(nz), key=nz.count)
    return out


FAIRE = (*mondes.WORLDS, vesper.monde)
NW = len(FAIRE)
BOSSES = np.array([[[boss_rows(w, p, s) for s in SIZES] for p in range(2)] for w in range(NW)])     # [world][pose][size]
ALLFRAMES = [np.array([[frame_rows(w, k, s) for s in SIZES] for k in range(len(KINDS))]) for w in range(NW)]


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


def cut(kind, z8, sx, sy, size, tops, nseg, piece=0, world=0):
    """The picture of an object, minus the pixels behind the land nearer than it. Kinds 6, 7: a third of the boss."""
    px = (FRAMES[kind, size] if kind < 9 else BOSSES[world, kind - 9, size][:, 16 * piece:16 * piece + 16]).copy()
    n = min(KOF[z8 >> 3], sum(m for m, _ in SEGS[:nseg])); at = [sum(m for m, _ in SEGS[:i]) for i in range(len(SEGS))]
    if kind > 8: n = max(a for a in at if a <= n)               # the boss: the recorded tops only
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


BDLINES = 112                               # the backdrop stream stops there (plane 2 changes hands)


PHASES = 8


def backdrop(phase=0):
    """Sky, then sea with glints: lighter lines, closer together far away, coming towards us."""
    b = smooth(SKY, range(HZ))
    for y in range(HZ, BDLINES - 1):
        w = 1.7 * math.sin(2 * math.pi * (260 / (y - HZ + 5) + phase / PHASES)) ** 3 * min(1, (y - HZ) / 8)
        c = [min(15, max(0, math.floor(v + max(0, w) * k + .5))) for v, k in zip(ramp(SEA, y), GLINT)]
        b.append(c[0] | c[1] << 4 | c[2] << 8)
    return b + [smooth(SEA, [BDLINES])[0]] * (152 - len(b))


def pal_lines():
    """Colours 1 and 2 of every screen line (the shadows fade into the haze) ; colour 3 = LIT, fixed."""
    return list(zip(smooth(DARK, range(152)), smooth(MID, range(152))))


# --- plane 2: a far range on the horizon and clouds, 256 px around, turning with the heading -----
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


WORLDS = [f() for f in FAIRE]

LIGHTS = WORLDS     # 0..7: 4 reliefs in 2 lights


def use(k):
    """The world (0..7) shown by render, backdrop, pal_lines, far_plane."""
    globals().update({n: v for n, v in LIGHTS[k].items() if n.isupper()}); globals()['FRAMES'] = ALLFRAMES[k % NW]; T.update({n: LIGHTS[k][n] for n in ('hm', 'near', 'far')})


def far_plane():
    """The far range and, over water, its reflection: rows 4..7 upside down in rows 8..11, colours 4..6."""
    p = np.zeros((112, 256), np.uint8); p[:64] = FP
    if WATERY: m = FP[32:64][::-1]; p[64:96] = np.where(m, m + 3, 0)
    return p


def mirror_colours():
    """HAZY half drowned in the sea."""
    s = ramp(SEA, 82); return [sum(min(15, int((c >> 4 * i & 15) * .42 + s[i] * .58 + .5)) << 4 * i for i in range(3)) for c in HAZY]


use(0)


def picture(tiles, ang=0, phase=0):
    bd = backdrop(phase); fp = far_plane(); img = np.zeros((152, 160, 3), np.uint8)
    pls = pal_lines()
    rgb = lambda w: [(w & 15) * 17, (w >> 4 & 15) * 17, (w >> 8 & 15) * 17]
    for y in range(152):
        img[y, :] = rgb(bd[y])
    hz = [*HAZY, *mirror_colours()]
    for y in range(112):
        for x in range(160):
            c = fp[y, (x + ang * 3) & 255]
            if c: img[y, x] = rgb(hz[c - 1])
    for y in range(H):
        for tc in range(20):
            o = tc * 2 * H + 2 * y; w = tiles[o] | tiles[o + 1] << 8
            for x in range(8):
                p = w >> (14 - 2 * x) & 3
                if p: img[TOPL + y, tc * 8 + x] = rgb((*pls[TOPL + y], LIT)[p - 1])
    return img
