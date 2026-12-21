"""MER DE VERRE, sol d'apres 8b g1 : texture 256x256 en tore + 3 versions pour le lointain, couleurs par ligne pour 16 niveaux d'aube.
    py -3.11 -B sol.py -> sol_*.bin, verre_couleurs.h, mesures
Codes : 0 OMBRE et FISSURES (fond, par ligne), 1 facette A, 2 facette B (par ligne), 3 plaque froide et lisere d'ombre (cyan FIXE).
Le jeu lit la texture sous le vaisseau : 0 = fissure (ralentit), 3 = plaque froide (accelere). Il dessine lui-meme l'ombre des objets.
Moteur : seq_verre/tools/gen_m7.py ; son jumeau exact, m7_jumeau.py, sert a tout verifier en perspective."""
import math, runpy, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
I = Path(__file__).resolve().parent; T7 = I.parents[1] / 'seq_verre/tools'
J = runpy.run_path(str(T7 / 'm7_jumeau.py')); RB = runpy.run_path(str(T7 / 'rangees.py'))['octets']()
ROWS = [struct.unpack_from('<4H', RB, 8 * i) for i in range(256 * 32)]
JL, JL2, MJ = 20, 6, 16
MIX = lambda a, b, f: tuple(x + (y - x) * f for x, y in zip(a, b))
Q = lambda c: tuple(int(min(15, max(0, round(v)))) for v in c)
rng = np.random.default_rng(12)


def sites(n, ecart):
    s = []
    while len(s) < n:
        p = rng.uniform(0, 256, 2)
        if all(np.hypot(*((p - q + 128) % 256 - 128)) > ecart for q in s): s.append(p)
    return np.array(s)


S = sites(34, 30); G = S[rng.choice(34, 9, replace=False)]                     # 34 facettes, 9 grandes dalles
tore = lambda d: (d + 128) % 256 - 128
GRP = np.array([np.argmin([np.hypot(*tore(s - g)) for g in G]) for s in S])
TON = np.array([0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 0, 1, 0, 0, 1, 0, 0, 1])
PLAQUES = [(52, 60, 0.4), (176, 40, 1.2), (118, 150, 2.0), (222, 188, 0.1), (40, 214, 2.6)]


def peindre(f, loin):
    """f = empreinte en texels du monde ; loin = carte lointaine (1 texel = 2x2, monde de 512 = 2x2 copies du tore)."""
    y, x = np.mgrid[0:256, 0:256].astype(float)
    X, Y = (x * 2 - 127, y * 2 - 127) if loin else (x + .5, y + .5)
    dx = tore(X[..., None] - S[:, 0]); dy = tore(Y[..., None] - S[:, 1]); D = np.hypot(dx, dy); o = np.argsort(D, 2)[..., :3]
    d = np.take_along_axis(D, o, 2); a = o[..., 0]; t = 1 + TON[a]; fis = np.full(t.shape, 99.)
    for k in (1, 2):                                                            # distance exacte a la mediatrice
        b = o[..., k]; e = np.hypot(tore(S[a, 0] - S[b, 0]), tore(S[a, 1] - S[b, 1]))
        dist = (d[..., k] ** 2 - d[..., 0] ** 2) / (2 * np.maximum(e, 1)); fis = np.where(GRP[a] != GRP[b], np.minimum(fis, dist), fis)
    if f < 8: t[fis < {1: .9, 2: 1.2, 4: 1.7}[f]] = 0
    for px, py, ang in PLAQUES:
        u, v = tore(X - px), tore(Y - py); c, s = math.cos(ang), math.sin(ang); u, v = u * c + v * s, v * c - u * s
        hexa = np.maximum(np.abs(v), (np.abs(v) + 1.6 * np.abs(u)) / 2); t[hexa < 9] = 3
        if f < 4: t[(hexa < 7) & (hexa > 3.6)] = 0
    return t


RAMPE = [(0, None), (.22, (4, 1, 7)), (.42, (9, 3, 7)), (.6, (14, 5, 5)), (.8, (15, 9, 4)), (1, (15, 12, 5))]


def ciel(y, a):
    """L'aube est DERRIERE : le chaud entre par le haut et descend. L'horizon reste la derniere bande de nuit (lignes 78 a 87 : jamais chaudes)."""
    nuit = MIX((0, 0, 3), (1, 1, 7), y / 87); t = min(1, max(0, (10 + 68 * a - y) / (12 + 56 * a))) * min(1, .35 + a * 1.1)
    for (h0, c0), (h1, c1) in zip(RAMPE, RAMPE[1:]):
        if t <= h1: return Q(MIX(c0 or nuit, c1, (t - h0) / (h1 - h0)))
    return Q(RAMPE[-1][1])


