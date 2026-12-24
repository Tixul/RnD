"""TERRAIN_DESTRUCTIBLE: generates the terrain (1024 x 152 px), the background (mountains and clouds, 256 px that wrap), the
sprites and the radius table -> src/terrain.h; build/terrain_idx.npy (index 0..3 of every pixel), build/terrain_pal.npy
(palette of every cell), build/monde.png (the whole terrain). Colour 0 of the terrain is TRANSPARENT: a hole shows
the background. Index 1 of every palette is the darkest: it is the burnt rim of a crater.
    python -B terrain.py"""
import math
from pathlib import Path
import numpy as np
from PIL import Image
H = Path(__file__).resolve().parent
W, HT = 1024, 152; TW, TH = W // 8, HT // 8
RN = 25                                            # radii 0..24 in the ISQ table
rng = np.random.default_rng(7)

def lisse(a, n):
    for _ in range(n): a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a

# ---- the terrain in colours (0..15 per channel), alpha = material
x = np.arange(W); ph = rng.random(4) * 2 * math.pi
surf = (74 + 20 * np.sin(2 * math.pi * x / 340 + ph[0]) + 9 * np.sin(2 * math.pi * x / 113 + ph[1]) + 3 * np.sin(2 * math.pi * x / 37 + ph[2])).astype(int)
roche = (116 + 7 * np.sin(2 * math.pi * x / 190 + ph[3])).astype(int)
y = np.arange(HT)[:, None]
grotte = lisse(rng.random((HT, W)), 40); grotte = (grotte - grotte.mean()) / grotte.std()
air = (y < surf[None, :]) | ((grotte > 1.6) & (y > surf[None, :] + 14) & (y < 138))
mat = np.where(air, 0, np.where(y < surf[None, :] + 4, 1, np.where(y < roche[None, :], 2, 3)))
mat[HT - 8:, :] = 3                                 # the last row: rock (indestructible)
brin = rng.random(W) < .45; mat[np.clip(surf - 1, 0, HT - 1)[brin], x[brin]] = 1     # blades of grass
grain = rng.random((HT, W))
C = {'gs': (2, 5, 1), 'g': (4, 11, 2), 'gc': (9, 14, 4), 'ts': (5, 3, 1), 't': (9, 6, 3), 'tc': (12, 9, 5),
     'rs': (4, 4, 5), 'r': (8, 8, 9), 'rc': (12, 12, 12)}
img = np.zeros((HT, W, 3), int)
bord = (mat > 0) & (np.roll(mat == 0, 1, 0) | np.roll(mat == 0, -1, 0) | np.roll(mat == 0, 1, 1) | np.roll(mat == 0, -1, 1))
for k, (s, m_, c) in {1: ('gs', 'g', 'gc'), 2: ('ts', 't', 'tc'), 3: ('rs', 'r', 'rc')}.items():
    z = mat == k
    if k == 1: t = np.where(y == surf[None, :] - 1, 'c', np.where(grain < .25, 's', np.where(grain > .8, 'c', 'm')))
    elif k == 2: t = np.where(grain < .12, 's', np.where(grain > .9, 'c', 'm'))
    else:
        band = np.sin(y * .55 + lisse(rng.random((HT, W)), 6) * 9)
        t = np.where(band > .55, 'c', np.where(band < -.6, 's', 'm'))
    for code, nom in (('s', s), ('m', m_), ('c', c)): img[z & (t == code)] = C[nom]
img[bord & (mat >= 2)] = C['ts']                      # the rim of the caves: dark
# palettes: index 1 = the darkest (burnt rim)
PALS = [[C['gs'], C['g'], C['gc']], [C['ts'], C['g'], C['t']], [C['ts'], C['t'], C['tc']], [C['rs'], C['t'], C['r']],
        [C['rs'], C['r'], C['rc']], [C['ts'], C['gc'], C['g']]]
