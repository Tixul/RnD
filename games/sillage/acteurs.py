"""ACTEURS 3D de SILLAGE (repris de GALERIE) : modeles en polygones (rochers, gemme, chasseur, mine,
vaisseau du joueur) et JUMEAU EXACT du
rendu fait par la console (main.c actor() + poly.asm _tri_draw), a l'octet pres.

Chaque acteur est dessine A CHAQUE IMAGE dans un carre de tuiles de sprites (8, 16, 24 ou 32 px) :
rotation (2 angles), projection orthographique (l'objet est petit devant sa distance), faces
tournees vers la camera seulement ; un modele est fait de PIECES CONVEXES dessinees de la plus
lointaine a la plus proche (centre de la piece tourne ; dans une piece rien ne se recouvre), une couleur de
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


def _hull_idx(V, idx):
    """faces (indices dans V) de l'enveloppe convexe des points idx, tournees vers l'exterieur"""
    from scipy.spatial import ConvexHull
    pts = np.array([V[i] for i in idx], float)
    h = ConvexHull(pts)
    c = pts.mean(axis=0)
    faces = []
    for sm in h.simplices:
        a, b, d = (pts[i] for i in sm)
        n = np.cross(b - a, d - a)
        if np.dot(n, (a + b + d) / 3 - c) < 0:
            sm = (sm[0], sm[2], sm[1])
        faces.append(tuple(idx[i] for i in sm))
    return faces


def _assemble(V, parts, sombres=()):
    """parts : liste de listes de faces ; -> (V, faces, [(f0, nf, centre, sombre)]) ; une piece
    SOMBRE (matiere : metal) prend toujours la teinte 1"""
    faces, info = [], []
    for q, fs in enumerate(parts):
        used = sorted({i for f in fs for i in f})
        c = tuple(int(round(np.mean([V[i][k] for i in used]))) for k in range(3))
        info.append((len(faces), len(fs), c, 1 if q in sombres else 0))
        faces += fs
    return V, faces, info


def _flat(a, b, c):
    """triangle plat vu des deux cotes (piece convexe degeneree : 2 faces)"""
    return [(a, b, c), (a, c, b)]


def _chasseur():
    """chasseur ennemi en croissant (concept chasseur 2) : corps + 2 ailes en 2 triangles plats
    chacune, cornes vers le haut ; le nez (-z) regarde le joueur quand ay = 0"""
    V = [(0, 0, -30), (0, 4, 24), (0, 14, 2), (0, -12, 4), (16, 0, 4), (-16, 0, 4)]
    V += [(46, -14, 10), (56, 40, 18), (28, 12, 8), (-46, -14, 10), (-56, 40, 18), (-28, 12, 8)]
    parts = [_hull_idx(V, [0, 1, 2, 3, 4, 5]), _flat(4, 6, 8), _flat(6, 7, 8), _flat(5, 9, 11), _flat(9, 10, 11)]
    return _assemble(V, parts)


def _mine():
    """mine (concept mine 2) : coeur cubique + 4 piquants (pyramides posees sur 4 faces du cube)"""
    r, t = 14, 54
    V = [(x, y, z) for x in (-r, r) for y in (-r, r) for z in (-r, r)]
    V += [(t, 0, 0), (-t, 0, 0), (0, t, 0), (0, -t, 0)]
    parts = [_hull_idx(V, list(range(8)))]
    for tip, (ax, sg) in zip(range(8, 12), ((0, 1), (0, -1), (1, 1), (1, -1))):
        base = [i for i in range(8) if V[i][ax] == sg * r]
        fs = [f for f in _hull_idx(V, base + [tip]) if tip in f]      # sans la base (dans le cube)
        parts.append(fs)
    return _assemble(V, parts, sombres=(1, 2, 3, 4))


def _un(vf):
    v, f = vf
    return v, f, [(0, len(f), (0, 0, 0), 0)]


MODELS3 = [_un(_rock(11)), _un(_rock(23, 10, (0.9, 1.0, 0.8))), _un(_rock(37, 12, (1.0, 0.75, 1.0))), _un(_gem()),
           _chasseur(), _mine()]
MODELS = [(v, f) for v, f, _ in MODELS3]
PARTS = [p for _, _, p in MODELS3]
NORMALS = [[_normal(v, f) for f in fs] for v, fs in MODELS]
M_ROCK, M_GEM, M_CHASSEUR, M_MINE = 0, 3, 4, 5
NVMAX = 12                   # sommets par modele au plus (poly.asm ad_vs)
_l = np.array([-0.45, 0.62, -0.64])
LIGHT = tuple(int(round(x)) for x in _l / np.linalg.norm(_l) * 60)
ML = [(0xFFFF >> (2 * k)) for k in range(8)]                  # pixels k..7 du mot de la rangee
MR = [((0xFFFF << (14 - 2 * k)) & 0xFFFF) for k in range(8)]  # pixels 0..k


def tables():
    """tableaux pour le C : sommets, faces, normales de tous les modeles + index"""
    mv, mf, mn, idx, pt = [], [], [], [], []
    for (v, f), n, parts in zip(MODELS, NORMALS, PARTS):
        assert len(v) <= NVMAX
        idx += [len(mv) // 3, len(v), len(mf) // 3, len(f), len(pt) // 6, len(parts)]
        mv += [c for p in v for c in p]
        mf += [i for t in f for i in t]
        mn += [c for p in n for c in p]
        for f0, nf, c, sb_ in parts:
            pt += [f0, nf, c[0], c[1], c[2], sb_]
    for c in mv + mn:
        assert -60 <= c <= 60
    return mv, mf, mn, idx, pt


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
    parts = PARTS[model]
    # pieces de la plus lointaine (zr du centre tourne le plus grand) a la plus proche ; a egalite,
    # l'ordre du modele (tri stable, comme l'insertion de main.c actor)
    order = sorted(range(len(parts)), key=lambda q: -rot(parts[q][2], ca, sa, cb, sb)[2])
    for q in order:
        f0, nf, _, sombre = parts[q]
        for f, n in zip(faces[f0:f0 + nf], nrm[f0:f0 + nf]):
            nx, ny, nz = rot(n, ca, sa, cb, sb)
            if nz >= 0:
                continue
            dot = (nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) >> 6
            lvl = 1 if dot < 8 or sombre else 2 if dot < 30 else 3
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


# ---------------------------------------------------------------- vaisseau du joueur (PRE-CALCULE)
# Concept "vaisseau 1" : fuselage blanc, ailes en fleche avant a bouts recourbes vers le bas,
# verriere, gros reacteur rond a l'arriere. Vu de DERRIERE (le nez part vers +z, loin de nous).
# Rendu en Python seulement (flottants, peintre par profondeur, roulis + tangage) : 21 poses en
# ROM, copiees par la console. Teintes : 1 = bleu nuit (ombre, verriere, reacteur), 2 = orange,
# 3 = blanc.
SHIP_W, SHIP_H = 32, 24
SHIP_ROLLS = (-36, -24, -12, 0, 12, 24, 36)       # degres (roulis), indice 0..6
SHIP_PITCH = (-38, -26, -14)                      # degres : camera au-dessus et derriere (-26 : on voit le dessus)


def _ship_model():
    """(sommets, [(face, matiere)]) ; matiere : coque, aile, verre, anneau, tuyere"""
    V, F = [], []

    def add(*pts):
        V.extend(pts)
        return list(range(len(V) - len(pts), len(V)))
    fus = add((0, 1, 30), (0, 7, 4), (0, 6, -14), (0, -4, -16), (0, -5, 10), (6, 1, -12), (-6, 1, -12),
              (5, 0, 10), (-5, 0, 10))
    for f in _hull_idx(V, fus):
        F.append((f, 'coque'))
    can = add((0, 9, 2), (2, 6, 8), (-2, 6, 8), (2, 6, -4), (-2, 6, -4))
    for f in _hull_idx(V, can):
        F.append((f, 'verre'))
    for sg in (1, -1):
        w = add((sg * 5, 0, -8), (sg * 5, 0, 6), (sg * 30, -1, 12), (sg * 31, -9, 8), (sg * 29, -1, 4))
        F.append(((w[0], w[1], w[2]), 'aile'))
        F.append(((w[0], w[2], w[4]), 'aile'))
        F.append(((w[2], w[3], w[4]), 'bout'))
    ring = add(*[(round(7 * math.cos(k * math.pi / 4)), 1 + round(7 * math.sin(k * math.pi / 4)), -17)
                 for k in range(8)])
    c0 = add((0, 1, -17))[0]
    for k in range(8):
        F.append(((c0, ring[k], ring[(k + 1) % 8]), 'anneau'))
    noz = add(*[(round(4 * math.cos(k * math.pi / 4)), 1 + round(4 * math.sin(k * math.pi / 4)), -18)
                for k in range(8)])
    c1 = add((0, 1, -18))[0]
    for k in range(8):
        F.append(((c1, noz[k], noz[(k + 1) % 8]), 'tuyere'))
    return V, F


def ship_image(roll, pitch):
    """canevas SHIP_H x SHIP_W (teintes 0..3) d'une pose"""
    return ship_render(0, roll, pitch, SHIP_W, SHIP_H, 0.48, SHIP_W / 2, SHIP_H / 2 - 1)