def lignes(y, a):
    """couleurs 0, 1, 2 du sol a la ligne y (88..151) : le chaud entre par le BAS et remonte ; l'horizon reste bleu."""
    z = 1920 / (9 + 2 * ((y - 88) // 2)); f = ((z - 27) / 186) ** .6; b = (2, 4, 9); t = min(1, max(0, (y - 151 + 58 * a) / (6 + 30 * a))) * min(1, a * 1.4)
    n = [MIX((0, 0, 2), (1, 0, 3), t), MIX((1, 4, 8), (11, 4, 5), t), MIX((2, 6, 11), (13, 6, 4), t)]
    return [Q(MIX(c, b, k * f)) for c, k in zip(n, (.2, .85, .85))]


FROID = (5, 14, 14)
lum = lambda c: (lambda y: 116 * y ** (1 / 3) - 16 if y > .008856 else 903.3 * y)(sum(k * (v / 15 / 12.92 if v / 15 <= .04045 else ((v / 15 + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), c)))


def vue(tx, cap, cu, cv, a=0., pal=None):
    cu, cv = cu % 256, cv % 256; cuf, cvf = (cu + 128) / 2, (cv + 128) / 2
    p = J['pixels'](J['rendu'](ROWS, tx, cap, int(cu * 256), int(cv * 256), JL, JL2, MJ, int(cuf * 256), int(cvf * 256)))
    im = np.zeros((152, 160, 3), int)
    for y in range(88): im[y] = ciel(y, a)
    for y in range(64): im[88 + y] = np.array((pal(88 + y) if pal else lignes(88 + y, a) + [FROID]))[np.array(p[y])]
    return im


def ombre(tx, x, y, cap, lon, lar):
    """essai : la bande d'ombre du jeu, posee sur les 4 textures (noire, lisere cyan), dirigee a 30 degres du cap"""
    ang = cap * math.pi / 128 + math.pi / 6; o = []
    for i, (b, m) in enumerate(zip(tx, (5, 0x55, 0x55, 0x55))):
        t = np.frombuffer(b, np.uint8).reshape(256, 256).copy(); q, p = np.mgrid[0:256, 0:256].astype(float); X, Y = (p + .5, q + .5) if i < 2 else (p * 2 - 127, q * 2 - 127)
        u, v = tore(X - x), tore(Y - y); u, v = u * math.cos(ang) + v * math.sin(ang), np.abs(v * math.cos(ang) - u * math.sin(ang)); k = (u > 0) & (u < lon) & (v < lar); t[k] = 3 * m; t[k & (v < lar - (1, 1.4, 2, 3)[i]) & (u < lon - (1.5, 2.5, 5, 7)[i])] = 0; o.append(t.tobytes())
    return o


def grouille(tx, pal=None):
    """scintillement du lointain (lignes 88..119) : ecart moyen de L* entre images successives, avance de 1,5 texel par image."""
    v = []
    for cap in (0, 40, 101, 170):
        a = cap * math.pi / 128; ims = [vue(tx, cap, 60 + 1.5 * k * math.cos(a), 90 + 1.5 * k * math.sin(a), 0., pal)[88:120] for k in range(6)]
        L = [np.array([[TL[tuple(c)] for c in r] for r in im]) for im in ims]; v += [np.abs(p - q).mean() for p, q in zip(L, L[1:])]
    return sum(v) / len(v)


class Lum(dict):
    def __missing__(s, c): s[c] = lum(c); return s[c]


TL = Lum()
if __name__ == '__main__':
    T = [peindre(1, False), peindre(2, False), peindre(4, True), peindre(10, True)]
    for n, t, m in zip(('sol_tex', 'sol_tex4', 'sol_tex4f', 'sol_tex8'), T, (5, 0x55, 0x55, 0x55)): (I / f'{n}.bin').write_bytes(bytes((t * m).astype(np.uint8).ravel()))
    tx = [bytes((T[i] * m).astype(np.uint8).ravel()) for i, m in ((0, 5), (1, 0x55), (2, 0x55), (3, 0x55))]
    print('surface %', {k: round(100 * float((T[0] == k).mean()), 1) for k in range(4)})
    bord = lambda t: max(float((t[0] != t[-1]).mean()), float((t[:, 0] != t[:, -1]).mean())); print('changement au raccord / a l interieur %', round(100 * bord(T[0]), 1), round(100 * float((T[0][1:] != T[0][:-1]).mean()), 1))
    pire = {}
    for a in range(16):
        for y in range(88, 152):
            c = [lum(k) for k in lignes(y, a / 15) + [FROID]]
            for n, v in (('ombre / facette', min(c[1:3]) - c[0]), ('facette A / B', abs(c[2] - c[1])), ('cyan / facette', c[3] - max(c[1:3])), ('cyan / ombre', c[3] - c[0])):
                if y >= 104: pire[n] = min(pire.get(n, (999,)), (round(v), 'aube', a, 'ligne', y))
    print('pire ecart de clarte, lignes 104 a 151, 16 niveaux :', pire)
    rgb12 = lambda c: c[2] << 8 | c[1] << 4 | c[0]; o = f'/* Genere par nadir/atelier/verre/sol.py - ne pas editer. [niveau d aube 0..15][ligne d ecran 0..151], couleurs console 0x0BGR.\n   VERRE_FOND : ciel (0..87) puis couleur 0 du sol (88..151). VERRE_C1, VERRE_C2 : facettes, lignes 88..151 (indice ligne - 88). Couleur 3 fixe : VERRE_C3. */\n#define VERRE_C3 0x{rgb12(FROID):04X}\n'
    for n, d in (('FOND', [[ciel(y, a / 15) if y < 88 else lignes(y, a / 15)[0] for y in range(152)] for a in range(16)]), ('C1', [[lignes(y, a / 15)[1] for y in range(88, 152)] for a in range(16)]), ('C2', [[lignes(y, a / 15)[2] for y in range(88, 152)] for a in range(16)])):
        o += f'static const unsigned short __far VERRE_{n}[16][{len(d[0])}] = {{\n' + ',\n'.join('{' + ','.join(f'0x{rgb12(c):04X}' for c in l) + '}' for l in d) + '\n};\n'
    (I / 'verre_couleurs.h').write_text(o, encoding='ascii')
