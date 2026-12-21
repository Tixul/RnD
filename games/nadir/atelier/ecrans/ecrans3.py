"""ECRANS du courrier, suite : RANGS (cinq timbres, cachet et meilleur temps) et CREDITS (papier a en-tete, texte libre).
    py -3.11 -B ecrans3.py -> ecrans3.h, attendu_RANGS/RANGS_VIDE/CREDITS*_x1.png, ecrans3_planche.png"""
import math, sys
from pathlib import Path
from PIL import Image
I = Path(__file__).resolve().parent; sys.path[:0] = [str(I)]
import ecrans as E, ecrans2 as E2, codeur, police
from ecrans import FOND, PAPIER, PLI, TRAIT, NOIR, CADRE, CLAIR, MOY, SOMB, CYAN
VIF = 0x7EE
BLOCS = [(1, 3), (7, 3), (13, 3), (4, 10), (10, 10)]             # colonne, rangee de chaque mission ; bloc de 6 x 6 cases
EX = [('S', '02:48'), ('B', '03:12'), ('A', '04:05'), ('C', '03:37'), ('D', '05:20')]


def rangs(joue):
    e = E.Ecran(); E.lettre(e); e.champ('TITRE', 1, 5, 9, 'MES RANGS', 'TITRE', True, False); e.champ('INVITE', 17, 5, 10, 'B : RETOUR', 'VALEUR', True, False)
    e.R(TRAIT, 16, 18, 128, 1)
    for m, (c, r) in enumerate(BLOCS):
        x, y = c * 8 + 4, r * 8
        if joue:
            (E.timbre if m < 2 else E2.timbre)(e, x, y, m + 1); cx, cy = (c + 4) * 8 + 3.5, (r + 3) * 8 + 3.5
            for j in range(-12, 13):
                for i in range(-12, 13):
                    a, b = int(cx + .5) + i, int(cy + .5) + j; d = math.hypot(a - cx, b - cy)
                    if d < 11.3: e.X(CYAN if 8.7 < d < 10.2 else NOIR, a, b)
        else:
            for k in range(0, 32, 4): [e.R(TRAIT, x + k + 1, v, 2, 1) for v in (y, y + 39)]
            for k in range(0, 40, 4): [e.R(TRAIT, v, y + k + 1, 1, 2) for v in (x, x + 31)]
        e.champ(f'RANG_{m + 1}', r + 3, c + 4, 1, EX[m][0] if joue else ' ', 'TITRE', False, False); e.champ(f'TEMPS_{m + 1}', r + 5, c, 5, EX[m][1] if joue else '     ', 'VALEUR', False, False)
    for r in range(19):                                          # 6 couleurs par case au plus : le bleu moyen rejoint le sombre
        for c in range(20):
            q = [(x, y) for y in range(r * 8, r * 8 + 8) for x in range(c * 8, c * 8 + 8)]
            if len({e.im.getpixel(z) for z in q} - {FOND}) > 6: [e.X(SOMB, *z) for z in q if e.im.getpixel(z) == MOY]
    return e


PAGES = [('CRÉDITS', ('UN JEU DE', 'TIXUL', '', 'MOTEUR', 'NGPCRAFT')), ('INSPIRATIONS', ('COMANCHE,', 'NOVALOGIC :', 'VOL EN RELIEF.', 'SNK : FENÊTRE', 'PAR LIGNE.')),
         ('INSPIRATIONS', ('THOR, SHADOW OF', 'DAWN : COULEURS,', 'SON, MODE 7.', '/MIC : SON PAR', 'DMA.'))]    # textes : doc/TEXTES_BRIEFING.md


def credits(p):
    e = E.Ecran(); E.lettre(e); x0, y0 = 116, 16; e.R(CADRE, x0, y0, 32, 40)
    for k in range(1, 32, 4): [e.X(PAPIER, x0 + k + a, y) for a in (0, 1) for y in (y0, y0 + 39)]
    for k in range(1, 40, 4): [e.X(PAPIER, x, y0 + k + a) for a in (0, 1) for x in (x0, x0 + 31)]
    e.R(NOIR, x0 + 3, y0 + 3, 26, 34)                            # le timbre du jeu : le soleil mange, et la nuit qui protege
    for a, b in ((6, 7), (25, 9), (8, 27), (22, 30)): e.X(CLAIR, x0 + a, y0 + b)
    e.d.ellipse((x0 + 7, y0 + 9, x0 + 24, y0 + 26), fill=CLAIR); e.d.ellipse((x0 + 8, y0 + 10, x0 + 23, y0 + 25), fill=VIF); e.d.ellipse((x0 + 10, y0 + 10, x0 + 25, y0 + 25), fill=NOIR); e.R(SOMB, x0 + 3, y0 + 33, 26, 4); e.P(SOMB, (x0 + 3, y0 + 34), (x0 + 9, y0 + 30), (x0 + 14, y0 + 34))
    for k in range(3):                                           # vagues d'obliteration, periode 16 px
        for x in range(16, 112): e.R(CYAN, x, 38 + 5 * k + round(1.4 * math.sin(x * math.pi / 8)), 1, 1)
    e.R(TRAIT, 16, 58, 128, 1); e.champ('TITRE', 3, 2, 12, PAGES[p][0], 'TITRE')
    for k, t in enumerate(PAGES[p][1]): e.champ(f'LIGNE_{k + 1}', 8 + 2 * k, 2, 16, t, 'VALEUR' if p == 0 and k in (1, 4) else 'TEXTE')
    e.t.add((17, 18)); return e


