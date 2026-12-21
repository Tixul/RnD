"""Musique et bruitages PSG de PLEIN GAZ (compositions originales, la majeur) -> src/son.h.
z80=False : le programme Z80 est celui du labo full-mix-racer (route + lecteur ultraleger), dans assets.h.
Les sons ECHANTILLONNES (moteur, crissement, souffle) sont mixes par le TLCS-900 (labo full-mix-racer)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

ENV_M = [5, 6, 7, 8, 9, 10, 11]          # musique plus discrete : le moteur passe devant
ENV_B = [6, 8, 10, 12]


def basse(racines):
    return " ".join(f"{a}:1 {b}:1 " * 2 for a, b in racines)


COURSE_M = ("A5:2 C#6:2 E6:2 A6:2  G#6:2 E6:2 C#6:2 E6:2  F#6:2 D6:2 A5:2 D6:2  E6:6 -:2 "
            "A5:2 C#6:2 E6:2 A6:2  B6:2 A6:2 G#6:2 E6:2  F#6:2 E6:2 D6:2 B5:2  A5:6 -:2")
COURSE_B = basse([("A2", "A3"), ("A2", "A3"), ("E3", "E4"), ("E3", "E4"), ("D3", "D4"), ("D3", "D4"), ("E3", "E4"),
                  ("E3", "E4"), ("A2", "A3"), ("A2", "A3"), ("E3", "E4"), ("E3", "E4"), ("D3", "D4"), ("E3", "E4"),
                  ("A2", "A3"), ("A2", "A3")])
course = son.mixe(son.voix(COURSE_M, 0, ENV_M, 6), son.voix(COURSE_B, 1, ENV_B, 6))
TIT_M = "E5:2 A5:2 C#6:2 E6:4 -:2  D6:2 C#6:2 B5:2 A5:4 -:2  F#5:2 A5:2 D6:2 F#6:4 E6:2  E6:6 -:6"
TIT_B = "A2:12  E3:12  D3:12  E3:12"
titre = son.mixe(son.voix(TIT_M, 0, [3, 4, 5, 6, 7, 8], 8), son.voix(TIT_B, 1, ENV_B, 8))
PODIUM_M = "A5:1 C#6:1 E6:1 A6:3 E6:1 A6:6 -:3"
PODIUM_B = "A3:1 E3:1 A3:1 C#4:3 A3:1 A3:6 -:3"
podium = son.mixe(son.voix(PODIUM_M, 0, [2, 3, 4, 5, 6], 8), son.voix(PODIUM_B, 1, ENV_B, 8))
DEFAITE_M = "E5:3 D#5:3 D5:3 C#5:9 -:2"
DEFAITE_B = "A3:3 G#3:3 G3:3 F#3:9 -:2"
defaite = son.mixe(son.voix(DEFAITE_M, 0, [3, 4, 5, 6, 8, 10, 12], 9), son.voix(DEFAITE_B, 1, ENV_B, 9))

d = son.diviseur
sfx = [
    ('BIP', [son.ton(2, d('A5')) + son.vol(2, 2)] * 8 + [son.vol(2, 15)]),
    ('GO', [son.ton(2, d('A6')) + son.vol(2, 1)] * 20 + [son.vol(2, 6), son.vol(2, 10), son.vol(2, 15)]),
    ('CHOC', [a + b for a, b in zip(son.glisse(2, d('C4'), d('G2'), 10, 2, 14), son.bruit(10, 5, 1, 14))]),
    ('TOUR', [son.ton(2, d(n)) + son.vol(2, 3) for n in ('E6', 'E6', 'E6', 'A6', 'A6', 'A6', 'A6', 'A6')] +
     [son.vol(2, 15)]),
    ('DEPASSE', [son.ton(2, d(n)) + son.vol(2, 5) for n in ('C#6', 'E6', 'A6')] + [son.vol(2, 15)]),
]
son.ecrit_h(HERE / 'src/son.h', {'COURSE': (course, 0), 'TITRE': (titre, 0), 'PODIUM': (podium, len(podium) - 1),
                                 'DEFAITE': (defaite, len(defaite) - 1)}, sfx, z80=False)
