"""NADIR - le MARTINET vu de dos, 24x16, 1 palette, d'apres 1i g1 (forme), 1h g3 (tuyere), 1j g3 (virages).
9 poses ; les virages de l'autre cote = miroir. POSES[nom] = 16 chaines de 24 : '.' vide, 1 contour, 2 bleu, 3 cyan.
9 poses dessinees a la main (martinet_poses.py).
1re version (vue de dessus) refusee : se lisait comme une meduse.       py -3.11 -B martinet.py  -> martinet.h, planche"""
from pathlib import Path
PAL = {1: 0x013, 2: 0x47C, 3: 0x8FF}
from martinet_poses import BRUTS                 # interieurs dessines a la main ; contour (1) pose autour par regle


def cerne(g):
    v = lambda x, y: 0 <= x < 24 and 0 <= y < 16 and g[y][x] != '.'
    return [''.join(c if c != '.' else '1' if v(x - 1, y) or v(x + 1, y) or v(x, y - 1) or v(x, y + 1) else '.'
                    for x, c in enumerate(r)) for y, r in enumerate(g)]


POSES = {n: cerne(g) for n, g in BRUTS.items()}
CHALEUR = [(0x013, 0x47C, 0x8FF), (0x312, 0x77B, 0xBEF), (0x511, 0xC86, 0xFEC), (0x710, 0xFA3, 0xFFD)]   # contour chaud SOMBRE : l'or se perdait sur la roche doree


def contour_ferme(g):
    """tout pixel plein qui touche le vide (4 voisins) est de couleur 1, sauf au bord de la case"""
    f = []
    for y in range(16):
        for x in range(24):
            if g[y][x] not in '.1':
                for a, b in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if not (0 <= a < 16 and 0 <= b < 24) or g[a][b] == '.': f.append((x, y)); break
    return f


def mots(g, tx, ty):
    return [sum((0 if g[ty + y][tx + x] == '.' else int(g[ty + y][tx + x])) << (14 - 2 * x) for x in range(8)) for y in range(8)]


if __name__ == '__main__':
    from PIL import Image
    I = Path(__file__).resolve().parent; A = I.parent / 'ia' / 'a1'
    rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))
    noms = list(POSES)
    for n, g in POSES.items(): print(n, 'contour ouvert :', contour_ferme(g))
    fonds = [0x113, 0x348, 0x8AD, 0xFC8]; im = Image.new('RGB', (len(noms) * 28 + 4, 20 * 6))
    for k, f in enumerate(fonds + [0xEEE, 0x348]):
        im.paste(rgb(f), (0, 20 * k, im.width, 20 * k + 20))
        for i, n in enumerate(noms):
            g = POSES[n.lstrip('-')]; g = [r[::-1] for r in g] if n[0] == '-' else g
            for y, r in enumerate(g):
                assert len(r) == 24 and len(g) == 16
                for x, v in enumerate(r):
                    if v != '.': im.putpixel((4 + 28 * i + x, 20 * k + 2 + y), (0, 0, 0) if k == 4 else rgb(CHALEUR[min(3, i // 2)][int(v) - 1] if k == 5 else PAL[int(v)]))
    im.save(I / 'martinet_x1.png'); im.resize((im.width * 3, im.height * 3), 0).save(I / 'martinet_x3.png'); im.resize((im.width * 6, im.height * 6), 0).save(I / 'martinet_x6.png')
    bgr = lambda c: ((c & 15) << 8) | (c & 0xF0) | (c >> 8)
    h = ['/* Genere par nadir/atelier/vol/martinet.py - ne pas editer. 24x16, 3 x 2 tuiles, rangee du haut puis du bas. */',
         '/* INCLINE / SERRE : aile GAUCHE en bas ; a droite : retourner les tuiles H et l\'ordre des colonnes. Couleur 1 = contour seul. */',
         'static const u16 __far MARTINET_PAL[16] = {   /* 4 niveaux de chaleur, froid -> or */', ',\n'.join('0,' + ','.join(f'0x{bgr(c):04X}' for c in p) for p in CHALEUR), '};', f'#define MARTINET_NB {len(POSES)}']
    h += [f'#define MARTINET_{n} {i}' for i, n in enumerate(POSES)]
    v = [w for g in POSES.values() for ty in (0, 8) for tx in (0, 8, 16) for w in mots(g, tx, ty)]
    h += [f'static const u16 __far MARTINET_TUILES[{len(v)}] = {{', ',\n'.join(','.join(f'0x{w:04X}' for w in v[i:i + 8]) for i in range(0, len(v), 8)), '};']
    t = I / 'martinet.h.tmp'; t.write_text('\n'.join(h) + '\n', encoding='ascii'); t.replace(I / 'martinet.h')
