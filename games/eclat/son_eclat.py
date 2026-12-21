"""Musique d'ECLAT (composition originale, mi mineur, rapide) -> src/son.h, lecteur Z80 ultraleger
(..\\son.py). Les bruitages sont echantillonnes et mixes sur le DAC (pcm.py), sauf le tir (PSG, ici)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 5    # double-croche... croche = 5 images
ENV_M = [2, 2, 3, 3, 4, 5, 6, 7, 8]
ENV_B = [3, 5, 7, 9, 11]
MEL = ("E5:3 B4:1 E5:2 G5:2  F#5:2 E5:2 D5:2 B4:2  C5:3 A4:1 C5:2 E5:2  D5:4 B4:4 "
       "E5:3 B4:1 E5:2 G5:2  A5:2 G5:2 F#5:2 D5:2  E5:2 D5:2 B4:2 G4:2  A4:2 B4:2 E5:4 "
       "G5:3 F#5:1 E5:2 D5:2  E5:2 G5:2 B5:4  A5:3 G5:1 F#5:2 E5:2  F#5:4 D5:4 "
       "G5:3 F#5:1 E5:2 G5:2  A5:2 B5:2 A5:2 F#5:2  G5:2 F#5:2 D5:2 B4:2  E5:6 -:2")
BAS = " ".join(f"{a}:1 {a}:1 {b}:1 {a}:1 " * 2 for a, b in [
    ("E2", "E3"), ("D3", "D4"), ("A2", "A3"), ("B2", "B3"), ("E2", "E3"), ("D3", "D4"), ("C3", "C4"), ("B2", "B3"),
    ("C3", "C4"), ("G2", "G3"), ("D3", "D4"), ("B2", "B3"), ("C3", "C4"), ("D3", "D4"), ("B2", "B3"), ("E2", "E3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
fin = son.mixe(son.voix("B4:2 G4:2 E4:2 D#4:8 -:2", 0, ENV_M + [10, 11, 12], 9),
               son.voix("E3:2 C3:2 A2:2 B2:8 -:2", 1, ENV_B, 9))
d = son.diviseur
# le TIR, tres frequent, reste sur le PSG (voix 2) : le mixer en PCM couterait ~12 lignes par bloc
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'FIN': (fin, len(fin) - 1)},
            [('TIR', son.glisse(2, d('C6'), d('C5'), 4, 4, 10))])
