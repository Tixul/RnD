"""Musique et bruitages de VIRAGE (compositions originales ; course en mi majeur, enlevee) -> src/son.h
(z80=True : le programme Z80 = le lecteur ultraleger seul, le sol mode 7 est sur le TLCS-900)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 6
ENV_M = [2, 3, 3, 4, 5, 6, 7, 8]
ENV_B = [3, 5, 7, 9]
MEL = ("E5:2 G#5:2 B5:2 G#5:2  A5:2 F#5:2 E5:4  C#5:2 E5:2 A5:2 E5:2  F#5:6 -:2 "
       "E5:2 G#5:2 B5:2 E6:2  D#6:2 B5:2 G#5:4  A5:2 G#5:2 F#5:2 D#5:2  E5:6 -:2 "
       "C#6:2 B5:2 A5:2 G#5:2  F#5:2 G#5:2 A5:4  B5:2 A5:2 G#5:2 F#5:2  G#5:6 -:2 "
       "A5:2 B5:2 C#6:2 E6:2  D#6:2 C#6:2 B5:4  A5:2 F#5:2 D#5:2 F#5:2  E5:6 -:2")
BAS = " ".join(f"{a}:1 {a}:1 {b}:1 {a}:1 " * 2 for a, b in [
    ("E3", "B3"), ("A2", "E3"), ("A2", "E3"), ("B2", "F#3"), ("E3", "B3"), ("B2", "F#3"), ("A2", "E3"),
    ("E3", "B3"), ("A2", "E3"), ("F#2", "C#3"), ("E3", "B3"), ("E3", "B3"), ("A2", "E3"), ("E3", "B3"),
    ("B2", "F#3"), ("E3", "B3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
TIT_M = "B4:4 E5:4 G#5:4 B5:4  A5:6 G#5:2 F#5:8  G#5:4 B5:4 E6:4 D#6:4  E6:12 -:4"
TIT_B = "E3:8 E3:8  A2:8 B2:8  E3:8 B2:8  E3:12 -:4"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M + [9, 10], 8), son.voix(TIT_B, 1, ENV_B, 8))
ARR_M = "E5:1 G#5:1 B5:1 E6:4 B5:1 E6:6 -:2"
ARR_B = "E4:1 B3:1 G#4:1 B4:4 G#4:1 G#4:6 -:2"
arrivee = son.mixe(son.voix(ARR_M, 0, ENV_M, 9), son.voix(ARR_B, 1, ENV_B, 9))

d = son.diviseur
sfx = [
    ('BIP', [son.ton(2, d('A5')) + son.vol(2, 2)] * 8 + [son.vol(2, 15)]),
    ('GO', [son.ton(2, d('A6')) + son.vol(2, 1)] * 18 + [son.vol(2, v) for v in (4, 8, 12, 15)]),
    ('CHOC', [a + b for a, b in zip(son.glisse(2, d('E3'), d('A2'), 10, 2, 12), son.bruit(10, 5, 1, 14))]),
    ('TOUR', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('E6', 'E6', 'E6', 'G#6', 'G#6', 'G#6', 'B6', 'B6', 'B6')] +
     son.glisse(2, d('E7'), d('E7'), 10, 2, 12)),
    ('HERBE', son.bruit(4, 5, 8, 13)),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'ARRIVEE': (arrivee, len(arrivee) - 1)},
            sfx, z80=True)
