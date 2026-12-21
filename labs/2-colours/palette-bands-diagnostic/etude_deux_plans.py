"""ETUDE (20/12/2026) - what does a SECOND plane bring to the bands? (Python 3.11: numpy, Pillow)

Measured just before: on the 256x152 stage the tile reduction costs only ~0.1 dB; the limit
is 3 colours (+ backdrop) per 8x8 cell. SCR1 drawn over SCR2 (its colour 0 is transparent)
gives a cell up to 6 colours + backdrop: each pixel takes the nearest of
  backdrop, the 3 colours of its SCR2 palette, the 3 colours of its SCR1 palette.
Tiles are NOT limited here (upper bound of the colour side; tiles are counted).
Configurations (all on the bands' backdrop per band):
  A  SCR2: 8 palettes per band                         (= bandes_defilement today)
  B  A + SCR1: 16 palettes GLOBAL (no extra copy)      (cost of the bands unchanged)
  C  A + SCR1: 8 palettes per band too                 (copy x2)
  S  standard: SCR2 16 global (reference)   S2  S + SCR1 16 global (no bands at all)
Writes build/etude_deux_plans.json and build/etude_<cfg>.png.
"""
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image

import convert as cv

HERE = Path(__file__).resolve().parent
ROUNDS = 10


def kfit(cells, P, bg, seed):
    return cv.fit(cells, P, bg, seed=seed).astype(float)


def two_layer(img, scr2_banded, scr1, rounds=ROUNDS, allowed=None, internals=False):
    """scr1: None, 'global' (16) or 'band' (8 per band). allowed: cells where SCR1 may draw.
    Returns psnr, colours, picture, stats (+ the solution if internals)."""
    cells = cv.cells_of(img)
    C = len(cells)
    allowed = np.ones(C, bool) if allowed is None else allowed
    band = np.arange(C) // cv.COLS
    if scr2_banded:
        bgs = np.array([cv.most_common(img[b * 8:b * 8 + 8]) for b in range(cv.ROWS)])
        p2 = np.array([kfit(cells[band == b], 8, bgs[b], 1) for b in range(cv.ROWS)])   # B,8,3,3
    else:
        bg0 = cv.most_common(img)
        bgs = np.repeat(bg0[None], cv.ROWS, 0)
        p2 = np.repeat(kfit(cells, 16, bg0, 1)[None], cv.ROWS, 0)                         # B,16,3,3
    bgc = bgs[band]                                                                       # C,3
    if scr1 == 'global':
        p1 = np.repeat(kfit(cells, 16, bgs[0], 7)[None], cv.ROWS, 0)
    elif scr1 == 'band':
        p1 = np.array([kfit(cells[band == b], 8, bgs[b], 7) for b in range(cv.ROWS)])
    else:
        p1 = None
    for it in range(rounds + 1):
        # SCR2 options per cell: backdrop + 3 colours of palette p  -> d2[c,p,px], i2
        cand2 = np.concatenate([np.broadcast_to(bgc[:, None, None], (C, p2.shape[1], 1, 3)),
                                p2[band]], 2)                                         # C,P2,4,3
        d2all = cv.dist(cells[:, None, :, None, :], cand2[:, :, None])                # C,P2,64,4
        d2 = d2all.min(-1); i2 = d2all.argmin(-1)
        if p1 is None:
            cost = d2.sum(-1)                                                           # C,P2
            p = cost.argmin(1); r = np.zeros(C, int)
            use1 = np.zeros((C, 64), bool)
            i1 = np.zeros((C, 64), int)
        else:
            d1all = cv.dist(cells[:, None, :, None, :], p1[band][:, :, None])          # C,P1,64,3
            d1 = d1all.min(-1); i1all = d1all.argmin(-1)
            tot = np.minimum(d2[:, :, None], d1[:, None]).sum(-1)                     # C,P2,P1,64->sum
            flat = tot.reshape(C, -1).argmin(1)
            p, r = np.divmod(flat, p1.shape[1])
            tot = np.where(allowed[:, None, None], tot, d2.sum(-1)[:, :, None])
            flat = tot.reshape(C, -1).argmin(1)
            p, r = np.divmod(flat, p1.shape[1])
            use1 = (d1[np.arange(C), r] < d2[np.arange(C), p]) & allowed[:, None]      # C,64
            i1 = i1all[np.arange(C), r]
        ii2 = i2[np.arange(C), p]
        if it == rounds:
            break
        # refit colours: mean of the pixels each (palette, index) shows; a GLOBAL set is
        # refitted on all cells and copied to every band row
        def refit(pal, banded, chosen, idx, layer1):
            groups = [band == b for b in range(cv.ROWS)] if banded else [np.ones(C, bool)]
            for g, sel in enumerate(groups):
                for q in range(pal.shape[1]):
                    m = sel & (chosen == q)
                    if not m.any():
                        continue
                    px = cells[m]; ix = idx[m]; u = use1[m]
                    for k in range(3):
                        mm = ((ix == k) & u) if layer1 else ((ix == k + 1) & ~u)
                        if mm.any():
                            v = px[mm].mean(0)
                            if banded:
                                pal[g, q, k] = v
                            else:
                                pal[:, q, k] = v
        refit(p2, scr2_banded, p, ii2, False)
        if p1 is not None:
            refit(p1, scr1 == 'band', r, i1, True)
        p2 = np.clip(np.rint(p2), 0, 15) if it == rounds - 1 else p2
        if p1 is not None:
            p1 = np.clip(np.rint(p1), 0, 15) if it == rounds - 1 else p1
    # picture and stats
    shown = np.where(use1[..., None], (p1[band][np.arange(C), r][np.arange(C)[:, None], i1]
                                       if p1 is not None else 0),
                     cand2[np.arange(C), p][np.arange(C)[:, None], ii2])
    pic = np.zeros((cv.H, cv.W, 3))
    for c in range(C):
        rr, cc = divmod(c, cv.COLS)
        pic[rr * 8:rr * 8 + 8, cc * 8:cc * 8 + 8] = shown[c].reshape(8, 8, 3)
    mse = float(((img - pic) ** 2).mean())
    pat2 = {tuple(x) for x in np.where(use1, 0, ii2).tolist()}
    pat1 = {tuple(x) for x in np.where(use1, i1 + 1, 0).tolist()} - {tuple([0] * 64)}
    if internals:
        return dict(cells=cells, band=band, p2=p2, p1=p1, p=p, r=r, use1=use1, ii2=ii2, i1=i1,
                    cand2=cand2, d2=d2, psnr=round(10 * np.log10(225 / mse), 2), pic=pic)
    return dict(psnr=round(10 * np.log10(225 / mse), 2),
                colours=len({tuple(v) for v in pic.reshape(-1, 3).astype(int)}),
                scr1_cells_used=int(use1.any(1).sum()), scr1_pixels=int(use1.sum()),
                patterns_scr2=len(pat2), patterns_scr1=len(pat1)), pic


