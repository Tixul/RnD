"""Clouds of the SCR1 plane (in front of the scenery): a cloud and its dithered shadow on the ground, in 8x8 tiles.
The plane scrolls with the ground (the shadow stays put) and drifts with the wind. -> src/nuages.h (not run by build.ps1)
Colours: SCR1 palette 1 = cloud (highlight, soft shade, belly), 2 = shadow on the ground (the outline colour K)."""
from pathlib import Path
import numpy as np
from PIL import Image
ICI = Path(__file__).resolve().parents[1]
DX, DY = 16, 40                     # the shadow: under the cloud (sun at the top left, cloud high up)

def forme(w, h, bosses):
    y, x = np.mgrid[0:h, 0:w] + .5; m = np.zeros((h, w), bool)
    for cx, cy, r, e in bosses: m |= ((x - cx) / r) ** 2 + ((y - cy) / (r * e)) ** 2 < 1
    m &= y < h - 3                                   # ventre plat
    return m

def nuage():
    """spherical bumps lit from the top left: the frontmost bump gives the normal of the pixel"""
    w, h = 56, 24
    B = [(14, 15, 11, .75), (27, 11, 13, .8), (41, 14, 11, .75), (22, 17, 12, .6), (36, 17, 12, .55)]
    y, x = np.mgrid[0:h, 0:w] + .5; best = np.full((h, w), -1.0); lum = np.zeros((h, w))
    L = np.array([-.45, -.65, .62]); L /= np.linalg.norm(L)
    for cx, cy, r, e in B:
        u, v = (x - cx) / r, (y - cy) / (r * e); d = u * u + v * v; z = np.sqrt(np.clip(1 - d, 0, 1))
        k = (d < 1) & (z + cy / 40 > best)
        lum = np.where(k, u * L[0] + v * L[1] + z * L[2], lum); best = np.where(k, z + cy / 40, best)
    m = (best > -1) & (y < h - 3)
    c = np.where(m, np.where(lum > .42, 1, np.where(lum > .05, 2, 3)), 0)
    c[m & (y >= h - 5)] = 3                          # ventre plat
    return m, c

def main():
    m, c = nuage(); h, w = m.shape
    BW, BH = (w + DX + 7) // 8 * 8 + 8, (h + DY + 7) // 8 * 8
    pix = np.zeros((BH, BW), int); pal = np.zeros((BH, BW), int)
    y, x = np.mgrid[0:h, 0:w]
    ch = m & ((x + y) % 2 == 0)                       # shadow: 1-in-2 dither, on the even grid
    sub = pix[DY:DY + h, DX:DX + w]; sub[ch] = 1; pal[DY:DY + h, DX:DX + w][ch] = 2
    sub = pix[:h, :w]; sub[m] = c[m]; pal[:h, :w][m] = 1
    tiles = {}; carte = []
    for ty in range(BH // 8):
        for tx in range(BW // 8):
            t = pix[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]; p = pal[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8].max()
            if not t.any(): carte.append(0); continue
            k = t.tobytes()
            if k not in tiles: tiles[k] = (len(tiles), t.copy())
            carte.append(tiles[k][0] + 1 | (int(p) << 9))
    words = []
    for _, t in sorted(tiles.values(), key=lambda v: v[0]):
        for r in range(8): words.append(sum(int(t[r, i]) << (14 - 2 * i) for i in range(8)))
    print('cloud', w, 'x', h, 'block', BW // 8, 'x', BH // 8, 'unique tiles', len(tiles))
    (ICI / 'src/nuages.h').write_text(
        '/* tools/nuages.py */\n#define NNT %d\n#define NBW %d\n#define NBH %d\n' % (len(tiles), BW // 8, BH // 8) +
        'static const u16 __far NUA_T[NNT * 8] = {' + ','.join(str(v) for v in words) + '};\n'
        'static const u16 __far NUA_M[NBW * NBH] = {' + ','.join(str(v) for v in carte) + '};  /* 0 = empty; else tile (1 + n) | palette << 9 */\n'
        'static const u16 __far NUA_P[8] = {0, 0xFFF, 0xEDC, 0xDBA, 0, 0x422, 0, 0};    /* SCR1 palettes 1 and 2: BGR */\n', encoding='ascii')
    # v6: 4 smoke tiles (sprites): dot, puff, big shaded puff, puff breaking up; 1 light, 2 shade
    F = ['........\n........\n........\n........\n...11...\n..1112..\n...12...\n........',
         '........\n........\n........\n..111...\n.11112..\n.11122..\n..122...\n........',
         '........\n..1111..\n.111112.\n1111112.\n1111122.\n.111222.\n..1222..\n........',
         '........\n..1..1..\n.11.1.2.\n1..1..2.\n.1.1.2..\n..1..22.\n.2..2...\n........']
    fw = []
    for f in F:
        for r in f.split('\n'): fw.append(sum((int(ch) if ch != '.' else 0) << (14 - 2 * i) for i, ch in enumerate(r)))
    with open(ICI / 'src/nuages.h', 'a', encoding='ascii') as o:
        o.write('static const u16 __far FUM_T[32] = {' + ','.join(map(str, fw)) + '};\n'
                'static const u16 __far FUM_P[4] = {0, 0xFEE, 0xCBB, 0};    /* sprite palette 8: smoke */\n'
                '/* a puff at the age t (0..95 images): x, y of its tile from the top of the roof, tile, height of its foot above the ground */\n'
                'static const s8 __far FX[96] = {' + ','.join(str(t // 12 - 4) for t in range(96)) + '};\n'
                'static const s8 __far FY[96] = {' + ','.join(str(-7 - t // 3) for t in range(96)) + '};\n'
                'static const u8 __far FT[96] = {' + ','.join(str(0 if t < 12 else 1 if t < 32 else 2 if t < 70 else 3) for t in range(96)) + '};\n'
                'static const u8 __far FH[96] = {' + ','.join(str(14 + t // 3) for t in range(96)) + '};\n')
    P = {1: {1: (15, 15, 15), 2: (12, 13, 14), 3: (10, 11, 13)}, 2: {1: (2, 2, 4)}}
    im = np.zeros((BH, BW, 3), np.uint8) + 60
    for yy in range(BH):
        for xx in range(BW):
            if pix[yy, xx]: im[yy, xx] = np.array(P[pal[yy, xx]][pix[yy, xx]]) * 17
    Image.fromarray(im).resize((BW * 4, BH * 4), Image.NEAREST).save(ICI / 'build/nuage.png')

if __name__ == '__main__':
    main()
