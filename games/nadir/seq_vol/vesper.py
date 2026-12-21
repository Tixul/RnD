"""VESPER, la cite. Tore de 256 texels, trame tournee de 14 degres : P = (4x + y)/256, Q = (4y - x)/256. Une seule avenue montante (P entier) s'enroule
sur la carte et longe 17 pates tous differents ; une seule avenue vers le soleil (Q entier) les recoupe tous. Pate (i, j) -> numero (j - 4i) mod 17 :
l'avenue montante les prend de 1 en 1, l'autre de 4 en 4. Chaque pate = 4 tours collees ; ce sont leurs hauteurs qui placent les ombres."""
import json, math, os, sys
from pathlib import Path
import numpy as np
D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
import soleil
N = 256; MAILLE = 256 / math.sqrt(17); NC = 17
SOL = 24; DEMI = 9.5                        # demi-largeur des avenues, en texels
Y, X = np.mgrid[0:N, 0:N].astype(float)
P, Q = (4 * X + Y) / N, (4 * Y - X) / N
I, J = np.floor(P).astype(int), np.floor(Q).astype(int); FP, FQ = (P - I) * MAILLE, (Q - J) * MAILLE       # texels depuis l'axe des avenues
NUM = (J - 4 * I) % NC
BORD = np.minimum(np.minimum(FP, MAILLE - FP), np.minimum(FQ, MAILLE - FQ)) - DEMI          # > 0 : dans le pate
QUART = (FP > MAILLE / 2).astype(int) + 2 * (FQ > MAILLE / 2)          # 0 NO, 1 NE, 2 SO, 3 SE (NO : cote soleil)
U1, U2 = np.array([1, -4]) / math.sqrt(17), np.array([-4, -1]) / math.sqrt(17)     # le sens des deux avenues
VERS = np.array(soleil.SOLEIL)
RAYON = soleil.rayon(4.0, tuple(range(1, 28, 2)))


def relief(hq):
    """hq[17][4] : hauteur au-dessus du sol de chaque quart de pate (0 = place)."""
    return np.where(BORD > 0, SOL + np.asarray(hq)[NUM, QUART], SOL).astype(np.uint8)


def ombre(hm): return hm.astype(int) + soleil.SEUIL < soleil.plafond(hm, RAYON)


def teintes(hq, hm, bas):
    """1 ombre, 2 chaussee au soleil, 3 mur ou toit au soleil. Un mur prend la teinte du point du toit ou tombe le rayon du moteur, 4 a 8 texels derriere
    l'arete : chaque point d'un toit prend donc la teinte de la facade la plus proche (ouest et nord au soleil, est et sud a l'ombre), calculee dans la
    trame : texel a texel, les aretes en escalier rayaient les murs. Un toit bas se voit d'en haut : il garde sa teinte au dela de `bas` texels."""
    h = np.asarray(hq); om = ombre(hm); q = np.where(om, 1, np.where(BORD > 0, 3, 2)); best = np.full(hm.shape, 999.); face = np.zeros(hm.shape, int); M = MAILLE / 2
    est, sud = QUART & 1, QUART >> 1; moi = h[NUM, QUART]; fp, fq = np.where(est, FP - M, FP - DEMI), np.where(sud, FQ - M, FQ - DEMI); L = M - DEMI
    for d, seul, t in ((fp, np.where(est, h[NUM, QUART & 2], 0), 3), (L - fp, np.where(est, 0, h[NUM, QUART | 1]), 1), (fq, np.where(sud, h[NUM, QUART & 1], 0), 3), (L - fq, np.where(sud, 0, h[NUM, QUART | 2]), 1)):
        ok = (moi > seul + 8) & (d < best); best[ok] = d[ok]; face[ok] = t
    return np.where((BORD > 0) & (moi > 0) & (face > 0) & ((moi > 34) | (best < bas)), face, q)


