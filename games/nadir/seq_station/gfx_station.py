"""STATION VESTA - graphismes PROVISOIRES + salle + tables de lumiere -> src/assets.h, build/station.json.
Les dessins definitifs viendront de l'artiste (atelier/) ; le decoupage (tailles, plans, palettes) est
celui qu'on lui demande.
  plan 2 = sol + murs + accessoires (16x16) ; plan 1 = rebords au premier plan + bandeau (rangees 28-29)
  sprites entre les deux plans (le rebord et le bandeau passent devant).
Trois jeux de couleurs du decor : NUIT (lampe), OEIL (un Veilleur vous tient), ALLUME (interrupteur)."""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from salles import DECO, PANNEAU, SALLES  # noqa: E402
sys.dont_write_bytecode = True               # l'atelier est en lecture seule
sys.path.insert(0, str(HERE.parent / 'atelier/station'))
import decor_station as DEC  # noqa: E402
import sprites_station as SPS  # noqa: E402
RW = 16
SALLE, RH = SALLES[0][1], 13                 # salle en cours de dessin
HUD_H = 8                    # bandeau commun, lignes 0..7
HUD_LINE = 143               # lignes de la vue decrites par la table (la 144e repete la precedente)


def bgr(c):
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


HUDPAL = {12: [0xDEF, 0x012, 0x37A],   # texte
          13: [0xFB3, 0x012, 0x246],   # jauge (la couleur 1 change avec le niveau)
          14: [0x6EF, 0x012, 0x27A],   # icones froides
          15: [0x346, 0x012, 0x124]}   # icones eteintes


class Tuiles:
    def __init__(self, base):
        self.base, self.motifs, self.index = base, [], {}

    def ajoute(self, ix):
        t = tuple(tuple(r) for r in ix)
        if not any(any(r) for r in t):
            return 0, 0
        for f, v in ((0, t), (1, tuple(r[::-1] for r in t)), (2, t[::-1]), (3, tuple(r[::-1] for r in t[::-1]))):
            if v in self.index:
                return self.index[v], f
        n = self.base + len(self.motifs)
        self.motifs.append(t)
        self.index[t] = n
        return n, 0


def flip(f):
    return (0x8000 if f & 1 else 0) | (0x4000 if f & 2 else 0)


MUR = set('#DOLd')


def at(x, y):
    if not (0 <= x < RW and 0 <= y < RH):
        return '#'
    return SALLE[y][x]


def mur(x, y):
    return at(x, y) in MUR


def dessine_sol(x, y):
    return DEC.sol(x, y, mur(x, y - 1)), 0


def dessine_mur(x, y):
    if not mur(x, y + 1):
        return DEC.mur_face(x), 2
    return DEC.mur_dessus(not mur(x - 1, y), not mur(x + 1, y), not mur(x, y - 1), x, y), 1


dessine_caisse = lambda x, y: (DEC.caisse(x), 4)
porte, support, inter = DEC.porte, DEC.support, DEC.interrupteur


def panneau(k, x):
    """panneau de l'artiste : 0 creve, 1 allume"""
    return DEC.panneau(k)


# ------------------------------------------------------------------ lampe : 64 angles, halo + cone
GLOW, GLOW_OFF, TAN, NOSE = 20, 12, 0.42, 4
LONGS = (30, 42, 54, 66, 78, 88)               # longueurs du cone : il s'arrete au premier mur de son axe


def lampe(k, long):
    """lignes (lo, hi) de halo U cone, angle k (0 = droite, sens horaire a l'ecran)"""
    import numpy as np
    a = k * 2 * math.pi / 64
    v = np.arange(-long, long + 1)
    dx, dy = np.meshgrid(v, v)
    d2 = dx * dx + dy * dy
    u, w = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
    m = (d2 <= (GLOW + .5) ** 2) | ((d2 <= (long + .5) ** 2) & (u > NOSE) & (abs(w) <= (u - NOSE) * TAN + 3))
    ys = np.where(m.any(1))[0]
    assert len(ys) == ys[-1] - ys[0] + 1
    return int(ys[0]) - long, [(int(np.where(m[y])[0][0]) - long, int(np.where(m[y])[0][-1]) - long + 1) for y in ys]


def disque(r):
    return [math.floor(math.sqrt((r + .5) ** 2 - d * d)) for d in range(r + 1)]


