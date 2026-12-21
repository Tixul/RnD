"""NADIR - theme de Nour et morceaux TITRE, DENTS, STATION (compositions originales).

THEME DE NOUR, 6 notes, la mineur :   A4  E5  C5  D5  B4  E4      rythme 3 3 2 / 2 2 4
Une quinte qui s'envole, un repli, puis une quinte qui retombe dans l'ombre. Ses deux bouts sont en miroir :
l'Heliostat pourra le retourner (A4 D4 F4 E4 G4 D5).
1re tete (A4 E5 D5 B4 C5 F4) ECARTEE : meme contour sur 5 notes que Over the Rainbow (controle.py).

    python -B morceaux.py     -> musique/sortie/nadir_musique.h, *.wav, mesures.json
"""
import json
from pathlib import Path
import numpy as np
import nadir_son as S
import son_labo as L

ICI = Path(__file__).resolve().parent
OUT = ICI / 'sortie'
THEME_A, THEME_B = 'A4:3 E5:3 C5:2', 'D5:2 B4:2 E4:4'
ACC = {'Am': ('A2', 'E3', 'C4', 'A3'), 'F': ('F3', 'C4', 'A4', 'F4'), 'Dm': ('D3', 'A3', 'F4', 'D4'),
       'G': ('G2', 'D3', 'B3', 'G3'), 'E': ('E3', 'B3', 'G#4', 'E4'), 'Em': ('E3', 'B3', 'G4', 'E4'),
       'C': ('C3', 'G3', 'E4', 'C4'), 'A#m': ('A#2', 'F3', 'C#4', 'A#3'), 'Bm': ('B2', 'F#3', 'D4', 'B3'), 'Cm': ('C3', 'G3', 'D#4', 'C4'),
       'D#m': ('D#3', 'A#3', 'F#4', 'D#4'), 'A': ('A2', 'E3', 'C#4', 'A3'), 'A#': ('A#2', 'F3', 'D4', 'A#3')}

# ---- TITRE : theme nu, puis porte par des arpeges lents. Croche = 24 images (75 a la noire). 3 voix.
T_TITRE = 24
TI_INTRO = [THEME_A, THEME_B, 'A4:3 E5:3 G5:2', 'E5:8']
TI_A = [THEME_A, THEME_B, 'A4:3 E5:3 G5:2', 'E5:8',
        'F5:3 E5:1 D5:2 C5:2', 'D5:3 B4:3 G4:2', 'B4:2 C5:2 A4:4', 'G#4:4 B4:4']
TI_B = ['E5:3 G5:3 C6:2', 'B5:4 G5:4', 'A5:3 C6:3 A5:2', 'G5:6 E5:2',
        'F5:3 A5:3 G5:2', 'E5:4 C5:4', 'A4:3 F5:3 E5:2', 'B4:3 G#4:5']
TI_C = [THEME_A, THEME_B, 'D5:3 C5:1 B4:2 G#4:2', 'A4:8']
AC_A = ['Am', 'Em', 'Am', 'C', 'Dm', 'G', 'Am', 'E']
AC_B = ['C', 'G', 'F', 'C', 'Dm', 'Am', 'F', 'E']
AC_C = ['Am', 'Em', 'E', 'Am']


