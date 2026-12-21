"""Musique et bruitages de TRAQUE (compositions originales ; musique de jeu en re mineur,
bruitages de LANTERNE) -> src/son.h. z80=False : le programme Z80 vient de z80_traque.py."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 8    # croche = 8 images : plus pressant que LANTERNE (on est chasse)
ENV_M = [3, 3, 4, 5, 6, 7, 8, 9]
ENV_B = [4, 6, 8, 10, 12]

MEL = ("D5:2 -:1 D5:1 F5:2 E5:2  D5:2 C#5:2 D5:4  A4:2 -:1 A4:1 C5:2 A#4:2  A4:6 -:2 "
       "D5:2 -:1 D5:1 F5:2 A5:2  G5:2 F5:2 E5:4  F5:2 E5:2 D5:2 C#5:2  D5:6 -:2 "
       "A5:3 G5:1 F5:2 E5:2  F5:3 E5:1 D5:2 C5:2  A#4:2 D5:2 G5:2 F5:2  E5:6 -:2 "
       "A5:3 G5:1 F5:2 A5:2  A#5:2 A5:2 G5:2 F5:2  E5:2 F5:2 C#5:2 E5:2  D5:6 -:2")
BAS = " ".join(f"{a}:1 {a}:1 {b}:1 {a}:1 " * 2 for a, b in [
    ("D3", "A3"), ("D3", "A3"), ("F3", "C4"), ("A2", "E3"), ("D3", "A3"), ("A#2", "F3"), ("A2", "E3"), ("D3", "A3"),
    ("F3", "C4"), ("F3", "C4"), ("G2", "D3"), ("A2", "E3"), ("D3", "A3"), ("A#2", "F3"), ("A2", "E3"), ("D3", "A3")])

jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
# fanfare de sortie (ne boucle pas : la boucle tombe sur la derniere image, muette)
SORT_M = "A4:1 C5:1 E5:1 A5:5 -:2"
SORT_B = "A3:1 E3:1 C4:1 E4:5 -:2"
sortie = son.mixe(son.voix(SORT_M, 0, ENV_M, 8), son.voix(SORT_B, 1, ENV_B, 8))
MORT_M = "E4:2 C4:2 A3:2 G#3:6 -:2"
MORT_B = "A2:2 A2:2 F3:2 E3:6 -:2"
mort = son.mixe(son.voix(MORT_M, 0, ENV_M + [10, 11, 12, 13], 12), son.voix(MORT_B, 1, ENV_B, 12))

d = son.diviseur
sfx = [
    ('COUP', son.bruit(7, 5, 2, 13)),
    ('FIOLE', son.glisse(2, d('C5'), d('C7'), 12, 2, 8)),
    ('CLE', [son.ton(2, d('E6')) + son.vol(2, 2)] * 5 + [son.ton(2, d('B6')) + son.vol(2, 2)] +
     [son.vol(2, v) for v in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12)]),
    ('AIE', [a + b for a, b in zip(son.glisse(2, d('A4'), d('A2'), 14, 1, 10), son.bruit(14, 6, 4, 14))]),
    ('POUF', [a + b for a, b in zip(son.glisse(2, d('E3'), d('A2'), 10, 3, 12), son.bruit(10, 4, 2, 14))]),
    ('COFFRE', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('C5', 'C5', 'C5', 'E5', 'E5', 'E5', 'G5', 'G5', 'G5')] +
     son.glisse(2, d('C6'), d('C6'), 12, 2, 12)),
    ('REFUS', [son.ton(2, d('C3')) + son.vol(2, 3)] * 6 + [son.vol(2, 15)] * 3 + [son.ton(2, d('C3')) + son.vol(2, 3)] * 6),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'SORTIE': (sortie, len(sortie) - 1),
                                 'MORT': (mort, len(mort) - 1)}, sfx, z80=False)