def cr_timbre(m):
    """compte rendu de la mission m ; seules les cases du timbre changent"""
    v = E.timbre
    def pose(e, x, y, _):
        (v if m < 3 else E2.timbre)(e, x, y, m)
        if m == 2:                                               # la station remonte : le grand cachet couvre le bas
            z = E.Ecran(); v(z, x, y, 2); e.R(NOIR, x + 3, y + 3, 26, 34); [e.X(CLAIR, x + a, y + b) for a, b in ((6, 6), (24, 5), (15, 20))]
            for b in range(20, 33): [e.X(z.im.getpixel((x + a, y + b)), x + a, y + b - 12) for a in range(3, 29) if z.im.getpixel((x + a, y + b)) != NOIR]
    E.timbre = pose
    try: return E.compte_rendu()
    finally: E.timbre = v


CRT = (14, 5, 5, 6)                                              # colonne, rangee, largeur, hauteur du bloc
REPERE = {'HAUT': '''.......nn.......
......nccn......
......nccn......
.....nccccn.....
.....nccccn.....
...nnnbccbnnn...
.nnccncbbcnccnn.
nccccccbbccccccn
nccbbcccccccbbcn
ncbnnbbccbbnnbcn
ncn..nnbbnn..ncn
.n....nccn....n.
.......nn.......
................
................
................'''}


def repere(n):
    if n == 'DROITE': return list(zip(*repere('HAUT')[::-1]))    # quart de tour a droite
    return [['.cbn'.index(v) for v in l] for l in REPERE[n].split('\n')]


def ombree(c):
    """lettre du menu : ombre portee sombre (couleur 3) en bas a droite, a droite et dessous"""
    g = police.tuile(c); return [[g[y][x] or (3 if any(0 <= y - b and 0 <= x - a and g[y - b][x - a] for a, b in ((1, 1), (1, 0), (0, 1))) else 0) for x in range(8)] for y in range(8)]


def monter(e, suite=False):
    im = e.im.copy()
    for nom, r, c, k, t, p, _ in e.champs: E.ecrire(im, r, c, t, p)
    if suite: E.ecrire(im, 17, 18, '>', 'VALEUR')
    return im