def main():
    global SALLE, RH
    T = Tuiles(1)

    def meta(g):
        e = []
        for ty in range(2):
            for tx in range(2):
                e.append(T.ajoute([[g[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)]))
        return e
    mots = lambda g, p: [(n | (p << 9) | flip(f)) for n, f in meta(g)]
    rebord, rf = T.ajoute(DEC.REBORD)
    mt, mt_ix, sd, st0, shaut, spos, sgenre, js, svei = [], {}, [], [], [], [], [], [], []
    for nom_s, SALLE, genre in SALLES:
        RH = len(SALLE)
        assert all(len(r) == RW for r in SALLE), nom_s
        pos, col, cases = {}, [0] * (RW * RH), []
        rails = {}                                         # rail trace au sol, sur toute la course d'une patrouille
        for y in range(RH):
            for x in range(RW):
                if SALLE[y][x] in 'PQ' and genre == 0:
                    ax, ay = (1, 0) if SALLE[y][x] == 'P' else (0, 1)
                    for sg in (1, -1):
                        k = 0
                        while SALLE[y + ay * k * sg][x + ax * k * sg] not in '#cDOLd':
                            rails[(x + ax * k * sg, y + ay * k * sg)] = ax; k += 1
        for y in range(RH):
            for x in range(RW):
                c = SALLE[y][x]
                m = {'#': lambda: mots(*dessine_mur(x, y)), 'D': lambda: mots(porte(0), 3), 'O': lambda: mots(support(0), 3),
                     'L': lambda: mots(inter(0), 3), 'c': lambda: mots(*dessine_caisse(x, y)), 'd': lambda: mots(porte(0), 3),
                     }.get(c, lambda: mots(*dessine_sol(x, y)))()
                for gx, gy, k in DECO[nom_s][0]:
                    if (gx, gy) == (x, y):
                        assert c in '.M', (nom_s, 'givre', x, y); m = mots(DEC.givre(k), 5)
                for gx, gy, nom_p in DECO[nom_s][1]:
                    if gy == y and x - gx in (0, 1):
                        assert c == '#' and not mur(x, y + 1), (nom_s, nom_p, x, y)
                        m = mots([r[16 * (x - gx):16 * (x - gx) + 16] for r in DEC.PIECES[nom_p]], 3 if nom_p == 'CASIERS' else 2)
                if (x, y) == PANNEAU.get(nom_s):
                    assert c == '#' and not mur(x, y + 1); m = mots(panneau(0, x), 3)
                if (x, y) in rails:
                    gr = DEC.sol(x, y, mur(x, y - 1))
                    for i in range(16):
                        for q in (5, 10):
                            if rails[(x, y)]: gr[q][i] = 3; gr[q + 1][i] = 1
                            else: gr[i][q] = 3; gr[i][q + 1] = 1
                    m = mots(gr, 0)
                solide = c in '#DOLcd'
                col[y * RW + x] = int(solide)
                if c not in '#.cd':
                    pos[c] = (x, y)
                lev = int(not solide and mur(x, y + 1) and genre != 1)     # rebord du mur du dessous (plan 1)
                k = tuple(m) + (solide * 0x80 | lev | (2 if c == 'd' else 0),)
                if k not in mt_ix:
                    mt_ix[k] = len(mt); mt.append(k)
                cases.append(mt_ix[k])
        vu, pile = {pos['S']}, [pos['S']]                              # tout le sol relie (portes 'd' comprises)
        while pile:
            x, y = pile.pop()
            for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (not col[v[1] * RW + v[0]] or SALLE[v[1]][v[0]] == 'd') and v not in vu:
                    vu.add(v); pile.append(v)
        assert len(vu) == col.count(0) + sum(r.count('d') for r in SALLE), nom_s + ' : salle non connexe'
        st0.append(len(sd)); sd += cases; shaut.append(RH); sgenre.append(genre)
        for c in 'SFVDOLXM':
            spos += pos.get(c, (0, 0)) if c in pos else (255, 255)
        ve = [(x, y, 'VPQT'.index(SALLE[y][x])) for c in 'VPQT' for y in range(RH) for x in range(RW) if SALLE[y][x] == c]
        assert len(ve) <= 3
        rail = set()                                       # un Veilleur en poste (ou sur son rail) ne doit jamais boucher la salle
        for x, y, ty in ve:
            if ty in (1, 2):
                for sg in (1, -1):
                    k = 0
                    while SALLE[y + (k * sg if ty == 2 else 0)][x + (k * sg if ty == 1 else 0)] not in '#cDOLd':
                        rail.add((x + (k * sg if ty == 1 else 0), y + (k * sg if ty == 2 else 0))); k += 1
        for bouche in [{(x, y)} for x, y, ty in ve] + [{c} for c in rail]:
            vu2, pile = {pos['S']}, [pos['S']]
            while pile:
                x, y = pile.pop()
                for v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if not col[v[1] * RW + v[0]] and v not in vu2 and v not in bouche:
                        vu2.add(v); pile.append(v)
            assert len(vu2) + len(bouche) >= col.count(0), (nom_s, 'Veilleur qui bouche la salle', bouche)
        for v in ve + [(0, 0, 255)] * (3 - len(ve)):
            svei += v
        js.append({'nom': nom_s, 'salle': SALLE, 'pos': pos, 'genre': genre})
    assert len(mt) <= 256
    etats = {'PORTE': sum((mots(porte(k), 3) for k in range(3)), []),
             'SUPPORT': sum((mots(support(k), 3) for k in range(2)), []),
             'PANNEAU': sum((mots(panneau(k, PANNEAU['SAS'][0]), 3) for k in range(2)), []),
             'INTER': sum((mots(inter(k), 3) for k in range(2)), [])}
    # ---- sprites
    spal = [list(d.values()) for d in (SPS.NOUR_A, SPS.NOUR_B, SPS.VEIL_DORT, SPS.VEIL_B, SPS.FUS_A, SPS.LUM, SPS.VEIL_EVEIL)]

    def sprite(fr, layers):
        n = len(fr) // 8
        out = []
        assert all(len(r) == len(fr) for r in fr), fr
        for keys, p in layers:
            ks = list(keys)
            for ty in range(n):
                for tx in range(n):
                    ix = [[ks.index(fr[ty * 8 + y][tx * 8 + x]) + 1 if fr[ty * 8 + y][tx * 8 + x] in ks else 0
                           for x in range(8)] for y in range(8)]
                    t, f = T.ajoute(ix)
                    if t:
                        out.append((tx * 8, ty * 8, (0x80 if f & 1 else 0) | (0x40 if f & 2 else 0) | 0x10 | (t >> 8), t & 255, p))
        return out
    F, noms = [], []
    for nom, fr, ly in ([(f'N{d}{k}', SPS.NOUR[dd][k], [(SPS.NOUR_B, 1), (SPS.NOUR_A, 0)]) for d, dd in enumerate(('bas', 'haut', 'cote')) for k in range(4)] +
                        [('CORPS', SPS.VEIL, [(SPS.VEIL_DORT, 2)]), ('CORPS_E', SPS.VEIL, [(SPS.VEIL_EVEIL, 6)]),
                         ('O_FERME', SPS.OEIL_FERME, [(SPS.VEIL_B, 3)]), ('O_MI', SPS.OEIL_MI, [(SPS.VEIL_B, 3)]),
                         ('O_OUVERT', SPS.OEIL_OUVERT, [(SPS.VEIL_B, 3)]), ('O_BRAQUE', SPS.OEIL_BRAQUE, [(SPS.VEIL_B, 3)]),
                         ('FUS', SPS.FUSIBLE, [(SPS.FUS_A, 4)]), ('DOT', SPS.GOUTTE, [(SPS.LUM, 5)]), ('LUEUR', SPS.g('........ ...C.... ..CCC... .CCcCC.. ..CCC... ...C.... ........ ........'), [(SPS.FUS_A, 4)]), *[(f'ETIN{k}', e, [(SPS.LUM, 5)]) for k, e in enumerate(SPS.ETINCELLES)], ('BORD', [('.' * (r // 2) + 'WWO').ljust(8, '.')[:8] for r in range(8)], [(SPS.LUM, 5)]), ('EXCL', SPS.EXCL, [(SPS.LUM, 5)]),
                         ('BULLE', SPS.BULLE_A, [(SPS.FUS_A, 4)]), ('MANQUE', SPS.BULLE_MANQUE, [(SPS.FUS_A, 4)])]):
        assert set(''.join(fr)) <= set('.').union(*(l[0] for l in ly)), (nom, set(''.join(fr)))
        noms.append(nom); F.append(sprite(fr, ly))
    # ---- bandeau
    def plein(rows):
        return [[{'1': 1, '2': 2, '3': 3, '.': 2}[c] for c in r] for r in rows]
    barre = []
    for k in range(9):
        g = [[2] * 8] + [[3] * 8] + [[1] * k + [2] * (8 - k) for _ in range(4)] + [[3] * 8] + [[2] * 8]
        barre.append(T.ajoute(g))
    icn = {k: T.ajoute([['#co'.index(c) + 1 for c in r] for r in v]) for k, v in SPS.BD.items()}
    icn['PLAQUE'] = T.ajoute([[1] * 8] * 8)
    vide = T.ajoute([[2] * 8] * 8)[0]
    font_base = T.base + len(T.motifs)
    ns = {}
    exec((HERE / 'tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G = ns['GLYPHS']
    G["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G['/'] = ['00001', '00010', '00010', '00100', '01000', '01000', '10000']
    font = []
    for code in range(32, 96):
        for r in G.get(chr(code), ['00000'] * 7) + ['00000']:
            font.append(sum((1 if b == '1' else 2) << (14 - 2 * x) for x, b in enumerate(r.ljust(8, '0'))))
    total = font_base + 64 + 13                    # + bandeau de l'artiste
    assert total <= 512, total
    tiles = [sum(t[y][x] << (14 - 2 * x) for x in range(8)) for t in T.motifs for y in range(8)]

    def arr(nom, v, typ='u16'):
        v = [int(a) for a in v]
        return f'static const {typ} __far {nom}[{len(v)}] = {{\n' + ',\n'.join(
            ','.join(map(str, v[i:i + 24])) for i in range(0, len(v), 24)) + '\n};'
    out = ['/* Genere par gfx_station.py - ne pas editer. Constantes typees : cc900 calcule les petites sur 8 bits. */', f'#define NTILES {len(T.motifs)}',
           f'#define FONT_BASE ((u16){font_base})', f'#define BD_BASE ((u16){font_base + 64})', f'#define RW ((u16){RW})', f'#define NSALLES ((u16){len(SALLES)})', f'#define T_REBORD {rebord | flip(rf)}', f'#define HUD_LINE ((s16){HUD_LINE})', f'#define HUD_H ((u16){HUD_H})',
           f'#define T_BARRE {barre[0][0]}', f'#define T_VIDE {vide}', f'#define GLOW ((s16){GLOW})', f'#define GLOW_OFF ((s16){GLOW_OFF})']
    assert [b[0] for b in barre] == list(range(barre[0][0], barre[0][0] + 9)) and not any(b[1] for b in barre)
    for k, (n, f) in icn.items():
        out.append(f'#define T_{k} {n | flip(f)}')
    for i, nom in enumerate(('DEP', 'FUS', 'VEI', 'POR', 'SUP', 'INT', 'SOR', 'MEM')):
        out += [f'#define P_{nom}_X ((s16)pos[{2 * i}])', f'#define P_{nom}_Y ((s16)pos[{2 * i + 1}])']
    for i, n in enumerate(noms):
        out.append(f'#define F_{n} {i}')
    out += [arr('TILES', tiles), arr('FONT', font), arr('MT', [v for k in mt for v in k[:4]]), arr('MT_F', [k[4] for k in mt], 'u8'),
            arr('S_CASES', sd, 'u8'), arr('S_ST', st0), arr('S_H', shaut, 'u8'), arr('S_GENRE', sgenre, 'u8'), arr('S_POS', spos, 'u8'), arr('S_VEI', svei, 'u8')]
    out += [arr('E_' + k, v) for k, v in etats.items()]
    for nom, cle in (('NUIT', 'NUIT'), ('OEIL', 'OEIL'), ('LUM', 'ALLUME')):
        p2 = [bgr(c) for p in DEC.PAL[cle] for c in (0,) + tuple(p)]
        out.append(arr('DP_' + nom, p2 + [bgr(c) for c in (0,) + tuple(DEC.PAL1[cle])]))
    # l'aube, une couleur par ligne : corail pres du front (haut du couloir), or, blanc au coeur ; 8 phases d'ondulation (chaleur)
    OFF, N, PH = 200, 420, 8
    CLE = [(-200, 0xF75), (0, 0xF75), (14, 0xF93), (30, 0xFB3), (52, 0xFD5), (84, 0xFE9), (120, 0xFFD), (220, 0xFFE)]

    def aube(t):
        for (a, ca), (b, cb) in zip(CLE, CLE[1:]):
            if t <= b:
                k = (t - a) / (b - a)
                return [((ca >> s) & 15) * (1 - k) + ((cb >> s) & 15) * k for s in (8, 4, 0)]
        return [15, 15, 14]
    tb = []
    for ph in range(PH):
        for i in range(N):
            u = i - OFF
            t = u + 5 * math.sin(2 * math.pi * (u / 23 - ph / PH)) * min(1, max(0, (u + 4) / 16))
            c = [min(15, max(0, int(v + (0.25 if (u & 1) else 0.75)))) for v in aube(t)]      # trame d'une ligne sur deux
            tb.append(bgr(c[0] << 8 | c[1] << 4 | c[2]))
    assert bgr(0x002) not in tb
    out += [f'#define AUBE_OFF ((s16){OFF})', f'#define AUBE_N ((u16){N})', arr('AUBE', tb),
            arr('AUBE_NOIR', [0x200] * 160), arr('AUBE_FLASH', [bgr(0xF64)] * 160)]
    ks = [s[0] for s in SALLES].index('SAS')
    out += [f'#define S_LEURRE ((u16){ks})', f"#define PANN_X ((s16){PANNEAU['SAS'][0]})", f"#define PANN_Y ((s16){PANNEAU['SAS'][1]})"]
    out.append(f"#define NDP {len(DEC.PAL['NUIT']) * 4}")
    hp = []
    for p in range(12, 16):
        hp += [0] + [bgr(c) for c in HUDPAL[p]]
    out.append(arr('HUDPAL', hp))
    out.append(arr('SPAL', [bgr(c) for p in spal for c in [0] + p]))
    out.append(f'#define NSPAL {4 * len(spal)}')
    st, n, d = [], [], []
    for f in F:
        st.append(len(d)); n.append(len(f))
        for e in f:
            d += e
    out += [arr('SPR_ST', st), arr('SPR_N', n, 'u8'), arr('SPR_D', d, 'u8')]
    # ---- lumiere
    ly, ln, ls, ld = [], [], [], []
    for lg in LONGS:
        for k in list(range(0, 17)) + list(range(48, 64)):             # moitie droite ; la gauche est lue en miroir
            y0, rows = lampe(k, lg)
            ly.append(y0); ln.append(len(rows)); ls.append(len(ld))
            for a, b in rows:
                ld += [a & 255, b & 255]
    ix = [(k if k <= 16 else k - 31) if (k <= 16 or k >= 48) else (32 - k if 32 - k >= 0 else 32 - k + 64 - 31) for k in range(64)]
    out += [f'#define NLONG ((u16){len(LONGS)})', arr('LAMPE_IX', ix, 'u8'), arr('LONGS', LONGS, 'u8'),
            arr('LAMPE_Y', ly, 's8'), arr('LAMPE_N', ln, 'u8'), arr('LAMPE_ST', ls), arr('LAMPE_D', ld, 'u8'),
            arr('COS16', [round(64 * math.cos(k * 2 * math.pi / 64)) for k in range(80)], 's8')]
    for r in (9, GLOW_OFF, GLOW, 16):
        h = disque(r)
        out.append(arr(f'HALO_{r}', [v for d in range(-r, r + 1) for v in (-h[abs(d)] & 255, h[abs(d)] + 1)], 'u8'))
    p = HERE / 'src/assets.h'
    tmp = p.with_suffix('.tmp'); tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(p)
    j = HERE / 'build/station.json'
    tmp = j.with_suffix('.tmp'); tmp.write_text(json.dumps({'salles': js}), encoding='ascii'); tmp.replace(j)
    print(f'tuiles {len(T.motifs)} + police 64 + bandeau 13 = {total}/512 ; lampe {len(ld)} octets ; sprites par image',
          dict(zip(noms, n)))


if __name__ == '__main__':
    main()
