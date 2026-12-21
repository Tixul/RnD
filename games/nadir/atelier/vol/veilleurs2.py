"""NADIR - complement de veilleurs_vol.py : REFLECTEUR casse (vol, replie), REFLECTEUR a mi-ouverture, et MEMOIRE cachee (une lettre).
Memes palettes que veilleurs.h : PAL_VEILLE ou PAL_ACTIF pour le Reflecteur, PAL_FROIDE pour la lettre. En 48x16 la case centrale CASSE est celle de
veilleurs.h, au point pres : REFLECTEUR_OEIL (9 regards) sert toujours.
    py -3.11 -B veilleurs2.py -> veilleurs2.h, veilleurs2_planche.png"""
from pathlib import Path
from PIL import Image
import veilleurs_vol as V
I = Path(__file__).resolve().parent; PAL = V.PAL
DEBRIS = {'VOL': [(32, 6, '1'), (33, 6, '1'), (34, 5, '1'), (35, 5, '1'), (36, 6, '1'), (32, 7, '3'), (33, 7, '3'), (34, 6, '3'), (35, 6, '2'), (32, 8, '2'), (33, 8, '2'), (34, 7, '2'), (35, 7, '1'), (32, 9, '1'), (33, 9, '1'), (34, 8, '1'), (34, 9, '1'), (35, 10, '1')],
          'REPLIE': [(33, 7, '1'), (34, 8, '1'), (35, 9, '1')]}
HEXA = '.111. 13221 12221 12211 .111.'.split()


def casse(pose):
    """l'aile de droite est arrachee : cassure dentelee au ras du disque, un hexagone pend au bout d'un cable"""
    o = [list(l) for l in V.reflecteur(pose)]
    for y in range(16):
        for x in range(32, 48): o[y][x] = '.'
        if o[y][31] != '.' and (pose == 'REPLIE' or y < 5 or y > 9): o[y][32] = '1'
        if pose == 'REPLIE' and o[y][31] in '23' and y % 3 == 0: o[y][32] = '2'; o[y][33] = '1'
    for x, y, c in DEBRIS[pose]: o[y][x] = c
    for j, l in enumerate(HEXA):
        for i, c in enumerate(l):
            if c != '.': o[(11 if pose == 'VOL' else 10) + j][(34 if pose == 'VOL' else 35) + i] = c
    return [''.join(l) for l in o]


def casse_petit(pose):
    a = V.reflecteur_petit(pose); d = {'VOL': '........ 1....... 21...... 1.1..... ...1.... ........ ........ ........', 'REPLIE': '........ 1....... 21...... 1....... 1....... 211..... 1..1.... ........'}[pose].split()
    return [l[:16] + r for l, r in zip(a, d)]


MIC = """
.....1111..
...1133331.
.1133322221
13332211221
12211332211
.1133222221
.1222221111
..111113321
....1322221
....1222221
.....11111.""".split()


def mi():
    """ailes a mi-course, 36 px, entre replie (28) et vol (48)"""
    o = [['.'] * 48 for _ in range(16)]
    for y, l in enumerate(MIC):
        for x, c in enumerate(l):
            if c != '.': o[2 + y][6 + x] = c; o[2 + y][41 - x] = c
    for y, l in enumerate(V.disque(48, 16, 8, 4.1, 1.7, 0, 0)):
        for x, c in enumerate(l):
            if c != '.': o[y][x] = c
    return [''.join(l) for l in o]


def mi_petit():
    a = '........ ..111... .133311. 13322131 .1113321 ...1221. ....11.. ........'.split(); o = [list(l + '.' * 8 + l[::-1]) for l in a]
    for y, l in enumerate(V.disque(24, 8, 4, 2.2, 1, 0, 0, 0)):
        for x, c in enumerate(l):
            if c != '.': o[y][x] = c
    return [''.join(l) for l in o]


CASSE = {p: (casse(p), casse_petit(p)) for p in ('VOL', 'REPLIE')}; MI = (mi(), mi_petit())
for p in CASSE: assert all(a[16:32] == b[16:32] for a, b in zip(CASSE[p][0], V.reflecteur(p))), 'la case centrale doit rester celle de veilleurs.h'
MEMOIRE = {16: V.g('''
................
................
................
1111111111111111
1322222222222231
1332222222222331
1333222222223331
1333322222233331
1333332222333331
1333323223233331
1333233333323331
1332333333332331
1323333333333231
1111111111111111
................
................'''), 12: V.g('''
............
............
111111111111
132222222231
133222222331
133322223331
133332233331
133323323331
133233332331
111111111111
............
............'''), 8: V.g('''
........
11111111
13222231
13322331
13333331
11111111
........
........'''), 5: V.g('''
.......
1111111
1322231
1332331
1333331
1111111
.......''')}


