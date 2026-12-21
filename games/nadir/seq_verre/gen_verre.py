"""MER DE VERRE : donnees -> donnees/*.bin, src/assets.h, src/son.h, src/bandeau.h.
Sol de l'artiste (atelier/verre)  : 0 = ombre et fissures, 1 et 2 = facettes, 3 = plaque froide (fixe). Couleurs et objets de l'artiste. Monde : 4096 texels en 12.4 (u16) ; le sol s'y repete tous les 256."""
import re
import json, math, random, runpy, shutil, sys
from pathlib import Path
import numpy as np
sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent; A = D.parent / 'atelier'
sys.path[:0] = [str(D / 'tools'), str(A / 'musique/sortie'), str(A / 'verre')]
import rangees, son, sfx_verre, verre_fr as F  # noqa: E402
SOL = runpy.run_path(str(A / 'verre/sol.py'))
bgr = lambda c: c[2] << 8 | c[1] << 4 | c[0]
hexa = lambda v: (v >> 8, v >> 4 & 15, v & 15)
SET_A, SET_B, HOR = 352, 192, 88
NIV = 32                                            # niveaux de couleurs ; niveau de jeu = niveau / 2
BIAIS = 18                                          # direction des ombres dans le monde : 25,3 degres vers la droite du trajet (256 par tour)

# ---- LES OMBRES SONT PEINTES DANS LE SOL. Le sol se repete tous les 256 texels, les objets abritants aussi : la carte A porte une file de 4
# objets (troncon 2), la carte B deux objets isoles (troncons 1 et 3). Le trajet suit l'axe x du sol ; son cap varie peu (controle plus bas).
tore = lambda a: (np.asarray(a) + 128) % 256 - 128
PLAQ = [(int(a), int(b)) for a, b, _ in re.findall(r'\((\d+), (\d+), ([\d.]+)\)', re.search(r'PLAQUES = \[(.*)\]', (A / 'verre/sol.py').read_text(encoding='utf-8'))[1])]; assert len(PLAQ) == 5
R_PLAQ, D_PLAQ = 9, 24                              # rayon d'une plaque ; regle du projet : 24 texels au moins d'une plaque a un objet abritant
DX, DY = math.cos(BIAIS * math.pi / 128), math.sin(BIAIS * math.pi / 128)
loin_plaque = lambda x, y: min(math.hypot(tore(x - a), tore(y - b)) for a, b in PLAQ) - R_PLAQ


def ombre(X, Y, objs, w, lon, bord):
    """(dedans, lisere) aux points X, Y du monde : bande de demi-largeur w qui part du pied de l'objet"""
    tout = np.zeros(X.shape, bool); coeur = tout.copy()
    for ox, oy in objs:
        u, v = tore(X - ox), tore(Y - oy); a, b = u * DX + v * DY, np.abs(v * DX - u * DY)
        tout |= (a >= 0) & (a <= lon) & (b <= w); coeur |= (a >= 0) & (a <= lon - bord) & (b <= w - bord)
    return tout, tout & ~coeur


yy, xx = np.mgrid[0:256, 0:256].astype(float)
W_A, LON_A, W_B, LON_B, PAS_FILE = 8, 66, 11.5, 60, 28
ECART_B, COTE_A = 38, 22                            # ecart lateral entre les deux abris isoles ; la route passe a COTE_A texels du milieu de la file
disque = np.any([np.hypot(tore(xx + .5 - a), tore(yy + .5 - b)) < R_PLAQ + 1 for a, b in PLAQ], 0)


def cherche(forme, w, lon, vise=None):
    """le decalage de la forme dans le tore le plus loin des plaques, ombre comprise ; vise : ordonnee voulue pour le milieu des ombres"""
    best = None
    for oy in range(0, 256, 4):
        for ox in range(0, 256, 4):
            o = [((ox + a) % 256, (oy + b) % 256) for a, b in forme]; m = min(loin_plaque(*p) for p in o)
            q = m if vise is None else -abs(float(tore(oy + sum(b for _, b in forme) / len(forme) + lon * DY / 2 - vise)))
            if m >= D_PLAQ + .2 and (best is None or q > best[2]) and not (ombre(xx + .5, yy + .5, o, w, lon, 1)[0] & disque).any(): best = (m, o, q)
    assert best, 'aucune place pour les ombres'
    return best


