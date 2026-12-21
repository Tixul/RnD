"""NADIR - Miroir, Reflecteur, balise froide pour le vol, d'apres 4c g2 et 4b g2. Dessines a la main, valeurs 0..3 ('.' = 0).
MIROIR[pose][taille] : poses FACE, TROIS_QUARTS, TRANCHE ; tailles 16, 12, 8, 5 (grille carree de cette taille).
eclat(grille) : meme dessin, tout le verre passe au blanc (couleur 3), l'oeil a l'argent : l'annonce du rayon.
REFLECTEUR[pose][(48, 16) | (24, 8)] : poses VOL et REPLIE (annonce du grand rayon) ; REGARDS : pupille mobile. BALISE[16 | 8].
Palettes 0xRGB (1, 2, 3 ; 3 = blanc) : VEILLE argent, ACTIF or (a echanger quand il vise), FROIDE pour la balise.
    py -3.11 -B veilleurs_vol.py -> veilleurs.h, A2_vol_veilleurs_planche.png"""
PAL = {'VEILLE': (0x236, 0x8AC, 0xFFF), 'ACTIF': (0x630, 0xFB3, 0xFFF), 'FROIDE': (0x025, 0x2BD, 0xDFF)}


def g(t, l=None):
    r = t.split(); assert all(len(x) == (l or len(r)) for x in r), [len(x) for x in r]; return r


MIROIR = {
    'FACE': {16: g("""
................
....11111111....
...1333332221...
..133333222221..
..133332222221..
.13333111122221.
.13331333312221.
1333313113122231
1333213113122331
.13321333312331.
.13222111123331.
..122222233331..
..122222333321..
...1222333321...
....11111111....
................"""), 12: g("""
...111111...
..13333221..
..13332221..
.1331111221.
.1313333121.
133131131231
133131131231
.1213333131.
.1221111331.
..12223331..
..12233331..
...111111..."""), 8: g("""
..1111..
.133321.
.131121.
13133131
13133131
.121131.
.123331.
..1111.."""), 5: g("""
.111.
13321
13131
12331
.111.""")},
    'TROIS_QUARTS': {16: g("""
................
......11111.....
.....1332211....
....133322121...
....133222121...
...1332111221...
...1321333121...
...1321313121...
...1321313121...
...1221333121...
...1222111321...
....122223121...
....122233121...
.....1223311....
......11111.....
................"""), 12: g("""
....1111....
...133211...
...1322121..
..13211121..
..13133121..
..13131121..
..13131121..
..12133121..
..12211121..
...1223121..
...122311...
....1111...."""), 8: g("""
...111..
..13211.
..13121.
.131321.
.131321.
..12121.
..12311.
...111.."""), 5: g("""
..11.
.1321
.1331
.1321
..11.""")},
    'TRANCHE': {16: g("""
................
.......11.......
......1321......
......1321......
......1321......
.....11321......
....133121......
....131321......
....131321......
....133121......
.....11321......
......1321......
......1321......
......1321......
.......11.......
................"""), 12: g("""
.....11.....
....1321....
....1321....
....1321....
...13121....
...11321....
...11321....
...13121....
....1321....
....1321....
....1321....
.....11....."""), 8: g("""
...11...
...131..
...131..
..1321..
..1321..
...131..
...131..
...11..."""), 5: g("""
..1..
.131.
.131.
.131.
..1..""")}}
# l'eclat : verre blanc ; seul l'anneau de l'oeil reste
eclat = lambda gr: [r.replace('2', '3') for r in gr]


HEX = ".332. 33222 32222 22223 .223.".split()
HEX_FACE = "..333.. .33333. 3333333 3333332 .33322. ..322..".split()          # tourne vers le joueur : tout blanc
PETIT = ".3. 322 .2.".split()


def disque(l, h, r, blanc, pupille, dx, dy, anneau=1):
    """demi-exacte : cercle de rayon r au centre, anneau argent a reflet haut gauche, blanc de l'oeil, pupille decalee"""
    o = [['.'] * l for _ in range(h)]
    for y in range(h):
        for x in range(l):
            u, v = x + .5 - l / 2, y + .5 - h / 2; d = (u * u + v * v) ** .5
            if d < r:
                o[y][x] = '1' if d > r - 1 else '3' if d < blanc else '1' if d < blanc + anneau else '3' if u + v < -r * .95 else '2'
                if d < blanc and ((u - dx) ** 2 + (v - dy) ** 2) ** .5 < pupille: o[y][x] = '1'
    return o