def titre():
    doux = S.Timbre([5, 4, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6, 7, 7, 7, 8], vib=4, vib_t=30)
    basse = S.Timbre([6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11], pan=(2, 0))
    halo = S.Timbre([7, 7, 8, 8, 9, 9, 10, 10, 11], pan=(0, 3))
    mel = ' '.join(TI_INTRO + TI_A + TI_B + TI_C)
    bas = ['-:8'] * 4
    for a in AC_A + AC_B + AC_C:
        r, q, t, o = ACC[a]
        bas.append(f'{r}:2 {q}:2 {t}:2 {q}:2')
    # voix 2 : echo du theme nu (retard 1 croche), contretemps en A, arpege continu en B
    v2 = ['-:1 ' + ' '.join(TI_INTRO[:-1]) + ' E5:7']
    for a in AC_A + AC_C[:0]:
        r, q, t, o = ACC[a]
        v2.append(f'-:1 {t}:1 -:1 {o}:1 -:1 {t}:1 -:1 {o}:1')
    for a in AC_B:
        r, q, t, o = ACC[a]
        v2.append(f'{o}:1 {t}:1 {q}:1 {t}:1 ' * 2)
    for a in AC_C:
        r, q, t, o = ACC[a]
        v2.append(f'-:1 {t}:1 -:1 {o}:1 -:1 {t}:1 -:1 {o}:1')
    T = T_TITRE
    return S.mixe(S.voix(mel, 0, doux, T), S.voix(' '.join(bas), 1, basse, T), S.voix(' '.join(v2), 2, halo, T)), 4 * 8 * T   # la reprise saute l'introduction


# ---- DENTS : le theme tient en UNE mesure syncopee 3 3 2 2 2 4. Double croche = 6 images (150 a la noire).
# Voix 0 et 1 + batterie au bruit ; voix 2 libre pour les bruitages.
T_DENTS = 6
TH = 'A4:3 E5:3 C5:2 D5:2 B4:2 E4:4'
DE_A = [(TH, 'Am Em'), ('G4:3 B4:3 D5:2 E5:8', 'G Em'), ('A4:3 E5:3 G5:2 E5:2 F5:2 C5:4', 'Am F'),
        ('D5:3 B4:3 G#4:2 B4:8', 'E E'), (TH, 'Am Em'), ('G4:3 B4:3 D5:2 G5:8', 'G Em'),
        ('A5:3 G5:3 E5:2 F5:2 E5:2 D5:4', 'Am Dm'), ('E5:4 B4:4 A4:6 -:2', 'E Am')]
DE_B = [('C5:6 A5:6 G5:4', 'F F'), ('E5:12 D5:2 C5:2', 'C C'), ('D5:6 B5:6 A5:4', 'G G'), ('G5:8 E5:8', 'Em Em'),
        ('F5:6 C6:6 B5:4', 'F F'), ('A5:4 G5:4 E5:8', 'C Am'), ('D5:3 F5:3 A5:2 G#5:8', 'Dm E'),
        ('B5:2 G#5:2 E5:4 -:8', 'E E')]
DE_C = [('A4:3 E5:3 C5:10', 'Am Am'), ('D5:2 B4:2 E4:12', 'Em Em'), ('A4:3 E5:3 F5:10', 'Dm Dm'),
        ('E5:2 D5:2 G#4:12', 'E E'), ('C5:3 G5:3 F5:10', 'C F'), ('D5:2 E5:2 A4:12', 'Am Am'),
        ('D5:3 A5:3 G#5:10', 'Dm E'), ('B5:4 A5:4 G#5:4 E5:4', 'E E')]


def dents():
    lead = S.Timbre([3, 2, 2, 3, 3, 4, 4, 5, 5, 5, 6], vib=5, vib_t=20)
    basse = S.Timbre([4, 5, 5, 6, 7, 8, 9], coupe=1)
    galop = lambda a: '{0}:2 {0}:1 {0}:1 {3}:2 {1}:2'.format(*ACC[a])
    creux = lambda a: '{0}:3 {0}:3 {1}:2'.format(*ACC[a])
    mel, bas, bat = ['-:64'], [], []
    for a in ('Am', 'Am', 'F', 'E'):
        bas += [galop(a), galop(a)]
    bat += ['K:4 H:4 K:4 H:4'] * 3 + ['K:4 S:4 S:2 S:2 S:2 S:2']
    std, relance = 'K:2 H:2 S:2 H:1 K:1 K:2 H:2 S:2 H:2', 'K:2 H:2 S:2 H:1 K:1 S:2 K:2 S:1 S:1 S:2'
    for sec in (DE_A, DE_B, DE_C, DE_A):
        for i, (m, acc) in enumerate(sec):
            assert S.pas(m) == 16, m
            mel.append(m)
            bas += [(creux if sec is DE_C else galop)(a) for a in acc.split()]
            if sec is DE_C:
                bat.append('K:6 H:2 S:6 k:2' if i < 7 else relance)
            else:
                bat.append(relance if i % 4 == 3 else std)
    T = T_DENTS
    # la boucle reprend APRES l'introduction (4 mesures de 16 pas)
    return S.mixe(S.voix(' '.join(mel), 0, lead, T), S.voix(' '.join(bas), 1, basse, T),
                  S.batterie(' '.join(bat), T)), 4 * 16 * T


