"""NADIR - bruitages PSG de la MER DE VERRE et de l'HELIOSTAT : voix 2 + bruit, meme format que sfx_station.py.
    python -B bruitages2.py -> sortie/sfx_verre.py, sfx_heliostat.py, bruitages_verre.wav, bruitages_heliostat.wav, melange_*.wav, bruitages2.json. JAMAIS ecoutes a l'oreille.
Regle du projet : aide = grave et doux, danger = aigu et sec. La batterie de la musique joue aussi sur le bruit : un bruitage qui s'en sert ecrit donc
son volume a CHAQUE image (il passe apres la musique et gagne), et un bruitage sans bruit n'y touche pas."""
import json, math, random
import numpy as np
import son_labo as S
import nadir_son as N
import morceaux as M
from bruitages import mesure, wav, I
d, P, V = S.diviseur, S.ton, S.vol


def ens(ton=(), br=(), mode=4):
    """ton = [(diviseur ou None, attenuation)], br = [attenuation], une valeur par image ; mode = un nombre ou {image: mode}"""
    o = []; md = mode if isinstance(mode, dict) else {0: mode}
    for i in range(max(len(ton), len(br))):
        b = []
        if i < len(ton): b += (P(2, ton[i][0]) if ton[i][0] else []) + V(2, ton[i][1])
        elif i == len(ton): b += V(2, 15)
        if br:
            if i in md and i < len(br): b += [0xE0 | md[i]]
            b += V(3, br[i] if i < len(br) else 15)
        o.append(b)
    return o + [V(2, 15) + (V(3, 15) if br else [])]


def g(n0, n1, n, v0, v1, k=1.0):
    """glissement en hauteur (rapport constant), k > 1 : part lentement"""
    a, b = d(n0), d(n1); return [(round(a * (b / a) ** ((i / max(1, n - 1)) ** k)), round(v0 + (v1 - v0) * i / max(1, n - 1))) for i in range(n)]
def notes(s, pas, env):
    """notes de `pas` images ; env = attenuations depuis l'attaque"""
    return [(d(n) if i == 0 else None, env[min(i, len(env) - 1)]) for n in s.split() for i in range(pas)]
