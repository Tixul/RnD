"""L'HELIOSTAT : coeur tournant (7a g2, sans l'oeil du haut) et couronne de 12 miroirs (7b g1).
    py -3.11 -B heliostat.py -> coeur_tex.bin, heliostat.h, heliostat_planche.png, mesures
COEUR : texture 256x256, un octet par pixel (0 transparent, 1..3), dessin 32x32 au centre : format du moteur de src/main.c. Trois etats par palette.
COURONNE : plan de fond, 12x12 cases. Chaque miroir possede ses cases : le jeu change l'etat d'UN miroir en recopiant ses mots de carte."""
import math
from pathlib import Path
from PIL import Image
I = Path(__file__).resolve().parent
FOND = 0x003
COEUR = {'DORT': (0x124, 0x358, 0x8EF), 'VEILLE': (0x235, 0x68A, 0xFFF), 'BRULE': (0x401, 0xA32, 0xFFC)}
MIROIR = {'VIF': (0x124, 0x357, 0x68A), 'BRULANT': (0x510, 0xB51, 0xE93), 'MORT': (0x012, 0x013, 0x235), 'REFLET': (0x235, 0x58A, 0x7AC)}          # REFLET : un seul miroir a la fois, il court autour de la couronne
ASTRE = [(0x013, 0x013, 0x422), (0x013, 0x411, 0xA42), (0x013, 0x932, 0xD63)]                          # phases 1, 2, 3 : memes tuiles, le croissant s'epaissit par la palette
BRAS = (0x012, 0x135, 0x358)
rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))


def coeur():
    g = [[0] * 32 for _ in range(32)]
    for y in range(32):
        for x in range(32):
            u, v = x - 15.5, y - 15.5; r = math.hypot(u, v); a = math.degrees(math.atan2(u, -v)); c = 0                # a = 0 en haut
            if 8 <= r < 15: c = 1 if r > 14 or r < 9 else 2 if r > 13 or r < 10 else 1                                      # anneau blinde : contour, lisere d'acier, blindage sombre
            if 10 <= r < 13 and min(abs(abs(a) - k) for k in (0, 60, 120)) * r / 57 < .8: c = 2                                # joints
            if v > 0 and abs(u) < 7 and 4 < v < 16:                                                                          # berceau de la lentille, en bas
                q = math.hypot(u, v - 10); c = 3 if q < 4.3 else 1 if q < 5.4 else 2 if q < 6.3 else c
            g[y][x] = c
    return g


POS = [(0, -40), (19, -37), (37, -19), (40, 0), (37, 19), (19, 37), (0, 40), (-19, 37), (-37, 19), (-40, 0), (-37, -19), (-19, -37)]     # de midi, sens horaire