def reduce(e, targets, budget, keep_empty=False):
    """Greedy tile reduction (as convert.py): e[c, Q, 64, 4] error tensor (inf = palette not
    allowed), targets[c, 64] = wanted pattern. Returns per-cell error and chosen pattern count."""
    C, Q = e.shape[:2]
    pool, seen = [], set()
    if keep_empty:
        seen.add(tuple([0] * 64)); pool.append(tuple([0] * 64))
    for t in targets:
        key = min(tuple(f.reshape(-1)) for f in cv.flips(t))
        if key not in seen:
            seen.add(key); pool.append(key)
    pool = np.array(pool)
    var = np.array([[f.reshape(-1) for f in cv.flips(pp)] for pp in pool])
    onehot = np.eye(4)[var].reshape(len(pool) * 4, 256)
    ee = np.where(np.isfinite(e), e, 1e9).reshape(C * Q, 256)
    E = (ee @ onehot.T).reshape(C, Q, len(pool), 4).transpose(0, 2, 1, 3).reshape(C, len(pool), Q * 4)
    arg = E.argmin(-1); E = E.min(-1)
    kept = np.ones(len(pool), bool)
    budget_eff = budget + (1 if keep_empty else 0)
    while kept.sum() > budget_eff:
        Ek = np.where(kept[None], E, np.inf)
        two = np.partition(Ek, 1, axis=1)[:, :2]
        best = Ek.argmin(1)
        loss = np.zeros(len(pool)); np.add.at(loss, best, two[:, 1] - two[:, 0])
        loss[~kept] = np.inf
        if keep_empty:
            loss[0] = np.inf
        kept[np.argmin(loss)] = False
    Ek = np.where(kept[None], E, np.inf)
    t = Ek.argmin(1)
    # shown index per pixel for the chosen (pattern, flip, palette)
    a = arg[np.arange(C), t]; q, f = a // 4, a % 4
    shown = np.array([cv.flips(pool[t[c]])[f[c]].reshape(-1) for c in range(C)])
    reduce.last = dict(pool=pool, t=t, f=f, q=q)  # pattern-level result, for the encoder
    return Ek.min(1), shown, q, int(kept.sum()) - (1 if keep_empty else 0)


