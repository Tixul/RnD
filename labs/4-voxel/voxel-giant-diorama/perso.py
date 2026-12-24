# -*- coding: utf-8 -*-
"""VOXEL_DIORAMA, reused by the seaplane: the actor is now the plane of avion.py, which writes build/perso.bin (see there).
src/perso.h: crystal (2 frames of 2 tiles, each followed by its U silhouette), shadow (2 tiles), arrow, palettes,
the interface and event tiles, and the DXT / DGT tables of the plane.
"""
import sys
from pathlib import Path
import numpy as np

ICI = Path(__file__).resolve().parent


def tuile(a):                                   # a: 8 x 8 values 0..3 -> 16 bytes
    o = bytearray()
    for r in range(8):
        v = sum(int(a[r, c]) << (14 - 2 * c) for c in range(8)); o += bytes((v & 255, v >> 8))
    return o


def image(cs):
    out = bytearray(); masks = []
    u = ((cs[0] > 0) | (cs[1] > 0) | (cs[2] > 0)).astype(np.uint8)
    for lay in list(cs) + [u]:
        m = 0
        for t in range(12):
            ty, tx = divmod(t, 3); a = lay[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            out += tuile(a)
            if a.any(): m |= 1 << t
        masks.append(m)
    for m in masks: out += bytes((m & 255, m >> 8))
    out += bytes(832 - len(out)); return out


def main():
    import avion as AV, math                      # VOXEL AVION: the seaplane (avion.py) in place of the adventurer
    avion_tables = ('static const s8 __far DXT[64] = {' + ','.join(str(round(24 * math.cos(k * math.pi / 32))) for k in range(64)) + '};\n'
                    'static const s8 __far DGT[64] = {' + ','.join(str(round(24 * AV.AV * math.sin(k * math.pi / 32))) for k in range(64)) + '};\n')
    AV.main(); data = (ICI / 'build/perso.bin').read_bytes()
    # shadow 16 x 8: ellipse; crystal 8 x 16, 2 frames (glint); arrow 8 x 8
    om = np.zeros((8, 16), np.uint8)
    for y in range(8):
        for x in range(16):
            if ((x - 7.5) / 7.6) ** 2 + ((y - 3.5) / 3.3) ** 2 < 1: om[y, x] = 1
    cri = []
    for k in range(2):
        a = np.zeros((16, 8), np.uint8)
        for y in range(16):
            w = 3.6 - abs(y - 6) * (0.6 if y < 6 else .42)
            for x in range(8):
                dx = x - 3.5
                if abs(dx) < w: a[y, x] = 1 if abs(dx) > w - 1.1 or y in (0, 15) else (3 if dx < -.3 and y < 9 else 2)
        if k: a[2, 2] = 3; a[3, 1:4] = 3; a[4, 2] = 3
        else: a[8, 5] = 3
        cri.append(a)
    fl = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            if y < 5 and abs(x - 3.5) < y + .6: fl[y, x] = 1 if abs(x - 3.5) > y - .6 else 2
    fl[5:8, 2:6] = 1; fl[5:7, 3:5] = 2
    un = lambda c: (c > 0).astype(np.uint8)
    tl = b''.join(tuile(c[:8]) + tuile(c[8:]) + tuile(un(c)[:8]) + tuile(un(c)[8:]) for c in cri) + tuile(om[:, :8]) + tuile(om[:, 8:]) + tuile(fl)
    # VOXEL AVION: 8 tiles of the interface and the events (T_HUD = 448): ring top-left, bottom-left (the right = mirror),
    # ring icon, buoy, altimeter (body, top), mark of the plane, mark of the ground
    an = np.zeros((16, 16), np.uint8)
    for y in range(16):
        for x in range(16):
            d = ((x - 7.5) / 7.3) ** 2 + ((y - 7.5) / 7.8) ** 2
            if d < 1: an[y, x] = 1 if d > .78 or d < .42 else 0
            if .5 < d < .72: an[y, x] = 3 if y < 8 else 2
            if .42 <= d <= .5 or .72 <= d <= .78: an[y, x] = 2 if y < 8 else 2
    for y in range(16):
        for x in range(16):
            d = ((x - 7.5) / 7.3) ** 2 + ((y - 7.5) / 7.8) ** 2
            if d <= .42: an[y, x] = 0
    ic = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            d = ((x - 3.5) / 3.6) ** 2 + ((y - 3.5) / 3.8) ** 2
            if d < 1: ic[y, x] = 1 if d > .72 else (3 if y < 4 else 2) if d > .3 else 0
    bo = np.array([[0,0,0,1,1,0,0,0],[0,0,1,3,3,1,0,0],[0,0,1,3,2,1,0,0],[0,1,3,3,2,2,1,0],[0,1,2,2,2,2,1,0],
                   [1,3,3,3,3,2,2,1],[1,2,2,2,2,2,2,1],[0,1,1,1,1,1,1,0]], np.uint8)
    co = np.zeros((8, 8), np.uint8); co[:, 2] = 1; co[:, 6] = 1; co[:, 3:6] = 2; co[0, 3:6] = 3
    so = co.copy(); so[0, 2:7] = 1; so[1, 3:6] = 3
    rp = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            if abs(y - 3.5) <= x * .5 and x < 6: rp[y, x] = 1 if abs(y - 3.5) > x * .5 - 1 or x == 5 else 2
    rs = np.zeros((8, 8), np.uint8); rs[3:5, 1:7] = 3; rs[2, 1:7] = 1; rs[5, 1:7] = 1
    hud = tuile(an[:8, :8]) + tuile(an[8:, :8]) + tuile(ic) + tuile(bo) + tuile(co) + tuile(so) + tuile(rp) + tuile(rs)
    w = lambda b: ','.join(str(x) for x in b)
    pal = lambda p: ','.join('0x%03X' % v for v in (0,) + tuple(p))
    (ICI / 'src/perso.h').write_text(
        '/* perso.py */\nstatic const u8 __far S_DIV[%d] = {%s};\n' % (len(tl), w(tl)) +
        'static const u8 __far S_HUD[128] = {%s};\n' % w(hud) +
        'static const u16 __far HPAL[12] = {0,0x422,0x26F,0x5DF, 0,0x422,0xB98,0xFFF, 0,0x422,0x2DF,0x369};  /* sprite palettes 9 ring/buoy, 10 gauge, 11 marks */\n' +
        'static const u16 __far SPAL[32] = {%s,%s,%s,%s,%s,%s,%s,%s};\n' % (
            pal(AV.PAL_A), pal(AV.PAL_B), pal(AV.PAL_C), pal((0x132, 0x132, 0x132)), pal((0x404, 0xA4C, 0xFBF)),
            pal((0x112, 0x2BF, 0xEFF)), pal((0xFFF, 0x311, 0x3DF)), pal((0x112, 0x2CF, 0x9FF))) + avion_tables, encoding='ascii')
    print('perso.bin', len(data), 'misc', len(tl))


if __name__ == '__main__':
    main()
