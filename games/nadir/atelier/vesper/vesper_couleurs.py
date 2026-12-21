"""VESPER : couleurs par ligne + lointain (256x64, indices 0..3, avec et sans soleil). Meme moteur que les Dents, brume B : l'OMBRE est la teinte fixe.
    py -3.11 -B vesper_couleurs.py  -> lointain_avec.png, lointain_sans.png, essai_x1/x3.png, ville_essai.png, contrastes
La ville d'essai (ville()) n'est PAS le relief du jeu : elle sert a juger les couleurs et a montrer la facon de peindre les tours."""
import math, re, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent; A = I.parent; HZ = 62
sys.path.insert(0, str(A / 'dents')); import dents_couleurs as D
rampe, L, h, tuiles = D.rampe, D.L, D.h, D.tuiles
OMBRE = (1, 2, 6)                                       # LIT du moteur, a ecrire 0x621
CIEL32 = (3, 2, 7)                                      # la brume : les deux teintes au soleil y fondent a la ligne 32
V = dict(SKY=[(0, (0, 1, 3)), (7, (0, 1, 3)), (8, (1, 1, 5)), (20, (2, 1, 6)), (32, CIEL32), (38, (6, 3, 8)), (45, (10, 5, 8)), (52, (14, 7, 7)), (61, (15, 11, 7))],
         SEA=[(62, (13, 9, 9)), (74, (9, 6, 9)), (110, (5, 4, 9))],
         MI=[(32, CIEL32), (37, (8, 4, 6)), (42, (12, 7, 5)), (62, (12, 7, 4)), (120, (9, 5, 3))],
         PLEIN=[(32, CIEL32), (38, (11, 6, 7)), (45, (15, 13, 8)), (120, (15, 13, 7))],
         HAZY=[(6, 3, 8), (5, 14, 14), (14, 11, 14)], ASTRE=[(15, 8, 5), (15, 13, 6), (15, 15, 15)])

g = D.g
# 1 tour dans la brume, 2 fenetre CYAN (la cite vit encore), 3 toit pale lilas, rien de jaune
CO = g("11111111 11121111 11111111 11111121 11111111 12111111 ........ ........")   # pied de tour
BA = g("........ .3333... .1111... 11113333 12111111 11111121 ........ ........")   # maisons basses
FU = g("11111111 12111111 11111111 11111211 11111111 11211111 11111111 11111121")   # corps de tour
TT = g("........ ........ ..33333. ..11111. ..11211. 33111133 11111111 12111111")   # haut de tour a gradin
FL = g("...2.... ...1.... ...1.... ..333... ..111... ..121... .33333.. .11111..")   # fleche, feu cyan au bout
FP = g(".11111.. .12111.. .11111.. .1111133 .1112111 11111111 ........ ........")   # son pied, dans les maisons
#        une lettre = une colonne de 8 pixels ; rangees 7, 6, 5
MOTS = {'b': (BA,), 't': (CO, TT), 'T': (CO, FU, TT), 'f': (FP, FL), '.': (BA,)}
SUITE = 'bbtbfbbTtbbfb' 'bbbtbb' 'bfbbtTbbbfbtb'     # 13 colonnes, 6 sous le soleil, 13


def astre(a, b):
    """soleil LEVE : coeur blanc plus large que celui des Dents, anneau d'or mince, couronne courte et serree ; memes 6 tuiles pleines que lui"""
    d = math.hypot(a + .5, b + .5); t = math.atan2(b + .5, a + .5)
    if d < 13.6: return 3
    if d < 16.2: return 2
    if min(a, b) >= 8 and max(a, b) >= 16: return 0
    return int(d < 18.3 + 1.3 * math.cos(t * 12) + .7 * math.cos(t * 28))


def lointain():
    p = np.zeros((64, 256), np.uint8); assert len(SUITE) == 32, len(SUITE)
    for n, c in enumerate(SUITE):
        for r, b in enumerate(MOTS[c]):
            p[56 - 8 * r:64 - 8 * r, n * 8:n * 8 + 8] = b if n < 16 else b[:, ::-1]      # le cote au soleil regarde le soleil
    assert not p[:48, 104:152].any()
    s = p.copy()
    for y in range(48):
        for x in range(104, 152): s[y, x] = astre(int(abs(x + .5 - 128)), int(abs(y + .5 - 24)))
    return s, p


PENTE = 4.0; SOL = 20                                    # essai : soleil a 45 degres (les Dents : 1.5)
def ville():
    """256x256 : hauteur (4 unites = 1 texel) et teinte 1 ombre, 2 mi, 3 plein. Pate de 32 : rue 10 ou avenue 14, le reste bati."""
    rng = np.random.default_rng(5); hm = np.full((256, 256), SOL)
    for by in range(8):
        for bx in range(8):
            x0 = bx * 32 + (7 if bx % 4 == 0 else 5); x1 = bx * 32 + 32 - (7 if bx % 4 == 3 else 5); y0 = by * 32 + 5; y1 = by * 32 + 27
            k = rng.integers(0, 5); H = int(rng.integers(60, 118))
            if k == 0: hm[y0:y1, x0:x1] = SOL + 14; continue                           # place basse, au soleil
            base = SOL + 22 if k < 4 else H
            hm[y0:y1, x0:x1] = base                                                    # socle
            if k < 4: hm[y0 + 5:y1 - 5, x0 + 5:x1 - 5] = H                              # tour en retrait
            if k == 3: hm[y0 + 8:y1 - 8, x0 + 8:x1 - 8] = min(122, H + 20)              # second gradin
    S = (-.8, -.6); pl = np.zeros_like(hm)
    for d in range(1, 28): pl = np.maximum(pl, np.roll(hm, (-round(S[1] * d), -round(S[0] * d)), (0, 1)) - round(PENTE * d))
    q = np.where(hm + 1 < pl, 1, 3)
    q[(q == 3) & (hm == SOL)] = 2                                                      # chaussee au soleil : mi-teinte
    opp = np.zeros(hm.shape, bool)                                                     # bord oppose au soleil : c'est LUI qui peint le mur
    for dx, dy in ((1, 0), (0, 1)): opp |= np.roll(hm, (-dy, -dx), (0, 1)) + 12 < hm
    q[opp] = 1
    return hm, q