if __name__ == '__main__':
    rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0)); F = (0x114, 0x226, 0x54A, 0xE84, 0xFD8); W, H = 330, 70
    im = Image.new('RGB', (W, H * len(F)))
    def pose(q, p, x, y):
        for j, l in enumerate(q):
            for i, c in enumerate(l):
                if c != '.': im.putpixel((x + i, y + j), rgb(PAL[p][int(c) - 1]))
    R = V.REFLECTEUR; L = [(R['REPLIE'][48, 16], R['REPLIE'][24, 8], 'VEILLE'), (*MI, 'VEILLE'), (*MI, 'ACTIF'), (R['VOL'][48, 16], R['VOL'][24, 8], 'ACTIF'), (*CASSE['REPLIE'], 'VEILLE'), (*CASSE['VOL'], 'ACTIF')]
    for k, f in enumerate(F):
        im.paste(rgb(f), (0, k * H, W, k * H + H))
        for i, (a, b, p) in enumerate(L): pose(a, p, 3 + 54 * i, k * H + 4); pose(b, p, 15 + 54 * i, k * H + 26)
        for i, t in enumerate((16, 12, 8, 5)): pose(MEMOIRE[t], 'FROIDE', 4 + 22 * i, k * H + 46); pose(V.BALISE[t], 'FROIDE', 104 + 22 * i, k * H + 46)
    pl = Image.new('RGB', (W * 4, H * 12 + 10 + H * 5), (40, 40, 48))
    for i, k in enumerate((0, 2, 4)): pl.paste(im.crop((0, k * H, W, k * H + H)).resize((W * 4, H * 4), 0), (0, i * (H * 4 + 2)))
    pl.paste(im, (0, H * 12 + 8)); pl.save(I / 'veilleurs2_planche.png')
    def cadre(q, l):
        w, h = len(q[0]), len(q); ox, oy = (l - w) // 2, (16 - h) // 2; o = [[0] * l for _ in range(16)]
        for y, r in enumerate(q):
            for x, c in enumerate(r): o[oy + y][ox + x] = 0 if c == '.' else int(c)
        return o
    tuiles = lambda o, xs: [sum(o[ty + y][tx + x] << (14 - 2 * x) for x in range(8)) for ty in (0, 8) for tx in xs for y in range(8)]
    cases = lambda q: sum((tuiles(cadre(q, 48), (c, c + 8)) for c in (0, 16, 32)), [])
    h = ['/* Genere par nadir/atelier/vol/veilleurs2.py - ne pas editer. Complement de veilleurs.h : meme rangement, memes palettes. */']
    def arr(nom, v): h.append(f'static const u16 __far {nom}[{len(v)}] = {{'); h.append(',\n'.join(','.join(f'0x{w:04X}' for w in v[i:i + 8]) for i in range(0, len(v), 8))); h.append('};')
    h.append('/* REFLECTEUR_CASSE[pose][taille][3 cases] : memes poses (vol, repliee) et tailles (48x16, 24x8) que REFLECTEUR_TUILES. En 48x16, case centrale inchangee ; en 24x8, prendre les 3 cases. */')
    arr('REFLECTEUR_CASSE', sum((cases(q) for p in CASSE for q in CASSE[p]), []))
    h.append('/* REFLECTEUR_MI[taille][3 cases] : ouverture a mi-course */'); arr('REFLECTEUR_MI', sum((cases(q) for q in MI), []))
    h.append('/* MEMOIRE_TUILES[taille][4 tuiles] : tailles 16, 12, 8, 5 (7 x 5 points), comme BALISE_TUILES ; PAL_FROIDE */'); arr('MEMOIRE_TUILES', sum((tuiles(cadre(MEMOIRE[t], 16), (0, 8)) for t in (16, 12, 8, 5)), []))
    ref = (I / 'veilleurs.h').read_text(); j = ref.index('REFLECTEUR_TUILES['); assert cases(R['VOL'][48, 16])[:8] == [int(x, 16) for x in ref[ref.index('{', j) + 1:].split('}')[0].replace('\n', '').split(',')[:8]], 'rangement different de veilleurs.h'
    (I / 'veilleurs2.h').write_text('\n'.join(h) + '\n', encoding='ascii'); print('veilleurs2.h ecrit')
