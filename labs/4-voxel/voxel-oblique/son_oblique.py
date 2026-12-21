"""Music and effects of VOXEL_OBLIQUE (common/son.py): voices 0-1 music, voice 2 + noise effects. Played by the Z80."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parents[2] / 'common'))
import son as S  # noqa: E402
T = 12; LEAD = [3, 2, 2, 3, 3, 4, 4, 5, 5, 6]; BASS = [4, 4, 5, 6, 7, 8, 9]
A = 'G4:3 A4:1 B4:2 D5:2  E5:3 D5:1 B4:4  A4:3 B4:1 C5:2 E5:2  D5:6 -:2  G5:3 F#5:1 E5:2 D5:2  C5:3 D5:1 E5:2 C5:2  B4:3 A4:1 G4:2 B4:2  A4:6 -:2 '
B = 'E5:2 E5:1 F#5:1 G5:2 E5:2  D5:2 B4:2 G4:2 B4:2  C5:2 C5:1 D5:1 E5:2 C5:2  D5:4 F#5:4  E5:2 G5:1 F#5:1 E5:2 D5:2  B4:3 D5:1 B4:2 A4:2  C5:3 B4:1 A4:2 C5:2  D5:3 E5:1 D5:4'
lo = {'G': ('G2', 'D3', 'G3'), 'E': ('E2', 'B2', 'E3'), 'C': ('C3', 'G3', 'C4'), 'D': ('D3', 'A3', 'D4'), 'A': ('A2', 'E3', 'A3')}
bass = lambda r: ' '.join(' '.join(f'{lo[c][int(k)]}:1' for k in '00121021') for c in r)
song = S.mixe(S.voix(A + A + B, 0, LEAD, T), S.voix(bass('GECDGCGD' * 2 + 'EGCDEGAD'), 1, BASS, T))
S.ecrit_h(HERE / 'src/son.h', {'JEU': (song, 0)}, [('TIR', S.glisse(2, 90, 260, 10, 3, 12)), ('BOUM', S.bruit(26, 6, 1, 14)), ('CANON', S.bruit(8, 5, 5, 13))])
