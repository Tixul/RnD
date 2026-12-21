"""BANDES_PALETTES - image converter (run with Python 3.11: numpy + Pillow).

Idea credited to Thor (HiColor, see CREDITS.md): palettes renewed every band
of 8 lines, double-buffered by tile-row parity. Our version runs IN GAME: an interrupt every
8 lines (Timer1 counting Timer0 = HBlank pin, TREG1 = 8) instead of a CPU busy all frame.

Two encodings of the same 160x152 picture on SCR2:
  STANDARD : 16 palettes x 3 colours for the whole screen + 1 backdrop colour   (<= 49)
  BANDES   : per band of 8 lines, 8 palettes x 3 colours + 1 backdrop colour     (<= 19 x 25)
             even bands use palettes 0-7, odd bands 8-15: the interrupt at the START of
             band k rewrites the half of band k+1 (used by band k-1, finished).
             The backdrop is poured per line by micro-DMA channel 0 (INTT0).
Writes src/image.h and build/convert.json (expected pictures for the bench, error, counts).
Usage: convert.py [source image]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    HERE.parents[2] / 'common/art/peaks_160x152.png'
W, H = 160, 152
TILE_BASE, FONT_BASE = 1, 448
WEIGHT = np.array([3.0, 4.0, 2.0])               # r, g, b


def load():
    im = Image.open(SRC).convert('RGB')
    w, h = im.size
    cw = int(h * W / H)                          # crop to the screen's aspect, centred
    x0 = (w - cw) // 2
    im = im.crop((x0, 0, x0 + cw, h)).resize((W, H), Image.LANCZOS)
    a = np.asarray(im).astype(np.float64)
    return np.clip(np.rint(a * 15 / 255), 0, 15)  # 12-bit colours (4 bits per channel)


def tiles_of(img, rows):
    out = []
    for r in rows:
        for c in range(W // 8):
            out.append(img[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64, 3))
    return np.array(out)


def most_common(px):
    v, n = np.unique(px.reshape(-1, 3), axis=0, return_counts=True)
    return v[np.argmax(n)]


def dist(a, b):
    return (((a - b) ** 2) * WEIGHT).sum(-1)


def fit(tiles, P, bg, iters=14, seed=1):
    """Choose P palettes of 3 colours (+ the shared bg) and a palette per tile."""
    T = len(tiles)
    rng = np.random.default_rng(seed)
    means = tiles.mean(1)
    order = np.argsort((means * WEIGHT).sum(1))
    pal = np.zeros((P, 3, 3))
    for p in range(P):                           # init: tiles spread along brightness
        t = tiles[order[min(T - 1, (2 * p + 1) * T // (2 * P))]]
        v, n = np.unique(t, axis=0, return_counts=True)
        v = v[np.argsort(-n)]
        v = [c for c in v if not np.array_equal(c, bg)] or [bg]
        for k in range(3):
            pal[p, k] = v[min(k, len(v) - 1)] + (0 if k < len(v) else rng.uniform(-1, 1, 3))
    for it in range(iters + 1):
        cand = np.concatenate([np.broadcast_to(bg, (P, 1, 3)), pal], 1)          # P,4,3
        d = dist(tiles[:, :, None, None, :], cand[None, None])                    # T,64,P,4
        best_c = d.min(-1)                                                         # T,64,P
        cost = best_c.sum(1)                                                       # T,P
        assign = cost.argmin(1)
        if it == iters:
            break
        idx = d[np.arange(T), :, assign].argmin(-1)                                # T,64
        for p in range(P):
            sel = assign == p
            if not sel.any():                    # empty palette: take the worst tile
                worst = cost[np.arange(T), assign].argmax()
                t = tiles[worst]
                pal[p] = t[rng.choice(64, 3, replace=False)]
                continue
            px = tiles[sel].reshape(-1, 3); ix = idx[sel].reshape(-1)
            for k in range(3):
                m = ix == k + 1
                if m.any():
                    pal[p, k] = px[m].mean(0)
        pal = np.clip(np.rint(pal), 0, 15) if it == iters - 1 else pal
    pal = np.clip(np.rint(pal), 0, 15)
    cand = np.concatenate([np.broadcast_to(bg, (P, 1, 3)), pal], 1)
    d = dist(tiles[:, :, None, None, :], cand[None, None])
    assign = d.min(-1).sum(1).argmin(1)
    idx = d[np.arange(T), :, assign].argmin(-1)
    return pal.astype(int), assign, idx


def word(c):
    r, g, b = (int(v) for v in c)
    return (b << 8) | (g << 4) | r


def tile_words(ix):
    return [sum(int(ix[y * 8 + x]) << (14 - 2 * x) for x in range(8)) for y in range(8)]


def encode(img, mode):
    rows = H // 8
    cols = W // 8
    patterns, pat_index = [], {}
    tmap = []
    pals_out = []                                # STANDARD: 16 x 4 ; BANDES: 19 x 8 x 4
    bgs = []
    expect = np.zeros((H, W, 3), int)
    if mode == 'std':
        bg = most_common(img)
        tiles = tiles_of(img, range(rows))
        pal, assign, idx = fit(tiles, 16, bg)
        groups = [(range(rows), pal, assign, idx, bg, 0)]
        bgs = [word(bg)]
        pals_out = [[0] + [word(c) for c in pal[p]] for p in range(16)]
    else:
        groups = []
        for b in range(rows):
            band = img[b * 8:b * 8 + 8]
            bg = most_common(band)
            tiles = tiles_of(img, [b])
            pal, assign, idx = fit(tiles, 8, bg)
            groups.append(([b], pal, assign, idx, bg, (b & 1) * 8))
            bgs.append(word(bg))
            pals_out.append([[0] + [word(c) for c in pal[p]] for p in range(8)])
    entries = {}
    for rows_g, pal, assign, idx, bg, slot0 in groups:
        t = 0
        for r in rows_g:
            for c in range(cols):
                key = tuple(int(v) for v in idx[t])
                if key not in pat_index:
                    pat_index[key] = len(patterns); patterns.append(key)
                p = int(assign[t])
                entries[(r, c)] = TILE_BASE + pat_index[key] + ((slot0 + p) << 9)
                cand = np.concatenate([bg[None], pal[p]], 0)
                expect[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = cand[np.array(key)].reshape(8, 8, 3)
                t += 1
    tmap = [entries[(r, c)] for r in range(rows) for c in range(cols)]
    tiles_words = [w for pat in patterns for w in tile_words(pat)]
    err = img - expect
    mse = float((err ** 2).mean())
    psnr = 10 * np.log10(15 ** 2 / mse) if mse else 99.0
    ncol = len({tuple(v) for v in expect.reshape(-1, 3)})
    return dict(tiles=tiles_words, ntiles=len(patterns), map=tmap, pals=pals_out, bgs=bgs,
                expect=[[word(expect[y, x]) for x in range(W)] for y in range(H)],
                psnr=round(psnr, 2), colours=ncol)


def c_array(name, data, per=16):
    rows = [','.join(f'0x{v:04X}' for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const u16 __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};\n'


def main():
    img = load()
    src_colours = len({tuple(v) for v in img.reshape(-1, 3).astype(int)})
    std, bnd = encode(img, 'std'), encode(img, 'bnd')
    assert std['ntiles'] <= FONT_BASE - TILE_BASE and bnd['ntiles'] <= FONT_BASE - TILE_BASE
    # backdrop per line for the DMA (palette writes land at once: entry j colours line j-1,
    # entry 0 lands during line 198; the last line keeps entry 151)
    bg_line = [bnd['bgs'][0]] + [bnd['bgs'][(j - 1) >> 3] for j in range(1, 152)]
    out = ['/* Generated by convert.py - do not edit. */',
           f'#define TILE_BASE {TILE_BASE}', f'#define FONT_BASE {FONT_BASE}',
           f'#define STD_NT {std["ntiles"]}', f'#define BND_NT {bnd["ntiles"]}',
           f'#define STD_BG 0x{std["bgs"][0]:04X}']
    out.append(c_array('STD_TILES', std['tiles']))
    out.append(c_array('STD_MAP', std['map']))
    out.append(c_array('STD_PAL', [w for p in std['pals'] for w in p]))
    out.append(c_array('BND_TILES', bnd['tiles']))
    out.append(c_array('BND_MAP', bnd['map']))
    out.append(c_array('BND_PAL', [w for b in bnd['pals'] for p in b for w in p]))
    out.append(c_array('BND_BG_LINE', bg_line))
    (HERE / 'src/image.h').write_text('\n'.join(out) + '\n', encoding='ascii')
    (HERE / 'build').mkdir(exist_ok=True)
    rep = {'source': SRC.name, 'source_colours_12bit': src_colours,
           'std': {k: std[k] for k in ('ntiles', 'psnr', 'colours')},
           'bnd': {k: bnd[k] for k in ('ntiles', 'psnr', 'colours')},
           'expect_std': std['expect'], 'expect_bnd': bnd['expect'], 'bnd_bgs': bnd['bgs'],
           'bg_line': bg_line}
    (HERE / 'build/convert.json').write_text(json.dumps(rep), encoding='ascii')
    for name, e in (('source', None), ('std', std), ('bnd', bnd)):
        if e is None:
            arr = (img * 17).astype(np.uint8)
        else:
            ex = np.array(e['expect'])
            arr = np.stack([(ex & 15) * 17, ((ex >> 4) & 15) * 17, ((ex >> 8) & 15) * 17], -1).astype(np.uint8)
        Image.fromarray(arr).resize((W * 3, H * 3), Image.NEAREST).save(HERE / f'build/convert_{name}.png')
    print('source colours (12-bit)', src_colours)
    print('STANDARD', rep['std']); print('BANDES  ', rep['bnd'])


if __name__ == '__main__':
    main()
