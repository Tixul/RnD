"""LES DENTS : massif de lames dressees perpendiculairement au soleil. Tore de 256 texels ; onde (4, 3) = normale (.8, .6)."""
import math, os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / 'outils')); sys.path.insert(0, str(Path(__file__).resolve().parent))
from mondes_labo import noise, grid, ease, erode, blur, tidy, around, WATER, HZ, N, ROLL, unit
import soleil


# Les 5 vallees du tore n'en font qu'UNE, longue de 1280 texels. s = position le long (vers (.6, -.8)), f = 0..1 en travers (vers (.8, .6)) :
# crete vers .35, fond de vallee .60 a 1. Passer dans la vallee voisine : f + 1 <=> s - 358,4 ; f - 1 <=> s + 358,4.
LONG = 1280; SAUT = 358.4
CLAIRIERES = ((225, 415), (675, 865))       # la crete y tombe : plaine au soleil, 4 dents isolees
ISOLEES = (38, 76, 114, 152)                # leur place depuis le debut de la clairiere
COLS = (560, 930)                           # crete basse, au soleil : la route y passe
BRECHES = (650, 1020)                        # le detour : couloir en biais, a l'ombre de sa paroi
RELAIS = 8                                  # une balise sur 8 est un point de reprise
ds = lambda s, c: (s - c + LONG / 2) % LONG - LONG / 2


def relief():
    rng = np.random.default_rng(11); x, y = grid()
    a = noise(rng, 3, x, y); b = noise(rng, 5, x, y)
    p = (4 * x + 3 * y) / N + .28 * a + .10 * b                  # rang : 5 vallees de 51 texels
    t = (3 * x - 4 * y) / N                                      # le long de la lame
    f = p - np.floor(p); r = np.floor(p); s = ((t - 7 * r) * 51.2) % LONG
    haut = 80 + 34 * noise(rng, 4, x, y)
    # largeur des dents inegale : phase deformee (reste periodique) ; decalage d'une lame a l'autre
    dent = np.abs(((t * 2 + 1.1 * noise(rng, 4, x, y) + .35 * noise(rng, 9, x, y)) % 1) - .5) * 2     # 1 = pointe, 0 = col
    crete = haut * (.14 + .88 * ease(dent, .06, .50))
    for d, e in CLAIRIERES:
        m = (d + e) / 2; w = 1 - ease(np.abs(ds(s, m)), (e - d) / 2 - 14, (e - d) / 2)
        c = 4 + 0 * s
        for i in ISOLEES: c = np.maximum(c, 56 * (1 - ease(np.abs(ds(s, d + i)), 4, 11)))
        crete = crete * (1 - w) + c * w
    for c in COLS: w = 1 - ease(np.abs(ds(s, c)), 12, 30); crete = crete * (1 - w) + 24 * w
    for c in BRECHES: w = 1 - ease(np.abs(ds(s, c + (f * 51.2 - 18) * 1.2)), 5, 11); crete = np.maximum(crete, 60 * (np.abs(ds(s, c)) < 45)) * (1 - w) + 3 * w
    prof = np.where(f < .34, ease(f, .04, .34) ** 1.2, 1 - ease(f, .36, .60))      # pente au soleil, puis a-pic a l'ombre
    fond = 30 + 7 * noise(rng, 6, x, y)
    h = fond + crete * prof
    return h, s, f


def carte():
    h, s, f = relief()
    h = blur(erode(h, 9, 4), 1)
    hm = np.clip(np.rint(h), WATER + 2, 122).astype(np.uint8)
    om = soleil.ombre(hm)
    H = hm.astype(float)
    gx = (ROLL(H, -2, 0) - ROLL(H, 2, 0)) * .25; gy = (ROLL(H, 0, -2) - ROLL(H, 0, 2)) * .25
    s = -(gx * soleil.SOLEIL[0] + gy * soleil.SOLEIL[1])
    clair = tidy(np.where(blur(s, 2) > .9, 3, 2), 3, 5)
    return hm, om, clair



def fond_de_route(s): return .87 if any(d + 10 < s % LONG < e - 10 for d, e in CLAIRIERES) else .84      # clairiere : la balise est au soleil


TRACE = [(s, fond_de_route(s)) for s in range(20, 541, 74)] + [(COLS[0] + SAUT + 50, .78)] + [(s, .84) for s in range(1042, 1240, 74)] + [(COLS[1] + SAUT, .72)] \
    + [(COLS[1] - 30, .80)] + [(s, fond_de_route(s)) for s in range(824, -440, -76)]         # aller ; col 1 ; suite ; col 2 et demi-tour ; retour


# Miroirs qui arrivent quand la balise k devient la prochaine : 0 rien, 5 ils s'en vont (clairiere, col : le soleil suffit), 1 un simple, 2 une paire en travers de la balise, 3 un porteur, 4 deux simples
VAGUE = (0,  0, 0, 1, 5, 5, 5, 1, 5,  0, 1, 2, 4, 5, 5, 5, 5,  1, 5, 1, 5, 5, 5, 3, 0,  0, 0, 0, 0, 0, 5)
MEMOIRE = (153, 0); MEM_ETAPES = (14, 18)  # la lettre cachee, dans la breche 1 : 26 texels de la route, vue 1,4 s ; la pendant ces balises
BOSS_PV = (18, 24, 27)
BOSS = 25; TOUR = 14                        # le Reflecteur arrive quand la balise 25 devient la prochaine ; apres la derniere, la route reprend a la 14 (la vallee boucle)