if __name__ == '__main__':
    bgr = lambda c: (c & 15) << 8 | c & 0xF0 | c >> 8; pal = lambda P: [v for p in P for v in ([0] + [bgr(c) for c in p] + [0] * 3)[:4]] or [0]
    tab = lambda n, d, k=20, ty='u16': f'static const {ty} __far {n}[{len(d)}] = {{\n' + ',\n'.join(','.join(f'0x{v:04X}' if ty == 'u16' else str(v) for v in d[i:i + k]) for i in range(0, len(d), k)) + '\n};\n'
    F = {'RANGS': rangs(True), 'RANGS_VIDE': rangs(False), 'CREDITS': credits(0)}; pl = Image.new('RGB', (1470, 630), (40, 40, 48))
    mix = monter(F['RANGS']); vide = monter(F['RANGS_VIDE'])      # partie en cours : trois missions jouees
    for c, r in BLOCS[3:]: b = (c * 8, r * 8, c * 8 + 48, r * 8 + 48); mix.paste(vide.crop(b), b[:2])
    IM = {'RANGS': monter(F['RANGS']), 'RANGS_3': mix, 'RANGS_VIDE': vide, 'CREDITS': monter(F['CREDITS'], True), 'CREDITS_2': monter(credits(1), True), 'CREDITS_3': monter(credits(2))}
    for k, (n, im) in enumerate(IM.items()): IM[n] = im = E.rgb(im); im.save(I / f'attendu_{n}_x1.png'); pl.paste(im, (10 + 170 * k, 468))
    for k, n in enumerate(('RANGS', 'RANGS_3', 'CREDITS')): pl.paste(IM[n].resize((480, 456), 0), (490 * k, 0))
    pl.save(I / 'ecrans3_planche.png')
    o = '/* Genere par nadir/atelier/ecrans/ecrans3.py - ne pas editer. Inclure ecrans.h d abord (police, palettes de texte). */\n'
    for n, L in (('RANGS', ('RANGS', 'RANGS_VIDE')), ('CREDITS', ('CREDITS',))):
        codeur.C = 20 * len(L); g = [sum(l, []) for l in zip(*(F[m].grille() for m in L))]; t = {(r, c + 20 * k) for k, m in enumerate(L) for r, c in F[m].t}
        P2, P1, D, c2, c1 = codeur.coder(g, t, FOND, 16, 11); print(n, 'tuiles', len(D), 'palettes', len(P2), '+', len(P1), 'avec police', len(D) + len(police.ORDRE), 'relu sans ecart')
        o += f'\n/* ---- {n} */\n#define {n}_NT {len(D)}\n#define {n}_NP2 {len(P2)}\n#define {n}_NP1 {len(P1)}\n' + tab(n + '_TUILES', [sum(v << 14 - 2 * x for x, v in enumerate(l)) for q in D for l in q], 8) + tab(n + '_PAL2', pal(P2), 4) + tab(n + '_PAL1', pal(P1), 4)
        for k, m in enumerate(L):
            for z, c in ((2, c2), (1, c1)): o += tab(f'{m}_CARTE{z}', [c[r * codeur.C + 20 * k + x] for r in range(19) for x in range(20)])
        for q, r, c, w, s, p, _ in F[n].champs: o += f'#define {n}_{q}_R {r}\n#define {n}_{q}_C {c}\n#define {n}_{q}_N {w}   /* TX_{p}, ex. "{s}" */\n'
    o += '/* bloc de chaque mission : colonne, rangee ; 6 x 6 cases a prendre dans RANGS (jouee) ou RANGS_VIDE */\n' + tab('RANGS_BLOC', [v for b in BLOCS for v in b], 10, 'u8')
    mots = lambda t: [sum(v << 14 - 2 * x for x, v in enumerate(l)) for l in t]
    a, b, w, h = CRT; Q = [cr_timbre(m) for m in range(1, 6)]; codeur.C = 5 * w; g = [sum((z.grille()[y][a * 8:(a + w) * 8] for z in Q), []) for y in range(b * 8, (b + h) * 8)]
    t = {(r - b, c - a + w * k) for k, z in enumerate(Q) for r, c in z.t if a <= c < a + w and b <= r < b + h}
    ref = cr_timbre(1).grille()
    for z in Q: assert all(ref[y][x] == v for y, l in enumerate(z.grille()) for x, v in enumerate(l) if not (a * 8 <= x < (a + w) * 8 and b * 8 <= y < (b + h) * 8)), 'le timbre deborde du bloc'
    P2, P1, D, c2, c1 = codeur.coder(g, t, FOND, 12, 9); print('CRT tuiles', len(D), 'palettes', len(P2), '+', len(P1), 'relu sans ecart')
    o += f'\n/* ---- CRT : timbre du compte rendu, missions 1 a 5. Bloc de CRT_L x CRT_H cases par mission, a poser sur CR en CRT_C, CRT_R. */\n#define CRT_NT {len(D)}\n#define CRT_NP2 {len(P2)}\n#define CRT_NP1 {len(P1)}\n#define CRT_C {a}\n#define CRT_R {b}\n#define CRT_L {w}\n#define CRT_H {h}\n' + tab('CRT_TUILES', [v for q in D for v in mots(q)], 8) + tab('CRT_PAL2', pal(P2), 4) + tab('CRT_PAL1', pal(P1), 4)
    for z, c in ((2, c2), (1, c1)): o += tab(f'CRT_CARTE{z}', [c[r * 5 * w + w * k + x] for k in range(5) for r in range(h) for x in range(w)], w)
    R = {n: repere(n) for n in ('HAUT', 'DROITE')}; o += '\n/* ---- repere du Martinet sur les cartes : 16 x 16, 2 x 2 tuiles, rangee par rangee, ordre HAUT DROITE */\n' + tab('REPERE_TUILES', [v for g in R.values() for r in (0, 8) for c in (0, 8) for v in mots([l[c:c + 8] for l in g[r:r + 8]])], 8) + tab('REPERE_PAL', [0, bgr(0xDFF), bgr(VIF), bgr(NOIR)], 4)
    o += '\n/* ---- police du menu, meme ordre que POLICE_TUILES, ombre en couleur 3 */\n' + tab('POLICE_OMBRE', [v for c in police.ORDRE for v in mots(ombree(c))], 8)
    (I / 'ecrans3.h').write_bytes(__import__('unicodedata').normalize('NFD', o).encode('ascii', 'ignore')); print('ecrans3.h ecrit')