# ---- STATION : le theme une octave plus bas, etouffe, troue de silences ; un coeur grave ; des gouttes de metal.
T_STATION = 20
ST = [(THEME_A.replace('4', '3').replace('5', '4'), 'A2'), ('D4:2 B3:2 E3:4', 'E3'), ('-:5 E6!:1 -:1 B5!:1', 'A2'),
      ('-:8', 'A2'), ('A3:3 E4:3 F4:2', 'A2'), ('E4:2 D#4:2 B3:4', 'B2'), ('-:3 C6!:1 -:4', 'A2'),
      ('-:6 F5!:1 -:1', 'A2'), ('D4:3 A4:3 G4:2', 'D3'), ('E4:2 F4:2 A#3:4', 'A#2'), ('-:4 D6!:1 A5!:1 -:2', 'D3'),
      ('-:8', 'D3'), ('C4:3 B3:3 G#3:2', 'E3'), ('A3:8', 'A2'), ('-:2 E6!:1 -:5', 'A2'), ('-:8', 'A2')]


def station():
    voile = S.Timbre([6, 5, 4, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6, 7], vib=6, vib_t=24)
    coeur = S.Timbre([2, 3, 4, 6, 7, 8, 10, 11, 13, 15], coupe=0)
    mel = ' '.join(m for m, _ in ST)
    bas = ' '.join(f'{b}:1 {b}:2 -:5' for _, b in ST)
    return S.mixe(S.voix(mel, 0, voile, T_STATION), S.voix(bas, 1, coeur, T_STATION)), 0


# ---- VERRE : le theme presse, notes martelees, 180 a la noire. En C il monte d'un demi-ton toutes les deux mesures : l'aube gagne.
T_VERRE = 5
VE_A = [('A4:2 A4:1 E5:2 E5:1 C5:2 D5:2 B4:2 E4:2 G4:2', 'Am Em'), ('A4:2 A4:1 E5:2 E5:1 G5:2 F5:2 E5:2 C5:4', 'Am F'),
        ('D5:2 D5:1 A5:2 A5:1 F5:2 G5:2 E5:2 A4:2 C5:2', 'Dm Am'), ('B4:3 D5:3 G#4:2 B4:2 E5:2 G#5:4', 'E E'),
        ('A4:2 A4:1 E5:2 E5:1 C5:2 D5:2 B4:2 E4:2 G4:2', 'Am Em'), ('A4:2 A4:1 E5:2 E5:1 G5:2 A5:2 G5:2 E5:4', 'Am C'),
        ('F5:3 A5:3 G5:2 F5:2 E5:2 D5:4', 'Dm G'), ('B5:3 G#5:3 E5:2 A4:6 -:2', 'E Am')]
VE_B = [('C6:6 A5:6 G5:4', 'F F'), ('B5:6 G5:6 D5:4', 'G G'), ('C6:3 B5:3 A5:2 E5:8', 'Am Am'), ('G5:4 E5:4 C5:4 G5:4', 'C C'),
        ('A5:6 F5:6 E5:4', 'Dm Dm'), ('D6:6 B5:6 A5:4', 'G G'), ('G#5:3 B5:3 E5:2 G#5:8', 'E E'), ('E5:1 E5:1 -:2 E5:1 E5:1 -:2 G#5:2 G#5:2 B5:4', 'E E')]
