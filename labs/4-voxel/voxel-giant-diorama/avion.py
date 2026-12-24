# -*- coding: utf-8 -*-
"""VOXEL AVION: the player's seaplane (from an AI concept picture, not included), redrawn to the pixel from a 3D MODEL
rendered with the projection of the scenery (ground seen at 0.42: line = y * 0.42 - z), 16 headings x 2 propeller frames.
One cell = 24 x 24 (3 x 3 tiles), the plane centred at (12, 12), scale 0.92. Three layers of 3 colours (stacked sprites):
  A: outline, yellow in shade, yellow        B: dark blue, blue, yellow glint        C: canopy, propeller, white
Output: build/perso.bin: 96 frames of 640 bytes, frame = (heading * 3 + bank) * 2 + propeller; one frame = layers A, B, C
  and U (union, for the silhouette) of 9 tiles each (576 bytes), then the 4 u16 masks of the non-empty tiles."""
import math
from pathlib import Path
import numpy as np
from PIL import Image
ICI = Path(__file__).resolve().parent
AV = 1024 / 3012                         # v9: the slope of the scenery camera (monde.py, 0.34; before 0.42)
S = 4                                   # sub-pixels per pixel for the model
# materials: 1 yellow, 2 blue, 3 canopy, 4 propeller
def maquette(helice):
    n = 30 * S; ax = (np.arange(-n, n) + .5) / S
    x, y, z = np.meshgrid(ax, ax, ax, indexing='ij'); m = np.zeros(x.shape, np.uint8)
    ell = lambda cx, cy, cz, rx, ry, rz: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 + ((z - cz) / rz) ** 2 < 1
    box = lambda x0, x1, y0, y1, z0, z1: (x >= x0) & (x < x1) & (y >= y0) & (y < y1) & (z >= z0) & (z < z1)
    m[ell(0, 0, 0, 10.5, 2.6, 2.8)] = 1                                   # fuselage
    m[ell(-6, 0, .8, 5, 1.6, 2)] = 1                                       # tapered tail
    m[ell(8.6, 0, 0, 2.2, 2.7, 2.9) & (x > 7.6)] = 2                       # blue cowling
    m[ell(3.6, 0, 2.4, 3.0, 2.0, 1.8) & (x > 1.2)] = 3                                 # canopy
    m[box(0, 4.5, -11.5, 11.5, 2.6, 3.6)] = 1                              # high wing
    m[box(0, 4.5, -11.5, -9.5, 2.6, 3.6) | box(0, 4.5, 9.5, 11.5, 2.6, 3.6)] = 2   # blue wing tips
    m[box(-10.5, -7.5, -5, 5, .2, 1.1)] = 1                                # tailplane
    m[box(-10.8, -7.5, -.6, .6, .5, 6.5) & (z - .5 < (x + 10.8) * 2.2)] = 1   # fin
    m[box(-10.8, -8.5, -.6, .6, 4.5, 6.5)] = 2                             # blue top of the fin
    for s in (-4.2, 4.2):
        m[ell(1.5, s, -4.6, 7.5, 1.0, .9)] = 2                              # floats
        m[box(-1, -.2, s - .25, s + .25, -4, -1) | box(4, 4.8, s - .25, s + .25, -4, -1)] = 1   # struts
    if helice == 0: m[box(10.6, 11.4, -.5, .5, -4, 4)] = 4
    else: m[box(10.6, 11.4, -4, 4, -.5, .5)] = 4
    m[box(10.4, 11.6, -.7, .7, -.7, .7)] = 2                               # hub
    return ax, m

def normales(m):
    o = (m > 0).astype(np.float32); b = o.copy()
    for a in range(3):
        for k in (1, 2): b += np.roll(o, k, a) + np.roll(o, -k, a)
    g = np.stack(np.gradient(b), -1); g = -g / (np.linalg.norm(g, axis=-1, keepdims=True) + 1e-6); return g

