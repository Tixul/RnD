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
CH = {'A': 'A3 C4 E4 C4', 'F': 'A3 C4 F4 C4', 'C': 'G3 C4 E4 C4', 'G': 'G3 B3 D4 B3', 'E': 'G#3 B3 E4 B3'}
arp = lambda roots: ' '.join(' '.join(f'{n}:1' for n in (CH[r] + ' ' + CH[r]).split()) for r in roots)


def drums(bars):
    """Noise voice: a tick on every eighth note, a snare on beats 2 and 4 (free since the effects are on the DAC)."""
    out = []
    for e in range(bars * 8):
        env = [4, 5, 7, 9, 11, 13, 15] if e % 4 == 2 else [9, 12, 15] if e % 2 == 0 else [12, 15]
        for i in range(T): out.append(([0xE0 | (5 if e % 4 == 2 else 4)] if i == 0 else []) + (S.vol(3, env[i]) if i < len(env) else []))
    return out


song = S.mixe(S.voix(A + ' ' + A + ' ' + B, 0, LEAD, T), S.voix(bass('AFCGAFGE' * 2 + 'FGAAFGAE'), 1, BASS, T), S.voix(arp('AFCGAFGE' * 2 + 'FGAAFGAE'), 2, [7, 7, 8, 9, 10, 11], T), drums(24))


def both(a, b):
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else []) + (b[i] if i < len(b) else []) for i in range(n)]


if __name__ == '__main__': S.ecrit_h(HERE / 'src/son_chasse.h', {'CHASSE': (song, 0)}, [
    ('VIDE', S.bruit(1))])
