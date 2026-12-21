"""Musique et bruitages d'ABYSSE (compositions originales) -> src/son.h.
Musique des profondeurs en mi mineur (dorien sur le pont), lente, arpeges graves ; fanfare de
sortie ; theme de naufrage. z80=False : le programme Z80 vient de z80_abysse.py (le meme Z80
fait la musique, le phare et les chemins)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 10   # croche = 10 images : lent, l'eau est lourde
ENV_M = [4, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8]
ENV_B = [5, 6, 7, 8, 9, 10]

MEL = ("E5:4 G5:2 F#5:2  E5:2 D5:2 B4:4  C5:4 D5:2 E5:2  B4:6 -:2 "
       "E5:4 G5:2 A5:2  B5:3 A5:1 G5:2 F#5:2  G5:2 F#5:2 D5:2 E5:2  E5:6 -:2 "
       "A5:4 G5:2 F#5:2  G5:3 F#5:1 E5:2 D5:2  C#5:2 E5:2 A5:2 G5:2  F#5:6 -:2 "
       "B5:4 A5:2 G5:2  F#5:2 E5:2 D5:2 F#5:2  E5:2 D5:2 B4:2 D5:2  E5:8")
ARP = [("E3", "B3", "G3"), ("E3", "B3", "G3"), ("C3", "G3", "E3"), ("B2", "F#3", "D#3"),
       ("E3", "B3", "G3"), ("G2", "D3", "B2"), ("C3", "G3", "E3"), ("E3", "B3", "G3"),
       ("A2", "E3", "C#3"), ("E3", "B3", "G3"), ("A2", "E3", "C#3"), ("D3", "A3", "F#3"),
       ("B2", "F#3", "D3"), ("E3", "B3", "G3"), ("C3", "G3", "E3"), ("E3", "B3", "G3")]
BAS = " ".join(f"{a}:1 {b}:1 {c}:1 {b}:1 " * 2 for a, b, c in ARP)

jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))
SORT_M = "B4:1 E5:1 G5:1 B5:2 A5:1 B5:6 -:2"
SORT_B = "E3:1 B3:1 E4:1 G4:2 F#4:1 G4:6 -:2"
sortie = son.mixe(son.voix(SORT_M, 0, ENV_M, 8), son.voix(SORT_B, 1, ENV_B, 8))
MORT_M = "B4:2 G4:2 E4:2 D#4:2 E4:8 -:2"
MORT_B = "E3:2 C3:2 A2:2 B2:2 E2:8 -:2"
mort = son.mixe(son.voix(MORT_M, 0, ENV_M + [9, 10, 11, 12, 13], 12), son.voix(MORT_B, 1, ENV_B, 12))

d = son.diviseur
sfx = [
    ('PERLE', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('E6', 'E6', 'G6', 'G6', 'B6', 'B6', 'E7', 'E7')] +
     [son.vol(2, v) for v in (3, 4, 5, 6, 8, 10, 12, 15)]),
    ('PILE', son.glisse(2, d('C5'), d('C7'), 14, 2, 9)),
    ('CHOC', [a + b for a, b in zip(son.glisse(2, d('C4'), d('C2'), 16, 1, 12), son.bruit(16, 6, 2, 14))]),
    ('COFFRE', [son.ton(2, d(n)) + son.vol(2, 2) for n in ('E5', 'E5', 'E5', 'G#5', 'G#5', 'G#5', 'B5', 'B5', 'B5')] +
     son.glisse(2, d('E6'), d('E6'), 12, 2, 12)),
    ('REFUS', [son.ton(2, d('C3')) + son.vol(2, 3)] * 6 + [son.vol(2, 15)] * 3 + [son.ton(2, d('C3')) + son.vol(2, 3)] * 6),
    ('CLIC', [son.ton(2, d('A6')) + son.vol(2, 4), son.vol(2, 8), son.vol(2, 15)]),
    ('ALERTE', [son.ton(2, d('E2')) + son.vol(2, 2)] * 4 + [son.vol(2, 9)] * 2 + [son.ton(2, d('E2')) + son.vol(2, 3)] * 4 +
     [son.vol(2, v) for v in (6, 9, 12, 15)]),
    ('OUVERT', son.glisse(2, d('E5'), d('E6'), 10, 2, 4) + son.glisse(2, d('B5'), d('B6'), 10, 2, 12)),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'SORTIE': (sortie, len(sortie) - 1),
                                 'MORT': (mort, len(mort) - 1)}, sfx, z80=False)
