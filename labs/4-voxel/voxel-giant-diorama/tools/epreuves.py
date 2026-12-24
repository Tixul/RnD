"""VOXEL AVION: the events placed on the height map (build/haut.bin, 256 x 256 cells of 4 px, screen coordinates).
  ANNEAUX (rings): a course of 8 rings in order, over the valleys (altitude = surrounding relief + 14..30);
  AMERRISSAGE (water landing): a buoy in the middle of a large lake. -> src/epreuves.h"""
import re
from pathlib import Path
import numpy as np
ICI = Path(__file__).resolve().parents[1]
t = (ICI / 'src/monde.h').read_text()
MFX, MFY = (int(re.search(r'#define %s (\d+)' % n, t).group(1)) for n in ('MFX', 'MFY'))   # DIORAMA_GEANT v2: MFX x MFY times 1024 px
N4, N4Y = 256 * MFX, 256 * MFY; S, SY = N4 * 4, N4Y * 4
H = np.frombuffer((ICI / 'build/haut.bin').read_bytes(), np.uint8).reshape(N4Y, N4)
hh = H.astype(int)                            # v8: 8 bits of height (relief x1.4)
DX, DY = (int(re.search(r'#define %s (\d+)' % n, t).group(1)) for n in ('DEP_X', 'DEP_Y'))
def haut_autour(cx, cy, r):
    ys, xs = np.mgrid[-r:r + 1, -r:r + 1]; return int(hh[(cy + ys) % N4Y, (cx + xs) % N4].max())
rng = np.random.default_rng(7)
best = None
for essai in range(400):                                    # the LOWEST course (you fly in the valleys), varied
    x, g, a = DX, DY, rng.uniform(0, 2 * np.pi); ring = []
    for i in range(8):
        a += rng.uniform(-1.0, 1.0); d = rng.uniform(150, 210)
        x = (x + d * np.cos(a)) % S; g = (g + d * np.sin(a) * 1024 / 3012) % SY
        cx, cy = int(x) // 4, int(g) // 4
        z = haut_autour(cx, cy, 6) + int(rng.integers(14, 30))
        ring.append((int(x), int(g), z))
    if max(r[2] for r in ring) > 200: continue
    cout = sum(r[2] for r in ring) - 3 * np.std([r[2] for r in ring])
    if best is None or cout < best[0]: best = (cout, ring)
ring = best[1]
# buoy: a water cell surrounded by water over 8 cells, the nearest one more than 300 px from the start
eau = hh == 0; ok = eau.copy()
for dy in range(-8, 9):
    for dx in range(-8, 9): ok &= np.roll(np.roll(eau, dy, 0), dx, 1)
cand = np.argwhere(ok); dd = [min(abs(c[1] * 4 - DX) % S, S - abs(c[1] * 4 - DX) % S) + min(abs(c[0] * 4 - DY) % SY, SY - abs(c[0] * 4 - DY) % SY) * 3012 / 1024 for c in cand]
i = min((k for k in range(len(cand)) if dd[k] > 300), key=lambda k: dd[k]); by, bx = cand[i]
print('anneaux', ring, '\nbouee', bx * 4 + 2, by * 4 + 2, 'distance', round(dd[i]))
(ICI / 'src/epreuves.h').write_text('/* tools/epreuves.py */\n#define NRING 8\nstatic const u16 __far RING[NRING * 3] = {' +
    ','.join('%d,%d,%d' % r for r in ring) + '};  /* column, ground line, height of the middle */\n#define BOUEE_X %d\n#define BOUEE_G %d\n' % (bx * 4 + 2, by * 4 + 2), encoding='ascii')