mA, OA, _ = cherche([(k * PAS_FILE, 0) for k in range(4)], W_A, LON_A)
mB, OB, _ = max((cherche([(0, 0), (e, d)], W_B, LON_B, OA[0][1] + LON_A * DY / 2) for e in (120, 128, 136) for d in (-ECART_B, ECART_B)), key=lambda t: t[2])
print('ombres peintes : file A', OA, 'isoles B', OB, '; pied le plus proche d une plaque', round(min(mA, mB), 1), 'texels')
FOND = np.zeros((64, 256), np.uint8)                # 8x2 : 64 x 64 texels de 4 texels du monde, deux fois de suite ; A a gauche, B a droite
NATURE = bytearray()                                # 1 bit par texel et par carte : a l'abri = peint (ombre et son lisere)
for c, o, w, lon in (('a', OA, W_A, LON_A), ('b', OB, W_B, LON_B)):
    for n, k, loin in (('tex', 5, 0), ('tex4f', 0x55, 1)):
        t = np.frombuffer((A / f'verre/sol_{n}.bin').read_bytes(), np.uint8).reshape(256, 256).copy(); assert set(np.unique(t)) <= {k * i for i in range(4)}, n
        tout, bord = ombre(*((xx * 2 - 127, yy * 2 - 127) if loin else (xx + .5, yy + .5)), o, w, lon, 2 if loin else 1)
        t[tout] = 0; t[bord] = 0 if loin else 3 * k;      # lisere cyan de pres seulement : au loin il scintille
        (D / f'donnees/{"loin" if loin else "pres"}_{c}.bin').write_bytes(t.tobytes())
        if loin:
            t = np.frombuffer((A / 'verre/sol_tex8.bin').read_bytes(), np.uint8).reshape(256, 256); assert (t[:128, :128] == t[128:, 128:]).all()
            t = np.where(tout, 0, t // k)[:128, :128].reshape(64, 2, 64, 2).transpose(0, 2, 1, 3).reshape(64, 64, 4)
            q = np.array([[max(range(4), key=lambda c: ((v == c).sum(), c != 0, -c)) for v in l] for l in t]); FOND[:, 128 * (c == 'b'):128 * (c == 'b') + 128] = np.tile(q, (1, 2)) * k
        if not loin: NATURE += np.packbits(tout, axis=1, bitorder='little').tobytes(); ABRI = globals().get('ABRI', []) + [tout]

(D / 'donnees/fond.bin').write_bytes(FOND.tobytes())
rb = rangees.octets(); assert len(rb) == 65536      # rangees 0 a 3 : echelle 1/4 au lieu de 1/2
for h in range(256):
    for j in range(4):
        o = (h * 32 + j) * 8; rb[o:o + 8] = b''.join((round((v - 65536 if v > 32767 else v) / 2) & 0xFFFF).to_bytes(2, 'little') for v in (int.from_bytes(rb[o + k:o + k + 2], 'little') for k in (0, 2, 4, 6)))
(D / 'donnees/rows.bin').write_bytes(rb)

# ---- couleurs par ligne : entree e = ligne e - 1
LIGNE_V = 141                                       # ligne du sol sous le vaisseau
NIV_CHAUD = next(n for n in range(NIV) if (lambda c: c[0] >= c[2])(SOL['lignes'](LIGNE_V, n / (NIV - 1))[1]))      # la facette y devient chaude


NUIT = (1, 2, 6)
C0, C1 = bytearray(352), bytearray()                # CIEL0 : 64 lignes utiles par niveau ; le DMA lit 88 entrees de plus avant (niveau d'avant, invisible)
for n in range(NIV + 24):                           # puis le PASSAGE FROID du relais : 8 ciels (niveau / 4) x 3 forces, sol bleu nuit uni, horizon cyan ; on change de carte dessous
    k = (n - NIV) % 3; a = (n if n < NIV else (n - NIV) // 3 * 4 + 1.5) / (NIV - 1)
    for e in range(152):
        y = max(0, e - 1); s = SOL['lignes'](max(y, HOR), a)
        if n >= NIV: s = [tuple(round(v + (g - v) * (.5, .8, 1)[k]) for v, g in zip(c, NUIT)) for c in s] if k == 0 or y > HOR + 1 else [SOL['FROID']] * 3
        if e >= 88: C0 += bgr(s[1]).to_bytes(2, 'little') + bgr(s[2]).to_bytes(2, 'little')
        C1 += bgr(SOL['ciel'](y, a) if y < HOR else s[0]).to_bytes(2, 'little')

# ---- trajet : 1 point tous les 4 texels, trois troncons
PAS = 4
LONG = [3000, 3400, 3700]
bornes = [0, LONG[0] // PAS, sum(LONG[:2]) // PAS, sum(LONG) // PAS]
N = bornes[3]


YA, YB = OA[0][1] + LON_A * DY / 2 + COTE_A, OB[0][1] + float(tore(OB[1][1] - OB[0][1])) / 2 + LON_B * DY / 2
if YB - YA > 128: YB -= 256
elif YA - YB > 128: YB += 256
S1, S2 = LONG[0], sum(LONG[:2])


def route(x):
    """ordonnee du trajet : suit la rangee d'ombres de la carte, en ondulant"""
    return np.interp(x, [0, S1 - 250, S1 + 250, S2 - 250, S2 + 250, 99999], [YB, YB, YA, YA, YB, YB]) + np.interp(x, [0, 400, S1 - 250, S1 + 250, S2, S2 + 300, 99999], [0, -14, -14, 14, 11, 7, 7]) * math.sin(x / 97)


P, H, x = [], [], 0.0
for i in range(N + 60):
    h = math.atan2(route(x + 2) - route(x - 2), 4); P.append((x % 4096, route(x) % 4096)); H.append(round(h * 128 / math.pi) & 255); x += PAS * math.cos(h)
rel = [BIAIS - ((h + 128) % 256 - 128) for h in H]; assert min(rel) >= 8 and max(rel) <= 32, (min(rel), max(rel))      # 11 a 45 degres : l'ombre reste du meme cote
print('ombre vue du trajet :', round(min(rel) * 180 / 128), 'a', round(max(rel) * 180 / 128), 'degres')

# ---- objets : 0 mat (n'abrite pas, aucune ombre), 1 conteneur, 2 epave, 3 lame. Ranges le long du trajet ; X, Y au sol
OBJ = []
XT = np.unwrap([p[0] for p in P], period=4096); YT = np.array([route(v) for v in XT])


def pose(X, Y, typ):
    i = int(np.argmin(np.abs(XT[:N] - X))); OBJ.append((i, round(X * 16) & 0xFFFF, round(Y * 16) & 0xFFFF, typ, 0, Y - YT[i]))


for t, (s0, s1) in enumerate(((0, S1), (S1, S2), (S2, sum(LONG)))):
    x0, x1 = XT[s0 // PAS], XT[s1 // PAS]
    for n in range(int(x0) // 256 - 1, int(x1) // 256 + 2):
        for j, (ox, oy) in enumerate(OA if t == 1 else OB):
            X = n * 256 + ox; y = float(np.interp(X, XT, YT)); Y = oy + round((y - oy) / 256) * 256
            if max(x0, 100) <= X < x1: pose(X, Y, 3 if t == 2 else 1 + (n + j) % 2)
for k, X in enumerate(range(170, int(XT[S2 // PAS]), 150)): pose(X, float(np.interp(X, XT, YT)) + (-44, 44)[k & 1], 0)
# MIROIRS du troncon 3 : un rayon au sol, 2 segments de 16 texels, barre l'entree de l'abri suivant ; un periode sur deux, une fois avant chaque abri
RAYONS, RAY_XY = [], []
for m, n in enumerate(range(int(XT[S2 // PAS]) // 256 + 2, int(XT[N - 1]) // 256, 2)):
    ox, oy = OB[m & 1]; X = n * 256 + ox - 9; y = float(np.interp(X, XT, YT)); Y = oy + LON_B * DY / 2 + round((y - oy) / 256) * 256; q = 1 if Y > y else -1
    pose(X, Y + q * 23, 4); pose(X, Y - 8, 5); pose(X, Y + 8, 5); RAYONS.append(OBJ[-1][0]); RAY_XY.append((X % 4096, Y % 256))
OBJ.sort(key=lambda o: (o[0], o[3]))
print('objets', [sum(o[3] == t for o in OBJ) for t in range(6)], 'rayons', len(RAYONS), 'ecart au trajet', round(min(o[5] for o in OBJ if o[3])), round(max(o[5] for o in OBJ if o[3])), 'points', N, 'texels', N * PAS)
u16b = lambda v: b''.join((int(a) & 0xFFFF).to_bytes(2, 'little') for a in v)
Z = bytearray()
off = {}
for nom, b in (('CIEL0', bytes(C0)), ('CIEL1', bytes(C1)), ('PX', u16b(round(p[0] * 16) for p in P)), ('PY', u16b(round(p[1] * 16) for p in P)),
               ('PA', bytes(H)), ('ABRI', bytes(NATURE)), ('OBJ', b''.join(u16b(o[:3]) + bytes((o[3], 0)) for o in OBJ + [(60000, OBJ[-1][1] + 32768, OBJ[-1][2], 0)] * 8))):
    if len(Z) & 1: Z.append(0)
    off[nom] = len(Z); Z += b
assert len(Z) <= 65536
(D / 'donnees/monde.bin').write_bytes(Z)

# ---- sprites de l'artiste (atelier/verre/verre_fr.py)
nb_ = lambda t: [int(v, 0) for v in re.findall(r'0x[0-9A-F]+|\d+', t)]
VT = list(F.TUILES) + [0, 0, 0, 0, 0, 0, 0x5050, 0] + [0, 0, 0, 0, 0, 0x5555, 0xAAAA, 0x5555] + [0, 0, 0, 0, 0x5555, 0xAAAA, 0xAAAA, 0x5555] + [0x5555] * 8      # rayon annonce, rayon loin, rayon pres ; derniere : plaque unie du bandeau
NB, TILE0 = 6, 1 + 24
FR = [[(TILE0 - 1 + t, dx, dy) for t, dx, dy in f] for f in F.FR]      # [type * 6 + taille] : (tuile et miroirs, dx, dy) depuis l'ancre (centre, sol)
OPAL = list(F.OPAL)


# ---- police du mot PAUSE (petit jeu de lettres)
ns = {}
exec((D / 'tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
LET = 'PAUSEBQITR'
def chaine(c):
    out = []; px = py = 0
    for i, (t, dx, dy) in enumerate(c):
        out += [t & 255, 0x18 | (t >> 8) | (6 if i else 0), (dx - px) & 255, (dy - py) & 255]; px, py = dx, dy
    return out + [0, 6, 0, 0] * (NB - len(c))


# 4 miroir (argent ; or des l'annonce et pendant le tir), 5 rayon annonce, 6 rayon tire : 16 texels de large, donc 48 a 8 points
T_RAY = TILE0 + len(VT) // 8 - 4
for tir in (0, 1):
    for k, nb in enumerate((6, 5, 4, 3, 2, 2)): FR.append([(T_RAY + (0 if not tir else 2 if k < 2 else 1), i * 8 - nb * 4, -8) for i in range(nb)])
FR += [[]] * 6                                      # 7 : rayon au repos, rien
NAVIRE = []
for mir in (0, 1):
    for f in range(4):
        c = chaine([(1 + f * 6 + k, (16 - k % 3 * 8) if mir else k % 3 * 8, k // 3 * 8) for k in range(6)])
        if mir: c[1::4] = [v | 0x80 for v in c[1::4]]
        NAVIRE += c
OPAL += list(F.MIROIR_ARGENT) + [0, 0x29F, 0x5DF, 0xFFF, 0, 0x16F, 0xCFF, 0xFFF]
HZ = (A / 'verre/verre_horizon.h').read_text(encoding='ascii'); HZ0 = TILE0 + len(VT) // 8; NHZ = int(re.search(r'VH_NT (\d+)', HZ)[1])
FONT0 = SET_B - 13 - len(LET); BD0 = SET_B - 13
assert HZ0 + NHZ <= FONT0, 'trop de tuiles'
font = [sum((1 if b == '1' else 0) << (15 - 2 * x) for x, b in enumerate(r.ljust(8, '0'))) for ch in LET for r in ns['GLYPHS'][ch] + ['00000']]
arr = lambda n, v, t='u16': f'static const {t} __far {n}[{len(v)}] = {{\n' + ',\n'.join(','.join(map(str, v[i:i + 24])) for i in range(0, len(v), 24)) + '\n};'
MONDE = 0x2B0000
MOT = lambda m: [FONT0 + LET.index(c) if c != ' ' else 0 for c in m]
out = ['/* Genere par gen_verre.py - ne pas editer. */', f'#define SET_A {SET_A}', f'#define SET_B {SET_B}', f'#define NPT ((u16){N})', f'#define NIV ((u16){NIV})', f'#define PT_1 ((u16){bornes[1]})', f'#define PT_2 ((u16){bornes[2]})',
       f'#define NOBJ ((u16){len(OBJ)})', f'#define NTILES {len(VT) // 8}', f'#define TILE0 {TILE0}', f'#define HZ0 {HZ0}', f'#define FONT0 {FONT0}', f'#define BD0 {BD0}', f'#define NB ((u16){NB})', '#define MIP_MJ 16',
       '#define FOND_ADDR 0x250000UL                      /* + 0xC000, force par le code */', '#define PRES_ADDR 0x260000UL                      /* cartes A, B */', '#define LOIN_ADDR 0x280000UL', '#define ROWS_ADDR 0x2A0000UL', f'#define FROID 0x{bgr(SOL["FROID"]):03X}', f'#define NUIT 0x{bgr(NUIT):03X}']
out += [f'#define {k}_ADDR 0x{MONDE + v:06X}UL' for k, v in off.items()]
out += [arr('TILES', VT), arr('FONT', font), arr('TZ', [v for i in range(608) for z in [4 * i + 2] for v in (min(80 * 65536 // z, 32767), min(88 + 30720 // z, 255) | [z >= k for k in (600, 800, 1066, 1466, 2112)].count(True) << 8)]), arr('SIN', [round(256 * math.sin(2 * math.pi * i / 256)) & 0xFFFF for i in range(256)]),
        arr('FRAMES', [v for f in FR for v in chaine(f)], 'u8'), arr('M_PAUSE', MOT('PAUSE')), arr('M_QUIT', MOT('B QUITTER'[:9])),
        arr('NAVIRE', NAVIRE, 'u8'), arr('OPAL', OPAL), arr('MIR_PAL', list(F.MIROIR_ARGENT) + list(F.MIROIR_OR)), arr('RAYONS', RAYONS + [65535]), f'#define NIV_CHAUD ((u16){NIV_CHAUD})']
(D / 'src/assets.h').write_text('\n'.join(out) + '\n', encoding='ascii')
SFX = sfx_verre.SFX
son.ecrit_h(D / 'src/son.h', {}, SFX)
t = (A / 'musique/sortie/nadir_musique.h').read_text(encoding='ascii'); i = t.index('static const u8 __far SONG_VERRE['); j = t.index('#define MUS_VERRE')
q = D / 'src/son.h'; q.write_text(q.read_text(encoding='ascii') + t[i:j], encoding='ascii')
shutil.copyfile(A / 'bandeau/bandeau.h', D / 'src/bandeau.h'); shutil.copyfile(A / 'vol/martinet.h', D / 'src/martinet.h')
shutil.copyfile(A / 'verre/martinet_plie.h', D / 'src/martinet_plie.h'); shutil.copyfile(A / 'verre/verre_horizon.h', D / 'src/verre_horizon.h')
print('tuiles', HZ0 + NHZ, '<=', FONT0, '; lumiere rase au niveau', NIV_CHAUD, 'sur', NIV, '; monde.bin', len(Z), 'octets')
