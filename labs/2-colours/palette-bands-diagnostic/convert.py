"""BANDES_LIGNE (from bandes_defilement) - converter for a SCROLLING stage (run with Python 3.11: numpy + Pillow).

Follow-up of ../../2-colours/palette-bands (idea credited to Thor, HiColor: palettes renewed every band
of 8 lines, double-buffered by tile-row parity; see CREDITS.md).
Here the picture is a 256x152 fighting stage = the whole hardware map width (32 tiles): the
plane scrolls horizontally and wraps by itself. Consequence for the bands: the 8 palettes of a
band must serve its WHOLE 256-pixel row, not only the 160 visible pixels.

Two encodings on SCR2:
  STANDARD : 16 palettes x 3 colours for the whole map + 1 backdrop colour
  BANDES   : per band of 8 lines, 8 palettes x 3 colours + 1 backdrop colour
608 cells do not fit in the 447 free tiles: a TILE REDUCTION shared by both encodings'
method keeps the patterns whose loss costs the least colour error. A cell may use a kept
pattern with H and/or V flip and ANY palette of its group (the error is computed for every
pattern x flip x palette), then the palettes are refitted (Lloyd steps) on the result.
Writes src/image.h and build/convert.json (expected 256x152 pictures for the bench).
Usage: convert.py [source image]
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    HERE.parents[2] / 'common/art/arena_256x152.png'
W, H = 256, 152
TILE_BASE, FONT_BASE = 1, 448
MAX_TILES = int(os.environ.get('MAX_TILES', FONT_BASE - TILE_BASE))   # 447
WEIGHT = np.array([3.0, 4.0, 2.0])               # r, g, b
ROWS, COLS = H // 8, W // 8
ROUNDS = int(os.environ.get('ROUNDS', '8'))     # assignment / re-centring / palette rounds
CENTRE = os.environ.get('CENTRE', '1') == '1'  # 0 = keep the original patterns (20/12 morning)
STEP = 1          # colour step: 1 = 12-bit; 2 = half steps (FRC study, ../../2-colours/temporal-blend)
SRC_EXACT = False  # True = source NOT rounded to 12 bits (fair reference for half steps)


def qround(v):
    return np.clip(np.rint(np.asarray(v) * STEP) / STEP, 0, 15)


def load():
    im = Image.open(SRC).convert('RGB').resize((W, H), Image.LANCZOS)   # any picture works
    a = np.asarray(im).astype(np.float64)
    return a * 15 / 255 if SRC_EXACT else np.clip(np.rint(a * 15 / 255), 0, 15)  # 12-bit colours


def cells_of(img):
    return np.array([img[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64, 3)
                     for r in range(ROWS) for c in range(COLS)])


def most_common(px):
    v, n = np.unique(px.reshape(-1, 3), axis=0, return_counts=True)
    return v[np.argmax(n)]


def dist(a, b):
    return (((a - b) ** 2) * WEIGHT).sum(-1)


def fit(tiles, P, bg, iters=14, seed=1):
    """Choose P palettes of 3 colours (+ the shared bg) and a palette per tile (k-means)."""
    T = len(tiles)
    rng = np.random.default_rng(seed)
    order = np.argsort((tiles.mean(1) * WEIGHT).sum(1))
    pal = np.zeros((P, 3, 3))
    for p in range(P):
        t = tiles[order[min(T - 1, (2 * p + 1) * T // (2 * P))]]
        v, n = np.unique(t, axis=0, return_counts=True)
        v = v[np.argsort(-n)]
        v = [c for c in v if not np.array_equal(c, bg)] or [bg]
        for k in range(3):
            pal[p, k] = v[min(k, len(v) - 1)] + (0 if k < len(v) else rng.uniform(-1, 1, 3))
    for it in range(iters):
        cand = np.concatenate([np.broadcast_to(bg, (P, 1, 3)), pal], 1)
        d = dist(tiles[:, :, None, None, :], cand[None, None])
        cost = d.min(-1).sum(1)
        assign = cost.argmin(1)
        idx = d[np.arange(T), :, assign].argmin(-1)
        for p in range(P):
            sel = assign == p
            if not sel.any():
                worst = cost[np.arange(T), assign].argmax()
                pal[p] = tiles[worst][rng.choice(64, 3, replace=False)]
                continue
            px = tiles[sel].reshape(-1, 3); ix = idx[sel].reshape(-1)
            for k in range(3):
                m = ix == k + 1
                if m.any():
                    pal[p, k] = px[m].mean(0)
    return qround(pal)


def flips(pat):
    a = np.asarray(pat).reshape(8, 8)
    return [a, a[:, ::-1], a[::-1, :], a[::-1, ::-1]]   # f bit 0 = H flip, bit 1 = V flip


class Group:
    """Palettes of one band (bands) or of the whole map (standard)."""
    def __init__(self, cells_idx, pal, bg, slot0):
        self.cells, self.pal, self.bg, self.slot0 = list(cells_idx), pal, bg, slot0

    def cand(self):                               # P,4,3
        P = len(self.pal)
        return np.concatenate([np.broadcast_to(self.bg, (P, 1, 3)), self.pal], 1)


def encode(img, mode):
    cells = cells_of(img)
    groups = []
    if mode == 'std':
        bg = qround(most_common(img))        # exact source: the backdrop must be a real colour
        groups.append(Group(range(len(cells)), fit(cells, 16, bg), bg, 0))
    else:
        for b in range(ROWS):
            band = img[b * 8:b * 8 + 8]
            bg = qround(most_common(band))
            ids = range(b * COLS, (b + 1) * COLS)
            groups.append(Group(ids, fit(cells[list(ids)], 8, bg), bg, (b & 1) * 8))
    NP = 16 if mode == 'std' else 8
    group_of = np.zeros(len(cells), int)
    for g, G in enumerate(groups):
        group_of[G.cells] = g

    def err_tensor():                             # cells, NP, 64, 4
        e = np.empty((len(cells), NP, 64, 4))
        for G in groups:
            cand = G.cand()                       # NP,4,3
            e[G.cells] = dist(cells[G.cells][:, None, :, None, :], cand[None, :, None, :, :])
        return e

    # initial patterns: each cell's own best index pattern with its best palette
    e = err_tensor()
    best_q = e.min(-1).sum(-1).argmin(1)
    own = e[np.arange(len(cells)), best_q].argmin(-1)                 # cells,64
    pool, seen = [], set()
    for pat in own:
        key = min(tuple(f.reshape(-1)) for f in flips(pat))
        if key not in seen:
            seen.add(key); pool.append(key)
    pool = np.array(pool)                                             # P,64
    initial_unique = len(pool)

    def scores(pool, e):
        """E[cell, pattern] = min over flip and palette; plus the argmin (flip, palette)."""
        var = np.array([[f.reshape(-1) for f in flips(p)] for p in pool])   # P,4,64
        onehot = np.eye(4)[var].reshape(len(pool) * 4, 256)                 # P*4, 256
        E = (e.reshape(len(cells) * NP, 256) @ onehot.T).reshape(len(cells), NP, len(pool), 4)
        flat = E.transpose(0, 2, 1, 3).reshape(len(cells), len(pool), NP * 4)
        arg = flat.argmin(-1)
        return flat.min(-1), arg // 4, arg % 4                       # E, palette, flip

    E, _, _ = scores(pool, e)
    kept = np.ones(len(pool), bool)
    while kept.sum() > MAX_TILES:                 # greedy: drop the cheapest pattern to lose
        Ek = np.where(kept[None], E, np.inf)
        two = np.partition(Ek, 1, axis=1)[:, :2]
        best = Ek.argmin(1)
        loss = np.zeros(len(pool))
        np.add.at(loss, best, two[:, 1] - two[:, 0])
        loss[~kept] = np.inf
        kept[np.argmin(loss)] = False
    pool = pool[kept]

    perm = [flips(np.arange(64))[k].reshape(-1) for k in range(4)]   # displayed pos -> stored pos
    for _ in range(ROUNDS):                       # Lloyd: assign, re-centre patterns, refit palettes
        E, q, f = scores(pool, e)
        t = E.argmin(1)
        qq = q[np.arange(len(cells)), t]; ff = f[np.arange(len(cells)), t]
        if CENTRE:                                # each kept pattern = best index per pixel for
            acc = np.zeros((len(pool), 64, 4))    # ALL its cells (their palette, their flip)
            for c in range(len(cells)):
                ec = e[c, qq[c]]                  # 64 displayed pixels x 4 indices
                acc[t[c]][perm[ff[c]]] += ec      # stored pixel perm[pos] is shown at pos
            moved = np.bincount(t, minlength=len(pool)) > 0
            pool = np.where(moved[:, None], acc.argmin(-1), pool)
            E, q, f = scores(pool, e)
            t = E.argmin(1)
            qq = q[np.arange(len(cells)), t]; ff = f[np.arange(len(cells)), t]
        shown = np.array([flips(pool[t[c]])[ff[c]].reshape(-1) for c in range(len(cells))])
        for g, G in enumerate(groups):
            for p in range(NP):
                sel = [c for c in G.cells if qq[c] == p]
                if not sel:
                    continue
                px = cells[sel].reshape(-1, 3); ix = shown[sel].reshape(-1)
                for k in range(3):
                    m = ix == k + 1
                    if m.any():
                        G.pal[p, k] = qround(px[m].mean(0))
        e = err_tensor()
    E, q, f = scores(pool, e)
    t = E.argmin(1)
    qq = q[np.arange(len(cells)), t]; ff = f[np.arange(len(cells)), t]

    used = sorted(set(t.tolist()))                # drop patterns no cell uses any more
    renum = {k: i for i, k in enumerate(used)}
    expect = np.zeros((H, W, 3), int if STEP == 1 else float)
    tmap = []
    for c in range(len(cells)):
        G = groups[group_of[c]]
        r, col = divmod(c, COLS)
        shown = flips(pool[t[c]])[ff[c]]
        expect[r * 8:r * 8 + 8, col * 8:col * 8 + 8] = G.cand()[qq[c]][shown]
        h, v = ff[c] & 1, (ff[c] >> 1) & 1
        tmap.append(TILE_BASE + renum[t[c]] + ((G.slot0 + int(qq[c])) << 9) + (h << 15) + (v << 14))
    tiles_words = [sum(int(p[y * 8 + x]) << (14 - 2 * x) for x in range(8))
                   for k in used for p in [pool[k]] for y in range(8)]
    err = img - expect
    mse = float((err ** 2).mean())
    psnr = 10 * np.log10(15 ** 2 / mse) if mse else 99.0
    word = lambda cc: (int(cc[2]) << 8) | (int(cc[1]) << 4) | int(cc[0])
    pals = [[0] + [word(cc) for cc in G.pal[p]] for G in groups for p in range(NP)]
    return dict(tiles=tiles_words, ntiles=len(used), initial_unique=initial_unique, map=tmap,
                pals=pals, bgs=[word(G.bg) for G in groups],
                expect=[[word(expect[y, x]) for x in range(W)] for y in range(H)],
                psnr=round(psnr, 2), colours=len({tuple(v) for v in expect.reshape(-1, 3)}),
                flipped_cells=int((ff != 0).sum()),
                pal_float=[G.pal.tolist() for G in groups], bg_float=[G.bg.tolist() for G in groups])


DUO_T1, DUO_CELLS = 240, 340                     # best split measured (etude_deux_plans.py)


def encode_duo(img, banded=True):
    """DUO: bands on SCR2 (8 palettes per band) + SCR1 drawn over it with 16 GLOBAL palettes
    (its colour 0 is transparent) on the DUO_CELLS cells where it helps most; tiles shared:
    SCR2 gets 447 - DUO_T1, SCR1 DUO_T1 (+ the blank tile 0). No extra copy per band: the
    SCR1 palettes never change. Built by etude_deux_plans.budgeted (see its docstring).
    banded=False -> '2 PLANS': SCR2 with 16 GLOBAL palettes too, no band at all (0 % CPU)."""
    import etude_deux_plans as et
    res = et.budgeted(img, 'global', DUO_T1, DUO_CELLS, scr2_banded=banded)
    enc = et.budgeted.last
    C = ROWS * COLS
    word = lambda cc: (int(cc[2]) << 8) | (int(cc[1]) << 4) | int(cc[0])
    tiles, index = [], {}

    def tile_of(key):
        key = tuple(int(v) for v in key)
        if not any(key):
            return 0                              # blank tile 0 (SCR1 transparent)
        if key not in index:
            index[key] = TILE_BASE + len(tiles); tiles.append(key)
        return index[key]

    r2 = enc['scr2']
    map2 = []
    for c in range(C):
        b = c // COLS
        f = int(r2['f'][c]); q = int(r2['q'][c])
        map2.append(tile_of(r2['pool'][r2['t'][c]]) + ((((b & 1) * 8 if banded else 0) + q) << 9)
                    + ((f & 1) << 15) + (((f >> 1) & 1) << 14))
    map1 = [0] * C
    if enc['scr1'] is not None:
        r1 = enc['scr1']
        for j, c in enumerate(enc['k']):
            key = r1['pool'][r1['t'][j]]
            if not any(key):
                continue
            f = int(r1['f'][j]); q = int(r1['q'][j])
            map1[c] = tile_of(key) + (q << 9) + ((f & 1) << 15) + (((f >> 1) & 1) << 14)
    assert len(tiles) <= MAX_TILES, len(tiles)
    colour = enc['colour'].astype(int)            # C,64,3
    expect = np.zeros((H, W, 3), int)
    for c in range(C):
        r, col = divmod(c, COLS)
        expect[r * 8:r * 8 + 8, col * 8:col * 8 + 8] = colour[c].reshape(8, 8, 3)
    p2 = enc['p2'].astype(int); p1 = enc['p1'].astype(int)
    bgs = [word(enc['bgs'][b * COLS]) for b in range(ROWS)]
    pal2 = [[0] + [word(cc) for cc in p2[b, q]] for b in range(ROWS) for q in range(8)] if banded else \
           [[0] + [word(cc) for cc in p2[0, q]] for q in range(16)]
    pal1 = [[0] + [word(cc) for cc in p1[0, q]] for q in range(16)]
    tw = [sum(int(k[y * 8 + x]) << (14 - 2 * x) for x in range(8)) for k in tiles for y in range(8)]
    return dict(tiles=tw, ntiles=len(tiles), map=map2, map1=map1, pals=pal2, pal1=pal1, bgs=bgs,
                expect=[[word(expect[y, x]) for x in range(W)] for y in range(H)],
                psnr=res['psnr'], colours=len({tuple(v) for v in expect.reshape(-1, 3)}),
                scr1_cells=sum(1 for v in map1 if v), tiles_scr2=res['tiles_scr2'],
                tiles_scr1=res['tiles_scr1'])


def c_array(name, data, per=16):
    rows = [','.join(f'0x{v:04X}' for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const u16 __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};\n'


def main():
    img = load()
    src_colours = len({tuple(v) for v in img.reshape(-1, 3).astype(int)})
    duo, p2 = encode_duo(img), encode_duo(img, False)
    import convert as cvm                     # BANDES_LIGNE: one backdrop for every band
    bg1 = most_common(img)                    # (etude_deux_plans uses the MODULE convert)
    cvm.most_common = lambda px: bg1
    bnd = encode_duo(img)
    assert len(set(bnd['bgs'])) == 1
    std = bnd                                 # same picture, the copy only comes 3 lines later
    assert std['ntiles'] <= MAX_TILES and bnd['ntiles'] <= MAX_TILES
    # backdrop per line for the DMA (entry j colours line j-1; the last line keeps entry 151)
    bg_line = [bnd['bgs'][0]] + [bnd['bgs'][(j - 1) >> 3] for j in range(1, 152)]
    out = ['/* Generated by convert.py - do not edit. */',
           f'#define TILE_BASE {TILE_BASE}', f'#define FONT_BASE {FONT_BASE}',
           f'#define MAP_W {COLS}',
           f'#define STD_NT {std["ntiles"]}', f'#define BND_NT {bnd["ntiles"]}',
           f'#define FIX_BG 0x{bnd["bgs"][0]:04X}']
    out.append(c_array('BND_TILES', bnd['tiles']))
    out.append(c_array('BND_MAP', bnd['map']))
    out.append(c_array('BND_PAL', [w for p in bnd['pals'] for w in p]))
    out.append(c_array('BND_MAP1', bnd['map1']))
    out.append(c_array('BND_PAL1', [w for p in bnd['pal1'] for w in p]))
    duo_line = [duo['bgs'][0]] + [duo['bgs'][(j - 1) >> 3] for j in range(1, 152)]
    out.insert(6, f'#define DUO_NT {duo["ntiles"]}')
    out.append(c_array('DUO_TILES', duo['tiles']))
    out.append(c_array('DUO_MAP', duo['map']))
    out.append(c_array('DUO_MAP1', duo['map1']))
    out.append(c_array('DUO_PAL', [w for p in duo['pals'] for w in p]))
    out.append(c_array('DUO_PAL1', [w for p in duo['pal1'] for w in p]))
    out.append(c_array('DUO_BG_LINE', duo_line))
    out.insert(7, f'#define P2_NT {p2["ntiles"]}')
    out.insert(8, f'#define P2_BG 0x{p2["bgs"][0]:04X}')
    out.append(c_array('P2_TILES', p2['tiles']))
    out.append(c_array('P2_MAP', p2['map']))
    out.append(c_array('P2_MAP1', p2['map1']))
    out.append(c_array('P2_PAL', [w for p in p2['pals'] for w in p]))
    out.append(c_array('P2_PAL1', [w for p in p2['pal1'] for w in p]))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build').mkdir(exist_ok=True)
    keys = ('ntiles', 'psnr', 'colours', 'scr1_cells')
    rep = {'source': SRC.name, 'size': [W, H], 'source_colours_12bit': src_colours,
           'std': {k: std[k] for k in keys}, 'bnd': {k: bnd[k] for k in keys},
           'duo': {k: duo[k] for k in ('ntiles', 'psnr', 'colours', 'scr1_cells', 'tiles_scr2', 'tiles_scr1')},
           'p2': {k: p2[k] for k in ('ntiles', 'psnr', 'colours', 'scr1_cells', 'tiles_scr2', 'tiles_scr1')},
           'expect_p2': p2['expect'],
           'expect_std': std['expect'], 'expect_bnd': bnd['expect'], 'expect_duo': duo['expect'],
           'bnd_bgs': bnd['bgs'],
           'bg_line': bg_line}
    (HERE / 'build/convert.json').write_text(json.dumps(rep), encoding='ascii')
    for name, e in (('source', None), ('std', std), ('bnd', bnd), ('duo', duo), ('p2', p2)):
        if e is None:
            arr = (img * 17).astype(np.uint8)
        else:
            ex = np.array(e['expect'])
            arr = np.stack([(ex & 15) * 17, ((ex >> 4) & 15) * 17, ((ex >> 8) & 15) * 17], -1).astype(np.uint8)
        Image.fromarray(arr).resize((W * 3, H * 3), Image.NEAREST).save(HERE / f'build/convert_{name}.png')
    print('source colours (12-bit)', src_colours)
    print('STANDARD', rep['std']); print('BANDES  ', rep['bnd']); print('DUO     ', rep['duo']); print('2 PLANS ', rep['p2'])


if __name__ == '__main__':
    main()