def route(hm):
    """Balises posees a la main en (s, f) ; rend les texels et les caps."""
    _, S, F = relief(); r = []
    for s, f in TRACE:
        c = np.abs(ds(S, s % LONG)) + np.abs(F - f) * 51.2; y, x = np.unravel_index(np.argmin(c), c.shape); r.append((int(x), int(y)))
    ecart = lambda a, b: ((b[0] - a[0] + 128) % N - 128, (b[1] - a[1] + 128) % N - 128); caps = []
    for a, b in zip(r, r[1:]): d = ecart(a, b); caps.append(round(math.atan2(d[0], -d[1]) * 128 / math.pi) & 255)
    L = [round(math.hypot(*ecart(a, b))) for a, b in zip(r, r[1:])]; print(len(r), 'balises, longueur', sum(L), 'etapes', min(L), 'a', max(L))
    return r, caps + [caps[-1]]


def loin():
    """Plan 2, dessin de l'artiste (atelier/dents) : avec l'etoile, sans l'etoile."""
    from PIL import Image
    return [np.array(Image.open(Path(__file__).resolve().parent / 'art' / f'lointain_{n}.png')).astype(np.uint8) for n in ('avec', 'sans')]


BRUME = os.environ.get('NADIR_BRUME', 'B')
CIEL32 = (3, 3, 8)                          # couleur du ciel a la ligne ou la vue commence : les dents s'y fondent
OCTET_OMBRE = 0xFF if BRUME == 'B' else 0x55


def dents():
    """BRUME B : la teinte FIXE du moteur est l'ombre, les deux teintes au soleil suivent la ligne et se fondent dans le ciel en haut de la vue.
    A : la teinte fixe est le plein soleil (coupee net en haut). 0 : sans brume."""
    hm, om, clair = carte()
    q = np.where(om, 1, clair); s = np.array([0, 0xFF, 0xAA, 0x55] if BRUME == 'B' else [0, 0x55, 0xAA, 0xFF], np.uint8)
    lointain = np.where(tidy(q, 2, 4) == 1, 1, np.where(tidy(q, 2, 4) == 3, 3, 2))
    r, caps = route(hm); L = loin()
    mid = [(32, CIEL32), (44, (13, 7, 3)), (62, (13, 7, 2)), (120, (9, 4, 1))] if BRUME != '0' else [(32, (13, 7, 3)), (62, (13, 7, 2)), (120, (9, 4, 1))]
    dark = [(32, CIEL32), (40, (4, 3, 10)), (62, (4, 3, 10)), (76, (2, 2, 8)), (120, (1, 1, 5))]
    lit = [(32, CIEL32), (46, (15, 12, 5)), (120, (15, 12, 5))]
    return dict(hm=hm, near=s[q], far=s[lointain], name='LES DENTS', WATERY=False, ROUTE=r, CAPS=caps, FP=L[0], FP0=L[1],
        HUD=(0x413, 0xB87), DUST=0xBDF, START=(*r[0], caps[0]), FOE=(0x013, 0x24E, 0xAEF), GLINT=(0, 0, 0), LIT=0x722 if BRUME == 'B' else 0x5CF, TOWN=0,
        SKY=[(0, (0, 1, 3)), (7, (0, 1, 3)), (8, (1, 1, 4)), (20, (2, 2, 6)), (32, (3, 3, 8)), (41, (5, 5, 9)), (49, (9, 6, 8)), (55, (13, 7, 6)), (61, (15, 11, 5))],
        SEA=[(62, (11, 8, 9)), (72, (7, 6, 10)), (110, (4, 4, 9))],
        MID=mid, DARK=lit if BRUME == 'B' else dark, HAZY=(0x945, 0x96A, 0xFEC))


WORLDS = (dents,)
if __name__ == '__main__':
    from PIL import Image
    hm, om, clair = carte(); print('hauteurs', hm.min(), hm.max(), 'moyenne', hm.mean(), 'ombre', om.mean())
    P = soleil.plafond(hm)
    for d in (0, 10, 14, 20, 30, 40, 60): print('a', d, 'au-dessus du sol : a l\'ombre', round(float((hm + d < P).mean()), 3))
    c = np.array([(40, 40, 110), (200, 130, 60), (255, 220, 140)], np.uint8)[np.where(om, 0, clair - 1)]
    g = np.repeat(hm[..., None] * 2, 3, 2).astype(np.uint8)
    r, caps = route(hm)
    for k, (a, b) in enumerate(r): c[b - 1:b + 2, a - 1:a + 2] = (0, 255, 255) if k % RELAIS == 0 else (255, 0, 0)
    print(r, caps)
    Image.fromarray(np.hstack([g, c])).resize((1536, 768), 0).save('build/carte.png')
