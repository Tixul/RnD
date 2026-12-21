"""Musique et bruitages de CREPUSCULE (compositions originales, re mineur) -> src/son.h
(z80=True : le programme Z80 = le lecteur ultraleger seul). Basses >= sol 2 (diviseur PSG <= 1023)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

ENV_M = [3, 4, 5, 6, 7, 8, 9, 10]
ENV_B = [4, 6, 8, 10, 12]


def basse(racines, n=2):
    return " ".join(f"{a}:{n} {b}:{n} " * (4 // n) for a, b in racines)


# niveau : 128 temps (tempo 7)
JEU_M = ("D5:2 F5:2 A5:2 D6:2  C6:2 A5:2 F5:2 A5:2  A#5:2 G5:2 D5:2 G5:2  A5:6 -:2 "
         "D5:2 F5:2 A5:2 D6:2  E6:2 D6:2 C6:2 A5:2  A#5:2 A5:2 G5:2 E5:2  D5:6 -:2 "
         "F5:2 A5:2 C6:2 F6:2  E6:2 C6:2 A5:2 C6:2  D6:2 A#5:2 G5:2 A#5:2  A5:6 -:2 "
         "A#5:2 A5:2 G5:2 F5:2  E5:2 F5:2 G5:2 A5:2  A#5:2 G5:2 E5:2 C#5:2  D5:6 -:2")
JEU_B = basse([("D3", "A3"), ("F3", "C4"), ("G2", "D3"), ("A2", "E3"), ("D3", "A3"), ("C3", "G3"), ("G2", "D3"),
               ("D3", "A3"), ("F3", "C4"), ("C3", "G3"), ("A#2", "F3"), ("A2", "E3"), ("A#2", "F3"), ("C3", "G3"),
               ("A2", "E3"), ("D3", "A3")])
jeu = son.mixe(son.voix(JEU_M, 0, ENV_M, 7), son.voix(JEU_B, 1, ENV_B, 7))

# boss : 64 temps (tempo 6)
BOSS_M = ("D5:1 D5:1 D6:2 D5:1 D5:1 C6:2 D5:1 D5:1 A#5:2 A5:2 G#5:2 "
          "D5:1 D5:1 D6:2 D5:1 D5:1 C6:2 A#5:2 A5:2 G5:2 A5:2 "
          "C5:1 C5:1 C6:2 C5:1 C5:1 A#5:2 C5:1 C5:1 A5:2 G5:2 F#5:2 "
          "G5:2 A5:2 A#5:2 C6:2 C#6:4 A5:4")
BOSS_B = "D3:1 D4:1 " * 16 + "C3:1 C4:1 " * 8 + "A2:1 A3:1 " * 8
boss = son.mixe(son.voix(BOSS_M, 0, ENV_M, 6), son.voix(BOSS_B, 1, ENV_B, 6))

TIT_M = "A5:4 D6:4 F6:4 E6:4  D6:4 C6:4 A5:8  A#5:4 A5:4 G5:4 F5:4  E5:8 A5:8"
TIT_B = "D3:16 F3:8 C3:8 G2:16 A2:16"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M, 9), son.voix(TIT_B, 1, ENV_B, 9))

PERDU_M = "A5:3 G#5:3 G5:3 F#5:9 -:2"
PERDU_B = "D3:3 C#3:3 C3:3 B2:9 -:2"
perdu = son.mixe(son.voix(PERDU_M, 0, ENV_M + [11, 12], 10), son.voix(PERDU_B, 1, ENV_B, 10))
FIN_M = "D5:2 F#5:2 A5:2 D6:6 C#6:2 D6:2 E6:2 F#6:8 -:4"
FIN_B = "D3:6 A2:6 D3:6 A2:4 D3:4 -:4"
fin = son.mixe(son.voix(FIN_M, 0, ENV_M, 8), son.voix(FIN_B, 1, ENV_B, 8))

d = son.diviseur
sfx = [
    ('TIR', [son.ton(2, d('A6')) + son.vol(2, 10), son.vol(2, 13), son.vol(2, 15)]),
    ('TOUCHE', [son.ton(2, d('E6')) + son.vol(2, 6), son.ton(2, d('C6')) + son.vol(2, 9), son.vol(2, 15)]),
    ('EXPLO', [a + b for a, b in zip(son.glisse(2, d('G4'), d('C3'), 14, 4, 14), son.bruit(14, 4, 2, 14))]),
    ('MORT', [a + b for a, b in zip(son.glisse(2, d('C6'), d('G2'), 30, 1, 14), son.bruit(30, 5, 1, 15))]),
    ('BOSS_TOUCHE', son.bruit(4, 6, 6, 13)),
    ('BOSS_MORT', [a + b for a, b in zip(son.glisse(2, d('D5'), d('G2'), 50, 0, 15), son.bruit(50, 4, 0, 15))]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'BOSS': (boss, 0), 'TITRE': (titre, 0),
                                 'PERDU': (perdu, len(perdu) - 1), 'FIN': (fin, len(fin) - 1)}, sfx, z80=True)
