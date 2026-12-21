"""Musique et bruitages de COLOSSE (compositions originales ; combat de boss en do mineur) -> src/son.h.
z80=False : le programme Z80 (musique + physique des balles) vient de z80_colosse.py."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 7
ENV_M = [2, 3, 4, 5, 6, 7, 8, 9]
ENV_B = [3, 5, 7, 9, 11]

MEL = ("C5:2 C5:1 D#5:1 G5:2 C5:2  A#4:2 G4:2 A#4:4  C5:2 C5:1 D#5:1 G5:2 G#5:2  G5:6 -:2 "
       "G#5:2 G5:2 F5:2 D#5:2  F5:2 D#5:2 D5:2 A#4:2  C5:2 D5:2 D#5:2 F5:2  D5:6 -:2 "
       "C6:3 A#5:1 G#5:2 G5:2  G#5:3 G5:1 F5:2 D#5:2  F5:2 D#5:2 D5:2 C5:2  B4:6 -:2 "
       "C5:2 D#5:2 G5:2 C6:2  A#5:2 G#5:2 G5:2 F5:2  D#5:2 D5:2 B4:2 D5:2  C5:6 -:2")
BAS = " ".join(f"{a}:1 {b}:1 {a}:1 {b}:1 " * 2 for a, b in [
    ("C3", "G3"), ("A#2", "F3"), ("C3", "G3"), ("D#3", "A#3"), ("G#2", "D#3"), ("A#2", "F3"), ("C3", "G3"),
    ("G2", "D3"), ("G#2", "D#3"), ("F2", "C3"), ("G2", "D3"), ("G2", "D3"), ("C3", "G3"), ("D#3", "A#3"),
    ("G2", "D3"), ("C3", "G3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))

TIT_M = "G4:4 C5:4 D#5:4 D5:2 C5:2  G5:8 F5:4 D#5:4  D5:4 D#5:4 F5:4 D5:4  C5:12 -:4"
TIT_B = "C3:8 C3:8  D#3:8 G#2:8  A#2:8 G2:8  C3:12 -:4"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M + [10, 11], 9), son.voix(TIT_B, 1, ENV_B, 9))

VIC_M = "C5:1 D#5:1 G5:1 C6:3 A#5:1 C6:6 -:2"
VIC_B = "C4:1 G3:1 D#4:1 G4:3 F4:1 E4:6 -:2"
victoire = son.mixe(son.voix(VIC_M, 0, ENV_M, 9), son.voix(VIC_B, 1, ENV_B, 9))
MORT_M = "G4:2 D#4:2 C4:2 B3:6 -:2"
MORT_B = "C3:2 C3:2 G#2:2 G2:6 -:2"
mort = son.mixe(son.voix(MORT_M, 0, ENV_M + [10, 11, 12, 13], 12), son.voix(MORT_B, 1, ENV_B, 12))

d = son.diviseur
sfx = [
    ('TIR', son.glisse(2, d('A6'), d('E6'), 3, 5, 11)),
    ('TOUCHE', [son.ton(2, d('E7')) + son.vol(2, 3), son.ton(2, d('B6')) + son.vol(2, 6)] +
     [son.vol(2, v) for v in (9, 12)]),
    ('AIE', [a + b for a, b in zip(son.glisse(2, d('A4'), d('A2'), 16, 1, 10), son.bruit(16, 6, 2, 14))]),
    ('BOUM', [a + b for a, b in zip(son.glisse(2, d('C3'), d('C2'), 40, 2, 14), son.bruit(40, 6, 0, 14))]),
    ('PHASE', [son.ton(2, d(n)) + son.vol(2, 3) for n in ('C5', 'C5', 'C5', 'C5', 'F#5', 'F#5', 'F#5', 'F#5') * 3] +
     [son.vol(2, 15)]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'VICTOIRE': (victoire, len(victoire) - 1),
                                 'MORT': (mort, len(mort) - 1)}, sfx, z80=False)
