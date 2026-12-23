"""ACTEURS 3D de GALERIE : modeles en polygones (rochers a facettes, gemme) et JUMEAU EXACT du
rendu fait par la console (main.c actor() + poly.asm _tri_draw), a l'octet pres.

Chaque acteur est dessine A CHAQUE IMAGE dans un carre de tuiles de sprites (8, 16, 24 ou 32 px) :
rotation (2 angles), projection orthographique (l'objet est petit devant sa distance), faces
tournees vers la camera seulement (objet convexe : elles ne se recouvrent pas), une couleur de
1 a 3 par face selon la lumiere (= 3 teintes de la palette du sprite), remplissage triangle par
triangle (centre des pixels, bords partages exacts : ni trou ni recouvrement).
Toute l'arithmetique est celle du C (16 bits signes, decalages arithmetiques, division tronquee)."""
import math

import numpy as np

MR_ = 58                     # rayon max des modeles (|coordonnee| <= 60 : produits 16 bits surs)
LIGHT = None                 # rempli plus bas (vecteur lumiere, longueur 60)


def _hull(points):
    from scipy.spatial import ConvexHull
    h = ConvexHull(np.array(points, float))
    c = np.mean(points, axis=0)
    faces = []
    for s in h.simplices:
        a, b, d = (np.array(points[i], float) for i in s)
        n = np.cross(b - a, d - a)
        if np.dot(n, (a + b + d) / 3 - c) < 0:
            s = (s[0], s[2], s[1])
        faces.append(tuple(int(i) for i in s))
    used = sorted({i for f in faces for i in f})
    remap = {o: k for k, o in enumerate(used)}
    return [points[i] for i in used], [tuple(remap[i] for i in f) for f in faces]


def _normal(v, f):
    a, b, d = (np.array(v[i], float) for i in f)
    n = np.cross(b - a, d - a)
    n = n / np.linalg.norm(n) * 60
    return tuple(int(round(x)) for x in n)


def _rock(seed, n=11, sq=(1.0, 0.8, 0.95)):
    rng = np.random.default_rng(seed)
    pts = []
    for _ in range(n):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        r = rng.uniform(0.75, 1.0)
        pts.append(tuple(int(round(MR_ * r * d[k] * sq[k])) for k in range(3)))
    return _hull(pts)


def _gem():
    v = [(0, 58, 0), (0, -58, 0), (34, 8, 0), (-34, 8, 0), (0, 8, 34), (0, 8, -34)]
    return _hull(v)


MODELS = [_rock(11), _rock(23, 10, (0.9, 1.0, 0.8)), _rock(37, 12, (1.0, 0.75, 1.0)), _gem()]
NORMALS = [[_normal(v, f) for f in fs] for v, fs in MODELS]
_l = np.array([-0.45, 0.62, -0.64])
LIGHT = tuple(int(round(x)) for x in _l / np.linalg.norm(_l) * 60)
ML = [(0xFFFF >> (2 * k)) for k in range(8)]                  # pixels k..7 du mot de la rangee
MR = [((0xFFFF << (14 - 2 * k)) & 0xFFFF) for k in range(8)]  # pixels 0..k