def cases(k):
    """cases (rangee, colonne) de la grille 12x12 qui appartiennent au miroir k"""
    x, y = POS[k]; return [(r, c) for r in range((y - 8) // 8 + 6, (y + 7) // 8 + 7) for c in range((x - 8) // 8 + 6, (x + 7) // 8 + 7)]


PARTAGE = {(9, 9), (9, 2), (2, 9), (2, 2)}                              # coin commun a deux miroirs : reste vide


def miroir(k, mort):
    """indices 96x96 du miroir k seul (hexagone tourne vers le coeur)"""
    X, Y = POS[k]; a = math.atan2(Y, X); g = {}
    for y in range(-9, 9):
        for x in range(-9, 9):
            u, v = x + .5, y + .5; p, q = u * math.cos(a) + v * math.sin(a), v * math.cos(a) - u * math.sin(a)          # p = vers l'exterieur
            h = max(abs(p), (abs(p) + 1.732 * abs(q)) / 2)
            if h >= 7.5: continue
            if not mort: c = 1 if h > 6.5 else 3 if h > 5.3 else 3 if q < -.4 else 2 if q > .6 else 1
            else:
                c = 1 if h > 6.5 else 3 if h > 5.6 else 2
                if q > 1.5 and p > -1 and h < 9: c = 0                                                                           # un morceau est parti
                elif abs(q + p * .6 + 1) < .6 or abs(q - p * 1.1 - 1) < .5: c = 1                                             # felures
            if c: g[48 + X + x, 48 + Y + y] = c
    return g


def structure():
    g = {}
    for X, Y in POS:
        n = math.hypot(X, Y)
        for t in range(34, 68):
            r = t / 2
            for w in (-1, 0, 1):
                x, y = 48 + X / n * r - Y / n * w * .9, 48 + Y / n * r + X / n * w * .9; q = (math.floor(x), math.floor(y)); g[q] = max(g.get(q, 0), 3 if w == 0 else 1)
    for y in range(96):
        for x in range(96):
            r = math.hypot(x - 47.5, y - 47.5)
            if r < 19.4: g[x, y] = 1 if r > 18.4 or r < 16.4 and r > 3.2 else 2 if r > 16.4 else (2 if r < 2.2 else 1)      # collier ; pivot TERNE au centre
    return g


def composer(etats):
    """-> index 96x96 et palette par case. etats[k] dans VIF, BRULANT, MORT"""
    g = structure(); pal = {}
    for k, e in enumerate(etats):
        own = set(cases(k)) - PARTAGE; m = miroir(k, e == 'MORT')
        for r, c in own:
            pal[r, c] = e
            for y in range(8):
                for x in range(8): q = (c * 8 + x, r * 8 + y); g[q] = m[q] if q in m else (g.get(q, 0) and 1)                  # un bras dans la case d'un miroir : ton sombre commun
    for r, c in PARTAGE:
        for y in range(8):
            for x in range(8): g.pop((c * 8 + x, r * 8 + y), None)
    return g, pal


def astre():
    """bord de la planete, lignes 120 a 151 (rangees 15 a 18), indices ; symetrique. 1 = nuit, 2 = coeur du croissant, 3 = lisere"""
    g = {}
    for x in range(160):
        u = x - 79.5; y0 = 124 + 250 - math.sqrt(250 * 250 - u * u); e = max(0, 1 - (u / 84) ** 2)
        for y in range(120, 152):
            d = y + .5 - y0
            if d >= 0: g[x, y] = 3 if d < .6 + 1.4 * e else 2 if d < .6 + 6 * e else 1
    return g


def dessine(im, etats, x0, y0):
    g, pal = composer(etats)
    for (x, y), v in g.items():
        if v: im.putpixel((x0 + x, y0 + y), rgb((MIROIR[pal[y // 8, x // 8]] if (y // 8, x // 8) in pal else BRAS)[v - 1]))


def rotor(im, etat, ang, cx, cy, z=1.):
    g = coeur(); c, s = math.cos(ang) / z, math.sin(ang) / z
    for y in range(-24, 24):
        for x in range(-24, 24):
            u, v = math.floor(16 + (x + .5) * c + (y + .5) * s), math.floor(16 - (x + .5) * s + (y + .5) * c)
            if 0 <= u < 32 and 0 <= v < 32 and g[v][u]: im.putpixel((cx + x, cy + y), rgb(COEUR[etat][g[v][u] - 1]))


if __name__ == '__main__':
    t = bytearray(65536); g = coeur()
    for y in range(32): t[(112 + y) * 256 + 112:(112 + y) * 256 + 144] = bytes(g[y])
    (I / 'coeur_tex.bin').write_bytes(t)
    T = {}; bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8
    def mot(gr, r, c, pal):
        m = tuple(tuple(gr.get((c * 8 + x, r * 8 + y), 0) for x in range(8)) for y in range(8))
        if not any(map(any, m)): return 0
        for f, w in ((0, m), (0x8000, tuple(l[::-1] for l in m)), (0x4000, m[::-1]), (0xC000, tuple(l[::-1] for l in m[::-1]))):
            if w in T: return T[w] | f | pal << 9
        T[m] = len(T) + 1; return T[m] | pal << 9
    P = ['VIF', 'BRULANT', 'MORT']; vif, pv = composer(['VIF'] * 12); mort, _ = composer(['MORT'] * 12)
    carte = [mot(vif, r, c, 1 if (r, c) in pv else 0) for r in range(12) for c in range(12)]; L = []
    for k in range(12):
        for r, c in sorted(set(cases(k)) - PARTAGE): L.append((k, r, c, mot(vif, r, c, 1), mot(mort, r, c, 3)))
    for k in range(12):
        for e in (False, True): p = [(x, y) for x, y in miroir(k, e) if (y // 8, x // 8) in PARTAGE]; assert not p, ('miroir coupe', k, len(p))
    assert len({(r, c) for _, r, c, _, _ in L}) == len(L), 'case partagee entre deux miroirs'
    deb = [next(i for i, l in enumerate(L) if l[0] == k) for k in range(12)] + [len(L)]
    tab = lambda n, d, ty='u16', k=12: f'static const {ty} __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' if ty == 'u16' else str(v) for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
    o = f'''/* Genere par nadir/atelier/heliostat/heliostat.py - ne pas editer. u8, u16 : types de la sequence.
   COURONNE : plan de fond, 12 x 12 cases ; centre du coeur = coin commun des 4 cases du milieu (48, 48). Mot = tuile (1..HC_NT) | palette << 9 | miroirs 0x8000 / 0x4000.
   Palettes HC_PAL : 0 structure, 1 miroir vif, 2 miroir brulant (les MEMES tuiles que vif), 3 miroir mort (autres tuiles), 4 reflet (les tuiles de vif : HC_VIF + 0x0600).
   Miroir k (0 = midi, sens horaire) : entrees HC_DEBUT[k] a HC_DEBUT[k+1]-1 de HC_CASE (rangee << 8 | colonne), HC_VIF, HC_MORT. Brulant = HC_VIF + 0x0200. */
#define HC_NT {len(T)}
'''
    o += tab('HC_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for m in T for l in m], k=8) + tab('HC_PAL', [v for p in (BRAS, *MIROIR.values()) for v in [0] + [bgr(c) for c in p]], k=4) + tab('HC_CARTE', carte)
    o += tab('HC_DEBUT', deb, 'u8', 13) + tab('HC_CASE', [r << 8 | c for _, r, c, _, _ in L]) + tab('HC_VIF', [l[3] for l in L]) + tab('HC_MORT', [l[4] for l in L]) + '/* coeur : DORT, VEILLE, BRULE */\n' + tab('HC_COEUR_PAL', [v for p in COEUR.values() for v in [0] + [bgr(c) for c in p]], k=4)
    A = astre(); base = T; T = {}; ca = [mot({(x, y - 120): v for (x, y), v in A.items()}, q, c, 0) for q in range(4) for c in range(20)]
    o += f'/* bord de la planete : 4 rangees x 20 colonnes, rangees 15 a 18 de l ecran ; tuiles 1..HA_NT, palette 0 a decaler. HA_PAL : phases 1, 2, 3. */\n#define HA_NT {len(T)}\n' + tab('HA_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for m in T for l in m], k=8) + tab('HA_CARTE', ca, k=20) + tab('HA_PAL', [v for p in ASTRE for v in [0] + [bgr(c) for c in p]], k=4)
    print('bord de la planete, tuiles', len(T)); T = base
    (I / 'heliostat.h').write_text(o, encoding='ascii')
    def lum(c):
        l = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in [((c >> s) & 15) / 15 for s in (8, 4, 0)]]; y = .2126 * l[0] + .7152 * l[1] + .0722 * l[2]; return 116 * y ** (1 / 3) - 16 if y > .008856 else 903.3 * y
    print('tuiles', len(T), 'cases par miroir', [deb[k + 1] - deb[k] for k in range(12)])
    print('clarte : lentille / anneau', {n: round(lum(p[2]) - lum(p[1])) for n, p in COEUR.items()}, '; lentille / reflet', {n: round(lum(p[2]) - lum(MIROIR['REFLET'][2])) for n, p in COEUR.items()}, 'reflet / vif', round(lum(MIROIR['REFLET'][2]) - lum(MIROIR['VIF'][2])), '; balle doree 0xFC3 / astre', [round(lum(0xFC3) - max(map(lum, p))) for p in ASTRE], '; lentille / miroir vif', round(lum(COEUR['VEILLE'][2]) - lum(MIROIR['VIF'][2])), '; lentille / miroir brulant', round(lum(COEUR['BRULE'][2]) - lum(MIROIR['BRULANT'][2])), '; miroir vif / mort (tons clairs)', round(lum(MIROIR['VIF'][2]) - lum(MIROIR['MORT'][2])), '; mort / fond', round(lum(MIROIR['MORT'][2]) - lum(FOND)), '; pivot / lentille en veille', round(lum(COEUR['VEILLE'][2]) - lum(BRAS[1])))
    V = [(['VIF'] * 2 + ['REFLET'] + ['VIF'] * 9, 'DORT', 0.), (['VIF'] * 5 + ['MORT', 'VIF', 'MORT', 'VIF', 'REFLET', 'VIF', 'VIF'], 'VEILLE', .9), (['MORT', 'BRULANT', 'MORT', 'BRULANT', 'BRULANT', 'MORT', 'BRULANT', 'MORT', 'MORT', 'BRULANT', 'MORT', 'BRULANT'], 'BRULE', -.7)]
    pl = Image.new('RGB', (1470, 640), (40, 40, 48))
    for i, (e, s, a) in enumerate(V):
        im = Image.new('RGB', (160, 152), rgb(FOND)); [im.putpixel(((37 * j * j + 11) % 160, (53 * j + 7 * j * j) % 152), (102, 119, 170)) for j in range(26)]
        for (x, y), v in astre().items(): im.putpixel((x, y), rgb(ASTRE[i][v - 1]))
        for b in range(9): x, y = 80 + round(52 * math.cos(.35 + b * .3)), 80 + round(62 * math.sin(.35 + b * .3)); im.paste(rgb(0x620), (x - 2, y - 2, x + 3, y + 3)); im.paste(rgb(0xFC3), (x - 1, y - 1, x + 2, y + 2))      # balles d'essai
        dessine(im, e, 32, 20); rotor(im, s, a, 80, 68); pl.paste(im.resize((480, 456), 0), (490 * i, 0)); pl.paste(im, (170 * i, 470))
    for i, s in enumerate(COEUR):
        for j in range(8): im = Image.new('RGB', (48, 48), rgb(FOND)); rotor(im, s, j * math.pi / 4, 24, 24); pl.paste(im, (520 + 50 * j, 470 + 52 * i)); 
        im = Image.new('RGB', (48, 48), rgb(FOND)); rotor(im, s, 0, 24, 24); pl.paste(im.resize((144, 144), 0), (930 + 150 * i, 470))
    pl.save(I / 'heliostat_planche.png')
