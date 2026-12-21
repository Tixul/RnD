"""Musique et bruitages de SPECTRE (compositions originales ; valse hantee en re mineur) -> src/son.h
(z80=True : le programme Z80 = le lecteur ultraleger seul). Les voix echantillonnees (gemissement,
rire) passent par le DAC (pcm_spectre.py), pas par le PSG."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
import son  # noqa: E402

T = 8
ENV_M = [3, 4, 4, 5, 6, 7, 8, 9, 10]
ENV_B = [4, 6, 8, 10, 12]

# valse a 3 temps (une mesure = 6 unites) : theme, reprise, pont en fa majeur, retour
MEL = ("A4:2 D5:2 F5:2  E5:3 D5:1 C#5:2  D5:2 A4:2 F4:2  E4:6 "
       "A4:2 D5:2 F5:2  G5:3 F5:1 E5:2  F5:2 E5:2 C#5:2  D5:6 "
       "C5:2 F5:2 A5:2  G5:3 F5:1 E5:2  F5:2 D5:2 A#4:2  A4:6 "
       "A#4:2 D5:2 G5:2  F5:3 E5:1 D5:2  C#5:2 E5:2 A4:2  D5:6")
BAS = " ".join(f"{a}:2 {b}:2 {b}:2 " for a, b in [
    ("D3", "A3"), ("A2", "E3"), ("D3", "A3"), ("A2", "C#3"), ("D3", "A3"), ("A#2", "G3"), ("A2", "E3"), ("D3", "A3"),
    ("F2", "C3"), ("C3", "G3"), ("A#2", "F3"), ("F2", "C3"), ("G2", "D3"), ("A#2", "G3"), ("A2", "E3"), ("D3", "A3")])
jeu = son.mixe(son.voix(MEL, 0, ENV_M, T), son.voix(BAS, 1, ENV_B, T))

TIT_M = "D5:6 F5:6  E5:4 D5:2 C#5:6  D5:3 E5:3 F5:3 G5:3  A5:12  A#5:6 A5:6  G5:4 F5:2 E5:6  F5:4 E5:2 C#5:6  D5:12"
TIT_B = "D3:12 A2:12 D3:12 F2:12 G2:12 C3:12 A2:12 D3:12"
titre = son.mixe(son.voix(TIT_M, 0, ENV_M + [10, 11], 10), son.voix(TIT_B, 1, ENV_B, 10))

SORT_M = "D5:1 F5:1 A5:1 D6:3 C#6:1 D6:5 -:2"
SORT_B = "D4:1 A3:1 F4:1 A4:3 E4:1 F4:5 -:2"
sortie = son.mixe(son.voix(SORT_M, 0, ENV_M, 8), son.voix(SORT_B, 1, ENV_B, 8))
MORT_M = "A4:3 F4:3 D4:3 C#4:6 D4:9 -:2"
MORT_B = "D3:3 A#2:3 G2:3 A2:6 D2:9 -:2"
mort = son.mixe(son.voix(MORT_M, 0, ENV_M + [11, 12, 13], 10), son.voix(MORT_B, 1, ENV_B, 10))
VIC_M = "D5:2 F5:2 A5:2 D6:6  C6:2 A#5:2 A5:2 G5:6  A5:2 C#6:2 E6:2 D6:12 -:4"
VIC_B = "D3:6 A3:6 C3:6 G3:6 A2:6 E3:6 D3:6 -:4"
victoire = son.mixe(son.voix(VIC_M, 0, ENV_M, 8), son.voix(VIC_B, 1, ENV_B, 8))

d = son.diviseur
sfx = [
    ('FEU', [son.ton(2, d(n)) + son.vol(2, v) for n, v in (('A6', 2), ('A6', 3), ('D7', 2), ('D7', 3), ('F#7', 3),
                                                           ('F#7', 6), ('F#7', 9), ('F#7', 12))]),
    ('FLASH', [a + b for a, b in zip(son.glisse(2, d('C5'), d('C7'), 14, 2, 12), son.bruit(14, 5, 3, 14))]),
    ('VIDE', [son.ton(2, d('C4')) + son.vol(2, 6), son.ton(2, d('C4')) + son.vol(2, 10), son.vol(2, 15)]),
    ('TONNERRE', son.bruit(50, 6, 0, 15)),
    ('AIE', [a + b for a, b in zip(son.glisse(2, d('A4'), d('A2'), 16, 1, 10), son.bruit(16, 6, 2, 14))]),
    ('VOILE', [son.ton(2, d('E6')) + son.vol(2, 4), son.ton(2, d('A6')) + son.vol(2, 4), son.vol(2, 15)]),
]
son.ecrit_h(HERE / 'src/son.h', {'JEU': (jeu, 0), 'TITRE': (titre, 0), 'SORTIE': (sortie, len(sortie) - 1),
                                 'MORT': (mort, len(mort) - 1), 'VICTOIRE': (victoire, len(victoire) - 1)},
            sfx, z80=True)