def ship_render(yaw, roll, pitch, W, H, sc, cx, cy, titre=False):
    """canevas H x W : cap (yaw, autour de y), puis tangage, puis roulis ; echelle sc, centre (cx, cy).
    titre : TAMPON DE PROFONDEUR par pixel (le tri par face ne suffit plus en grand) et ombrage en
    2 tons plus marque ; sans titre : le rendu des 21 poses du jeu, inchange"""
    V, F = _ship_model()
    r, pt, yw = math.radians(roll), math.radians(pitch), math.radians(yaw)
    out = []
    for x, y, z in V:
        x, z = x * math.cos(yw) + z * math.sin(yw), -x * math.sin(yw) + z * math.cos(yw)   # cap
        y, z = y * math.cos(pt) - z * math.sin(pt), y * math.sin(pt) + z * math.cos(pt)    # tangage
        x, y = x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)        # roulis
        out.append((x, y, z))
    L = np.array([-0.35, 0.8, -0.5])
    L /= np.linalg.norm(L)
    LT = np.array([-0.75, 0.55, -0.35])              # titre : lumiere rasante, plus de faces a l'ombre
    LT /= np.linalg.norm(LT)
    cv = np.zeros((H, W), int)
    zb = np.full((H, W), 1e9)
    faces = sorted(F, key=lambda fm: -sum(out[i][2] for i in fm[0]) / 3)      # du plus loin au plus pres
    for f, mat in faces:
        a, b, c = (np.array(out[i]) for i in f)
        n = np.cross(b - a, c - a)
        nn = np.linalg.norm(n)
        if nn == 0:
            continue
        lit = abs(np.dot(n / nn, L))
        if titre:
            lit = abs(np.dot(n / nn, LT))
            t = (3 if lit > 0.55 else 1) if mat in ('coque', 'aile') else 2 if mat in ('anneau', 'bout') else 1
            P = [(cx + p[0] * sc, cy - p[1] * sc) for p in (a, b, c)]
            Z = [p[2] for p in (a, b, c)]
            x0, x1 = int(max(0, min(p[0] for p in P))), int(min(W - 1, max(p[0] for p in P) + 1))
            y0, y1 = int(max(0, min(p[1] for p in P))), int(min(H - 1, max(p[1] for p in P) + 1))
            den = (P[1][1] - P[2][1]) * (P[0][0] - P[2][0]) + (P[2][0] - P[1][0]) * (P[0][1] - P[2][1])
            if abs(den) < 1e-9:
                continue
            yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
            px, py = xx + 0.5, yy + 0.5
            w0 = ((P[1][1] - P[2][1]) * (px - P[2][0]) + (P[2][0] - P[1][0]) * (py - P[2][1])) / den
            w1 = ((P[2][1] - P[0][1]) * (px - P[2][0]) + (P[0][0] - P[2][0]) * (py - P[2][1])) / den
            w2 = 1 - w0 - w1
            ins = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            zz = w0 * Z[0] + w1 * Z[1] + w2 * Z[2]
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            put = ins & (zz < sub)
            sub[put] = zz[put]
            cv[y0:y1 + 1, x0:x1 + 1][put] = t
            continue
        if mat == 'coque':
            t = 3 if lit > 0.45 else 2 if lit > 0.2 else 1
        elif mat == 'aile':
            t = 3 if lit > 0.75 else 2 if lit > 0.25 else 1
        elif mat in ('anneau', 'bout'):
            t = 2
        else:
            t = 1
        P = [(cx + p[0] * sc, cy - p[1] * sc) for p in (a, b, c)]
        x0, x1 = int(max(0, min(p[0] for p in P))), int(min(W - 1, max(p[0] for p in P) + 1))
        y0, y1 = int(max(0, min(p[1] for p in P))), int(min(H - 1, max(p[1] for p in P) + 1))
        for yy in range(y0, y1 + 1):
            for xx in range(x0, x1 + 1):
                px, py = xx + 0.5, yy + 0.5
                d = [(P[(k + 1) % 3][0] - P[k][0]) * (py - P[k][1]) - (P[(k + 1) % 3][1] - P[k][1]) * (px - P[k][0])
                     for k in range(3)]
                if all(v >= 0 for v in d) or all(v <= 0 for v in d):
                    cv[yy, xx] = t
    return cv


