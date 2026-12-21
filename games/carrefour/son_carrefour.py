"""Musique et bruitages de CARREFOUR (compositions originales, fa majeur, sautillant) -> src/son.h."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 6    # croche = 6 images
ENV_M = [2, 3, 4, 5, 6, 7, 8, 9]
ENV_B = [3, 5, 7, 9, 11, 13]
MEL = ("F4:1 -:1 A4:1 C5:1 F5:2 E5:1 D5:1  C5:2 A4:2 C5:4  Bb4:1 -:1 G4:1 Bb4:1 D5:2 C5:1 Bb4:1  A4:2 F4:2 A4:4 "
       "F4:1 -:1 A4:1 C5:1 F5:2 G5:1 A5:1  G5:2 E5:2 C5:4  D5:1 E5:1 F5:1 D5:1 C5:2 Bb4:1 G4:1  F4:6 -:2 "
       "A5:2 A5:1 G5:1 F5:2 C5:2  D5:2 F5:2 C5:4  Bb4:2 Bb4:1 A4:1 G4:2 C5:2  A4:2 F4:2 C5:4 "
       "A5:2 A5:1 G5:1 F5:2 A5:2  Bb5:2 A5:1 G5:1 F5:2 D5:2  C5:2 E5:2 G5:2 E5:2  F5:6 -:2")
BAS = " ".join(f"{r}:2 {o}:2 {r}:2 {o}:2" for r, o in [
    ("F2", "C3"), ("F2", "C3"), ("A#2", "F3"), ("F2", "C3"), ("F2", "C3"), ("C3", "G3"), ("A#2", "C3"), ("F2", "C3"),
    ("F2", "C3"), ("A#2", "F3"), ("G2", "C3"), ("F2", "C3"), ("F2", "C3"), ("A#2", "F3"), ("C3", "G3"), ("F2", "C3")])
MEL = MEL.replace('Bb', 'A#')
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
fin = son.mixe(son.voix("C5:1 F5:1 A5:1 C6:1 A5:1 C6:6 -:2", 0, ENV_M, 7),
               son.voix("F2:1 C3:1 F3:1 A3:1 F3:1 F3:6 -:2", 1, ENV_B, 7))
perdu = son.mixe(son.voix("C5:2 B4:2 A#4:2 A4:8 -:2", 0, ENV_M + [10, 11, 12], 9),
                 son.voix("F3:2 E3:2 D#3:2 D3:8 -:2", 1, ENV_B, 9))
d = son.diviseur
sfx = [
    ('HOP', son.glisse(2, d('C5'), d('G5'), 4, 3, 8)),
    ('CHOC', [a + b for a, b in zip(son.glisse(2, d('G3'), d('C3'), 14, 1, 14), son.bruit(14, 4, 0, 14))]),
    ('ARRIVEE', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('F5', 'F5', 'F5', 'A5', 'A5', 'A5', 'C6', 'C6', 'C6')]
     + [son.ton(2, d('F6')) + son.vol(2, v) for v in (2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)]),
    ('KLAXON', [son.ton(2, d('A4')) + son.vol(2, 3)] * 6 + [son.vol(2, 15)] * 2 + [son.ton(2, d('A4')) + son.vol(2, 3)] * 8
     + [son.vol(2, 15)]),
    ('BIP', [son.ton(2, d('E6')) + son.vol(2, 3)] * 5 + [son.vol(2, 15)]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'FIN': (fin, len(fin) - 1), 'PERDU': (perdu, len(perdu) - 1)}, sfx)
