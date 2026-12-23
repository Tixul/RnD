"""Musique et bruitages de SILLAGE (compositions originales, mi mineur, vol dans un canyon) -> src/son.h.
Pilote Z80 ULTRALEGER commun (common/son.py) : la musique reste sur le Z80."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

ENV_M = [3, 4, 5, 6, 7, 8, 9, 10]
ENV_B = [2, 4, 6, 8, 10, 12]

# en jeu : basse en croches qui pousse, melodie heroique en mi mineur (8 mesures de 16 temps)
T = 5
MEL = ("E5:2 -:1 E5:1 G5:2 B5:2 A5:3 G5:1 F#5:2 E5:2  D5:2 -:1 D5:1 F#5:2 A5:2 G5:6 -:2  "
       "E5:2 -:1 E5:1 G5:2 B5:2 C6:3 B5:1 A5:2 G5:2  F#5:2 G5:2 A5:2 F#5:2 E5:6 -:2  "
       "C6:4 B5:2 A5:2 B5:4 G5:4  A5:4 G5:2 F#5:2 G5:4 E5:4  "
       "C5:2 D5:2 E5:2 G5:2 F#5:4 D5:4  E5:12 -:4")
BAS = " ".join(f"{a}:1 {a}:1 {b}:1 {a}:1 " * 4 for a, b in [
    ("E3", "B3"), ("D3", "A3"), ("C3", "G3"), ("B2", "F#3"),
    ("C3", "G3"), ("A2", "E3"), ("D3", "A3"), ("E3", "B3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))

TIT_M = "E4:4 B4:4 E5:6 D5:2  C5:4 B4:4 A4:8  G4:4 A4:4 B4:4 D5:4  E5:12 -:4"
TIT_B = "E3:8 E3:8  C3:8 A2:8  G2:8 D3:8  E3:12 -:4"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M + [11, 12], 10), son.voix(TIT_B, 1, ENV_B, 10))

FIN_M = "B4:2 G4:2 E4:2 D#4:6 E4:8 -:2"
FIN_B = "E3:2 E3:2 C3:2 B2:6 E2:8 -:2"
fin = son.mixe(son.voix(FIN_M, 0, ENV_M + [11, 12, 13], 10), son.voix(FIN_B, 1, ENV_B, 10))

d = son.diviseur
sfx = [
    ('GEMME', [son.ton(2, d(n)) + son.vol(2, v) for n, v in
               (('E6', 2), ('E6', 3), ('B6', 2), ('B6', 4), ('E7', 3), ('E7', 6), ('E7', 9), ('E7', 12))]),
    ('BOUM', [a + b for a, b in zip(son.glisse(2, d('D3'), d('D2'), 40, 1, 14), son.bruit(40, 6, 0, 14))]),
    ('FROTTE', son.bruit(6, 5, 6, 13)),
    ('DEPART', son.glisse(2, d('E4'), d('E6'), 18, 3, 9) + [son.vol(2, 15)]),
    ('TIR', son.glisse(2, d('B6'), d('E5'), 6, 3, 11) + [son.vol(2, 15)]),
    ('EXPLO', son.bruit(14, 5, 1, 14)),
    ('TOUCHE', [a + b for a, b in zip(son.glisse(2, d('A3'), d('E2'), 16, 1, 13), son.bruit(16, 4, 2, 14))]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'FIN': (fin, len(fin) - 1)}, sfx)