def rendre(cap, helice, roulis=0, cache={}):
    if helice not in cache:
        ax, m = maquette(helice); nm = normales(m); i = np.nonzero(m)
        cache[helice] = (ax[i[0]], ax[i[1]], ax[i[2]], m[i], nm[i])
    x, y, z, mat, n = cache[helice]
    if roulis:                                                        # bank in a turn: around the axis of the fuselage
        r = roulis * math.radians(28); cr, sr = math.cos(r), math.sin(r)
        y, z = y * cr - z * sr, y * sr + z * cr; n = n.copy(); n[:, 1], n[:, 2] = n[:, 1] * cr - n[:, 2] * sr, n[:, 1] * sr + n[:, 2] * cr
    t = cap * 2 * math.pi / 16; c, s = math.cos(t), math.sin(t)          # heading 0 = east (right), clockwise on screen
    xr, yr = x * c - y * s, x * s + y * c
    nx, ny = n[:, 0] * c - n[:, 1] * s, n[:, 0] * s + n[:, 1] * c; nz = n[:, 2]
    L = np.array([-.55, -.45, .70]); L /= np.linalg.norm(L); lum = nx * L[0] + ny * L[1] + nz * L[2]
    E = .92                                                          # scale: the plane fits in 24 x 24 (3 x 3 tiles)
    px = np.floor(xr * E + 12).astype(int); py = np.floor((yr * AV - z) * E + 12).astype(int); prof = yr + AV * z
    W, H = 24, 24; zb = np.full((H, W), -1e9); im = np.zeros((H, W), int); li = np.zeros((H, W))
    ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
    for a, b, d, mm, l in zip(px[ok], py[ok], prof[ok], mat[ok], lum[ok]):
        if d > zb[b, a]: zb[b, a] = d; im[b, a] = mm; li[b, a] = l
    return im, li

def calques(im, li):
    """-> 3 layers of values 1..3; outline in A1 around the silhouette and between parts at distant depths"""
    H, W = im.shape; A = np.zeros((H, W), np.uint8); B = A.copy(); C = A.copy()
    for yy in range(H):
        for xx in range(W):
            mm = im[yy, xx]; l = li[yy, xx]
            if mm == 1:
                if l > .55: B[yy, xx] = 3
                elif l > -.25: A[yy, xx] = 3
                else: A[yy, xx] = 2
            elif mm == 2: B[yy, xx] = 2 if l > -.1 else 1
            elif mm == 3: C[yy, xx] = 3 if l > .6 else 1
            elif mm == 4: C[yy, xx] = 2
    o = im > 0
    bord = ~o & (np.roll(o, 1, 0) | np.roll(o, -1, 0) | np.roll(o, 1, 1) | np.roll(o, -1, 1))
    A[bord] = 1
    return [A, B, C]

PAL_A = (0x412, 0x07C, 0x2DF)     # night-blue outline, yellow in shade (orange), yellow        (BGR)
PAL_B = (0xA42, 0xE73, 0xAFF)     # dark blue, blue, pale yellow glint
PAL_C = (0xFDA, 0x999, 0xFFF)     # canopy, propeller, white

def image9(cs):
    import perso as P
    out = bytearray(); masks = []
    u = ((cs[0] > 0) | (cs[1] > 0) | (cs[2] > 0)).astype(np.uint8)
    for lay in list(cs) + [u]:
        m = 0
        for t in range(9):
            ty, tx = divmod(t, 3); a = lay[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            out += P.tuile(a)
            if a.any(): m |= 1 << t
        masks.append(m)
    for m in masks: out += bytes((m & 255, m >> 8))
    return out + bytes(640 - len(out))

def main():
    data = bytearray(); vue = Image.new('RGB', (16 * 26, 6 * 26), (90, 120, 60))
    rgb = lambda w: ((w & 15) * 17, (w >> 4 & 15) * 17, (w >> 8 & 15) * 17)
    for cap in range(16):
      for b, rl in enumerate((0, 1, -1)):                             # frame = (heading * 3 + bank) * 2 + propeller
        for h in range(2):
            cs = calques(*rendre(cap, h, rl)); data += image9(cs)
            for yy in range(24):
                for xx in range(24):
                    for lay, pal in zip(cs, (PAL_A, PAL_B, PAL_C)):
                        if lay[yy, xx]: vue.putpixel((cap * 26 + xx, (b * 2 + h) * 26 + yy), rgb(pal[lay[yy, xx] - 1])); break
    (ICI / 'build/perso.bin').write_bytes(data)
    vue.resize((vue.width * 3, vue.height * 3), Image.NEAREST).save(ICI / 'build/avion_16caps.png')
    print('perso.bin', len(data))

if __name__ == '__main__':
    main()