# LA ROUTE : 12 pates sur l'avenue montante, la place du tournant, puis l'avenue vers le soleil, qui boucle au bout de 17 pates (le combat y tourne).
# Une balise au milieu de chaque pate ; 8, 16 et 24 sont les PORTIQUES, qui sont aussi les relais.
RELAIS = 8; BOSS = 25; TOUR = 12; COIN = 12
TOURNANT = U1 * COIN * MAILLE
TRACE = [U1 * (k + .5) * MAILLE for k in range(COIN)] + [TOURNANT + U2 * (m + .5) * MAILLE for m in range(NC)]
TRACE[8] = TRACE[8] - np.array([-U1[1], U1[0]]) * 3            # les portiques, du cote de l'ombre : on passe DEDANS en longeant le mur
for _k in (16, 24): TRACE[_k] = TRACE[_k] + np.array([-U2[1], U2[0]]) * 3.5
VAGUE = (0,  0, 0, 1, 0, 1, 1, 5, 5,  1, 0, 5, 5, 1, 0, 5, 5,  2, 1, 1, 5, 4, 0, 5, 5,  0, 0, 0, 0)
def pate(i, j): return (j - 4 * i) % NC
# (pate, quart) -> hauteur imposee : les tours qui portent les portiques, la place dans le coin interieur du tournant
FIXE = {(pate(-1, -COIN), 1): 0}
for _i, _j, _q in ((-1, -9, (1, 3)), (0, -9, (0, 2)), (-5, -13, (2, 3)), (-5, -12, (0, 1)), (-13, -13, (2, 3)), (-13, -12, (0, 1))):
    for _k in _q: FIXE.setdefault((pate(_i, _j), _k), 80)


def route():
    r = [(int(math.floor(q[0])) % N, int(math.floor(q[1])) % N) for q in TRACE]; ecart = lambda a, b: ((b[0] - a[0] + 128) % N - 128, (b[1] - a[1] + 128) % N - 128)
    caps = [round(math.atan2(d[0], -d[1]) * 128 / math.pi) & 255 for d in (ecart(a, b) for a, b in zip(r, r[1:] + [r[TOUR]]))]
    return r, caps


V = dict(SKY=[(0, (0, 1, 3)), (7, (0, 1, 3)), (8, (1, 1, 5)), (20, (2, 1, 6)), (32, (3, 2, 7)), (38, (6, 3, 8)), (45, (10, 5, 8)), (52, (14, 7, 7)), (61, (15, 11, 7))],
         SEA=[(62, (13, 9, 9)), (66, (8, 5, 9)), (71, (3, 2, 6)), (78, (0, 1, 4)), (100, (0, 1, 3)), (120, (0, 1, 3))],
         MID=[(32, (3, 2, 7)), (37, (8, 4, 6)), (42, (12, 7, 5)), (62, (12, 7, 4)), (120, (9, 5, 3))],
         DARK=[(32, (3, 2, 7)), (38, (11, 6, 7)), (45, (15, 13, 8)), (120, (15, 13, 7))])      # atelier/vesper/vesper_couleurs.py


def loin():
    from PIL import Image
    return [np.array(Image.open(D / f'art/vesper_{n}.png')).astype(np.uint8) for n in ('avec', 'sans')]


MEMOIRE = (101, 212); MEM_ETAPES = (4, 6)      # la lettre : rue de traverse a droite, au 5e croisement de l'avenue montante
BOSS_PV = (9, 13, 14)                       # chacun des deux Reflecteurs


def ouvre(m, n=3):
    """Ne garde que ce qui contient un carre plein de n x n : les pointes d'ombre d'un ou deux texels clignotaient en vol."""
    r = lambda a, u, v: np.roll(np.roll(a, u, 0), v, 1); c = [(u, v) for u in range(n) for v in range(n)]
    p = np.all([r(m, -u, -v) for u, v in c], 0); return np.any([r(p, u, v) for u, v in c], 0)


def monde(hq=None, r=None, caps=None):
    if hq is None: hq = json.loads((D / 'art/vesper_ville.json').read_text())
    if r is None: r, caps = route()
    hm = relief(hq); s = np.array([0, 0xFF, 0xAA, 0x55], np.uint8); L = loin()
    au_sol = ombre(hm) & (BORD <= 0); large = ouvre(ombre(hm) | (BORD > 0)); fine = au_sol & ~large; au_sol &= large; rue = lambda t: np.where(fine & (t == 0xFF), 0xAA, np.where(au_sol & (t == 0xFF), 0, t)).astype(np.uint8)      # la rue a l'ombre : octet 0, transparent, on y voit la couleur de fond de la ligne (SEA)
    return dict(hm=hm, near=rue(s[teintes(hq, hm, 5)]), far=rue(s[teintes(hq, hm, 9)]), name='VESPER', WATERY=False, ROUTE=list(r), CAPS=list(caps), FP=L[0], FP0=L[1], HUD=(0x413, 0xB87), DUST=0xBDF, START=(*r[0], caps[0]),
                FOE=(0x013, 0x24E, 0xAEF), GLINT=(0, 0, 0), LIT=0x731, TOWN=0, HAZY=(0x836, 0xEE5, 0xEBE), **V)