VE_C = [('A4:3 E5:3 C5:2 A4:3 E5:3 C5:2', 'Am Am'), ('D5:2 B4:2 E4:2 B4:2 G4:4 -:4', 'Em Em'), ('A#4:3 F5:3 C#5:2 A#4:3 F5:3 C#5:2', 'A#m A#m'),
        ('A#4:1 C#5:1 F5:2 A#5:4 F5:4 C#5:4', 'A#m A#m'), ('B4:3 F#5:3 D5:2 B4:3 F#5:3 D5:2', 'Bm Bm'), ('B4:1 D5:1 F#5:2 B5:4 F#5:4 D5:4', 'Bm Bm'),
        ('C5:3 G5:3 D#5:2 C5:3 G5:3 D#5:2', 'Cm Cm'), ('B5:4 G#5:4 E5:2 G#5:2 B5:4', 'E E')]


def baisse(im, n):
    """tout le morceau n crans plus bas (2 dB par cran ; n < 0 = plus fort ; un silence reste un silence) : seuls les octets de volume changent, l'equilibre des voix reste"""
    f = lambda l: [b & 0xF0 | max(0, min(15, (b & 15) + n)) if b & 0x90 == 0x90 and b & 15 != 15 else b for b in l]
    return [(f(d), f(g)) for d, g in im]


def verre():
    lead = S.Timbre([3, 2, 2, 3, 4, 4, 5, 5, 6], vib=5, vib_t=16, coupe=1); basse = S.Timbre([4, 5, 6, 7, 9, 11], coupe=1)
    moteur = lambda a: '{0}:1 {0}:1 {3}:1 {0}:1 {0}:1 {0}:1 {1}:1 {3}:1'.format(*ACC[a])
    mel, bas, bat = ['-:32'], [moteur('Am')] * 4, ['K:2 H:2 K:2 H:2 K:2 H:2 K:2 H:2', 'K:2 H:2 K:2 H:2 S:1 S:1 S:2 S:1 S:1 S:1 S:1']
    std, rel = 'K:2 H:1 H:1 S:2 K:1 K:1 K:2 H:1 K:1 S:2 H:2', 'K:2 H:1 H:1 S:2 K:1 K:1 S:1 S:1 S:2 S:1 S:1 S:1 S:1'
    for sec in (VE_A, VE_B, VE_C, VE_A):
        for i, (m, acc) in enumerate(sec):
            assert S.pas(m) == 16, m
            mel.append(m); bas += [moteur(a) for a in acc.split()]; bat.append(rel if i % 4 == 3 else std)
    return baisse(S.mixe(S.voix(' '.join(mel), 0, lead, T_VERRE), S.voix(' '.join(bas), 1, basse, T_VERRE), S.batterie(' '.join(bat), T_VERRE)), 1), 2 * 16 * T_VERRE


# ---- HELIOSTAT : le theme RETOURNE (les intervalles inverses : A4 D4 F4 E4 G4 D5), lourd, sur une basse qui frotte (A / A#).
# En C, Nour essaie de reprendre son theme a l'endroit ; la machine la coupe une octave plus haut.
T_HELIO = 7
INV = 'A4:3 D4:3 F4:2 E4:2 G4:2 D5:4'
HE_A = [(INV, 'Dm Dm'), ('A4:3 D4:3 F4:2 E4:4 G#4:4', 'Dm E'), ('A#4:3 D#4:3 F#4:2 F4:2 G#4:2 D#5:4', 'D#m D#m'), ('D5:4 A#4:4 A4:8', 'A# A'),
        (INV, 'Dm Dm'), ('F5:3 A4:3 D5:2 C5:2 E5:2 A5:4', 'Dm Am'), ('A#5:3 F5:3 D5:2 C#5:2 E5:2 A5:4', 'A# A'), ('A5:2 E5:2 C#5:4 A4:6 -:2', 'A A')]
