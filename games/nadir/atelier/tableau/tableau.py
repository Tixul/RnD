"""TABLEAU DE BORD du vol : plan 2, rangees 15 a 18, 20 colonnes. 8 tuiles + les 10 chiffres redessines. Couleur 2 = tole PARTOUT.
    py -3.11 -B tableau.py -> tableau.h, tableau_x1.png, tableau_x4.png (montage sur captures ROM)"""
import math
from pathlib import Path
from PIL import Image
I = Path(__file__).resolve().parent; N = I.parents[1]
TOLE = 0x235; ALERTE = 0x612
PAL = {'TOLE': (0x112, TOLE, 0x59B), 'RADAR': (0x012, TOLE, 0x4BD), 'ICONE': (0x2BD, TOLE, 0xDFF), 'CHIFFRES': (0x58B, TOLE, 0xCEF)}
g = lambda t: [[int(c) for c in l] for l in t.split()]
LISERE = g("33333333 11111111 22222222 22222222 22222222 22222222 22222222 22222222")
ICONE = g("22211222 22133122 21322312 13233231 13233231 21322312 22133122 22211222")      # la balise : le meme losange que vol/veilleurs_vol.py (BALISE[8])
RIVET = g("12222222 12222222 12232222 12211222 12222222 12222222 12222222 12222222")      # joint a gauche + rivet ; miroirs = les 4 coins
JOINT = g("12222222 12222222 12222222 12222222 12222222 12222222 12222222 12222222")


def radar(x, y):   # quart haut-gauche 16x16 ; centre du disque au coin (16, 16) ; pas de pixel clair hors de l'anneau
    d = math.hypot(15.5 - x, 15.5 - y)
    if d > 15.9: return 2
    if d > 14.4: return 3
    if d > 13.4: return 1
    if (x >= 15 or y >= 15) and d > 11.6: return 3                     # reperes haut, bas, gauche, droite, soudes a l'anneau
    return 2 if 7.2 < d < 8.2 or ((x == 15 or y == 15) and d > 3) else 1


Q = [[radar(x, y) for x in range(16)] for y in range(16)]
RAD = [[r[a:a + 8] for r in Q[b:b + 8]] for b in (0, 8) for a in (0, 8)]
NOMS = ['LISERE', 'ICONE', 'RIVET', 'JOINT', 'RADAR_0', 'RADAR_1', 'RADAR_2', 'RADAR_3']; TU = [LISERE, ICONE, RIVET, JOINT] + RAD
CH = """.####. ##..## ##..## ##..## ##..## ##..## .####.|..##.. .###.. ..##.. ..##.. ..##.. ..##.. .####.|.####. ##..## ....## ..###. .##... ##.... ######|.####. ##..## ....## ..###. ....## ##..## .####.|...##. ..###. .#.##. ##.##. ###### ...##. ...##.|###### ##.... #####. ....## ....## ##..## .####.|.####. ##.... #####. ##..## ##..## ##..## .####.|###### ....## ...##. ...##. ..##.. ..##.. ..##..|.####. ##..## ##..## .####. ##..## ##..## .####.|.####. ##..## ##..## .##### ....## ....## .####.""".split('|')
CHIF = [[[2] * 8] + [[2] + [(3 if j < 4 else 1) if c == '#' else 2 for c in l] + [2] for j, l in enumerate(t.split())] for t in CH]
VIDE = [[2] * 8] * 8
H, V = 0x8000, 0x4000


def carte():   # (nom, palette, miroirs) ; 'ESPACE' = ta tuile d'espace, pleine de couleur 2
    m = [[('ESPACE', 'TOLE', 0)] * 20 for _ in range(4)]
    for c in range(16): m[0][c] = ('LISERE', 'TOLE', 0)
    for c, f in ((0, 0), (9, H), (10, 0), (15, H)):
        m[1][c] = ('RIVET', 'TOLE', f); m[2][c] = ('JOINT', 'TOLE', f); m[3][c] = ('RIVET', 'TOLE', f | V)
    m[3][5] = ('RIVET', 'TOLE', V); m[3][4] = ('RIVET', 'TOLE', V | H)                      # une piece rapportee, sous le message
    m[2][11] = ('ICONE', 'ICONE', 0)
    for k in range(3): m[2][12 + k] = (f'CHIFFRE_{k}', 'CHIFFRES', 0)
    for r in range(4):
        for c in range(4): m[r][16 + c] = (f'RADAR_{min(r, 3 - r) * 2 + min(c, 3 - c)}', 'RADAR', (V if r > 1 else 0) | (H if c > 1 else 0))
    return m


def pose(im, x0, y0, nombre, tole, message=None):
    for r, l in enumerate(carte()):
        for c, (n, p, f) in enumerate(l):
            t = VIDE if n == 'ESPACE' else CHIF[int(nombre[int(n[-1])])] if n[:3] == 'CHI' else TU[NOMS.index(n)]; q = [tole if k == 1 else v for k, v in enumerate(PAL[p])]
            for y in range(8):
                for x in range(8):
                    v = q[t[7 - y if f & V else y][7 - x if f & H else x] - 1]; im.putpixel((x0 + c * 8 + x, y0 + r * 8 + y), tuple(17 * ((v >> s) & 15) for s in (8, 4, 0)))
    for x, y, c in ((143, 135, (255, 255, 255)), (150, 126, (255, 204, 51))):              # les points que le jeu pose en sprites
        for a in (0, 1):
            for b in (0, 1): im.putpixel((x0 + x + a, y0 + y - 120 + b), c)


if __name__ == '__main__':
    assert all(v in (1, 2, 3) for t in TU + CHIF for l in t for v in l) and all(len(t) == 8 and all(len(l) == 8 for l in t) for t in TU + CHIF)
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; w = lambda t: [sum(v << 14 - 2 * x for x, v in enumerate(l)) for l in t]
    tab = lambda n, d, k=8: f'static const u16 __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
    ps = list(PAL); o = '/* Genere par nadir/atelier/tableau/tableau.py - ne pas editer. Couleur 2 = tole dans toutes les palettes. */\n' + ''.join(f'#define TB_{n} {i}\n' for i, n in enumerate(NOMS)) + ''.join(f'#define TB_PAL_{n} {i}\n' for i, n in enumerate(ps))
    o += f'#define TB_TOLE 0x{bgr(TOLE):04X}\n#define TB_TOLE_ALERTE 0x{bgr(ALERTE):04X}\n' + tab('TB_TUILES', [v for t in TU for v in w(t)]) + tab('TB_CHIFFRES', [v for t in CHIF for v in w(t)]) + tab('TB_PALETTES', [v for p in PAL.values() for v in [0] + [bgr(c) for c in p]], 4)
    num = lambda n: 0xFF if n == 'ESPACE' else 0x80 + int(n[-1]) if n[:3] == 'CHI' else NOMS.index(n)
    o += '/* carte 4 rangees x 20 : bits 0-7 = tuile TB_ (0xFF = ta tuile d\'espace pleine de couleur 2, 0x80 a 0x82 = chiffre des centaines, dizaines, unites), bits 9-12 = palette TB_PAL_, 0x8000 / 0x4000 = miroirs. Message (17, 1..8) : cases d\'espace, a toi. */\n'
    o += tab('TB_CARTE', [num(n) | ps.index(p) << 9 | f for l in carte() for n, p, f in l], 20)
    (I / 'tableau.h').write_text(o, encoding='ascii')
