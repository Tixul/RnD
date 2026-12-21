"""Musique et bruitages de CAP COUCHANT (compositions originales) -> src/son.h.
Course : la mineur, basse en octaves qui roule (style « route du soir ») ; titre : lent, ample ;
arrivee : fanfare courte. z80=True : le programme Z80 = le lecteur ultraleger seul (le sol mode 7
est dessine par le TLCS-900)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 7
ENV_M = [2, 3, 3, 4, 4, 5, 6, 7]
ENV_B = [3, 5, 7, 9]
MEL = ("A4:2 C5:2 E5:2 A5:4 G5:2 E5:4  D5:2 E5:2 G5:2 E5:6 -:4 "
       "F5:2 E5:2 D5:2 C5:4 D5:2 E5:4  B4:2 C5:2 D5:2 E5:6 -:4 "
       "A4:2 C5:2 E5:2 A5:4 B5:2 C6:4  B5:2 A5:2 G5:2 E5:6 -:4 "
       "F5:2 G5:2 A5:2 G5:2 F5:2 E5:2 D5:2 C5:2  B4:2 C5:2 B4:2 A4:6 -:4")
BAS = " ".join(f"{a}:1 {b}:1 " * 4 for a, b in [
    ("A2", "A3"), ("A2", "A3"), ("G2", "G3"), ("G2", "G3"), ("F2", "F3"), ("F2", "F3"), ("E2", "E3"), ("E2", "E3"),
    ("A2", "A3"), ("A2", "A3"), ("C3", "C4"), ("G2", "G3"), ("F2", "F3"), ("D2", "D3"), ("E2", "E3"), ("A2", "A3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
TIT_M = "E5:6 D5:2 C5:4 E5:4  A5:8 G5:8  F5:6 E5:2 D5:4 C5:4  E5:16  C5:6 B4:2 A4:4 C5:4  D5:8 E5:8  F5:4 E5:4 D5:4 B4:4  A4:16"
TIT_B = "A2:8 A2:8  F2:8 G2:8  D3:8 F2:8  E2:16  A2:8 A2:8  F2:8 G2:8  D2:8 E2:8  A2:16"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M + [8, 9, 10], 9), son.voix(TIT_B, 1, ENV_B, 9))
ARR_M = "A5:1 C6:1 E6:1 A6:4 E6:1 A6:6 -:2"
ARR_B = "A4:1 E4:1 C5:1 E5:4 C5:1 C#5:6 -:2"
arrivee = son.mixe(son.voix(ARR_M, 0, ENV_M, 9), son.voix(ARR_B, 1, ENV_B, 9))

d = son.diviseur
sfx = [
    ('BIP', [son.ton(2, d('E5')) + son.vol(2, 2)] * 8 + [son.vol(2, 15)]),
    ('GO', [son.ton(2, d('E6')) + son.vol(2, 1)] * 18 + [son.vol(2, v) for v in (4, 8, 12, 15)]),
    ('CHOC', [a + b for a, b in zip(son.glisse(2, d('E3'), d('A2'), 10, 2, 12), son.bruit(10, 5, 1, 14))]),
    ('TOUR', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('A5', 'A5', 'A5', 'C6', 'C6', 'C6', 'E6', 'E6', 'E6')] +
     son.glisse(2, d('A6'), d('A6'), 10, 2, 12)),
    ('HERBE', son.bruit(4, 5, 8, 13)),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'ARRIVEE': (arrivee, len(arrivee) - 1)},
            sfx, z80=True)
