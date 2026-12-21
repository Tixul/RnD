"""ECRANS de papier du courrier : COMPTE RENDU, BRIEFING, CARTE DES DENTS, CARTE DE VESTA. La mission est un timbre, le rang un cachet postal.
    py -3.11 -B ecrans.py -> ecrans.h, attendu_*_x1.png, ecrans_planche.png       d'apres les concepts 9a g1, 9b g2, 9c g1"""
import math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent; sys.path[:0] = [str(I), str(I.parent / 'nour'), str(I.parent / 'titre')]
import codeur, police
import portrait as NR
FOND, PAPIER, PLI, TRAIT, NOIR = 0x113, 0x124, 0x135, 0x358, 0x012
CADRE, CLAIR, MOY, SOMB = 0xACE, 0x58B, 0x347, 0x236
CYAN, PALE, OR, CREME, CORAIL = 0x4BC, 0xDFF, 0xEA4, 0xFEB, 0xF75
TXT = {'TITRE': (0xDFF, 0x7BD, 0x012), 'TEXTE': (0xCDF, 0x9BE, 0x012), 'VALEUR': (0x7EE, 0x4BC, 0x012), 'PERDU': (0xFBA, 0xF76, 0x012), 'COQUE': (0x124, 0x7EE, 0x7EE)}   # COQUE : tuiles du bandeau posees sur le papier


class Ecran:
    def __init__(s, fond=FOND): s.im = Image.new('I', (160, 152), fond); s.d = ImageDraw.Draw(s.im); s.t = set(); s.champs = []
    def P(s, c, *p): s.d.polygon(p, fill=c)
    def R(s, c, x, y, w, h): s.d.rectangle((x, y, x + w - 1, y + h - 1), fill=c)
    def L(s, c, *p): s.d.line(p, fill=c)
    def X(s, c, x, y):
        if 0 <= x < 160 and 0 <= y < 152: s.im.putpixel((int(x), int(y)), c)
    def champ(s, nom, r, c, n, exemple, pal, libelle=False, haut=True): s.t |= {(q, c + k) for k in range(n) for q in ((r - 1, r) if haut else (r,))}; s.champs.append((nom, r, c, n, exemple, pal, libelle))
    def grille(s): return [[s.im.getpixel((x, y)) for x in range(160)] for y in range(152)]


