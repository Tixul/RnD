"""ECRANS du courrier, missions 3 a 5 : MER DE VERRE, VESPER, HELIOSTAT. Briefing (timbre) et carte pour chacune. Meme police, memes palettes de texte et meme format que ecrans.h.
    py -3.11 -B ecrans2.py -> ecrans2.h, attendu_*_x1.png, ecrans2_planche.png       d'apres 9d g1, 9e g2, 9f g1, 9g g1 (sans aucune coque rouge)"""
import math, random, sys
from pathlib import Path
from PIL import Image
I = Path(__file__).resolve().parent; sys.path[:0] = [str(I), str(I.parent / 'verre')]
import ecrans as E, codeur, police, sol as S, objets as O, horizon as H
from ecrans import FOND, PAPIER, PLI, TRAIT, NOIR, CADRE, CLAIR, MOY, SOMB, CYAN, OR, CREME
VIF = 0x7EE


def timbre(e, x0, y0, m):
    e.R(CADRE, x0, y0, 32, 40)
    for k in range(1, 32, 4): [e.X(PAPIER, x0 + k + a, y) for a in (0, 1) for y in (y0, y0 + 39)]
    for k in range(1, 40, 4): [e.X(PAPIER, x, y0 + k + a) for a in (0, 1) for x in (x0, x0 + 31)]
    x, y = x0 + 3, y0 + 3; e.R(NOIR, x, y, 26, 34)
    P = lambda c, *p: e.P(c, *[(x + a, y + b) for a, b in p]); L = lambda c, *p: e.L(c, *[(x + a, y + b) for a, b in p])
    if m == 3:                                                   # une epave prise dans la mer de verre
        e.R(SOMB, x, y + 20, 26, 14); P(MOY, (0, 26), (9, 21), (14, 27), (8, 33), (0, 33)); L(NOIR, (9, 20), (14, 27), (8, 33)); L(NOIR, (14, 27), (25, 24)); L(NOIR, (17, 26), (20, 33))
        P(NOIR, (3, 22), (3, 16), (8, 11), (19, 7), (23, 9), (23, 15), (18, 20), (8, 23)); P(CLAIR, (4, 18), (8, 13), (19, 8), (22, 10), (20, 14), (8, 19)); P(CADRE, (5, 16), (9, 12), (18, 9), (17, 11), (8, 16)); L(NOIR, (11, 11), (13, 18)); L(NOIR, (16, 9), (18, 16))
        [e.X(CADRE, x + a, y + b) for a, b in ((4, 4), (14, 3), (21, 5))]
    elif m == 4:                                                 # l'arche entre les tours
        for a, h, w in ((0, 16, 5), (4, 22, 4), (18, 20, 4), (21, 13, 5)):
            e.R(SOMB, x + a, y + 34 - h, w, h); e.R(MOY, x + a, y + 34 - h, 1, h)
            for k in range(3, h - 2, 5): e.X(CYAN, x + a + 2, y + 34 - h + k) if y + 34 - h + k < 47 else None
        P(CADRE, (12, 5), (13, 5), (16, 11), (16, 29), (9, 29), (9, 11)); P(CLAIR, (13, 5), (16, 11), (16, 29), (13, 29)); P(CLAIR, (9, 22), (6, 29), (6, 32), (9, 30)); P(CLAIR, (16, 22), (19, 29), (19, 32), (16, 30)); e.R(NOIR, x + 11, y + 13, 4, 4); e.R(CYAN, x + 12, y + 14, 2, 2); e.R(NOIR, x + 9, y + 26, 8, 1)
    else:                                                        # le miroir et son rayon
        for a in range(26):
            for b in range(26, 34):
                if math.hypot(a - 12.5, b - 52) < 24.5: e.X(SOMB, x + a, y + b)
        for k in range(8):
            a = k * math.pi / 4; u, v = round(12.5 + 9 * math.cos(a)), round(11 + 8 * math.sin(a)); L(MOY, (12, 11), (u, v)); e.R(CLAIR, x + u - 1, y + v - 1, 3, 3); e.X(CADRE, x + u - 1, y + v - 1)
        e.R(OR, x + 12, y + 14, 2, 14); e.d.ellipse((x + 9, y + 8, x + 16, y + 14), fill=MOY); e.R(CREME, x + 12, y + 11, 2, 2)


LIEUX = {3: (' LA MER  ', 'DE VERRE '), 4: ('         ', ' VESPER  '), 5: ('         ', 'HÉLIOSTAT')}
TEXTES = {3: ('PAS DE RELIEF', 'ICI. SEULES LES', 'ÉPAVES DONNENT', 'DE L\'OMBRE.'), 4: ('L\'ARCHE A TROIS', 'PYLÔNES. JE DOIS', 'PASSER DESSOUS', 'POUR L\'ALLUMER.'), 5: ('L\'ARCHE EST', 'PRÊTE. LÀ-HAUT,', 'L\'HÉLIOSTAT', 'L\'ATTEND.')}