def reflecteur(pose, dx=0, dy=0):
    """48x16. Interieurs poses a gauche, miroir a droite, contour d'1 px pose autour ; puis le disque par-dessus."""
    o = [['.'] * 48 for _ in range(16)]
    def met(m, x, y):
        for j, r in enumerate(m):
            for i, c in enumerate(r):
                if c != '.': o[y + j][x + i] = c; o[y + j][47 - x - i] = c
    if pose == 'VOL':
        met(".333............ ...3333333...... .......22233.... ...........233.. ............223. .............22.".split(), 0, 1)
        met(PETIT, 1, 4); met(HEX, 5, 5); met(HEX, 10, 8)
    else:                                                    # aile repliee : trois miroirs autour du disque
        met(HEX_FACE, 14, 0); met(HEX_FACE, 10, 5); met(HEX_FACE, 14, 10)
    v = lambda x, y: 0 <= x < 48 and 0 <= y < 16 and o[y][x] in '23'
    o = [[c if c != '.' else '1' if v(x - 1, y) or v(x + 1, y) or v(x, y - 1) or v(x, y + 1) else '.' for x, c in enumerate(r)] for y, r in enumerate(o)]
    for y, r in enumerate(disque(48, 16, 8, 4.1, 1.7, dx, dy)):
        for x, c in enumerate(r):
            if c != '.': o[y][x] = c
    return [''.join(r) for r in o]


def reflecteur_petit(pose):
    """24x8 : silhouette et oeil"""
    a = {'VOL': "11...... 1331111. .1333331 ..111223 ....1221 .....11. ........ ........", 'REPLIE': "....111. ...13331 ..133331 ..133312 ..133312 ..133331 ...13331 ....111."}[pose].split()
    o = [list(r + '........' + r[::-1]) for r in a]
    for y, r in enumerate(disque(24, 8, 4, 2.2, 1, 0, 0, 0)):
        for x, c in enumerate(r):
            if c != '.': o[y][x] = c
    return [''.join(r) for r in o]


REGARDS = [(dx, dy) for dy in (-2, 0, 2) for dx in (-2, 0, 2)]    # 9 positions de la pupille
REFLECTEUR = {n: {(48, 16): reflecteur(n), (24, 8): reflecteur_petit(n)} for n in ('VOL', 'REPLIE')}
BALISE = {16: g("""
.......11.......
......1331......
......1331......
.....132231.....
....13211231....
...1321..1231...
..1321.11.1231..
.1331.1331.1331.
.1331.1331.1331.
..1321.11.1231..
...1321..1231...
....13211231....
.....132231.....
......1331......
......1331......
.......11......."""), 12: g("""
.....11.....
....1331....
...132231...
..1321.231..
.1321...231.
133.1331.331
133.1331.331
.1321...231.
..1321.231..
...132231...
....1331....
.....11....."""), 5: g("""
.131.
13131
31.13
13131
.131."""), 8: g("""
...11...
..1331..
.13..31.
13.33.31
13.33.31
.13..31.
..1331..
...11...""")}

