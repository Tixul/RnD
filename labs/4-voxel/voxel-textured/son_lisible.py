"""Music of VOXEL_LISIBLE: calm flight, voices 0-1; effects on voice 2 + noise. Played by the Z80."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parents[2] / 'common'))
import son as S  # noqa: E402
T = 14; LEAD = [4, 3, 3, 4, 4, 5, 5, 6, 6, 7]; BASS = [5, 5, 6, 7, 8, 9, 10]
A = 'F4:3 A4:1 C5:4  E5:3 D5:1 C5:4  D5:3 C5:1 A4:2 G4:2  A4:6 -:2  F4:3 A4:1 C5:2 F5:2  E5:3 C5:1 D5:4  A#4:3 C5:1 D5:2 C5:2  F4:6 -:2 '
B = 'D5:2 D5:1 E5:1 F5:2 D5:2  C5:2 A4:2 F4:2 A4:2  A#4:2 A#4:1 C5:1 D5:2 A#4:2  C5:4 E5:4  D5:2 F5:1 E5:1 D5:2 C5:2  A4:3 C5:1 A4:2 G4:2  A#4:3 A4:1 G4:2 A#4:2  C5:3 D5:1 C5:4 '
lo = {'F': ('F2', 'C3', 'F3'), 'C': ('C3', 'G3', 'C4'), 'D': ('D3', 'A3', 'D4'), 'B': ('A#2', 'F3', 'A#3')}
bass = lambda r: ' '.join(' '.join(f'{lo[c][int(k)]}:1' for k in '01210121') for c in r)
song = S.mixe(S.voix(A + A + B, 0, LEAD, T), S.voix(bass('FCDFFCBF' * 2 + 'DFBCDFBC'), 1, BASS, T))
S.ecrit_h(HERE / 'src/son.h', {'JEU': (song, 0)}, [('BALLON', S.glisse(2, 260, 90, 12, 2, 12)), ('GAGNE', S.glisse(2, 300, 70, 30, 2, 24)), ('SOL', S.bruit(10, 6, 5, 14))])
