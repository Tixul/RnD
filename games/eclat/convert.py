"""ECLAT - sprites et police -> src/sprites.h, build/sprites.json (nombre de tuiles : le decor
prend le reste, voir convert_decor.py). Ressources de la banque tilesets_ngpc :
  vaisseau 04 (24x24, 3 calques : coque, verriere, flammes), drone 09 (16x16, 2 calques),
  tirs 06 (laser / balle ennemie, 8x16), impact 06 (16x16, 2 calques).
Les sprites sont places EN HAUT de la memoire des tuiles, juste sous la police (448..511) :
le decor en bandes commence a la tuile 1.
Image de sprite = liste de (dx, dy, attribut, tuile, palette) ; attribut = PR.C devant (0x18)
+ miroirs + bit 8 de la tuile.
"""
import json
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
P = HERE.parents[1] / 'common/art/bank' / 'persos'
FONT_BASE = 448


def hx(s):
    return int(s, 16)


def bgr(c):
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def c12(p):
    return ((p[0] >> 4) << 8) | ((p[1] >> 4) << 4) | (p[2] >> 4)


def dist(a, b):
    return sum((((a >> s) & 15) - ((b >> s) & 15)) ** 2 for s in (0, 4, 8))


def main():
    motifs, index = [], {}

    def ajoute(ix):
        t = tuple(tuple(r) for r in ix)
        if not any(any(r) for r in t):
            return None, 0
        for flip, v in ((0, t), (1, tuple(r[::-1] for r in t)), (2, t[::-1]), (3, tuple(r[::-1] for r in t[::-1]))):
            if v in index:
                return index[v], flip
        index[t] = len(motifs)
        motifs.append(t)
        return index[t], 0

    spal = []

    def palette(cols):
        if cols in spal:
            return spal.index(cols)
        spal.append(cols)
        return len(spal) - 1

    images = []                                    # [(dx, dy, flip, motif, pal)]

    def feuille(png, fw, fh, n, calques, cadre=None):
        im = Image.open(png).convert('RGBA')
        pals = [palette([hx(c) for c in cq]) for cq in calques]
        first = len(images)
        for i in range(n):
            spr = []
            for row in (2, 1, 0) if len(calques) == 3 else (1, 0):   # calque du haut devant
                if row >= len(calques):
                    continue
                pal = spal[pals[row]]
                for ty in range(fh // 8):
                    for tx in range(fw // 8):
                        px = [[im.getpixel((i * fw + tx * 8 + x, row * fh + ty * 8 + y)) for x in range(8)] for y in range(8)]
                        ix = [[0 if p[3] == 0 else 1 + min(range(3), key=lambda k: dist(c12(p), pal[k])) for p in r] for r in px]
                        m, f = ajoute(ix)
                        if m is not None:
                            spr.append((tx * 8, ty * 8, f, m, pals[row]))
            images.append(spr)
        return first

    vj = json.loads((P / '04_vaisseau_shmup/vaisseau.json').read_text(encoding='utf-8'))
    i_ship = feuille(P / '04_vaisseau_shmup/vaisseau_feuille.png', 24, 24, 9, [c['palette'] for c in vj['calques']])
    dj = json.loads((P / '09_drone_ennemi_volant/drone.json').read_text(encoding='utf-8'))
    i_drone = feuille(P / '09_drone_ennemi_volant/drone_feuille.png', 16, 16, 6, [c['palette'] for c in dj['calques']])
    tj = json.loads((P / '06_effets_tirs_explosion/tirs/tirs.json').read_text(encoding='utf-8'))
    i_tir = feuille(P / '06_effets_tirs_explosion/tirs/tirs_feuille.png', 8, 16, 4, [c['palette'] for c in tj['calques']])
    ij = json.loads((P / '06_effets_tirs_explosion/impact_16/impact.json').read_text(encoding='utf-8'))
    i_imp = feuille(P / '06_effets_tirs_explosion/impact_16/impact_feuille.png', 16, 16, 5, [c['palette'] for c in ij['calques']])
    # balle ennemie RONDE 8x8 (1 sprite, palette de la balle) : visee dans toutes les directions
    orbe = ['00111100', '01222210', '12332221', '12332221', '12222221', '12222221', '01222210', '00111100']
    m, f = ajoute([[int(c) for c in r] for r in orbe])
    i_orb = len(images)
    images.append([(0, 0, f, m, palette([hx(c) for c in tj['calques'][1]['palette']]))])
    ns = len(motifs)
    base = FONT_BASE - ns
    # police 5x7 (plan 1, HUD) : fond sombre opaque (couleur 3), ombre 2, lettre 1
    lab = LABS / '1-per-line/window-mask/tools/make_font.py'
    g = {}
    exec(lab.read_text(encoding='utf-8').split('pixels = []')[0], g)
    G = g['GLYPHS']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    font = []
    for code in range(32, 96):
        rows = [r.ljust(8, '0') for r in G.get(chr(code), ['00000'] * 7)] + ['0' * 8]
        gg = [[0] + [1 if b == '1' else 0 for b in r][:7] for r in rows]
        for y in range(8):
            v = 0
            for x in range(8):
                c = 1 if gg[y][x] else (2 if y and x and gg[y - 1][x - 1] else 3)
                v |= c << (14 - 2 * x)
            font.append(v)
    out = ['/* Genere par convert.py - ne pas editer. */', f'#define SPR_BASE {base}', f'#define NSPRT {ns}',
           f'#define FONT_BASE {FONT_BASE}', f'#define I_SHIP {i_ship}', f'#define I_DRONE {i_drone}',
           f'#define I_TIR {i_tir}', f'#define I_ORB {i_orb}', f'#define I_IMP {i_imp}', f'#define NSPAL {len(spal)}']
    d, st, n = [], [], []
    for spr in images:
        st.append(len(d) // 5); n.append(len(spr))
        for dx, dy, f, m, p in spr:
            t = base + m
            d += [dx, dy, 0x18 | ((f & 1) << 7) | ((f >> 1) << 6) | (t >> 8), t & 255, p]

    def arr(name, vals, typ='u16'):
        body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
        return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'
    words = []
    for t in motifs:
        words += [sum(t[y][x] << (14 - 2 * x) for x in range(8)) for y in range(8)]
    out += [arr('SPR_TILES', words), arr('FONT', font), arr('SPR_D', d, 'u8'), arr('SPR_ST', st), arr('SPR_N', n, 'u8'),
            arr('SPAL', [bgr(c) for p in spal for c in [0] + p])]
    p = HERE / 'src' / 'sprites.h'
    p.parent.mkdir(exist_ok=True)
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'build' / 'sprites.json').write_text(json.dumps({'tuiles_sprites': ns, 'base': base}), encoding='ascii')
    print(f'sprites : {ns} tuiles (de {base} a {FONT_BASE - 1}), {len(spal)} palettes, '
          f'sprites par image : vaisseau {max(n[i_ship:i_ship + 9])}, drone {max(n[i_drone:i_drone + 6])}, '
          f'impact {max(n[i_imp:i_imp + 5])} ; decor : {base - 1} tuiles au plus')


if __name__ == '__main__':
    main()