if __name__ == '__main__':
    from pathlib import Path
    from PIL import Image
    I = Path(__file__).resolve().parent; A = I.parent / 'ia' / 'a1'
    rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))
    fonds = (0x114, 0x54A, 0xE84, 0xFD8); W, H = 210, 74; im = Image.new('RGB', (W, H * len(fonds)))
    for k, f in enumerate(fonds):
        im.paste(rgb(f), (0, k * H, W, k * H + H))
        def pose(gr, pal, x, y):
            for j, r in enumerate(gr):
                for i, c in enumerate(r):
                    if c != '.': im.putpixel((x + i, k * H + y + j), rgb(PAL[pal][int(c) - 1]))
        x = 3
        for p in MIROIR.values(): pose(p[16], 'VEILLE', x, 3); x += 18
        pose([r[::-1] for r in MIROIR['TROIS_QUARTS'][16]], 'VEILLE', x, 3); x += 18
        pose(MIROIR['FACE'][16], 'ACTIF', x, 3); x += 18
        pose(eclat(MIROIR['FACE'][16]), 'ACTIF', x, 3); x += 22
        for p in MIROIR.values():
            for t in (12, 8, 5): pose(p[t], 'VEILLE', x, 3); x += t + 2
        pose(REFLECTEUR['VOL'][(48, 16)], 'VEILLE', 3, 26); pose(REFLECTEUR['REPLIE'][(48, 16)], 'ACTIF', 57, 26)
        pose(REFLECTEUR['VOL'][(24, 8)], 'VEILLE', 112, 26); pose(REFLECTEUR['REPLIE'][(24, 8)], 'ACTIF', 112, 38)
        pose(BALISE[16], 'FROIDE', 145, 26); pose(BALISE[12], 'FROIDE', 163, 26); pose(BALISE[8], 'FROIDE', 178, 26); pose(BALISE[5], 'FROIDE', 189, 26)
        pose(eclat(MIROIR['TROIS_QUARTS'][16]), 'ACTIF', 3, 48); pose(eclat(MIROIR['TRANCHE'][16]), 'ACTIF', 21, 48)
    pose(reflecteur('VOL', -2, 2), 'VEILLE', 57, 48); pose(reflecteur('REPLIE', 2, 2), 'ACTIF', 112, 52)
    im.save(I / 'veilleurs_x1.png')
    # .h : images posees au centre d'une case 16x16 (ou 48x16), tuiles rangee du haut puis du bas
    def cadre(gr, l):
        w, h = len(gr[0]), len(gr); ox, oy = (l - w) // 2, (16 - h) // 2; o = [[0] * l for _ in range(16)]
        for y, r in enumerate(gr):
            for x, c in enumerate(r): o[oy + y][ox + x] = 0 if c == '.' else int(c)
        return o
    def tuiles(o, xs): return [sum(o[ty + y][tx + x] << (14 - 2 * x) for x in range(8)) for ty in (0, 8) for tx in xs for y in range(8)]
    bgr = lambda c: ((c & 15) << 8) | (c & 0xF0) | (c >> 8)
    h = ['/* Genere par nadir/atelier/vol/veilleurs_vol.py - ne pas editer. Couleur 3 = blanc. Autre cote du trois quarts : miroir H. */']
    def arr(nom, v):
        h.append(f'static const u16 __far {nom}[{len(v)}] = {{'); h.append(',\n'.join(','.join(f'0x{w:04X}' for w in v[i:i + 8]) for i in range(0, len(v), 8))); h.append('};')
    h.append('/* MIROIR_TUILES[pose][taille][4 tuiles] : poses face, 3/4, tranche, puis les 3 memes en ECLAT ; tailles 16, 12, 8, 5 */')
    v = []
    for f in (lambda q: q, eclat):
        for q in MIROIR.values():
            for t in (16, 12, 8, 5): v += tuiles(cadre(f(q[t]), 16), (0, 8))
    arr('MIROIR_TUILES', v)
    h.append('/* REFLECTEUR_TUILES[pose][taille] : 3 cases 16x16 cote a cote, 4 tuiles chacune ; poses vol, repliee ; tailles 48x16, 24x8 */')
    v = []
    for q in REFLECTEUR.values():
        for t in q.values():
            o = cadre(t, 48)
            for cx in (0, 16, 32): v += tuiles(o, (cx, cx + 8))
    arr('REFLECTEUR_TUILES', v)
    h.append('/* REFLECTEUR_OEIL[pose][regard] : case CENTRALE seule (4 tuiles), 48x16 ; regard = (dy + 1) * 3 + (dx + 1), dx et dy dans -1..1 (4 = centre) */')
    arr('REFLECTEUR_OEIL', sum((tuiles(cadre(reflecteur(n, *q), 48), (16, 24)) for n in REFLECTEUR for q in REGARDS), []))
    arr('BALISE_TUILES', sum((tuiles(cadre(q, 16), (0, 8)) for q in (BALISE[t] for t in (16, 12, 8, 5))), []))
    for n, q in PAL.items(): arr('PAL_' + n, [0] + [bgr(c) for c in q])
    t = I / 'veilleurs.h.tmp'; t.write_text('\n'.join(h) + '\n', encoding='ascii'); t.replace(I / 'veilleurs.h')