def tuiles_rect(cv):
    """canevas h x w -> tuiles rangee de tuiles par rangee"""
    h, w = cv.shape
    out = []
    for ty in range(h // 8):
        for tx in range(w // 8):
            for r in range(8):
                v = 0
                for i in range(8):
                    v |= int(cv[ty * 8 + r, tx * 8 + i]) << (14 - 2 * i)
                out += [v & 255, v >> 8]
    return bytes(out)


def ship_blob():
    """21 poses (tangage, puis roulis) x 12 tuiles (4 x 3, rangee par rangee) x 16 octets"""
    out = b''
    for p in SHIP_PITCH:
        for r in SHIP_ROLLS:
            out += tuiles_rect(ship_image(r, p))
    return out


TITLE_W, TITLE_H = 96, 72                          # vaisseau de l'ecran titre : 12 x 9 tuiles
TITLE_N = 96                                      # images d'un tour complet (30 images/s : 3,2 s)


def title_image(k):
    """image k du vaisseau qui tourne sur lui-meme (ecran titre), detouree en teinte 1"""
    yaw = 360.0 * k / TITLE_N
    roll = 10 * math.sin(2 * math.pi * k / TITLE_N * 2)
    cv = ship_render(yaw, roll, -22, TITLE_W, TITLE_H, 1.38, TITLE_W / 2, TITLE_H / 2, titre=True)
    m = cv > 0
    edge = np.zeros_like(m)
    edge[1:] |= m[:-1]; edge[:-1] |= m[1:]; edge[:, 1:] |= m[:, :-1]; edge[:, :-1] |= m[:, 1:]
    cv[edge & ~m] = 1
    return cv


def title_blob():
    """TITLE_N images x 108 tuiles (12 x 9, rangee par rangee) x 16 octets"""
    return b''.join(tuiles_rect(title_image(k)) for k in range(TITLE_N))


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