HE_B = [('D5:1 D5:1 -:2 D5:1 D5:1 -:2 F5:2 E5:2 D5:4', 'Dm Dm'), ('A#4:1 A#4:1 -:2 A#4:1 A#4:1 -:2 D5:2 C5:2 A#4:4', 'A# A#'),
        ('D5:1 D5:1 -:2 D5:1 D5:1 -:2 A5:2 G5:2 F5:4', 'Dm Dm'), ('C#5:4 E5:4 A5:8', 'A A'),
        ('A#5:6 F5:6 D5:4', 'A# A#'), ('A5:6 E5:6 C#5:4', 'A A'), ('F5:3 D5:3 A4:2 A#4:8', 'Dm A#'), ('A4:2 C#5:2 E5:2 A5:2 E5:2 C#5:2 A4:4', 'A A')]
HE_C = [(TH, 'Am Em'), ('A5:3 D5:3 F5:2 E5:2 G5:2 D6:4', 'Dm Dm'), ('C5:3 G5:3 E5:2 D5:2 B4:2 G4:4', 'C G'), ('A#5:3 D#5:3 F#5:2 F5:2 G#5:2 D#6:4', 'D#m D#m'),
        ('A4:3 E5:3 C5:2 D5:2 B4:2 E5:4', 'Am Em'), ('A5:2 F5:2 D5:4 A#5:2 F5:2 D5:4', 'Dm A#'), ('C#5:4 E5:4 G5:4 A#5:4', 'A A'), ('A5:1 A5:1 -:2 A5:1 A5:1 -:2 A5:4 -:4', 'A A')]


def heliostat():
    lead = S.Timbre([1, 1, 2, 2, 3, 3, 3, 4, 4, 5], vib=8, vib_t=14); basse = S.Timbre([2, 3, 4, 5, 6, 8, 10], coupe=1)
    pilon = lambda a: '{0}:2 {0}:1 {0}:1 {0}:2 {1}:1 {0}:1'.format(*ACC[a])
    mel, bas, bat = ['-:32'], ['A2:2 A2:1 A2:1 A#2:2 A2:2'] * 4, ['K:4 K:4 S:4 K:4', 'K:4 K:4 S:4 S:2 S:2']
    std, rel = 'K:2 K:2 S:4 K:2 K:1 K:1 S:2 H:2', 'K:2 K:2 S:4 K:1 S:1 K:1 S:1 S:1 S:1 S:1 S:1'
    for sec in (HE_A, HE_B, HE_C, HE_A):
        for i, (m, acc) in enumerate(sec):
            assert S.pas(m) == 16, m
            mel.append(m); bas += [pilon(a) for a in acc.split()]; bat.append(rel if i % 4 == 3 else std)
    return baisse(S.mixe(S.voix(' '.join(mel), 0, lead, T_HELIO), S.voix(' '.join(bas), 1, basse, T_HELIO), S.batterie(' '.join(bat), T_HELIO)), 1), 2 * 16 * T_HELIO


# ---- BRIEFING : calme, resolu ; le theme en valeurs longues sous une ligne qui parle. 3 voix (pas de bruitage sur cet ecran). Croche = 17 images.
T_BRIEF = 17
BR = [('A4:3 E5:3 C5:2', 'Am'), ('D5:2 B4:2 E4:4', 'Em'), ('F4:3 C5:3 A4:2', 'F'), ('G4:2 B4:2 D5:4', 'G'), ('A4:3 E5:3 G5:2', 'Am'), ('E5:2 C5:2 G4:4', 'C'), ('F5:2 E5:2 D5:4', 'Dm'), ('B4:3 G#4:5', 'E'),
      ('C5:2 E5:2 A5:4', 'F'), ('G5:2 E5:2 C5:4', 'C'), ('D5:2 G5:2 B5:4', 'G'), ('A5:2 G5:2 E5:4', 'Am'), ('F5:3 D5:3 A4:2', 'Dm'), ('E5:3 C5:3 A4:2', 'Am'), ('G#4:2 B4:2 E5:4', 'E'), ('A4:7 -:1', 'Am')]