P = np.array(PALS, int)
idx = np.zeros((HT, W), np.uint8); tpal = np.zeros((TH, TW), np.uint8)
for cy in range(TH):
    for cx in range(TW):
        b = img[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]; plein = mat[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8] > 0
        if not plein.any(): continue
        d = ((b[None, :, :, None, :] - P[:, None, None, :, :]) ** 2).sum(-1)       # palette, y, x, colour
        e = (d.min(-1) * plein[None]).sum((1, 2)); p = int(e.argmin()); tpal[cy, cx] = p
        idx[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8] = np.where(plein, d[p].argmin(-1) + 1, 0)
def mots(t):                                       # one 8 x 8 tile of indices -> 8 words (pixel 0 = bits 15..14)
    return [sum(int(t[r, c]) << (14 - 2 * c) for c in range(8)) for r in range(8)]
seen, tl, carte = {}, [], np.zeros((TH, TW), np.int64)
for cy in range(TH):
    for cx in range(TW):
        k = idx[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8].tobytes()
        if k not in seen: seen[k] = len(seen); tl += mots(idx[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8])
        carte[cy, cx] = seen[k]
print('terrain : tuiles', len(seen), 'cases pleines', int((tpal >= 0).sum()))
# ---- the background (plane 1): mountains (period 64 px) and clouds (period 128 px), 256 x 152
fx = np.arange(256); m = (88 + 9 * np.sin(2 * math.pi * fx / 64) + 5 * np.sin(2 * math.pi * fx / 32 + 1)).astype(int)
fy = np.arange(HT)[:, None]; fond = np.zeros((HT, 256), np.uint8); fpal = np.zeros((TH, 32), np.uint8)
mont = fy >= m[None, :]; fond[mont] = 2; fond[mont & (fy < m[None, :] + 3) & (m[None, :] < 86)] = 3        # snow on the peaks
fond[mont & (fy > m[None, :] + 14)] = 1                      # the foot of the mountains, darker
for cx0, cy0, rx, ry in ((20, 22, 18, 6), (84, 36, 14, 5)):
    for d in (0, 128):
        e = ((fx[None, :] - cx0 - d) / rx) ** 2 + ((fy - cy0) / ry) ** 2 < 1
        fond[e] = np.where(fy[:, 0:1].repeat(256, 1)[e] > cy0 + 1, 2, 3); fpal[(np.argwhere(e)[:, 0] // 8), (np.argwhere(e)[:, 1] // 8)] = 1
BGP = [[(3, 5, 9), (6, 8, 11), (13, 14, 15)], [(9, 11, 14), (12, 13, 15), (15, 15, 15)]]
bseen, btl, bmap = {}, [], np.zeros((TH, 32), np.int64)
for cy in range(TH):
    for cx in range(32):
        t = fond[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]
        if not t.any(): bmap[cy, cx] = -1; continue
        k = t.tobytes()
        if k not in bseen: bseen[k] = len(bseen); btl += mots(t)
        bmap[cy, cx] = bseen[k]
print('fond : tuiles', len(bseen))
# ---- sprites (8 x 8): sight, bomb, ball, 3 blasts 16 x 16 (4 tiles each)
def spr(lignes): return np.array([[int(c) for c in l] for l in lignes], np.uint8)
VISEUR = spr(['00011000', '00011000', '00000000', '11000011', '11000011', '00000000', '00011000', '00011000'])
BOMBE = spr(['00033000', '00330000', '01111110', '11122111', '11112111', '11111111', '01111110', '00111100'])
BILLE = spr(['00111100', '01333310', '13322331', '13222231', '12222221', '12222221', '01222210', '00111100'])
ecl = []
for f, (r0, r1) in enumerate(((3, 6), (5, 8), (6, 8))):
    yy, xx = np.mgrid[0:16, 0:16]; d = np.hypot(xx - 7.5, yy - 7.5); a = np.arctan2(yy - 7.5, xx - 7.5)
    rr = r1 + (np.sin(a * 7 + f) * 1.2 if f < 2 else 0)
    t = np.where(d < r0, 3, np.where(d < rr - 1, 2, np.where(d < rr, 1, 0))).astype(np.uint8)
    if f == 2: t = np.where((d < rr) & (d > r0) & (np.sin(a * 9) > 0), 1, 0).astype(np.uint8)
    ecl.append(t)
stl = mots(VISEUR) + mots(BOMBE) + mots(BILLE)
for t in ecl:
    for q in ((0, 0), (0, 8), (8, 0), (8, 8)): stl += mots(t[q[0]:q[0] + 8, q[1]:q[1] + 8])
SPAL = [[(15, 15, 15), (15, 4, 2), (0, 0, 0)], [(2, 2, 3), (6, 6, 7), (15, 12, 2)], [(2, 2, 6), (4, 8, 15), (12, 14, 15)], [(10, 2, 0), (15, 10, 0), (15, 15, 10)]]
ISQ = np.full((RN, RN), 255, np.uint8)
for R in range(RN):
    for d in range(R + 1): ISQ[R, d] = int(math.isqrt(R * R - d * d))
# ---- outputs
w = lambda c: (c[2] << 8) | (c[1] << 4) | c[0]
pw = lambda L: ','.join('0x%03X' % v for p in L for v in [0] + [w(c) for c in p])
arr = lambda n, t, v: 'static const %s __far %s[%d] = {\n%s};\n' % (t, n, len(v), ',\n'.join(','.join(str(int(a)) for a in list(v)[i:i + 24]) for i in range(0, len(v), 24)))   # short lines (THC1: Too large string)
txt = ('/* terrain.py - do not edit. TERRAIN_DESTRUCTIBLE: %d x %d px, %d x %d cells */\n#define TW %d\n#define TH %d\n#define NTT %d\n#define NBT %d\n#define RN %d\n'
       % (W, HT, TW, TH, TW, TH, len(seen), len(bseen), RN) +
       arr('TTILES', 'u16', tl) + arr('CARTE', 'u16', carte.ravel()) + arr('TPAL', 'u8', tpal.ravel()) +
       'static const u16 __far PAL2[%d] = {%s};\n' % (len(PALS) * 4, pw(PALS)) +
       arr('BTILES', 'u16', btl) + arr('BMAP', 'u16', [0xFFFF if v < 0 else v | (int(fpal.ravel()[i]) << 9) for i, v in enumerate(bmap.ravel())]) +
       'static const u16 __far PAL1[8] = {%s};\n' % pw(BGP) + arr('STILES', 'u16', stl) + 'static const u16 __far SPAL[16] = {%s};\n' % pw(SPAL) +
       arr('ISQ', 'u8', ISQ.ravel()) + arr('EXP', 'u16', [sum(3 << (14 - 2 * i) for i in range(8) if v & (0x80 >> i)) for v in range(256)]) +   # 8 pixels -> mask of 2 bits per pixel
 '#define CIEL 0x%03X\n' % w((10, 13, 15)))
(H / 'src/terrain.h').write_text(txt, encoding='ascii')
np.save(H / 'build/terrain_idx.npy', idx); np.save(H / 'build/terrain_pal.npy', tpal); np.save(H / 'build/terrain_carte.npy', carte)
np.save(H / 'build/terrain_tiles.npy', np.array(tl, np.uint16).reshape(-1, 8))
# image of the world
def rgb(c): return np.array(c) * 17
vue = np.zeros((HT, W, 3), np.uint8); vue[:] = rgb((10, 13, 15))
for cy in range(HT):
    pass
for cy in range(TH):
    for cx in range(TW):
        t = idx[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8]; p = PALS[tpal[cy, cx]]
        for k in (1, 2, 3): vue[cy * 8:cy * 8 + 8, cx * 8:cx * 8 + 8][t == k] = rgb(p[k - 1])
Image.fromarray(vue).save(H / 'build/monde.png'); print('ok', len(txt) // 1024, 'Kio de C')