def lettre(e):
    """bord rayé du courrier aerien (periode 16 px, 2 tuiles) et papier"""
    e.R(PAPIER, 0, 0, 160, 152)
    for y in range(152):
        for x in range(160):
            b = min(x, y, 159 - x, 151 - y)
            if b < 5: e.X((CYAN, SOMB)[((x + y) // 4) % 4 > 0] if ((x + y) // 4) % 2 == 0 else PAPIER, x, y)
            elif b == 6: e.X(TRAIT, x, y)


def timbre(e, x0, y0, m):
    """32x40, dentele. m = 1 : les Dents, 2 : la station Vesta"""
    e.R(CADRE, x0, y0, 32, 40)
    for k in range(1, 32, 4): [e.X(PAPIER, x0 + k + a, y) for a in (0, 1) for y in (y0, y0 + 39)]
    for k in range(1, 40, 4): [e.X(PAPIER, x, y0 + k + a) for a in (0, 1) for x in (x0, x0 + 31)]
    x, y = x0 + 3, y0 + 3; e.R(NOIR, x, y, 26, 34)
    def P(c, *p): e.P(c, *[(x + a, y + b) for a, b in p])
    if m == 1:
        P(SOMB, (0, 33), (0, 22), (4, 16), (10, 26), (16, 26), (21, 15), (25, 21), (25, 33))
        P(MOY, (2, 33), (12, 5), (13, 5), (23, 33)); P(CLAIR, (2, 33), (12, 5), (13, 14), (10, 20), (12, 26), (8, 33))
        P(OR, (12, 4), (13, 4), (17, 14), (15, 13), (14, 17), (13, 10)); e.L(CREME, (x + 12, y + 4), (x + 14, y + 9)); [e.X(CADRE, x + a, y + b) for a, b in ((4, 5), (20, 4), (22, 11))]
    else:
        e.d.ellipse((x + 12, y + 3, x + 23, y + 14), fill=SOMB); e.d.ellipse((x + 10, y + 3, x + 20, y + 13), fill=NOIR)
        for a in (1, 18):
            e.R(CADRE, x + a, y + 18, 7, 11)
            for i in (0, 1):
                for j in range(3): e.R(MOY, x + a + 1 + 3 * i, y + 19 + 3 * j + (j > 0), 2, 2)
        e.R(CLAIR, x + 8, y + 23, 10, 1); e.d.ellipse((x + 8, y + 18, x + 17, y + 28), fill=CADRE); e.d.pieslice((x + 8, y + 18, x + 17, y + 28), -50, 130, fill=CLAIR); e.R(NOIR, x + 11, y + 21, 4, 4); e.R(CYAN, x + 12, y + 22, 2, 2)


def cachet(e, cx, cy):
    """cachet postal 48x48 ; le centre 24x24 (3x3 cases) recoit la lettre du rang"""
    for y in range(-21, 21):
        for x in range(-21, 21):
            d = math.hypot(x + .5, y + .5)
            if d < 20: e.X(CYAN if d > 18.4 or 14.8 < d < 15.8 else NOIR, cx + x, cy + y)
    for k in range(12):
        a = math.pi * (k + .5) / 6; e.R(CYAN, round(cx + 17 * math.cos(a) - 1), round(cy + 17 * math.sin(a) - 1), 2, 2)


def compte_rendu():
    e = Ecran(); lettre(e); timbre(e, 116, 42, 1); cachet(e, 132, 84)
    e.R(TRAIT, 16, 26, 128, 1)
    e.champ('TITRE', 2, 4, 12, 'COMPTE RENDU', 'TITRE', True); e.champ('RESULTAT', 4, 5, 9, 'ACCOMPLIE', 'VALEUR')
    for n, r, t, c, k, x in (('COQUE', 6, 'COQUE', 10, 4, None), ('TEMPS', 8, 'TEMPS', 9, 5, '03:12'), ('MEMOIRES', 10, 'MÉMOIRE', 11, 3, '0/1'), ('CONTINUES', 12, 'CONTINUES', 13, 1, '1'), ('EXPOSITION', 14, 'EXPOSITION', 14, 4, ' 47%'), ('COQUES_PERDUES', 16, 'COQUES PERDUES', 17, 1, '2')):
        e.champ('L_' + n, r, 2, len(t), t, 'TEXTE', True); e.champ(n, r, c, k, x, 'COQUE' if n == 'COQUE' else 'VALEUR')
        y = r * 8 + 10; e.L(PLI, (16, y), (107 if r < 13 else 143, y))
    for r in range(3): e.t |= {(9 + r, 15 + c) for c in range(3)}
    return e


def briefing(m=1):
    e = Ecran(); lettre(e); e.R(TRAIT, 7, 15, 66, 66); e.R(FOND, 8, 16, 64, 64); timbre(e, 100, 16, m)
    e.R(TRAIT, 16, 82, 128, 1); e.champ('LIEU_1', 8, 11, 7, ('  LES  ', 'STATION')[m - 1], 'TITRE', haut=False); e.champ('LIEU_2', 9, 11, 7, (' DENTS ', ' VESTA ')[m - 1], 'VALEUR', haut=False)
    for k, t in enumerate((('LA DERNIÈRE EST', 'À VESTA, DE', 'L\'AUTRE CÔTÉ DES', 'DENTS.'), ('VESTA NE RÉPOND', 'PLUS. LES', 'VEILLEURS Y', 'DORMENT.'))[m - 1]): e.champ(f'LIGNE_{k + 1}', 11 + 2 * k, 2, 16, t, 'TEXTE')
    e.t.add((17, 18)); return e


ROUTE = [None, None]


def chaine(e, y0, s, dore, rnd):
    """une chaine de dents : crete dentelee qui descend du bord exterieur vers la vallee ; versant clair, versant sombre, pied. s = -1 : a droite de la vallee"""
    vx = 78 - s * 6; ext = 8 if s > 0 else 152; n = 4; C = []
    for k in range(n + 1):                                             # sommets et creux alternes
        x = ext + (vx - ext) * k / n; y = y0 + 56 * (k / n) ** 1.15; C.append((round(x), round(y - (9 - k) * (k < n) + rnd.randint(-2, 2))))
        if k < n: C.append((round(x + (vx - ext) / n * .55), round(y + 9 + 4 * k / n + rnd.randint(-1, 2))))
    bas = [(x, y + 80) for x, y in reversed(C)]; e.P(PAPIER, *C, *bas)
    e.P(SOMB, *C, *[(x, y + 17 + (k % 2) * 4) for k, (x, y) in reversed(list(enumerate(C)))]); e.P(MOY, *C, *[(x, y + (9 if k % 2 == 0 else 3)) for k, (x, y) in reversed(list(enumerate(C)))])
    for x, y in C[2:-1:2]: e.L(SOMB, (x, y + 2), (x + s * 4, y + 13)); e.L(NOIR, (x + s * 5, y + 18), (x + s * 9, y + 30))
    e.L(NOIR, *[(x, y - 1) for x, y in C]); e.L(NOIR, C[-1], (C[-1][0], C[-1][1] + 30))
    if dore:                                                          # liseré d'or continu, qui s'amincit vers la vallee
        m = C[:7]; e.P(OR, *m, *[(x, y + (4 - k // 2 if k % 2 == 0 else 1)) for k, (x, y) in reversed(list(enumerate(m)))]); e.L(CREME, *m[:4])


vallee = lambda y: 78 + 7 * math.sin((y - 20) / 19)


def carte(titre, n):
    e = Ecran(); lettre(e); e.champ('TITRE', 1, 3, 14, titre, 'TITRE', haut=False); e.champ('INVITE', 17, 5, 10, 'A : PARTIR', 'VALEUR', haut=False)
    e.R(TRAIT, 8, 16, 144, 120); e.R(FOND, 9, 17, 142, 118); return e


def cadrer(e, base):
    for y in range(152):
        for x in range(160):
            if not (9 <= x < 151 and 17 <= y < 135): e.X(base.im.getpixel((x, y)), x, y)


SUITE = [[2, 0, 3, 1, 0, 2, 1, 3, 1], [2, 1, 2, 3, 0, 1, 3, 0, 2]]           # 4 chaines dans un ordre sans periode ; le moins de tuiles parmi 26 tirages


def dents():
    e = carte('   LES DENTS  ', 1); b = carte('', 1); e.R(PLI, 9, 17, 142, 118)                    # les tuiles se repetent, pas le dessin
    for k in range(-3, 6): chaine(e, 24 * k, 1, False, random.Random(4 + SUITE[0][k + 3])); chaine(e, 24 * k + 9, -1, True, random.Random(9 + SUITE[1][k + 3]))
    for y in range(17, 135):
        c, l = vallee(y), 11 + 2 * math.sin(y / 5) + (y // 7 % 2); e.L(NOIR, (round(c - l), y), (round(c + l), y))
    e.L(PLI, *[(round(vallee(y)) - 6, y) for y in range(17, 135)]); ROUTE[0] = [(round(vallee(y) + 3 * math.sin(y / 9)), y) for y in range(132, 16, -6)]; chemin(e, ROUTE[0], (3, 9, 15)); cadrer(e, b)
    for r in range(19):                                                # une case ne garde le creme que s'il lui reste une couleur
        for c in range(20):
            q = [(x, y) for y in range(r * 8, r * 8 + 8) for x in range(c * 8, c * 8 + 8)]; k = {e.im.getpixel(z) for z in q} - {FOND}
            if len(k) > 6: [e.X(OR, *z) for z in q if e.im.getpixel(z) == CREME]
    return e


def chemin(e, pts, relais, canal=False):
    if canal: e.R(NOIR, pts[0][0] - 2, pts[0][1] - 1, pts[-1][0] - pts[0][0] + 2, 3)
    for (a, b), (c, d) in zip(pts, pts[1:]):
        n = max(1, round(math.hypot(c - a, d - b) / 4))
        for k in range(n): e.R(0x7EE, round(a + (c - a) * k / n), round(b + (d - b) * k / n), 2, 1)
    for k in relais:
        x, y = pts[k]
        for j in range(-5, 6):
            for i in range(-5, 6):
                if abs(i) + abs(j) <= 5: e.X(NOIR if abs(i) + abs(j) == 5 or i == j == 0 else 0x7EE, x + i, y + j)


def vesta():
    e = carte(' STATION VESTA', 2); b = carte('', 2); X, Y = 80, 76
    for x, y in ((20, 30), (43, 24), (140, 28), (124, 40), (17, 92), (30, 128), (146, 118), (118, 130), (54, 119), (104, 22), (13, 58), (147, 70)): e.X(CLAIR, x, y)
    def panneau(x, y, w, h, nx, ny):
        e.R(CLAIR, x, y, w, h); e.R(NOIR, x + 1, y + 1, w - 2, h - 2)
        for i in range(nx):
            for j in range(ny):
                a = x + 2 + i * (w - 3) // nx; c = y + 2 + j * (h - 3) // ny; e.R(MOY if i + j < (nx + ny) // 2 else SOMB, a, c, (w - 3) // nx - 1, (h - 3) // ny - 1)
        e.R(OR, x + w - 1, y, 1, h)
    for sx in (-1, 1):
        for sy in (-1, 1):
            panneau(X + (18 if sx > 0 else -42), Y + (15 if sy > 0 else -39), 24, 24, 3, 3); e.R(CLAIR, X + sx * 30 - (sx < 0), Y + (9 if sy > 0 else -15), 2, 6)
            panneau(X + (54 if sx > 0 else -63), Y + (6 if sy > 0 else -20), 9, 14, 1, 2); panneau(X + (7 if sx > 0 else -20), Y + (46 if sy > 0 else -55), 13, 9, 2, 1)
    def bras(x, y, w, h, v):
        e.R(NOIR, x - 1, y - 1, w + 2, h + 2); e.R(CADRE, x, y, w, h); (e.R(CLAIR, x + w // 2, y, w - w // 2, h) if v else e.R(CLAIR, x, y + h // 2, w, h - h // 2))
        for k in range(5, (h if v else w) - 2, 7): e.R(NOIR, x + (0 if v else k), y + (k if v else 0), w if v else 1, 1 if v else h)
    bras(X - 52, Y - 6, 40, 12, 0); bras(X + 12, Y - 6, 40, 12, 0); bras(X - 6, Y - 46, 12, 34, 1); bras(X - 6, Y + 12, 12, 34, 1)
    bras(X - 64, Y - 3, 12, 6, 0); bras(X + 52, Y - 3, 12, 6, 0); bras(X - 3, Y - 56, 6, 10, 1); bras(X - 3, Y + 46, 6, 10, 1)
    oc = lambda r, c: e.P(c, *[(X + round(r * math.cos(math.pi * (k + .5) / 4)) - .5, Y + round(r * math.sin(math.pi * (k + .5) / 4)) - .5) for k in range(8)])
    oc(17, NOIR); oc(16, CADRE); e.P(CLAIR, (X + 14, Y - 6), (X + 14, Y + 6), (X + 6, Y + 14), (X - 6, Y + 14), (X, Y)); oc(10, NOIR); oc(8, MOY); oc(4, 0x7EE)
    chemin(e, ROUTE[1], (), True); cadrer(e, b); return e


ROUTE[1] = [(18, 76), (30, 76), (45, 76), (60, 76), (68, 76)]


def rang(c):
    """lettre 24x24 du rang : glyphe de la police agrandi trois fois avec diagonales lissees ; '-' = pas de rang"""
    g = police.G[c]; g = [l[:6] for l in g]; b = lambda x, y: 0 <= y < 7 and 0 <= x < 6 and g[y][x] == '#'; o = [[0] * 24 for _ in range(24)]
    for y in range(7):
        for x in range(6):
            for j in range(3):
                for i in range(3):
                    v = b(x, y); u, w = b(x, y - 1) if j == 0 else b(x, y + 1), b(x - 1, y) if i == 0 else b(x + 1, y)
                    if i != 1 and j != 1:
                        if v and not u and not w and not b(x + i - 1, y + j - 1): v = False
                        elif not v and u and w and b(x + i - 1, y + j - 1) and False: v = True
                    if v: o[2 + y * 3 + j][3 + x * 3 + i] = 1 if y < 4 else 2
    return o


RANGS = 'SABCD-'


def ecrire(im, r, c, t, pal):
    for k, ch in enumerate(t):
        for q, g in (((r - 1, police.QUEL[ch]), (r, police.BASE[ch])) if ch in police.BASE else ((r, ch),)):
            for y, l in enumerate(police.tuile(g)):
                for x, v in enumerate(l):
                    if v: im.putpixel(((c + k) * 8 + x, q * 8 + y), TXT[pal][v - 1])


def rgb(im):
    o = Image.new('RGB', im.size); o.putdata([tuple(17 * ((v >> s) & 15) for s in (8, 4, 0)) for v in im.get_flattened_data()]); return o


def monter(nom, e):
    im = e.im.copy()
    for n, r, c, k, t, p, _ in e.champs:
        if t: ecrire(im, r, c, t, p)
    if nom == 'CR':
        for y, l in enumerate(rang('B')):
            for x, v in enumerate(l):
                if v: im.putpixel((120 + x, 72 + y), TXT['TITRE'][v - 1])
        sys.path.insert(0, str(I.parent / 'bandeau')); src = (I.parent / 'bandeau/bandeau.py').read_text(encoding='utf-8'); q = {}; exec(src.split('def case')[0], {'__file__': str(I.parent / 'bandeau/bandeau.py')}, q)
        for k in range(4):
            for y, l in enumerate(q['COQUE_P'] if k < 3 else q['COQUE_V']):
                for x, v in enumerate(l):
                    if v == 'c': im.putpixel((80 + 8 * k + x, 48 + y), TXT['VALEUR'][0])
    if nom[:2] == 'BR':
        for y, l in enumerate(NR.nour()):
            for x, v in enumerate(l): im.putpixel((8 + x, 16 + y), v)
        ecrire(im, 17, 18, '>', 'VALEUR')
    return im


EC = {'CR': compte_rendu, 'BR1': lambda: briefing(1), 'BR2': lambda: briefing(2), 'DENTS': dents, 'VESTA': vesta}


def sortie():
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; mots = lambda t: [sum(v << 14 - 2 * x for x, v in enumerate(l)) for l in t]
    tab = lambda n, d, k=20, ty='u16': f'static const {ty} __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' if ty == 'u16' else str(v) for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
    lat = police.ORDRE; assert max(map(ord, lat)) < 256
    o = '/* Genere par nadir/atelier/ecrans/ecrans.py - ne pas editer. */\n#define EC_FOND 0x%04X\n' % bgr(FOND)
    o += f'#define POLICE_NT {len(lat)}\n' + tab('POLICE_TUILES', [v for c in police.ORDRE for v in mots(police.tuile(c))], 8) + '/* index de tuile (0 = espace) pour le caractere latin-1 32..255 */\n' + tab('POLICE_INDEX', [lat.index(c) if c in lat else 0 for c in map(chr, range(32, 256))], 32, 'u8')
    o += '/* accents : 0 = aucun, sinon tuile a poser dans la case du DESSUS ; POLICE_BASE donne alors la lettre nue */\n' + tab('POLICE_ACCENT', [lat.index(police.QUEL[c]) if c in police.QUEL else 0 for c in map(chr, range(32, 256))], 32, 'u8') + tab('POLICE_BASE', [lat.index(police.BASE.get(c, c)) if c in lat else 0 for c in map(chr, range(32, 256))], 32, 'u8')
    for k, n in enumerate(TXT): o += f'#define TX_{n} {k}\n'
    o += tab('TX_PALETTES', [v for p in TXT.values() for v in [0] + [bgr(c) for c in p]], 4)
    o += '/* rang : 3 x 3 tuiles, rangee par rangee, dans l ordre ' + ' '.join(RANGS) + ' (tiret = pas de rang) */\n' + tab('RANG_TUILES', [v for c in RANGS for r in range(3) for k in range(3) for v in mots([l[k * 8:k * 8 + 8] for l in rang(c)[r * 8:r * 8 + 8]])], 8)
    bilan = []
    for n, f in EC.items():
        e = f(); P2, P1, D, c2, c1 = codeur.coder(e.grille(), e.t, FOND, 12, 8); pal = lambda P: [v for p in P for v in ([0] + [bgr(c) for c in p] + [0] * 3)[:4]] or [0]
        o += f'\n/* ---- {n} */\n#define {n}_NT {len(D)}\n#define {n}_NP2 {len(P2)}\n#define {n}_NP1 {len(P1)}\n' + tab(n + '_TUILES', [v for t in D for v in mots(t)], 8) + tab(n + '_PAL2', pal(P2), 4) + tab(n + '_PAL1', pal(P1), 4) + tab(n + '_CARTE2', c2) + tab(n + '_CARTE1', c1)
        for m, r, c, w, t, p, lib in e.champs: o += f'#define {n}_{m}_R {r}\n#define {n}_{m}_C {c}\n#define {n}_{m}_N {w}   /* ' + ('libelle' if lib else 'valeur') + f', TX_{p}, ex. "{t or "icones COQUE du bandeau"}" */\n'
        bilan.append((n, len(D), len(P2), len(P1)))
    for n, q in zip(('DENTS', 'VESTA'), ROUTE): o += f'#define {n}_ROUTE_N {len(q)}\n' + tab(n + '_ROUTE', [v for z in q for v in z], 20, 'u8')
    (I / 'ecrans.h').write_bytes(__import__('unicodedata').normalize('NFD', o).encode('ascii', 'ignore')); return bilan


if __name__ == '__main__':
    pl = Image.new('RGB', (1480, 960), (40, 40, 48))
    for k, (n, f) in enumerate(EC.items()):
        e = f(); im = rgb(monter(n, e)); im.save(I / f'attendu_{n}_x1.png'); pl.paste(im.resize((480, 456), 0), (490 * (k % 3), 466 * (k // 3))); pl.paste(im, (980 + 165 * (k % 3), 480 + 160 * (k // 3)))
        g = e.grille(); trop = []
        for r in range(19):
            for c in range(20):
                s = {v for l in g[r * 8:r * 8 + 8] for v in l[c * 8:c * 8 + 8]} - {FOND}
                if len(s) > (3 if (r, c) in e.t else 6): trop.append((r, c, len(s), (r, c) in e.t))
        print(n, 'cases trop colorees', trop)
    pl.save(I / 'ecrans_planche.png')
    for n, t, a, b in sortie(): print(n, 'tuiles', t, 'palettes', a, '+', b, '; relu sans ecart ; total avec police', t + len(police.ORDRE) + (54 if n == 'CR' else 104 if n[:2] == 'BR' else 0), '/ 511')