def tables():
    """tableaux pour le C : sommets, faces, normales de tous les modeles + index"""
    mv, mf, mn, idx = [], [], [], []
    for (v, f), n in zip(MODELS, NORMALS):
        idx += [len(mv) // 3, len(v), len(mf) // 3, len(f)]
        mv += [c for p in v for c in p]
        mf += [i for t in f for i in t]
        mn += [c for p in n for c in p]
    for c in mv + mn:
        assert -60 <= c <= 60
    return mv, mf, mn, idx


def s16(x):
    x &= 0xFFFF
    return x - 65536 if x & 0x8000 else x


def tdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def taille(rad):
    """cote du carre de tuiles (pixels) pour un rayon a l'ecran ; rad <= 15"""
    return 8 if rad < 4 else 16 if rad < 8 else 24 if rad < 12 else 32


def rot(p, ca, sa, cb, sb):
    x, y, z = p
    xr = s16(x * ca + z * sa) >> 8
    z1 = s16(z * ca - x * sa) >> 8
    yr = s16(y * cb - z1 * sb) >> 8
    zr = s16(y * sb + z1 * cb) >> 8
    return xr, yr, zr


def pente(dx, dy):
    """(dx << 8) / dy tronque, borne a +-32767 (dy > 0)"""
    num = dx * 256
    if abs(num) >= 32767 * dy:
        return 32767 if num > 0 else -32767
    return tdiv(num, dy)


def rangees(canvas, r0, n, xl, xr, sl, sr, pat, w):
    """jumeau de la boucle de _tri_draw : n rangees a partir de r0, bords 8.8 accumules en 16 bits"""
    for k in range(n):
        a = s16(xl + 127) >> 8
        b = s16(xr + 127) >> 8
        if a < b:
            assert 0 <= a and b <= w          # le noyau ne borne pas : sommets a >= 2 px du bord
            canvas[r0 + k, a:b] = pat
        xl = s16(xl + sl)
        xr = s16(xr + sr)


def actor(model, ay, ax, rad, SIN):
    """canevas (fr x fr, couleurs 0..3) dessine comme sur la console"""
    v, faces = MODELS[model]
    nrm = NORMALS[model]
    fr = taille(rad)
    cv = np.zeros((fr, fr), int)
    ca, sa = SIN[(ay + 64) & 255], SIN[ay & 255]
    cb, sb = SIN[(ax + 64) & 255], SIN[ax & 255]
    k = rad * 4
    c8 = fr * 128
    sx, sy = [], []
    for p in v:
        xr, yr, _ = rot(p, ca, sa, cb, sb)
        sx.append(s16(c8 + xr * k))
        sy.append(s16(c8 - yr * k))
    for f, n in zip(faces, nrm):
        nx, ny, nz = rot(n, ca, sa, cb, sb)
        if nz >= 0:
            continue
        dot = (nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) >> 6
        lvl = 1 if dot < 8 else 2 if dot < 30 else 3
        tri(cv, [(sx[i], sy[i]) for i in f], lvl, fr)
    return cv


def tri(cv, pts, lvl, fr):
    (x0, y0), (x1, y1), (x2, y2) = sorted(pts, key=lambda p: p[1])
    r0, r1, r2 = (y0 + 127) >> 8, (y1 + 127) >> 8, (y2 + 127) >> 8
    if r2 <= r0:
        return
    s02 = pente(x2 - x0, y2 - y0)
    cross = (x2 - x0) * (y1 - y0) - (x1 - x0) * (y2 - y0)
    left = cross > 0                        # le sommet du milieu est a gauche
    if r1 > r0:
        s01 = pente(x1 - x0, y1 - y0)
        d = r0 * 256 + 128 - y0
        xa = s16(x0 + ((d * s02) >> 8))
        xb = s16(x0 + ((d * s01) >> 8))
        if left:
            rangees(cv, r0, r1 - r0, xb, xa, s01, s02, lvl, fr)
        else:
            rangees(cv, r0, r1 - r0, xa, xb, s02, s01, lvl, fr)
    if r2 > r1:
        s12 = pente(x2 - x1, y2 - y1)
        xa = s16(x0 + (((r1 * 256 + 128 - y0) * s02) >> 8))
        xb = s16(x1 + (((r1 * 256 + 128 - y1) * s12) >> 8))
        if left:
            rangees(cv, r1, r2 - r1, xb, xa, s12, s02, lvl, fr)
        else:
            rangees(cv, r1, r2 - r1, xa, xb, s02, s12, lvl, fr)


def tuiles(cv):
    """canevas -> octets des tuiles (rangee de tuiles par rangee, 16 octets par tuile)"""
    fr = cv.shape[0]
    out = []
    for ty in range(fr // 8):
        for tx in range(fr // 8):
            for r in range(8):
                w = 0
                for i in range(8):
                    w |= int(cv[ty * 8 + r, tx * 8 + i]) << (14 - 2 * i)
                out += [w & 255, w >> 8]
    return bytes(out)


def tuiles_col(cv):
    """acteur en TEMPS REEL (24 ou 32 px) -> octets des tuiles en COLONNES de 4 tuiles (tuile de la
    rangee r, colonne c = r + 4 c ; colonne = 32 rangees contigues) : 11 tuiles pour 24 px (les
    tuiles 3 et 7 restent vides), 16 pour 32 px"""
    fr = cv.shape[0]
    big = np.zeros((32, fr), int)
    big[:fr] = cv
    out = []
    nb = 16 if fr == 32 else 11
    for t in range(nb):
        c, r = t // 4, t % 4
        for y in range(8):
            w = 0
            for i in range(8):
                w |= int(big[r * 8 + y, c * 8 + i]) << (14 - 2 * i)
            out += [w & 255, w >> 8]
    return bytes(out)


PRE_RMAX = 7                 # acteurs de rayon 1..7 (8 et 16 px) : images PRE-CALCULEES (ROM)
PRE_NAY, PRE_NAX = 16, 8     # caps (pas de 16) x inclinaisons (pas de 32, centre +16)


def pre_angles(ay, ax):
    """angles reellement dessines pour une image pre-calculee"""
    return ay & 0xF0, ((ax & 0xE0) + 16) & 255


def pre_octets(rad):
    return 16 if rad < 4 else 64


def prerendu(SIN):
    """bloc ROM : pour rad = 1..7, (modele, cap, inclinaison) -> tuiles ; et le debut de chaque rad"""
    blob, ofs = b'', [0] * (PRE_RMAX + 1)
    for rad in range(1, PRE_RMAX + 1):
        ofs[rad] = len(blob)
        for m in range(len(MODELS)):
            for qa in range(PRE_NAY):
                for qx in range(PRE_NAX):
                    ay, ax = pre_angles(qa * 16, qx * 32)
                    t = tuiles(actor(m, ay, ax, rad, SIN))
                    assert len(t) == pre_octets(rad)
                    blob += t
    return blob, ofs


if __name__ == '__main__':
    import sys
    sys.path.insert(0, '.')
    SIN = [round(256 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
    for m, (v, f) in enumerate(MODELS):
        print('modele', m, len(v), 'sommets', len(f), 'faces')
    for rad in (3, 7, 11, 15):
        cv = actor(0, 40, 20, rad, SIN)
        print(rad, cv.shape, ''.join(' .:#'[c] for c in cv[cv.shape[0] // 2]))
    cv = actor(3, 10, 30, 15, SIN)
    for row in cv:
        print(''.join(' .:#'[c] for c in row))