def briefing():
    voixh = S.Timbre([5, 4, 4, 4, 5, 5, 5, 6, 6, 6, 7, 7, 8], vib=4, vib_t=28); basse = S.Timbre([5, 6, 6, 7, 8, 8, 9, 10], pan=(1, 0)); halo = S.Timbre([8, 8, 9, 9, 10, 10, 11, 12], pan=(0, 2))
    bas = ' '.join('{0}:3 {0}:1 {1}:2 {0}:2'.format(*ACC[a]) for _, a in BR); arp = ' '.join('-:1 {2}:1 {3}:1 {2}:1 -:1 {2}:1 {1}:1 {2}:1'.format(*ACC[a]) for _, a in BR)
    return S.mixe(S.voix(' '.join(m for m, _ in BR), 0, voixh, T_BRIEF), S.voix(bas, 1, basse, T_BRIEF), S.voix(arp, 2, halo, T_BRIEF)), 0


# ---- VESPER : le soleil est leve, la cite est belle et mortelle. Le theme part de F et de C (majeur), sur une basse qui saute d'ombre en ombre.
VS_A = [('A4:3 E5:3 C5:2 D5:2 E5:2 G5:4', 'F C'), ('A5:3 G5:3 E5:2 D5:4 B4:4', 'Am G'), ('A4:3 E5:3 C5:2 D5:2 E5:2 C6:4', 'F C'), ('B5:3 G5:3 D5:2 E5:6 -:2', 'G C'),
        ('F5:3 A5:3 E5:2 F5:2 D5:2 A4:4', 'Dm Dm'), ('E5:3 C5:3 G4:2 A4:2 C5:2 E5:4', 'C Am'), ('D5:3 F5:3 A5:2 C6:4 A5:4', 'Dm F'), ('B5:3 G#5:3 E5:2 G#5:4 B5:4', 'E E')]
VS_B = [(TH, 'Am Em'), ('A4:3 E5:3 G5:2 A5:2 G5:2 E5:4', 'Am C'), ('F5:6 C6:6 A5:4', 'F F'), ('B5:4 D6:4 G5:8', 'G G'),
        ('E5:1 E5:1 -:1 A5:1 -:1 E5:1 -:2 C5:2 D5:2 E5:4', 'Am Am'), ('D5:1 D5:1 -:1 G5:1 -:1 D5:1 -:2 B4:2 C5:2 D5:4', 'G G'), ('C5:2 F5:2 A5:4 G5:2 E5:2 C5:4', 'F C'), ('G#4:2 B4:2 E5:4 G#5:4 -:4', 'E E')]
VS_C = [('C6:8 G5:8', 'C C'), ('B5:6 D5:6 G5:4', 'G G'), ('A5:8 E5:8', 'Am Am'), ('F5:6 A5:6 C6:4', 'F F'),
        ('D6:4 C6:4 A5:4 F5:4', 'Dm Dm'), ('E5:3 G5:3 C6:2 E6:8', 'C C'), ('D6:3 B5:3 G5:2 D5:4 F5:4', 'G G'), ('E5:3 G#5:3 B5:2 E5:4 G#5:4', 'E E')]


