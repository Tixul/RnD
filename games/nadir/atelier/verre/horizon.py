"""MER DE VERRE, horizon : bande 256x32 (rangees 7 a 10, lignes 56 a 87) pour le plan 2, un tour complet. Bleu sur bleu, jamais dore.
Trois troncons : les memes epaves, et les tours de VESPER qui grandissent (centrees en x = 128).     py -3.11 -B horizon.py -> verre_horizon.h, horizon_x4.png"""
import random, sys
from pathlib import Path
from PIL import Image, ImageDraw
I = Path(__file__).resolve().parent; sys.path.insert(0, str(I)); import sol as S
PAL = [(0x238, 0x35A, 0x6DE), (0x126, 0x238, 0x35A)]                        # 0 VESPER : masse, face claire, fenetres froides ; 1 epaves : masse, masse claire, arete


def bande(t):
    V = Image.new('L', (256, 32)); d = ImageDraw.Draw(V); E = Image.new('L', (256, 32)); e = ImageDraw.Draw(E); R = random.Random(3)
    # --- epaves, basses
    for x, k in ((14, 0), (38, 1), (62, 2), (84, 1), (182, 0), (206, 2), (228, 1), (246, 3)):
        if k == 0: e.polygon([(x - 7, 31), (x - 5, 27), (x + 4, 25), (x + 8, 28), (x + 9, 31)], fill=1); e.line([(x - 5, 27), (x + 4, 25)], fill=3); e.line([(x, 26), (x, 31)], fill=2)
        elif k == 1: e.line([(x, 31), (x + 2, 20)], fill=2); e.point((x + 2, 19), fill=3); e.rectangle((x - 2, 30, x + 2, 31), fill=1)
        elif k == 2: e.polygon([(x - 5, 31), (x - 5, 28), (x + 5, 26), (x + 6, 31)], fill=1); e.line([(x - 5, 28), (x + 5, 26)], fill=3)
        else: e.polygon([(x - 3, 31), (x - 1, 24), (x + 1, 31)], fill=1); e.line([(x - 1, 24), (x - 2, 30)], fill=3)
    for x in range(0, 256):
        if (x // 8) % 5 != 3 and not (92 < x < 164): e.point((x, 31), fill=1)
    # --- VESPER : (x, largeur, hauteur) des tours, l'arche au milieu
    s = (.24, .52, 1)[t]; T = [(-32, 5, 11), (-26, 6, 17), (-19, 4, 13), (-14, 7, 24), (12, 6, 21), (19, 5, 27), (25, 6, 15), (32, 5, 10)]
    for x, w, h in T:
        x, w, h = 128 + round(x * s), max(1, round(w * s)), max(2, round(h * s)); y = 32 - h; d.rectangle((x, y, x + w - 1, 31), fill=1); d.line([(x, y), (x, 31)], fill=2)
        if t == 2: d.rectangle((x + 2, y - 2, x + 2, y), fill=2)
        if t: [d.point((x + w // 2 + (k % 2) * (w > 3), y + 2 + 3 * k), fill=3) for k in range(h // 3 - 1) if R.random() < (.45 if t == 2 else .35)]
    h = round(20 * s); a, b = 128 - round(5 * s) - (t == 0), 128 + round(5 * s)
    d.rectangle((a, 32 - h, a, 31), fill=2); d.rectangle((b, 32 - h, b, 31), fill=2); d.line([(a, 32 - h), (b, 32 - h)], fill=2); d.point(((a + b) // 2, 32 - h - 1), fill=3)          # l'arche sur son portique
    if t == 2: d.polygon([(128, 15), (130, 19), (130, 31), (126, 31), (126, 19)], fill=1); d.line([(126, 19), (126, 31)], fill=2); d.point((128, 22), fill=3)
    return V.load(), E.load()


if __name__ == '__main__':
    Tu, C = {}, []; pl = Image.new('RGB', (1034, 3 * 170 + 4), (40, 40, 48)); rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))
    for t in range(3):
        V, E = bande(t); m = []; im = Image.new('RGB', (256, 40))
        for y in range(40):
            for x in range(256): im.putpixel((x, y), tuple(17 * v for v in (S.ciel(56 + y, (.1, .5, .95)[t]) if y < 32 else S.lignes(56 + y, (.1, .5, .95)[t])[1])))
        for r in range(4):
            for c in range(32):
                p = 0 if any(V[c * 8 + x, r * 8 + y] for x in range(8) for y in range(8)) else 1; L = (V, E)[p]
                g = tuple(tuple(L[c * 8 + x, r * 8 + y] for x in range(8)) for y in range(8)); w = 0
                if any(map(any, g)):
                    f = next((Tu[z] | b for b, z in ((0, g), (0x8000, tuple(l[::-1] for l in g))) if z in Tu), None)
                    if f is None: Tu[g] = len(Tu) + 1; f = Tu[g]
                    w = f | p << 9
                    for y in range(8):
                        for x in range(8):
                            if g[y][x]: im.putpixel((c * 8 + x, r * 8 + y), rgb(PAL[p][g[y][x] - 1]))
                m.append(w)
        C.append(m); pl.paste(im.resize((1024, 160), 0), (5, 5 + 170 * t)); print('troncon', t + 1, 'tuiles propres', len({w & 511 for w in m} - {0}))
    pl.save(I / 'horizon_x4.png'); print('tuiles en tout', len(Tu))
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8
    o = f'/* Genere par nadir/atelier/verre/horizon.py - ne pas editer. Plan 2, rangees 7 a 10, 32 colonnes, defile avec le cap. VESPER au centre (x = 128) : regler le defilement pour qu elle soit devant quand on suit le trajet.\n   Mot = tuile (1..VH_NT) | palette << 9 | miroir 0x8000. Palette 0 = VESPER, 1 = epaves. Couleur 0 : le ciel par ligne. */\n#define VH_NT {len(Tu)}\nstatic const unsigned short __far VH_TUILES[{8 * len(Tu)}] = {{\n' + ',\n'.join(','.join(f'0x{sum(v << 14 - 2 * x for x, v in enumerate(l)):04X}' for l in g) for g in Tu) + '\n};\nstatic const unsigned short __far VH_PAL[8] = {' + ','.join('0,' + ','.join(f'0x{bgr(c):04X}' for c in p) for p in PAL) + '};\nstatic const unsigned short __far VH_CARTE[3][128] = {\n' + ',\n'.join('{' + ','.join(f'0x{w:04X}' for w in m) + '}' for m in C) + '\n};\n'
    (I / 'verre_horizon.h').write_text(o, encoding='ascii')