def budgeted(img, scr1, t1, n_cells, total=cv.MAX_TILES, scr2_banded=True):
    """Bands on SCR2 + SCR1 ('global' or 'band') on the n_cells best cells, tiles: SCR2 gets
    total - t1, SCR1 gets t1 (the empty SCR1 tile is free)."""
    full = two_layer(img, scr2_banded, scr1, internals=True)
    gain = full['d2'][np.arange(len(full['p'])), full['p']].sum(-1)            # SCR2 alone
    cells = full['cells']
    pic = full['pic']
    with_l1 = np.array([((cells[c] - pic[(c // cv.COLS) * 8:(c // cv.COLS) * 8 + 8,
                                          (c % cv.COLS) * 8:(c % cv.COLS) * 8 + 8].reshape(64, 3)) ** 2
                         * cv.WEIGHT).sum() for c in range(len(cells))])
    order = np.argsort(-(gain - with_l1))
    allowed = np.zeros(len(cells), bool); allowed[order[:n_cells]] = True
    s = two_layer(img, scr2_banded, scr1, allowed=allowed, internals=True) if n_cells else \
        two_layer(img, scr2_banded, None, internals=True)
    C = len(cells); band = s['band']
    # SCR2: pixels covered by SCR1 do not count
    w = (~s['use1']).astype(float)
    e2 = cv.dist(cells[:, None, :, None, :], s['cand2'][:, :, None]) * w[:, None, :, None]
    err2, sh2, q2, n2 = reduce(e2, s['ii2'], total - t1)
    enc = dict(scr2=reduce.last, scr1=None, k=None, p2=s['p2'], p1=s['p1'], band=band,
               bgs=s['cand2'][np.arange(C), 0, 0])
    cand2 = s['cand2'][np.arange(C), q2]                                       # C,4,3
    shown2 = cand2[np.arange(C)[:, None], sh2]                                 # C,64,3
    base = cv.dist(cells, shown2)                                              # C,64
    colour = shown2.astype(float).copy()                                      # C,64,3
    n1 = 0
    if n_cells and t1:
        k = np.nonzero(allowed)[0]
        p1 = s['p1'][band[k]]                                                  # K,P1,3,3
        e1 = np.empty((len(k), p1.shape[1], 64, 4))
        e1[..., 0] = base[k][:, None, :]
        e1[..., 1:] = cv.dist(cells[k][:, None, :, None, :], p1[:, :, None])
        tg = np.where(s['use1'][k], s['i1'][k] + 1, 0)
        err1, sh1, q1, n1 = reduce(e1, tg, t1, keep_empty=True)
        enc['scr1'] = reduce.last; enc['k'] = k
        pal1 = p1[np.arange(len(k)), q1]                                       # K,3,3
        top = pal1[np.arange(len(k))[:, None], np.maximum(sh1 - 1, 0)]           # K,64,3
        colour[k] = np.where((sh1 > 0)[..., None], top, colour[k])
    mse = float(((cells - colour) ** 2).mean())
    budgeted.last = dict(enc, colour=colour)
    return dict(scr2='bands' if scr2_banded else 'global16', scr1=scr1, t1=t1, n_cells=n_cells, tiles_scr2=n2, tiles_scr1=n1,
                psnr=round(10 * np.log10(225 / mse), 2),
                colours=len({tuple(v) for v in colour.reshape(-1, 3).astype(int)}))


def main_budget():
    img = cv.load()
    rows = []
    for scr2_banded, scr1 in ((True, 'global'), (True, 'band'), (False, 'global')):
        for t1, n in ((0, 0), (60, 90), (120, 180), (180, 260), (240, 340), (300, 420)):
            r = budgeted(img, scr1, t1, n, scr2_banded=scr2_banded)
            rows.append(r); print(r, flush=True)
    (HERE / 'build/etude_budget.json').write_text(json.dumps(rows, indent=1), encoding='ascii')


def main():
    img = cv.load()
    out = {}
    for name, banded, s1 in (('S', False, None), ('S2', False, 'global'), ('A', True, None),
                             ('B', True, 'global'), ('C', True, 'band')):
        res, pic = two_layer(img, banded, s1)
        out[name] = res
        print(name, res, flush=True)
        Image.fromarray((pic * 17).astype(np.uint8)).resize((cv.W * 3, cv.H * 3), Image.NEAREST) \
            .save(HERE / f'build/etude_{name}.png')
    (HERE / 'build/etude_deux_plans.json').write_text(json.dumps(out, indent=1), encoding='ascii')


if __name__ == '__main__':
    import sys
    main_budget() if os.environ.get('ETUDE') == 'budget' else main()
