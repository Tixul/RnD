"""NADIR - bandeau commun, 1 ligne de 8 px en haut : colonnes 0-3 coque, 4-9 libres, 10-19 exposition.
    py -3.11 -B bandeau.py   -> bandeau.h, bandeau_x1.png, bandeau_x3.png, mesures
13 tuiles, 2 palettes. Couleurs : 0 transparent (inutilise), 1 plaque nuit, 2 cyan froid, 3 or.
Colonne 10 = soleil, 11 a 18 = 8 cases de 8 px (64 crans), 19 = embout. Cases 17-18 (au-dela de 75) en palette CHAUDE.
"""
from pathlib import Path
from PIL import Image, ImageDraw
ICI = Path(__file__).resolve().parent
PAL = {'FROIDE': (0x000, 0x013, 0x5CD, 0xFC2), 'CHAUDE': (0x000, 0x013, 0xF75, 0xFED)}   # 0xRGB
S = '.#co'                       # 0 transparent, 1 plaque, 2 cyan, 3 or
COQUE_P = ['###c####', '##ccc###', '#ccccc##', 'cc#c#cc#', 'c##c##c#', '###c####', '##c#c###', '########']   # le Martinet
COQUE_V = ['########', '########', '########', '###cc###', '###cc###', '########', '########', '########']
SOLEIL = ['########', '##o##o##', '###oo###', '#oooooo#', '#oooooo#', '###oo###', '##o##o##', '########']
FIN = ['########', 'c#######', 'c#######', 'c#######', 'c#######', 'c#######', 'c#######', '########']


def case(n):
    corps = 'o' * n + '#' * (8 - n)
    return ['#' * 8, 'c' * 8] + [corps] * 4 + ['c' * 8, '#' * 8]


NOMS = ['COQUE_PLEINE', 'COQUE_VIDE', 'SOLEIL', 'FIN'] + [f'CASE_{n}' for n in range(9)]
TUILES = [[[S.index(c) for c in r] for r in t] for t in [COQUE_P, COQUE_V, SOLEIL, FIN] + [case(n) for n in range(9)]]


def rang(coque, expo):
    crans = (expo * 164) >> 8                     # 0..100 -> 0..64, sans division (meme formule en C)
    r = [(0 if i < coque else 1, 'FROIDE') for i in range(4)] + [None] * 6 + [(2, 'FROIDE')]
    for i in range(8):
        r.append((4 + max(0, min(8, crans - 8 * i)), 'CHAUDE' if i >= 6 else 'FROIDE'))
    return r + [(3, 'CHAUDE')]


def rgb(c):
    return tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))


def lum(c):
    l = [v / 255 for v in rgb(c)]
    l = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in l]
    y = .2126 * l[0] + .7152 * l[1] + .0722 * l[2]
    return 116 * y ** (1 / 3) - 16 if y > .008856 else 903.3 * y


def main():
    fonds = [('nuit', 0x114), ('noir', 0x000), ('aube', 0xFDA)]
    vals = [(4, 0), (3, 40), (2, 74), (1, 88), (0, 100)]
    im = Image.new('RGB', (160 * 3 + 16, 16 * len(vals)), (90, 90, 90))
    for fx, (_, f) in enumerate(fonds):
        for vy, (c, e) in enumerate(vals):
            x0, y0 = fx * 168, vy * 16
            im.paste(rgb(f), (x0, y0, x0 + 160, y0 + 15))
            for col, t in enumerate(rang(c, e)):
                if t:
                    for y in range(8):
                        for x in range(8):
                            v = TUILES[t[0]][y][x]
                            if v:
                                im.putpixel((x0 + col * 8 + x, y0 + y), rgb(PAL[t[1]][v]))
    im.save(ICI / 'bandeau_x1.png'); im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(ICI / 'bandeau_x3.png')
    assert (100 * 164) >> 8 == 64 and len(TUILES) <= 16
    for n, p in PAL.items():
        print(n, 'dL signe/plaque', [round(lum(p[k]) - lum(p[1]), 1) for k in (2, 3)])
    for n, f in fonds:
        print(n, 'dL max(plaque, filet) / fond', round(max(abs(lum(PAL['FROIDE'][k]) - lum(f)) for k in (1, 2)), 1))
    mots = [sum(r[x] << (14 - 2 * x) for x in range(8)) for t in TUILES for r in t]
    bgr = lambda c: ((c & 15) << 8) | (c & 0xF0) | (c >> 8)
    h = ['/* Genere par nadir/atelier/bandeau/bandeau.py - ne pas editer. 13 tuiles, 2 palettes. */',
         '#define BANDEAU_NB_TUILES 13'] + [f'#define BD_{n} {i}' for i, n in enumerate(NOMS)]
    h += ['/* colonnes : 0-3 coque ; 10 BD_SOLEIL ; 11-18 BD_CASE_0 + remplissage (0..8) ; 19 BD_FIN.',
          '   crans = (expo * 164) >> 8 (0..64, calcul en u16) ; case i : crans - 8*i borne a 0..8.',
          '   palette CHAUDE aux colonnes 17, 18, 19 ; FROIDE ailleurs. Clignoter au-dessus de 75 : echanger les palettes. */',
          'static const u16 __far BANDEAU_TUILES[104] = {', ',\n'.join(','.join(f'0x{m:04X}' for m in mots[i:i + 8]) for i in range(0, 104, 8)), '};']
    for n, p in PAL.items():
        h.append(f'static const u16 __far BANDEAU_PAL_{n}[4] = {{{",".join(f"0x{bgr(c):04X}" for c in p)}}};')
    t = ICI / 'bandeau.h.tmp'; t.write_text('\n'.join(h) + '\n', encoding='ascii'); t.replace(ICI / 'bandeau.h')


main()
