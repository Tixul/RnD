"""VIRAGE - assets -> src/assets.h, build/tex.bin, build/tex4.bin, build/rows.bin, build/apercu_*.png.

  - CIRCUIT : spline fermee (Catmull-Rom) dans la texture 256 x 256 du sol mode 7 (un octet par
    texel, stocke c x 5 comme mode7-floor) : 0 herbe claire (transparente : le fond = DMA), 1 herbe
    foncee (damier 16 texels), 2 piste, 3 blanc (bords, tirets, damier de depart). Copie LOD
    (c x 0x55, labo mode7-lod) et table des lignes (256 caps x 32 lignes, labo mode7-floor).
  - TRAJET : ligne centrale reechantillonnee tous les 1 texel : X, Y (8.8) et cap (256 par tour)
    pour les rivaux et pour mesurer l'avance du joueur.
  - VOITURES : modele de ROUTE (02_route/convert.py, d'apres le concept ComfyUI arriere_g1)
    redessine a 4 tailles (32x24, 24x16, 16x12, 8x8), 4 couleurs (joueur rouge, 3 rivaux).
  - BRUME / CIEL : tables des 2 canaux DMA du labo mode7-fog (couleurs 1-2 du sol et fond).
"""
import math
import runpy
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
M7 = runpy.run_path(str(LABS / '3-rendering/mode7-floor/generate.py'))
LOD = runpy.run_path(str(LABS / '3-rendering/mode7-lod/generate.py'))
RT = runpy.run_path(str(HERE.parent / 'route/convert.py'))
HALF = 12.0                          # demi-largeur de la piste (texels)
FONT_BASE = 448
SPR_FIRST = 4                        # tuiles 1..3 : montagnes ; sprites ensuite (< 256)

PTS = [(50, 214), (128, 226), (200, 210), (226, 166), (204, 128), (160, 136), (126, 116),
       (138, 80), (186, 70), (214, 40), (160, 20), (84, 26), (38, 60), (28, 124), (32, 176)]


def spline(pts, n=48):
    out = []
    m = len(pts)
    for i in range(m):
        p0, p1, p2, p3 = (np.array(pts[(i + k) % m], float) for k in (-1, 0, 1, 2))
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


