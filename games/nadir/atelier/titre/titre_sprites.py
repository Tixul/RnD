"""Ce qui bouge sur le titre : lettres de APPUYEZ SUR A en sprites (12), etoiles (15), Martinet, voiles de brume (sprites).
    py -3.11 -B titre_sprites.py -> titre_sprites.h, titre_final_x1/x3.png, titre_anime.gif (apercu PC, pas la ROM)"""
import math
from pathlib import Path
import titre as T
import encoder as E
I = Path(__file__).resolve().parent
g = lambda t: [[0 if c == '.' else int(c) for c in l] for l in t.split()]
L = {'A': "...33... ..3333.. .33..33. .33..33. .222222. .22..22. .22..22. ........", 'P': ".33333.. .33..33. .33..33. .33333.. .22..... .22..... .22..... ........",
     'U': ".33..33. .33..33. .33..33. .33..33. .22..22. .222222. ..2222.. ........", 'Y': ".33..33. .33..33. ..3333.. ...33... ...22... ...22... ...22... ........",
     'E': ".333333. .33..... .33..... .33333.. .22..... .22..... .222222. ........", 'Z': ".333333. .....33. ....33.. ...33... ..22.... .22..... .222222. ........",
     'S': "..33333. .33..... .333.... ..3333.. ....222. .....22. .22222.. ........", 'R': ".33333.. .33..33. .33..33. .33333.. .22.22.. .22..22. .22..22. ........"}
L = {k: g(v) for k, v in L.items()}; TEXTE = "APPUYEZ SUR A"; X0 = 28   # 13 lettres = 104 pixels, centrees
MA = [l.ljust(16, '.') for l in T.MARTINET] + ['.' * 16] * 2; MA = [[' abc'.find(c) if c != '.' else 0 for c in l] for l in MA]
ET = [g("........ ........ ........ ...3.... ........ ........ ........ ........"), g("........ ........ ...1.... ..131... ...1.... ........ ........ ........")]
VO = g("""
........................
.........1111...........
...1111111111111........
.11111111111111111111...
....1111111111111111111.
.........11111111.......
........................
........................""")
PAL = {'TEXTE': (0, 0x58B, 0xBEF), 'MARTINET': (0x113, 0x5BD, 0xBFF), 'ETOILE_VIVE': (0x57A, 0, 0xEFF), 'ETOILE_FAIBLE': (0x235, 0, 0x79C), 'VOILE': (0x67A, 0, 0)}


def plage(y):   # x ou un voile pose a la ligne y ne touche QUE la brume, dans tous les etats (aucun masquage possible sur la console)
    return [x for x in range(-8, 160) if all(0 <= x + a < 160 and q[y + b][x + a] == T.BRUME for q in E.E for b in range(8) for a in range(24) if VO[b][a])]


VOILES = [(y, min(plage(y)), max(plage(y)), per) for y, per in ((114, 24), (120, 16), (125, 20))]   # y, x mini, x maxi, images par pixel ; aller-retour


def pose(q, m, p, x0, y0):
    for y, l in enumerate(m):
        for x, v in enumerate(l):
            X, Y = x0 + x, y0 + y
            if v and 0 <= X < 160 and 0 <= Y < 152: q[Y][X] = p[v - 1]


def image(t, etat):   # t = image a 60 par seconde
    q = [l[:] for l in E.E[etat]]; pal = PAL
    for k, (y, a, b, per) in enumerate(VOILES): u = (t // per + k * 17) % (2 * (b - a) or 1); pose(q, VO, pal['VOILE'], a + min(u, 2 * (b - a) - u), y)
    for i, (x, y) in enumerate(T.ETOILES):
        f = (t + i * 47) % 240 < 24; pose(q, ET[f], pal['ETOILE_VIVE' if i % 3 == 0 or f else 'ETOILE_FAIBLE'], x - 3, y - 3)
    pose(q, MA, pal['MARTINET'], 73 + round(9 * math.sin(t / 190)), 106 + round(2 * math.sin(t / 70)))
    if t % 64 < 44:
        for i, c in enumerate(TEXTE):
            if c != ' ': pose(q, L[c], pal['TEXTE'], X0 + 8 * i, 137)
    return T.image(q)


if __name__ == '__main__':
    print('voiles', VOILES)
    im = image(0, 0); im.save(I / 'titre_final_x1.png'); im.resize((480, 456), 0).save(I / 'titre_final_x3.png')
    f = [image(t, min(5, t // 160)).resize((320, 304), 0) for t in range(0, 960, 8)]; f[0].save(I / 'titre_anime.gif', save_all=True, append_images=f[1:], duration=130, loop=0)
    w = lambda m, x=0: [sum(m[y][x + k] << 14 - 2 * k for k in range(8)) for y in range(8)]; bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8
    tab = lambda n, d: f'static const u16 __far {n}[{len(d)}] = {{' + ','.join(f'0x{v:04X}' for v in d) + '};\n'
    o = '/* Genere par nadir/atelier/titre/titre_sprites.py - ne pas editer. Couleur 0 = transparent. */\n/* lettres dans l\'ordre A P U Y E Z S R ; texte APPUYEZ SUR A en x = 28, y = 137 */\n'
    o += tab('TITRE_LETTRES', [v for m in L.values() for v in w(m)]) + '/* Martinet 16x8 : 2 tuiles ; etoile : repos, eclat ; voile de brume 24x8 : 3 tuiles ; VOILES = y, x mini, x maxi, images par pixel, aller-retour : dans ces bornes il ne touche que la brume */\n'
    o += tab('TITRE_MARTINET', w(MA) + w(MA, 8)) + tab('TITRE_ETOILE', w(ET[0]) + w(ET[1])) + tab('TITRE_VOILE', w(VO) + w(VO, 8) + w(VO, 16)) + tab('TITRE_ETOILES_XY', [v for x, y in T.ETOILES for v in (x - 3 & 255, y - 3 & 255)])
    o += tab('TITRE_VOILES', [v for l in VOILES for v in l])
    for k, p in PAL.items(): o += tab('TITRE_PAL_' + k, [0] + [bgr(c) for c in p])
    (I / 'titre_sprites.h').write_text(o, encoding='ascii')
    from PIL import Image
    p = Image.new('RGB', (980, 760)); p.paste(im.resize((800, 760), 0), (0, 0)); p.paste(im, (810, 10)); p.paste(image(220, 3), (810, 180)); p.paste(image(500, 5), (810, 350)); p.save(I / 'titre_apercu.png')
