"""Musique et bruitages de ROUTE (compositions originales, sol majeur, entrainant) -> src/son.h."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 7    # croche = 7 images
ENV_M = [2, 2, 3, 4, 5, 6, 7, 8]
ENV_B = [3, 4, 6, 8, 10, 12]
MEL = ("G4:2 B4:2 D5:2 G5:2  F#5:2 D5:2 E5:4  D5:2 B4:2 C5:2 A4:2  B4:6 -:2 "
       "G4:2 B4:2 D5:2 G5:2  A5:2 G5:2 F#5:4  E5:2 C5:2 D5:2 F#5:2  G5:6 -:2 "
       "E5:2 E5:2 G5:2 E5:2  D5:2 D5:2 B4:4  C5:2 C5:2 E5:2 C5:2  B4:2 A4:2 G4:4 "
       "E5:2 E5:2 G5:2 B5:2  A5:2 G5:2 F#5:2 E5:2  D5:2 F#5:2 A5:2 F#5:2  G5:6 -:2")
BAS = " ".join(f"{r}:2 {o}:2 {r}:2 {o}:2" for r, o in [
    ("G2", "G3"), ("D3", "D4"), ("C3", "C4"), ("G2", "G3"), ("G2", "G3"), ("D3", "D4"), ("C3", "C4"), ("G2", "G3"),
    ("C3", "C4"), ("G2", "G3"), ("A2", "A3"), ("D3", "D4"), ("C3", "C4"), ("A2", "A3"), ("D3", "D4"), ("G2", "G3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
fin_m = "G4:1 B4:1 D5:1 G5:1 B5:1 D6:6 -:2"
fin_b = "G2:1 D3:1 G3:1 B3:1 D4:1 G4:6 -:2"
fin = son.mixe(son.voix(fin_m, 0, ENV_M, 7), son.voix(fin_b, 1, ENV_B, 7))
rate_m = "D5:2 C#5:2 C5:2 B4:8 -:2"
rate_b = "G3:2 F#3:2 F3:2 E3:8 -:2"
rate = son.mixe(son.voix(rate_m, 0, ENV_M + [9, 10, 11], 9), son.voix(rate_b, 1, ENV_B, 9))
d = son.diviseur
sfx = [
    ('BIP', [son.ton(2, d('A5')) + son.vol(2, 2)] * 8 + [son.vol(2, 15)]),
    ('GO', [son.ton(2, d('A6')) + son.vol(2, 1)] * 20 + [son.vol(2, v) for v in range(2, 15)]),
    ('CHOC', [a + b for a, b in zip(son.glisse(2, d('C3'), d('G2'), 12, 1, 12), son.bruit(12, 4, 0, 14))]),
    ('ETAPE', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('C6', 'C6', 'C6', 'C6', 'E6', 'E6', 'E6', 'E6', 'G6', 'G6', 'G6', 'G6')]
     + [son.ton(2, d('C7')) + son.vol(2, v) for v in (2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12)]),
    ('DEPASSE', son.glisse(2, d('E5'), d('E6'), 8, 4, 9)),
    ('HERBE', son.bruit(4, 6, 8, 12)),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'FIN': (fin, len(fin) - 1), 'RATE': (rate, len(rate) - 1)}, sfx, z80=False)