def vesper():
    lead = S.Timbre([3, 2, 2, 3, 3, 4, 4, 4, 5, 5, 6], vib=5, vib_t=18); basse = S.Timbre([4, 5, 5, 6, 7, 9, 11], coupe=1)
    saut = lambda a: '{0}:1 {0}:1 -:1 {3}:1 {0}:1 {1}:1 {3}:2'.format(*ACC[a]); large = lambda a: '{0}:2 {1}:2 {3}:2 {1}:2'.format(*ACC[a])
    mel, bas, bat = ['-:32'], [saut(a) for a in ('F', 'F', 'G', 'G')], ['K:4 H:4 K:4 H:4', 'K:4 H:4 S:2 S:2 S:2 S:2']
    std, rel = 'K:2 H:1 H:1 S:2 H:2 K:1 K:1 H:2 S:2 H:1 K:1', 'K:2 H:1 H:1 S:2 H:2 K:1 S:1 S:2 S:1 S:1 S:2'
    for sec in (VS_A, VS_B, VS_C, VS_A):
        for i, (m, acc) in enumerate(sec):
            assert S.pas(m) == 16, m
            mel.append(m); bas += [(large if sec is VS_C else saut)(a) for a in acc.split()]; bat.append(rel if i % 4 == 3 else std)
    return S.mixe(S.voix(' '.join(mel), 0, lead, 6), S.voix(' '.join(bas), 1, basse, 6), S.batterie(' '.join(bat), 6)), 2 * 16 * 6


# ---- FIN : le theme complet, enfin. Mineur et seul, puis le meme contour en do majeur, a trois voix ; il finit sur la tonique et reprend au debut du majeur.
FI = [(THEME_A, 'Am'), (THEME_B, 'Em'), ('A4:3 E5:3 G5:2', 'Am'), ('F5:3 E5:5', 'F'), (THEME_A, 'Am'), (THEME_B, 'Em'), ('F4:3 C5:3 A4:2', 'F'), ('B4:4 D5:4', 'G'),
      ('C5:3 G5:3 E5:2', 'C'), ('F5:2 D5:2 G4:4', 'G'), ('C5:3 G5:3 B5:2', 'C'), ('A5:3 G5:5', 'F'), ('A5:2 C6:2 G5:4', 'C'), ('F5:2 A5:2 E5:4', 'Am'), ('D5:3 F5:3 A5:2', 'Dm'), ('G5:4 B5:4', 'G'),
      ('C6:3 G5:3 E5:2', 'C'), ('A5:2 F5:2 C5:4', 'F'), ('E5:3 G5:3 C6:2', 'C'), ('B5:3 G5:5', 'G'), ('A5:3 E5:3 C5:2', 'Am'), ('D5:2 F5:2 A5:4', 'Dm'), ('G5:3 D5:3 B4:2', 'G'), ('C5:7 -:1', 'C')]


def fin():
    ch = S.Timbre([4, 3, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 7], vib=4, vib_t=26); basse = S.Timbre([5, 5, 6, 6, 7, 8, 8, 9, 10], pan=(1, 0)); halo = S.Timbre([6, 6, 7, 7, 8, 8, 9, 10], pan=(0, 2))
    bas = ' '.join(('{0}:8' if i < 4 else '{0}:3 {1}:3 {3}:2' if i < 8 else '{0}:2 {1}:2 {3}:2 {1}:2').format(*ACC[a]) for i, (_, a) in enumerate(FI))
    arp = ' '.join('-:8' if i < 4 else ('-:1 {2}:1 {3}:1 {2}:1 ' * 2 if i < 8 else '{3}:1 {2}:1 {1}:1 {2}:1 ' * 2).format(*ACC[a]).strip() for i, (_, a) in enumerate(FI))
    return baisse(S.mixe(S.voix(' '.join(m for m, _ in FI), 0, ch, 20), S.voix(bas, 1, basse, 20), S.voix(arp, 2, halo, 20)), -1), 8 * 8 * 20   # reprise au debut du do majeur


# ---- JINGLES (3 voix, une seule fois : pas de boucle). RELAIS : la tete du theme. PERDU : le theme retourne qui s'eteint. ACCOMPLIE : le theme arrive enfin en majeur.
def jingle(m, b, h, T):
    t1 = S.Timbre([3, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9], vib=4, vib_t=20); t2 = S.Timbre([5, 5, 6, 6, 7, 7, 8, 9, 10]); t3 = S.Timbre([6, 6, 7, 7, 8, 8, 9, 10], pan=(0, 1))
    return S.mixe(S.voix(m, 0, t1, T), S.voix(b, 1, t2, T), S.voix(h, 2, t3, T)), 0