r = lambda a, b, n: [round(a + (b - a) * i / max(1, n - 1)) for i in range(n)]
def impulsions(n1, n2, L, v):
    o = []
    for k, l in enumerate(L): o += [(d((n1, n2)[k % 2]), v)] * max(1, l // 2) + [(None, 15)] * (l - max(1, l // 2))
    return o


def verre():
    h = random.Random(4)
    return [
        ('ACCEL', ens(g('E4', 'B4', 15, 6, 12, .6), r(9, 14, 15), 6)),
        ('FREIN', ens(g('B4', 'E4', 12, 6, 12), r(8, 14, 12), 5)),
        ('FISSURE', ens([(d('D6'), 4), (None, 8), (None, 15), (d('A#5'), 5), (None, 9), (None, 13)], [3, 7, 15, 5, 9, 13], 4)),
        ('PLAQUE', ens(notes('A3 E4 A4', 6, [4, 5, 6, 7, 8, 9]) + [(None, v) for v in (10, 11, 12, 13)])),
        ('OMBRE', ens(notes('A4 E4', 7, [5, 6, 7, 8, 9, 10, 11]) + [(None, 13)])),
        ('SORTIE', ens(notes('A5 E6', 3, [4, 7, 11]))),
        ('RAYON_ANNONCE', ens(impulsions('A5', 'D#6', (9, 8, 7, 6, 5, 4, 3, 2, 2), 2))),
        ('RAYON_TIR', ens(g('E7', 'A5', 14, 0, 5, .6) + [(d('A5' if i % 4 < 2 else 'A#5'), 5 + i // 9) for i in range(36)],     # la claque, puis le rayon qui gresille : 50 images, la duree du tir
                          r(0, 8, 14) + [8 + i // 12 + (i % 3 == 2) * 3 for i in range(36)], 4)),
        ('RELAIS', ens(notes('A4 E5 C5', 8, [2, 3, 4, 5, 6, 7, 8, 9]) + [(None, v) for v in (10, 11, 12, 13, 14)])),
        ('CHOC', ens(g('E6', 'A4', 14, 0, 11, .5), r(1, 13, 18), 4)),
        ('BRULE', ens([(round(a * (1.06 if i % 4 < 2 else .94)), v) for i, (a, v) in enumerate(g('E7', 'A4', 36, 0, 10, 1.4))], r(1, 13, 36), 4)),
        ('AUBE_TOUCHE', ens(sum(([(d('B6'), 2), (None, 3), (d('A#6'), 2), (None, 3), (None, 15), (None, 15)] for _ in range(5)), []))),
    ]


def heliostat():
    h = random.Random(9); br = verre()
    eclats = [(d(h.choice(('E6', 'G6', 'B6', 'D7', 'F#6', 'A6'))), min(13, 1 + i // 3 + h.randrange(3))) if i % 2 == 0 else (None, min(14, 4 + i // 3)) for i in range(28)]
    fin = []
    for k in range(5): fin += g(('A5', 'F5', 'D5', 'A#4', 'E4')[k], ('A4', 'F4', 'D4', 'A#3', 'E3')[k], 14 + 2 * k, 1 + k // 2, 8, .7)
    fin += notes('A3 E4 A4', 10, [5, 6, 6, 7, 7, 8, 8, 9, 10, 11]); nb = []
    for k in range(5): nb += r(k // 2, 9 + k // 2, 14 + 2 * k)
    return [
        ('TIR', ens(g('E5', 'A4', 5, 6, 11))),
        ('LENTILLE', ens(notes('A4 E5', 4, [1, 3, 5, 7]) + [(None, v) for v in (8, 10, 12)], [3, 6, 10], 5)),
        ('BLINDAGE', ens([(d('E4'), 5), (None, 8), (None, 12)], [6, 11], 6)),
        ('BRISE', ens(eclats, r(1, 13, 24), 4)),
        ('FAISCEAU_ANNONCE', ens([(a, 1 if i % 6 < 4 else 7) for i, (a, _) in enumerate(g('A4', 'A6', 40, 0, 0, 1.3))])),
        ('FAISCEAU', ens([(d('A6' if i % 4 < 2 else 'A#6'), 1 + i // 9) for i in range(36)], r(1, 9, 36), 4)),
        ('PHASE', ens(notes('A4 D4 F4 E4', 12, [2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 11]))),
        ('DESTRUCTION', ens(fin, nb, {0: 4, 14: 4, 30: 5, 48: 5, 68: 6})),
        ('TOUCHE', dict(br)['BRULE']),
        ('FAISCEAU_TENUE', ens([(d('A6' if i % 4 < 2 else 'A#6'), (9, 7, 6, 5, 4, 4, 4, 5, 6, 7, 9, 11)[i % 12]) for i in range(36)], [(13, 11, 10, 9, 9, 9, 9, 9, 10, 11, 13, 14)[i % 12] for i in range(36)], 4)),     # a relancer quand il finit : la coupure tombe dans un creux
    ]


def melange(chanson, sfx, depart):
    """la musique du jeu, avec le bruitage ajoute a la suite dans la meme image, comme le lecteur"""
    o = []
    for i in range(len(sfx) + 30):
        dr, ga = chanson[(depart + i) % len(chanson)]; e = ([0x40 | len(dr)] + dr if dr else []) + ([len(ga)] + ga if ga else []) + (S.encode_image(sfx[i]) if i < len(sfx) else [])
        o += [len(e)] + e
    return N.decode(o)


if __name__ == '__main__':
    m = {}
    for nom, L, song in (('verre', verre(), M.verre()[0]), ('heliostat', heliostat(), M.heliostat()[0])):
        suite, mel, tot = [], [], 0; enc = lambda im: N.decode(sum(([len(q)] + q for q in map(S.encode_image, im)), []))
        for n, im in L:
            e = S.sfx(im); tot += len(e); et = enc(im); x = N.rendu(et).mean(1); q = mesure(x, N.SR); assert et[-1][1][2] == et[-1][1][3] == 15, n
            c = []                                               # niveau du bruitage contre la musique, a 8 moments du morceau
            for k in range(8):
                z = melange(song, im, k * len(song) // 8); a = N.rendu(z, (2, 3) if any(b & 0xF0 == 0xF0 for i in im[:-1] for b in i if b & 128) else (2,))[:len(im) * N.SR // 60]; b = N.rendu(z, (0, 1))[:len(a)]
                c.append(20 * math.log10(((a ** 2).mean() ** .5 + 1e-6) / ((b ** 2).mean() ** .5 + 1e-6)))
            q.pop('hors_300_3500_pct'); m[f'{nom} {n}'] = dict(q, octets=len(e), images=len(im), octets_image_max=max(len(S.encode_image(b)) for b in im), dB_sur_musique=[round(min(c)), round(max(c))])
            suite += [x, np.zeros(N.SR // 3)]; mel += [N.rendu(melange(song, im, 0)).mean(1), np.zeros(N.SR // 4)]
        wav(f'bruitages_{nom}.wav', np.concatenate(suite), N.SR); wav(f'melange_{nom}.wav', np.concatenate(mel), N.SR)
        (I / f'sfx_{nom}.py').write_text(f'"""Genere par bruitages2.py : bruitages PSG ({nom}), images d\'octets, a passer a son.ecrit_h(..., bruitages=SFX)."""\nSFX = [\n' + ''.join(f'    {q!r},\n' for q in L) + ']\n', encoding='ascii'); print(nom, tot, 'octets')
    (I / 'bruitages2.json').write_text(json.dumps(m, indent=1))
    for k, q in m.items(): print(f'{k:27}', *q.values())
