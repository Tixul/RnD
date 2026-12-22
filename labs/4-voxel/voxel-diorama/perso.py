# -*- coding: utf-8 -*-
"""VOXEL_DIORAMA: the actor = the adventurer of the tile bank (p02_aventurier.py, already approved), idle 2 + walk 4
frames, 4 directions (left = right flipped HERE, so that the masking stays in screen coordinates).
build/perso.bin: 24 frames of 832 bytes (d * 6 + k; d = down, up, right, left; k 0-1 idle, 2-5 walk):
  0..575   layers A, B, C: 12 tiles each (3 x 4, row by row), 2 bits per pixel;
  576..767 U = union of the three layers, pixel 1 wherever there is something (silhouette when it is hidden);
  768..775 u16 masks of the non-empty tiles: A, B, C, U.
src/perso.h: crystal (2 frames of 2 tiles, each followed by its U silhouette), shadow (2 tiles), arrow, palettes.
"""
import sys
from pathlib import Path
import numpy as np

ICI = Path(__file__).resolve().parent
import p02_aventurier as P  # noqa: E402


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
    data = bytearray()
    for d in ('bas', 'haut', 'droite', 'gauche'):
        src = 'droite' if d == 'gauche' else d
        poses = P.POSES['attente_' + src] + P.POSES['marche_' + src]
        assert len(poses) == 6, len(poses)
        for g, _ in poses:
            cs = [c[:32, :24] for c in P.calques(g)]
            if d == 'gauche': cs = [c[:, ::-1].copy() for c in cs]
            data += image(cs)
    (ICI / 'build/perso.bin').write_bytes(data)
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
    w = lambda b: ','.join(str(x) for x in b)
    pal = lambda p: ','.join('0x%03X' % v for v in (0,) + tuple(p))
    (ICI / 'src/perso.h').write_text(
        '/* perso.py */\nstatic const u8 __far S_DIV[%d] = {%s};\n' % (len(tl), w(tl)) +
        'static const u16 __far SPAL[32] = {%s,%s,%s,%s,%s,%s,%s,%s};\n' % (
            pal(P.PAL_A), pal(P.PAL_B), pal(P.PAL_C), pal((0x132, 0x132, 0x132)), pal((0x404, 0xA4C, 0xFBF)),
            pal((0x112, 0x2BF, 0xEFF)), pal((0xFFF, 0x311, 0x3DF)), pal((0x112, 0x2CF, 0x9FF))), encoding='ascii')
    print('perso.bin', len(data), 'misc', len(tl))


if __name__ == '__main__':
    main()