def resample(poly, step=1.0):
    seg = np.linalg.norm(np.roll(poly, -1, 0) - poly, axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    total = cum[-1]
    n = int(round(total / step))
    s = np.arange(n) * total / n
    closed = np.vstack([poly, poly[:1]])
    x = np.interp(s, cum, closed[:, 0]); y = np.interp(s, cum, closed[:, 1])
    return np.stack([x, y], 1), total


def track():
    poly = spline(PTS)
    path, total = resample(poly, 1.0)
    N = len(path)
    ys, xs = np.mgrid[0:256, 0:256]
    P = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
    best = np.full(len(P), 1e9); idx = np.zeros(len(P), int)
    for k in range(0, N, 1):
        # distance sur un tore 256 (la texture boucle)
        d = P - path[k]
        d = (d + 128) % 256 - 128
        dd = (d ** 2).sum(1)
        m = dd < best
        best[m] = dd[m]; idx[m] = k
    dist = np.sqrt(best).reshape(256, 256); idx = idx.reshape(256, 256)
    t = (((xs >> 4) + (ys >> 4)) & 1).astype(int)                 # herbe : damier 0 / 1
    road = dist < HALF
    t[road] = 2
    t[(dist >= HALF - 1.6) & road] = 3                            # bords blancs
    t[(dist < 0.75) & ((idx // 6) % 2 == 0)] = 3                  # tirets du milieu
    start = road & (idx < 4)
    t[start] = np.where(((xs[start] >> 2) + (ys[start] >> 2)) & 1, 3, 2)
    # separation : deux morceaux non voisins du trajet ne doivent pas se toucher
    mind = 1e9
    for k in range(0, N, 4):
        d = path - path[k]
        d = (d + 128) % 256 - 128
        dd = np.sqrt((d ** 2).sum(1))
        gap = np.abs((np.arange(N) - k + N // 2) % N - N // 2)
        far = gap > 3 * HALF * 1.6
        mind = min(mind, dd[far].min())
    return t, path, mind


def heading(path):
    N = len(path)
    out = []
    for k in range(N):
        q, p = path[(k + 3) % N], path[(k - 3) % N]
        out.append(round(math.atan2(q[1] - p[1], q[0] - p[0]) * 128 / math.pi) & 255)
    return out


def font_words():
    g = {}
    exec((LABS / '1-per-line/window-mask/tools/make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], g)
    G = g['GLYPHS']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G[':'] = ['00000', '00100', '00100', '00000', '00100', '00100', '00000']
    G['/'] = ['00001', '00010', '00010', '00100', '01000', '01000', '10000']
    G['.'] = ['00000', '00000', '00000', '00000', '00000', '01100', '01100']
    out = []
    for code in range(32, 96):
        rows = [r.ljust(8, '0') for r in G.get(chr(code), ['00000'] * 7)] + ['0' * 8]
        gg = [[0] + [1 if b == '1' else 0 for b in r][:7] for r in rows]
        for y in range(8):
            v = 0
            for x in range(8):
                c = 1 if gg[y][x] else (2 if y and x and gg[y - 1][x - 1] else 3)
                v |= c << (14 - 2 * x)
            out.append(v)
    return out


def arr(name, vals, typ='u16'):
    body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
    return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'


def main():
    t, path, mind = track()
    assert mind > 2 * HALF + 4, f'piste qui se touche : {mind:.1f}'
    tex = bytes(int(v) * 5 for v in t.ravel())
    (HERE / 'build/tex.bin').write_bytes(tex)
    (HERE / 'build/tex4.bin').write_bytes(bytes(b // 5 * 0x55 for b in tex))
    rb = bytearray()
    for r in M7['ROWS']:
        for v in r:
            rb += v.to_bytes(2, 'little')
    (HERE / 'build/rows.bin').write_bytes(bytes(rb))
    hd = heading(path)
    # voitures : [variante][taille]
    B = RT['Banque'](SPR_FIRST)
    K, G = RT['K'], RT['G']
    VAR = [(0xD22, 0xEEE), (0x24C, 0xEEE), (0x2A4, 0xEEE), (0xEB2, 0x222)]
    SPAL = []
    for corps, clair in VAR:
        SPAL += [[K, corps, clair], [K, G, corps]]
    TAILLES = [(32, 24), (24, 16), (16, 12), (8, 8)]
    imgs = []
    for v, (corps, clair) in enumerate(VAR):
        for w, h in TAILLES:
            imgs.append((RT['en_sprites'](RT['voiture'](w, h, corps, clair), SPAL[2 * v:2 * v + 2], B, 2 * v), w, h))
    nspr_t = len(B.motifs)
    assert SPR_FIRST + nspr_t <= 256, nspr_t
    d, st, n = [], [], []
    for spr, w, h in imgs:
        st.append(len(d) // 5); n.append(len(spr))
        for dx, dy, tl, f, p in spr:
            # l'origine du sprite = milieu du bas de la voiture (le point au sol)
            d += [(dx - w // 2) & 255, (dy - h) & 255, 0x18 | ((f & 1) << 7) | ((f >> 1) << 6) | (tl >> 8), tl & 255, p]
    fog0, fog1 = LOD['tables'](True)
    N = len(path)
    out = ['/* Genere par convert.py - ne pas editer. */',
           f"#define FLOOR_BASE {M7['FLOOR_BASE']}", f"#define NTILES {M7['NTILES']}", f'#define FONT_BASE {FONT_BASE}',
           f"#define TEX_ADDR 0x{0x200000 + M7['TEX_OFS']:06X}UL", f"#define ROWS_ADDR 0x{0x200000 + M7['ROWS_OFS']:06X}UL",
           f"#define TEX4_ADDR 0x{0x200000 + LOD['LOD_OFS']:06X}UL", f'#define NPATH {N}', f'#define SPR_FIRST {SPR_FIRST}',
           f'#define NSPRT {nspr_t}', f'#define NSPAL {len(SPAL)}',
           arr('PATH_X', [round(p[0] * 256) & 0xFFFF for p in path]),
           arr('PATH_Y', [round(p[1] * 256) & 0xFFFF for p in path]),
           arr('PATH_A', hd, 'u8'),
           arr('SKY', LOD['sky_tiles']()), arr('FONT', font_words()), arr('SPR_TILES', B.mots()),
           arr('SPR_D', d, 'u8'), arr('SPR_ST', st), arr('SPR_N', n, 'u8'),
           arr('SPAL', [RT['bgr'](c) for p in SPAL for c in [0] + p]),
           arr('FOG0', fog0), arr('FOG1', fog1),
           arr('SIN', [round(256 * math.sin(2 * math.pi * i / 256)) & 0xFFFF for i in range(256)])]
    p = HERE / 'src' / 'assets.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(p)
    pal = {0: (90, 170, 40), 1: (50, 110, 20), 2: (110, 110, 110), 3: (240, 240, 240)}
    im = Image.new('RGB', (256, 256))
    im.putdata([pal[int(v)] for v in t.ravel()])
    im.resize((512, 512), Image.NEAREST).save(HERE / 'build' / 'apercu_circuit.png')
    print(f'circuit : trajet {N} texels, separation mini {mind:.1f} ; sprites {nspr_t} tuiles ({SPR_FIRST}..'
          f'{SPR_FIRST + nspr_t - 1}), par voiture {[n[i] for i in range(4)]}')


if __name__ == '__main__':
    main()
