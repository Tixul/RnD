"""Music and effects of VOXEL_CHASSE (composed here), with the shared module common/son.py:
voices 0-1 = music, voice 2 + noise = effects. Played by the Z80."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'common'))
import son as S  # noqa: E402

T = 11                                     # frames per eighth note (~164 bpm)
LEAD = [2, 1, 1, 2, 2, 3, 3, 3, 4, 4, 5]
BASS = [3, 3, 4, 5, 6, 7, 8]


def bass(roots):
    lo = {'A': ('A2', 'A3'), 'F': ('F2', 'F3'), 'C': ('C3', 'C4'), 'G': ('G2', 'G3'), 'E': ('E2', 'E3')}
    return ' '.join(' '.join(f'{lo[r][int(k)]}:1' for k in '00100101') for r in roots)


A = ('A4:2 C5:1 E5:3 D5:1 C5:1  A4:2 F4:1 A4:3 C5:2  G4:2 C5:1 E5:3 G5:1 E5:1  D5:3 B4:1 G4:2 B4:2 '
     'A4:2 C5:1 E5:3 A5:1 G5:1  F5:2 E5:1 C5:3 A4:2  B4:2 D5:1 G5:3 F5:1 D5:1  E5:4 G#4:2 B4:2')
B = ('F5:3 E5:1 D5:2 C5:2  G5:3 F5:1 E5:2 D5:2  E5:1 A5:1 E5:1 C5:1 A4:2 C5:2  E5:6 -:2 '
     'F5:3 E5:1 D5:2 C5:2  G5:3 A5:1 B5:2 G5:2  A5:1 E5:1 C5:1 E5:1 A5:1 E5:1 C5:1 E5:1  G#5:3 E5:1 B4:2 G#4:2')
song = S.mixe(S.voix(A + ' ' + A + ' ' + B, 0, LEAD, T), S.voix(bass('AFCGAFGE' * 2 + 'FGAAFGAE'), 1, BASS, T))


def both(a, b):
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else []) + (b[i] if i < len(b) else []) for i in range(n)]


if __name__ == '__main__': S.ecrit_h(HERE / 'src/son_chasse.h', {'CHASSE': (song, 0)}, [
    ('TIR', S.glisse(2, 60, 260, 7, 4, 12)),
    ('BONUS', S.glisse(2, 420, 150, 14, 3, 12)),
    ('BOUM', both(S.glisse(2, 400, 1000, 12, 3, 13), S.bruit(30, 5, 0, 14))),
    ('TOUCHE', both(S.glisse(2, 900, 300, 16, 2, 12), S.bruit(16, 4, 2, 13))),
    ('PERDU', both(S.glisse(2, 200, 1020, 50, 2, 13), S.bruit(60, 6, 0, 14)))])