def briefing(m):
    e = E.Ecran(); E.lettre(e); e.R(TRAIT, 7, 15, 66, 66); e.R(FOND, 8, 16, 64, 64); timbre(e, 100, 16, m)
    e.R(TRAIT, 16, 82, 128, 1); e.champ('LIEU_1', 8, 10, 9, LIEUX[m][0], 'TITRE', haut=False); e.champ('LIEU_2', 9, 10, 9, LIEUX[m][1], 'VALEUR', haut=False)
    for k, t in enumerate(TEXTES[m]): e.champ(f'LIGNE_{k + 1}', 11 + 2 * k, 2, 16, t, 'TEXTE')
    e.t.add((17, 18)); return e


def sprite(e, g, pal, x, y):
    for j, l in enumerate(g):
        for i, v in enumerate(l):
            if v: e.X(pal[v - 1], x + i, y + j)



def carte(titre):
    e = E.Ecran(); E.lettre(e); e.champ('TITRE', 1, (20 - len(titre)) // 2, len(titre), titre, 'TITRE', haut=False); e.champ('INVITE', 17, 5, 10, 'A : PARTIR', 'VALEUR', haut=False)
    e.R(TRAIT, 8, 16, 144, 120); e.R(FOND, 9, 17, 142, 118)
    for k, ch in enumerate(titre):                               # l'accent du titre est dessine dans le cadre, une case au-dessus : le titre s'ecrit avec la lettre de base
        if ch in police.BASE:
            x = ((20 - len(titre)) // 2 + k) * 8; e.R(PAPIER, x + 1, 5, 7, 3)
            for j, l in enumerate(police.tuile(police.QUEL[ch])): [e.X(E.TXT['TITRE'][0], x + i, j) for i, v in enumerate(l) if v]
    return e


def carte_verre():
    e = carte('LA MER DE VERRE'); b = carte('LA MER DE VERRE'); T = S.peindre(1, False)
    V, _ = H.bande(2); HZ = 42
    for y in range(32):
        for x in range(142):
            v = V[57 + x, y]
            if v and HZ - 32 + y >= 17: e.X((SOMB, MOY, VIF)[v - 1], 9 + x, HZ - 32 + y)
    for y in range(HZ, 135):
        z = 7200 / (y - HZ + 46); w = z / 92
        for x in range(9, 151):
            k = T[int(z * 2.3 + 8) % 256][int((x - 80) * w * 1.9 + 92) % 256]
            e.X((NOIR, SOMB, MOY, VIF)[k] if y < 120 else (0x213, 0x325, 0x437, 0x437)[k] if y < 128 else (0x511, 0x713, 0xA34, 0xA34)[k], x, y)
    for n, x, y in (('EPAVE', 30, 66), ('CONTENEUR', 104, 92), ('EPAVE', 112, 58)):                       # ombre du jeu : noire, liseree de cyan, vers l'avant et la droite
        e.P(VIF, (x + 4, y + 16), (x + 23, y + 15), (x + 39, y - 3), (x + 24, y - 3)); e.P(NOIR, (x + 6, y + 15), (x + 22, y + 14), (x + 36, y - 2), (x + 25, y - 2)); sprite(e, O.dessin(n, 0), (NOIR, 0x358, 0x8DD), x, y)
    q = [(round(80 + 10 * math.sin((y - 40) / 17)), y) for y in range(132, 44, -8)]; ROUTE['VERRE'] = q; E.chemin(e, q, (2, 5, 8)); E.cadrer(e, b); return e


def boite(e, x, y, w, h, toit, g, d, fen=None):
    """tour isometrique ; (x, y) = coin bas du losange de base"""
    e.P(g, (x, y), (x - w, y - w // 2), (x - w, y - w // 2 - h), (x, y - h)); e.P(d, (x, y), (x + w, y - w // 2), (x + w, y - w // 2 - h), (x, y - h)); e.P(toit, (x, y - h), (x - w, y - w // 2 - h), (x, y - w - h), (x + w, y - w // 2 - h))
    e.L(NOIR, (x, y), (x - w, y - w // 2), (x - w, y - w // 2 - h), (x, y - w - h), (x + w, y - w // 2 - h), (x + w, y - w // 2), (x, y)); e.L(NOIR, (x, y), (x, y - h))
    if fen and x > 24:
        for k in range(5, h, 5): e.L(fen, (x + 3, y - k), (x + w - 3, y - k - w // 2 + 3))


DORES = ((-3, -1), (-1, -5), (-1, -3), (-2, 1), (2, -1), (3, 1), (2, 4))       # sept toits : soleil a droite, toit et flanc droit dores, flanc gauche a l ombre


def carte_vesper():
    e = carte('VESPER'); b = carte('VESPER'); e.R(PAPIER, 9, 17, 142, 118); cx, cy = 80, 84
    for s in (-1, 1): e.P(PLI, (cx - 90, cy - s * 45 - 7), (cx + 90, cy + s * 45 - 7), (cx + 90, cy + s * 45 + 7), (cx - 90, cy - s * 45 + 7))
    e.P(PLI, (cx, cy - 18), (cx + 36, cy), (cx, cy + 18), (cx - 36, cy))
    B = []
    for i in range(-5, 6):
        for j in range(-5, 6):
            if abs(i) < 1 or abs(j) < 1 or abs(i) + abs(j) < 3: continue
            x, y = cx + (i - j) * 16, cy + (i + j) * 8 + 8; B.append((y, x, (14, 22, 30, 18)[(i * 3 + j * 5) % 4] - (8 if y > cy + 8 else 0), i, j))
    def arche():
        e.R(NOIR, cx - 5, cy - 36, 11, 40); e.P(CADRE, (cx, cy - 46), (cx - 4, cy - 36), (cx - 4, cy), (cx, cy)); e.P(CLAIR, (cx, cy - 46), (cx + 4, cy - 36), (cx + 4, cy), (cx, cy)); e.P(CLAIR, (cx - 4, cy - 10), (cx - 9, cy + 2), (cx - 4, cy)); e.P(MOY, (cx + 4, cy - 10), (cx + 9, cy + 2), (cx + 4, cy)); e.R(VIF, cx - 1, cy - 32, 2, 3)
        e.P(CLAIR, (cx - 1, cy - 46), (cx + 1, cy - 46), (cx, cy - 50))
        for x, y in ((cx - 30, cy + 2), (cx + 30, cy + 2), (cx, cy + 19)):
            h = 26 if y < cy + 9 else 15; e.R(NOIR, x - 2, y - h, 5, h + 1); e.R(CADRE, x - 1, y - h, 1, h); e.R(CLAIR, x, y - h, 2, h); e.d.ellipse((x - 4, y - h - 7, x + 4, y - h + 1), fill=NOIR); e.d.ellipse((x - 3, y - h - 6, x + 3, y - h), fill=VIF)
    fait = False
    for y, x, h, i, j in sorted(B):
        if y > cy + 6 and not fait: arche(); fait = True
        dore = (i, j) in DORES; boite(e, x, y, 14, h, *((OR, SOMB, 0xA62, NOIR) if dore else (MOY, SOMB, PAPIER, MOY if (i + j) % 3 else CYAN)))
    q = [(cx - 68 + 8 * k, cy + 34 - 4 * k) for k in range(6)] + [(cx + 28 + 8 * k, cy - 14 - 4 * k) for k in range(6)]; ROUTE['VESPER'] = q[:6]; E.chemin(e, q[:6], ()); E.chemin(e, q[6:], ()); E.cadrer(e, b); return e


def carte_helio():
    e = carte('L\'HÉLIOSTAT'); b = carte('L\'HÉLIOSTAT'); X, Y = 80, 60
    r = random.Random(8)
    for _ in range(26): e.X((CLAIR, MOY)[r.random() < .6], r.randrange(12, 148), r.randrange(19, 104))
    R = 210; e.d.ellipse((X - R - 2, 106, X + R + 2, 106 + 2 * R + 4), fill=TRAIT); e.d.ellipse((X - R, 108, X + R, 108 + 2 * R), fill=SOMB); e.d.ellipse((X - R - 10, 114, X + R - 26, 114 + 2 * R), fill=PAPIER)
    for x, y, w in ((46, 126, 18), (104, 122, 14), (118, 130, 20), (64, 118, 10)): e.L(SOMB, (x, y), (x + w, y)); e.L(SOMB, (x + 3, y + 1), (x + w - 4, y + 1))
    M = [(X + 50 * math.cos(math.pi * k / 6), Y + 30 * math.sin(math.pi * k / 6), k) for k in range(12)]
    for x, y, k in M: e.L(TRAIT, (X, Y), (round(x), round(y)))
    e.R(NOIR, X - 3, Y + 10, 7, 40); e.R(OR, X - 2, Y + 10, 5, 42); e.R(CREME, X - 1, Y + 10, 3, 42); e.d.ellipse((X - 11, 108, X + 11, 115), fill=0xA62); e.d.ellipse((X - 7, 109, X + 7, 113), fill=OR); e.R(CREME, X - 3, 110, 7, 2)
    for x, y, k in sorted(M, key=lambda m: m[1]):
        w = 5 + 3 * abs(math.sin(math.pi * k / 6)); h = 7; f = lambda c, a, b: e.P(c, *[(round(x + a * math.cos(math.pi * (j + .5) / 4)), round(y + b * math.sin(math.pi * (j + .5) / 4))) for j in range(8)])
        f(NOIR, w + 2, h + 2); f(CADRE, w + 1, h + 1); f(CLAIR, w - .5, h - .5); e.L(MOY, (round(x - w * .5), round(y + h * .5)), (round(x + w * .5), round(y - h * .5)))
    e.d.ellipse((X - 13, Y - 12, X + 13, Y + 12), fill=NOIR); e.d.ellipse((X - 11, Y - 10, X + 11, Y + 10), fill=CLAIR); e.d.ellipse((X - 11, Y - 7, X + 11, Y + 10), fill=MOY); e.d.ellipse((X - 6, Y - 5, X + 6, Y + 6), fill=NOIR); e.d.ellipse((X - 4, Y - 3, X + 4, Y + 4), fill=CREME)
    q = [(132 - round(14 * math.sin(k / 3.2)), 122 - 7 * k) for k in range(8)]; ROUTE['HELIO'] = q; E.chemin(e, q, ()); E.cadrer(e, b); return e


ROUTE = {}
EC = {'BR3': lambda: briefing(3), 'BR4': lambda: briefing(4), 'BR5': lambda: briefing(5), 'VERRE': carte_verre, 'VESPER': carte_vesper, 'HELIO': carte_helio}


def monter(n, e):
    im = e.im.copy()
    for nom, r, c, k, t, p, _ in e.champs:
        if nom.startswith('LIGNE') or nom == 'LIEU_2': E.ecrire(im, r, c, t, p)
        else:
            for i, ch in enumerate(t):
                if nom == 'TITRE': ch = police.BASE.get(ch, ch)
                for y, l in enumerate(police.tuile(ch)):
                    for x, v in enumerate(l):
                        if v: im.putpixel(((c + i) * 8 + x, r * 8 + y), E.TXT[p][v - 1])
    if n[:2] == 'BR':
        for y, l in enumerate(E.NR.nour()):
            for x, v in enumerate(l): im.putpixel((8 + x, 16 + y), v)
        E.ecrire(im, 17, 18, '>', 'VALEUR')
    return im


if __name__ == '__main__':
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; pal = lambda P: [v for p in P for v in ([0] + [bgr(c) for c in p] + [0] * 3)[:4]] or [0]
    tab = lambda n, d, k=20, ty='u16': f'static const {ty} __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' if ty == 'u16' else str(v) for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
    o = '/* Genere par nadir/atelier/ecrans/ecrans2.py - ne pas editer. Missions 3 a 5. Inclure ecrans.h d abord (police, palettes de texte). */\n'
    pl = Image.new('RGB', (1970, 930), (40, 40, 48)); ko = False
    for k, (n, f) in enumerate(EC.items()):
        e = f(); im = E.rgb(monter(n, e)); im.save(I / f'attendu_{n}_x1.png'); pl.paste(im.resize((480, 456), 0), (490 * (k % 3), 466 * (k // 3))); pl.paste(im, (1480 + 165 * (k % 3), 10 + 160 * (k // 3)))
        try: P2, P1, D, c2, c1 = codeur.coder(e.grille(), e.t, FOND, 12, 8)
        except AssertionError as x: print(n, 'KO', x); ko = True; continue
        print(n, 'tuiles', len(D), 'palettes', len(P2), '+', len(P1), 'total avec police', len(D) + len(police.ORDRE) + (104 if n[:2] == 'BR' else 0))
        o += f'\n/* ---- {n} */\n#define {n}_NT {len(D)}\n#define {n}_NP2 {len(P2)}\n#define {n}_NP1 {len(P1)}\n' + tab(n + '_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for t in D for l in t], 8) + tab(n + '_PAL2', pal(P2), 4) + tab(n + '_PAL1', pal(P1), 4) + tab(n + '_CARTE2', c2) + tab(n + '_CARTE1', c1)
        for m, r, c, w, t, p, lib in e.champs: o += f'#define {n}_{m}_R {r}\n#define {n}_{m}_C {c}\n#define {n}_{m}_N {w}   /* TX_{p}, ex. "{t}" */\n'
        if n in ROUTE: o += f'#define {n}_ROUTE_N {len(ROUTE[n])}\n' + tab(n + '_ROUTE', [v for z in ROUTE[n] for v in z], 20, 'u8')
    pl.save(I / 'ecrans2_planche.png')
    if not ko: (I / 'ecrans2.h').write_bytes(__import__('unicodedata').normalize('NFD', o).encode('ascii', 'ignore')); print('ecrans2.h ecrit')
