"""Le Martinet AILES REPLIEES (mer de verre), vu de dos, au ras du sol. 24x16, 3x2 sprites, memes couleurs et niveaux de chaleur que vol/martinet.py.
    py -3.11 -B martinet_plie.py -> martinet_plie.h, martinet_plie_x6.png     PLIE_DROIT, PLIE_INCLINE, PLIE_SERRE (aile GAUCHE en bas ; a droite = miroir), PLIE_FREIN (ailes entrouvertes)"""
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent; sys.path.insert(0, str(I.parent / 'vol')); import martinet as M
K = 12


def pose(angle, frein=0):
    im = Image.new('L', (24 * K, 16 * K)); d = ImageDraw.Draw(im); c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    q = lambda p: [((12 + x * c + y * s) * K, (8.2 - angle * .045 - x * s + y * c) * K) for x, y in p]
    P = lambda v, *p: d.polygon(q(p), fill=v); f = frein
    for m in (-1, 1):
        P(2, (m * .6, -3.4), (m * (4 + f), -1.6), (m * (9.6 + f * .7), 3.6 - f * 1.3), (m * (9 + f * .7), 5 - f * 1.3), (m * (4.4 + f), 2.2), (m * 1.6, 2.4))                 # aile en faux, serree contre la coque
        P(3, (m * 2, -2.9), (m * (4.2 + f), -1.7), (m * (9.7 + f * .7), 3.7 - f * 1.3), (m * (9 + f * .7), 4.1 - f * 1.3), (m * (3.8 + f), -.3), (m * 2, -1.6))                          # bord d'attaque clair
        P(2, (m * .2, 2), (m * 2, 2.2), (m * 3, 5.6), (m * 1.8, 5.2))                                                                         # queue fourchue
    P(2, (0, -5.6), (1.9, -3), (2.3, 2.6), (-2.3, 2.6), (-1.9, -3)); P(3, (-1.5, -.6), (1.5, -.6), (1.7, 1.6), (.8, 2.5), (-.8, 2.5), (-1.7, 1.6))           # dos et tuyere
    g = []
    for y in range(16):
        l = ''
        for x in range(24):
            h = list(im.crop((x * K, y * K, x * K + K, y * K + K)).get_flattened_data()); n = {v: h.count(v) for v in (0, 2, 3)}
            l += '.' if n[0] > K * K * .5 else '3' if n[3] * 1.15 >= n[2] else '2'
        g.append(l)
    if angle == 0: g = [l[:12] + l[:12][::-1] for l in g]
    return M.cerne(g)


POSES = {'PLIE_DROIT': pose(0), 'PLIE_INCLINE': pose(16), 'PLIE_SERRE': pose(31), 'PLIE_FREIN': pose(0, 1.8)}
if __name__ == '__main__':
    rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0)); F = [0x26B, 0x148, 0x657, 0xB44, 0xEEE]; im = Image.new('RGB', (28 * 7 + 4, 20 * 5))
    for k, f in enumerate(F):
        im.paste(rgb(f), (0, 20 * k, im.width, 20 * k + 20))
        for i, n in enumerate(('PLIE_DROIT', 'PLIE_INCLINE', '-PLIE_INCLINE', 'PLIE_SERRE', '-PLIE_SERRE', 'PLIE_FREIN')):
            for y, l in enumerate(POSES[n.lstrip('-')]):
                for x, v in enumerate(l[::-1] if n[0] == '-' else l):
                    if v != '.': im.putpixel((4 + 28 * i + x, 20 * k + 2 + y), (0, 0, 0) if k == 4 else rgb(M.CHALEUR[max(0, k - 1)][int(v) - 1]))
    im.resize((im.width * 6, im.height * 6), 0).save(I / 'martinet_plie_x6.png')
    for n, g in POSES.items(): print(n, 'contour ouvert', M.contour_ferme(g))
    v = [w for g in POSES.values() for ty in (0, 8) for tx in (0, 8, 16) for w in M.mots(g, tx, ty)]
    (I / 'martinet_plie.h').write_text('/* Genere par nadir/atelier/verre/martinet_plie.py. 24x16, 3 x 2 tuiles, rangee du haut puis du bas ; palettes : MARTINET_PAL de vol/martinet.h. Aile GAUCHE en bas ; a droite : miroir et colonnes inversees. */\n' + ''.join(f'#define MARTINET_{n} {i}\n' for i, n in enumerate(POSES)) + f'static const unsigned short __far MARTINET_PLIE[{len(v)}] = {{\n' + ',\n'.join(','.join(f'0x{w:04X}' for w in v[i:i + 8]) for i in range(0, len(v), 8)) + '\n};\n', encoding='ascii')