def vue(hm, q, x, y, cap, alt, plan, dec):
    o = np.zeros((152, 160, 3), np.uint8)
    for l in range(8, 120):
        o[l] = rampe(V['SKY'] if l < HZ else V['SEA'], l)
        if l < 64:
            for c in range(160):
                k = plan[l, (c + dec) & 255]
                if k: o[l, c] = V['ASTRE' if l < 48 and 104 <= (c + dec & 255) < 152 else 'HAZY'][k - 1]
    for c in range(0, 160, 4):
        a = cap + math.atan((c + 2 - 80) / 138); co = math.cos(a - cap); bas = 120; z = 6.
        while z < 150 and bas > 32:
            u = int(x + math.sin(a) * z / co) & 255; v = int(y - math.cos(a) * z / co) & 255
            l = max(32, round(HZ + (alt - int(hm[v, u])) / 4 * 138 / z))
            if l < bas:
                for m in range(l, bas): o[m, c:c + 4] = OMBRE if q[v, u] == 1 else rampe(V['MI' if q[v, u] == 2 else 'PLEIN'], m)
                bas = l
            z *= 1.012 if z > 40 else 1.02
    return o


def martinet(o, cx, cy, chaud=0):
    m = [int(w, 0) for w in re.sub(r'/\*.*?\*/', '', re.search(r'MARTINET_TUILES\[\d*\] = \{(.*?)\};', (A / 'vol/martinet.h').read_text(encoding='utf-8'), re.S)[1], flags=re.S).split(',') if w.strip()][:48]
    for n in range(6):
        for r in range(8):
            for c in range(8):
                k = m[n * 8 + r] >> 14 - 2 * c & 3
                if k: o[cy + n // 3 * 8 + r, cx + n % 3 * 8 + c] = h(D.MART[chaud][k - 1])


if __name__ == '__main__':
    s, p = lointain(); print('tuiles, vide compris :', tuiles(s, p))
    for nom, q in (('avec', s), ('sans', p)):
        im = Image.fromarray(q, 'P'); im.putpalette([0, 0, 0] + [17 * v for c in V['HAZY'] for v in c]); im.save(I / f'lointain_{nom}.png')
    hm, q = ville(); print('part a l ombre au sol', round(float((q[hm == SOL] == 1).mean()), 2), 'partout', round(float((q == 1).mean()), 2))
    c = np.array([(17, 34, 102), (204, 119, 68), (255, 221, 136)], np.uint8)[q - 1]; gr = np.repeat((hm * 2)[..., None], 3, 2).astype(np.uint8)
    Image.fromarray(np.hstack([gr, c])).resize((1024, 512), 0).save(I / 'ville_essai.png')
    vues = ((0, 250, 0, 50, 0), (0, 200, 0, 78, 0), (128, 120, .35, 60, 1), (64, 40, -math.pi / 2, 55, 0), (0, 100, math.pi, 60, 2), (200, 130, 2.4, 95, 3)); pl = Image.new('RGB', (480, 304))
    for n, (x, y, cap, alt, ch) in enumerate(vues):
        o = vue(hm, q, x, y, cap, alt, s if n in (0, 1, 2) else p, (48, 60, 90, 0, 170, 220)[n]); martinet(o, 68, 92, ch)
        pl.paste(Image.fromarray(o * 17), (n % 3 * 160, n // 3 * 152))
    pl.save(I / 'essai_x1.png'); pl.resize((1440, 912), 0).save(I / 'essai_x3.png')
    fond = lambda y: rampe(V['SKY'] if y < HZ else V['SEA'], y); T = dict(OMBRE=lambda y: OMBRE, MI=lambda y: rampe(V['MI'], y), PLEIN=lambda y: rampe(V['PLEIN'], y), FOND=fond)
    for a, b in (('OMBRE', 'MI'), ('OMBRE', 'PLEIN'), ('MI', 'PLEIN'), ('OMBRE', 'FOND'), ('PLEIN', 'FOND'), ('MI', 'FOND')):
        e = {y: round(abs(L(T[a](y)) - L(T[b](y)))) for y in range(32, 120)}; print(a, b, {y: e[y] for y in (32, 36, 40, 44, 50, 56, 61, 62, 74, 90, 110, 119)}, 'premiere ligne >= 25 :', next((y for y in e if e[y] >= 25), None))
    for i, c in enumerate(V['HAZY']): print('lointain', i + 1, {y: round(L(c) - L(fond(y))) for y in (41, 48, 52, 56, 61)})
    for i, m in enumerate(D.MART): print('Martinet', i, {k: [round(L(h(c)) - L(T[k](100))) for c in m] for k in ('OMBRE', 'MI', 'PLEIN')})
