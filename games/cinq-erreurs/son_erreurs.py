"""Musique et bruitages de LES 5 ERREURS (compositions originales ; ritournelle en sol majeur) -> src/son.h
(z80=True : le programme Z80 = le lecteur ultraleger seul)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 9
ENV_M = [3, 4, 5, 6, 7, 8, 9, 10]
ENV_B = [4, 6, 8, 10, 12]
MEL = ("G5:1 B5:1 D6:2 B5:2 G5:2  A5:1 B5:1 C6:2 A5:2 F#5:2  G5:2 E5:2 C5:2 E5:2  D5:6 -:2 "
       "G5:1 B5:1 D6:2 B5:2 G5:2  C6:1 B5:1 A5:2 C6:2 E6:2  D6:2 B5:2 A5:2 F#5:2  G5:6 -:2 "
       "E5:2 G5:2 C6:2 G5:2  F#5:2 A5:2 D6:2 A5:2  B5:2 G5:2 E5:2 G5:2  A5:6 -:2 "
       "B5:1 C6:1 D6:2 G6:2 D6:2  E6:1 D6:1 C6:2 B5:2 A5:2  G5:2 B5:2 A5:2 F#5:2  G5:6 -:2")
BAS = " ".join(f"{a}:2 {b}:2 " * 2 for a, b in [
    ("G2", "D3"), ("D2", "A2"), ("C3", "G3"), ("D3", "A3"), ("G2", "D3"), ("A2", "E3"), ("D3", "A3"), ("G2", "D3"),
    ("C3", "G3"), ("D3", "A3"), ("E3", "B3"), ("A2", "E3"), ("G2", "D3"), ("C3", "G3"), ("D3", "A3"), ("G2", "D3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
TIT_M = "D5:2 G5:2 B5:2 D6:4 -:2  C6:2 A5:2 F#5:2 D5:4 -:2  E5:2 G5:2 C6:2 E6:4 D6:2  B5:6 A5:2 G5:8"
TIT_B = "G3:12  D3:12  C3:12  G2:8 D3:4 G2:4"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M, 9), son.voix(TIT_B, 1, ENV_B, 9))
BRAVO_M = "G5:1 B5:1 D6:1 G6:3 D6:1 G6:6 -:3"
BRAVO_B = "G4:1 D4:1 B4:1 D5:3 B4:1 B4:6 -:3"
bravo = son.mixe(son.voix(BRAVO_M, 0, ENV_M, 8), son.voix(BRAVO_B, 1, ENV_B, 8))
PERDU_M = "D5:3 C#5:3 C5:3 B4:9 -:2"
PERDU_B = "G3:3 F#3:3 F3:3 E3:9 -:2"
perdu = son.mixe(son.voix(PERDU_M, 0, ENV_M + [11, 12], 10), son.voix(PERDU_B, 1, ENV_B, 10))
FIN_M = "G5:2 B5:2 D6:2 G6:6  F#6:2 E6:2 D6:2 B5:6  C6:2 E6:2 A5:2 F#5:2  G5:12 -:4"
FIN_B = "G3:6 D3:6 B2:6 D3:6 C3:6 A2:6 D3:6 -:6"
fin = son.mixe(son.voix(FIN_M, 0, ENV_M, 8), son.voix(FIN_B, 1, ENV_B, 8))

d = son.diviseur
sfx = [
    ('TROUVE', [son.ton(2, d(n)) + son.vol(2, v) for n, v in (('C6', 1), ('C6', 2), ('E6', 1), ('E6', 2), ('G6', 1),
                                                              ('G6', 2), ('C7', 1), ('C7', 3), ('C7', 6), ('C7', 9),
                                                              ('C7', 12))]),
    ('RATE', [a + b for a, b in zip(son.glisse(2, d('C4'), d('F3'), 12, 2, 12), son.bruit(12, 5, 6, 14))]),
    ('INDICE', [son.ton(2, d(n)) + son.vol(2, 3) for n in ('A6', 'A6', 'E6', 'E6', 'A6', 'A6', 'E6', 'E6')] +
     [son.vol(2, 15)]),
    ('TIC', [son.ton(2, d('E7')) + son.vol(2, 4), son.vol(2, 10), son.vol(2, 15)]),
    ('BIP', [son.ton(2, d('G6')) + son.vol(2, 4)] * 3 + [son.vol(2, 15)]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'BRAVO': (bravo, len(bravo) - 1),
                                 'PERDU': (perdu, len(perdu) - 1), 'FIN': (fin, len(fin) - 1)}, sfx, z80=True)
