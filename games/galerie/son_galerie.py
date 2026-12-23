"""Musique et bruitages de GALERIE (compositions originales, re mineur, ambiance de mine) -> src/son.h.
Pilote Z80 ULTRALEGER commun (common/son.py) : la musique reste sur le Z80."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

ENV_M = [3, 4, 5, 6, 7, 8, 9, 10]
ENV_B = [2, 4, 6, 8, 10, 12]

# en jeu : basse qui roule comme un wagonnet, melodie en re mineur
T = 6
MEL = ("D5:4 -:2 A4:2 D5:2 E5:2 F5:4  E5:2 D5:2 C5:2 A4:2 -:4  "
       "D5:4 -:2 A4:2 D5:2 E5:2 F5:2 G5:2  A5:6 G5:2 F5:4 -:4  "
       "A#5:4 A5:2 G5:2 F5:4 E5:4  G5:4 F5:2 E5:2 D5:4 C5:4  "
       "D5:2 E5:2 F5:2 E5:2 D5:2 C#5:2 A4:2 C#5:2  D5:12 -:8")
BAS = " ".join(f"{a}:1 {a}:1 {b}:1 {a}:1 " * 4 for a, b in [
    ("D3", "A3"), ("C3", "G3"), ("D3", "A3"), ("F3", "C4"),
    ("A#2", "F3"), ("C3", "G3"), ("A2", "E3"), ("D3", "A3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))

TIT_M = "A4:4 D5:4 F5:4 E5:2 D5:2  C5:6 A4:2 G4:8  A4:4 D5:4 F5:4 G5:2 A5:2  D5:12 -:4"
TIT_B = "D3:8 D3:8  C3:8 C3:8  A#2:8 A2:8  D3:12 -:4"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M + [11, 12], 10), son.voix(TIT_B, 1, ENV_B, 10))

FIN_M = "A4:2 F4:2 D4:2 C#4:6 D4:8 -:2"
FIN_B = "D3:2 D3:2 A#2:2 A2:6 D2:8 -:2"
fin = son.mixe(son.voix(FIN_M, 0, ENV_M + [11, 12, 13], 10), son.voix(FIN_B, 1, ENV_B, 10))

d = son.diviseur
sfx = [
    ('GEMME', [son.ton(2, d(n)) + son.vol(2, v) for n, v in
               (('E6', 2), ('E6', 3), ('A6', 2), ('A6', 4), ('E7', 3), ('E7', 6), ('E7', 9), ('E7', 12))]),
    ('BOUM', [a + b for a, b in zip(son.glisse(2, d('D3'), d('D2'), 40, 1, 14), son.bruit(40, 6, 0, 14))]),
    ('FROTTE', son.bruit(6, 5, 6, 13)),
    ('DEPART', son.glisse(2, d('D4'), d('D6'), 18, 3, 9) + [son.vol(2, 15)]),
    ('VITESSE', [son.ton(2, d(n)) + son.vol(2, 5) for n in ('A5', 'A5', 'D6', 'D6')] + [son.vol(2, 15)]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'FIN': (fin, len(fin) - 1)}, sfx, z80=False)
