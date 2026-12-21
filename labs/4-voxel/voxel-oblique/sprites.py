# -*- coding: utf-8 -*-
"""Helicopter, tank, explosions: small VOXEL models seen from the same angle as the world (screen y = y - z), 16 headings."""
import math, numpy as np
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
def splat(parts, a, size, zc, step=.45):
    """parts = [(x0,x1,y0,y1,z0,z1,layer,shade,shape)], front = -y. Returns layer x size x size indices 0..3."""
    buf = np.full((size, size), -1e9); lay = np.zeros((size, size), int); ton = np.zeros((size, size), int); ca, sa = math.cos(a), math.sin(a)
    for x0, x1, y0, y1, z0, z1, L, t, shape in parts:
        for x in np.arange(x0, x1 + .01, step):
            for y in np.arange(y0, y1 + .01, step):
                for z in np.arange(z0, z1 + .01, step):
                    if shape and not shape(x, y, z): continue
                    X, Y = x * ca - y * sa, x * sa + y * ca; px, py = int(math.floor(X + size / 2)), int(math.floor(size / 2 + Y - (z - zc)))
                    if 0 <= px < size and 0 <= py < size and Y + z > buf[py, px]:
                        buf[py, px] = Y + z; lay[py, px] = L; up = z > z1 - step * 1.2; ton[py, px] = t if t > 0 else (3 if up and X < 1.5 else 2 if up or X < -.5 else 1)
    return lay, ton, buf > -1e8
ell = lambda cx, cy, cz, a, b, c: (lambda x, y, z: ((x - cx) / a) ** 2 + ((y - cy) / b) ** 2 + ((z - cz) / c) ** 2 <= 1)
HELI = [(-4, 4, -8, 5, -1, 7, 1, 0, ell(0, -1.5, 3, 4, 6.4, 3.8)), (-3, 3, -9, -3, 2, 7, 2, 3, ell(0, -4.6, 3.8, 3.1, 3.6, 2.7)), (-1.1, 1.1, 3, 11, 2.4, 4.4, 1, 0, None), (-.5, .5, 9, 11.4, 4, 8, 1, 0, None),
        (-3.4, 3.4, 8.6, 10.4, 3.4, 4, 1, 0, None), (-4.6, -3.7, -5, 3, -2, -1.2, 2, 1, None), (3.7, 4.6, -5, 3, -2, -1.2, 2, 1, None)]
def rotor(ph, L=11.6):
    c, s = math.cos(ph), math.sin(ph)
    return [(-L, L, -L - 1, L - 1, 9, 9, 2, 2, lambda x, y, z: abs(x * c + (y + 1) * s) < .62 and x * x + (y + 1) ** 2 < L * L)]
TANK = [(-4.6, 4.6, -5.5, 5.5, 0, 2.4, 1, 1, lambda x, y, z: abs(x) > 2.8), (-3.6, 3.6, -5, 5, 2, 3.6, 1, 0, None), (-2.3, 2.3, -2, 3, 4, 6, 1, 0, None), (-.6, .6, -8, -2, 4.6, 5.6, 1, 0, None)]
def tiles(idx):
    o = bytearray(); h, w = idx.shape
    for r in range(0, h, 8):
        for c in range(0, w, 8):
            for y in range(8): v = sum(int(idx[r + y, c + x]) << (14 - 2 * x) for x in range(8)); o += bytes((v & 255, v >> 8))
    return bytes(o)
def boom(k):
    o = np.zeros((16, 16), int)
    for y in range(16):
        for x in range(16):
            a = math.atan2(y - 7.5, x - 7.5); r = math.hypot(x - 7.5, y - 7.5) / 8 * (1.12 + .22 * math.sin(a * 5 + k * 2))
            o[y, x] = (3 if r < .32 else 2 if r < .62 else 1 if r < .86 else 0) if k == 0 else (0 if r > .98 or r < .42 else 1 if r > .8 or r < .55 else 2)
    return o