relais = lambda: jingle('A4:1 E5:1 C5:1 E5:1 A5:4 -:1', 'A2:2 E3:2 A3:4 -:1', '-:1 C5:1 A4:1 C5:1 E5:4 -:1', 8)
perdu = lambda: jingle('A4:3 D4:3 F4:2 E4:3 D#4:3 D4:8 -:1', 'D3:6 A#2:2 A2:3 G#2:3 G2:8 -:1', 'F4:6 D4:2 C4:3 C4:3 A#3:8 -:1', 9)
accomplie = lambda: jingle('A4:3 E5:3 C5:2 D5:2 B4:2 G5:4 A5:3 G5:1 E5:2 G5:2 C6:10 -:2', 'A2:4 E3:4 G2:4 G3:4 F3:4 G3:4 C3:10 -:2', 'E4:4 C5:4 B4:4 D5:4 C5:4 B4:4 E5:10 -:2', 8)


def theme():
    tb = S.Timbre([4, 3, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8], vib=4, vib_t=30)
    return S.mixe(S.voix(THEME_A + ' ' + THEME_B + ' -:4', 0, tb, T_TITRE)), 0


def rms_db(x):
    return float(20 * np.log10(max(1e-9, np.sqrt((x ** 2).mean()))))


def main():
    OUT.mkdir(exist_ok=True)
    mesures, h = {}, ['/* Genere par nadir/atelier/musique/morceaux.py - ne pas editer. Lecteur : son.inc. */']
    for k, (nom, f) in enumerate((('THEME', theme), ('TITRE', titre), ('DENTS', dents), ('STATION', station), ('BRIEFING', briefing), ('VERRE', verre), ('HELIOSTAT', heliostat),
                                   ('J_RELAIS', relais), ('J_PERDU', perdu), ('J_ACCOMPLIE', accomplie), ('VESPER', vesper), ('FIN', fin))):
        images, boucle = f()
        data, octet_boucle, _ = S.encode(images, boucle)
        etats = S.decode(data)
        assert len(etats) == len(images)
        x = S.rendu(etats)
        # le WAV joue la boucle 1 fois, puis 8 s de reprise pour entendre la couture
        reprise = x if nom == 'THEME' or nom[:2] == 'J_' else np.concatenate([x, x[boucle * 800:boucle * 800 + 8 * S.SR]])
        S.ecrit_wav(OUT / f'{nom.lower()}.wav', reprise)
        par_voix = [round(rms_db(S.rendu(etats, (v,))), 1) for v in range(4)]
        ecart = max((abs(1200 * np.log2(S.hz(n + str(o)) / (440 * 2 ** ((12 * (o + 1) + L.NOTES[n] - 69) / 12))))
                     for n in L.NOTES for o in (3, 4, 5)))
        mesures[nom] = {'images': len(images), 'secondes': round(len(images) / 60, 1), 'boucle_image': boucle,
                        'octets': len(data), 'max_octets_par_image': max(len(d) + len(g) + 2 for d, g in images),
                        'crete': round(float(abs(x).max()), 3), 'rms_db': round(rms_db(x), 1), 'rms_db_par_voix': par_voix,
                        'justesse_max_cents_oct3a5': round(float(ecart), 1),
                        'voix_audible_fin': [int(v) for v in etats[-1][1]], 'voix2_utilisee': par_voix[2] > -100}
        if nom != 'THEME':
            h += [L.c_arr(f'SONG_{nom}', data), f'#define SONG_{nom}_LEN {len(data)}',
                  f'#define SONG_{nom}_LOOP {octet_boucle}', f'#define MUS_{nom} {k - 1}']
    for nom, texte in (('nadir_musique.h', '\n'.join(h) + '\n'), ('mesures.json', json.dumps(mesures, indent=1))):
        t = OUT / (nom + '.tmp'); t.write_text(texte, encoding='ascii'); t.replace(OUT / nom)
    print(json.dumps(mesures, indent=1))


if __name__ == '__main__':
    main()