def main():
    body, top, shad, show = [], [], [], []
    for d in range(16):
        a = d * 2 * math.pi / 16; lay, ton, m = splat(HELI, a, 24, 3); body.append(np.where(m & (lay == 1), ton, 0))
        for ph in (0, 1):
            l2, t2, m2 = splat(HELI + rotor(ph * math.pi / 2 + .4), a, 24, 3); top.append(np.where(m2 & (l2 == 2), t2, 0)); show.append((body[-1], top[-1]))
        flat = [(x0, x1, y0, y1, 0, 0, L, t, (lambda f, z: (lambda x, y, _: f(x, y, z)) if f else None)(f, (z0 + z1) / 2)) for x0, x1, y0, y1, z0, z1, L, t, f in HELI]
        flat = [p for p in flat]; _, _, ms = splat(flat, a, 24, 0); q = ms[0:24, 0:24]; q = q[4:20, 4:20] if False else q; yy, xx = np.mgrid[0:24, 0:24]; shad.append(np.where(q, 1, 0))
    tank = []
    for d in range(8): lay, ton, m = splat(TANK, d * math.pi / 4, 16, 3); tank.append(np.where(m, ton, 0))
    wreck = np.where(tank[1] > 0, np.minimum(tank[1], 2), 0); yy, xx = np.mgrid[0:16, 0:16]; wreck = np.where((xx * 3 + yy * 5) % 7 == 0, 0, wreck)
    arrow = np.array([[int(c) for c in r] for r in ('11111110', '13333310', '01333100', '01333100', '00131000', '00131000', '00010000', '00000000')])
    shot = np.array([[int(c) for c in r] for r in ('00000000', '00111000', '01232100', '01333100', '01232100', '00111000', '00000000', '00000000')])
    puff = np.array([[int(c) for c in r] for r in ('00000000', '00110000', '01221100', '12232210', '01222210', '00111100', '00000000', '00000000')])
    fixed = [wreck, boom(0), boom(1), arrow, shot, puff]
    out = ['/* sprites.py */']; arr = lambda n, b: out.append(f'static const u8 __far {n}[{len(b)}] = {{\n' + ',\n'.join(','.join(map(str, b[i:i + 32])) for i in range(0, len(b), 32)) + '};')
    arr('S_BODY', b''.join(map(tiles, body))); arr('S_TOP', b''.join(map(tiles, top))); arr('S_SHAD', b''.join(map(tiles, shad))); arr('S_TANK', b''.join(map(tiles, tank))); arr('S_FIX', b''.join(map(tiles, fixed)))
    (HERE / 'src/sprites.h').write_text('\n'.join(out) + '\n', encoding='ascii')
    A = np.array([(0, 0, 0), (5, 1, 2), (13, 3, 2), (15, 10, 5)]); B = np.array([(0, 0, 0), (1, 1, 2), (10, 10, 11), (11, 14, 15)]); T = np.array([(0, 0, 0), (3, 3, 3), (9, 8, 6), (14, 13, 10)])
    im = np.full((24 * 4, 16 * 24, 3), (5, 10, 3))
    for d in range(16):
        for ph in (0, 1): b, t = show[d * 2 + ph]; c = np.where((t > 0)[..., None], B[t], np.where((b > 0)[..., None], A[b], im[0, 0])); im[ph * 24:ph * 24 + 24, d * 24:d * 24 + 24] = c
        im[48:72, d * 24:d * 24 + 24] = np.where((shad[d] > 0)[..., None], (1, 4, 2), im[0, 0])
        if d < 8: im[74:90, d * 24:d * 24 + 16] = np.where((tank[d] > 0)[..., None], T[tank[d]], im[0, 0])
    Image.fromarray((im * 17).astype(np.uint8)).resize((16 * 24 * 3, 24 * 4 * 3), 0).save(HERE / 'build/sprites.png')
if __name__ == '__main__': main()
