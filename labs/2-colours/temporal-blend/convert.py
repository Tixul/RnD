"""FONDU_TEMPOREL - calibration ROM generator (20/12/2026). Python 3.11 (numpy, Pillow).

Question for the CONSOLE (the emulator cannot answer it): does the NGPC Color screen blend two
frames shown in turn, and from which colour gap does the flicker show?
Three test screens (static, SCR1/SCR2 only; the text is in sprites):
  0 AMPLITUDE  12 squares: rows = grey / red / blue, columns = gap 1, 2, 4, 8 steps (of 15).
               Each square: left cell = colour a (static), right cell = colour b (static),
               the 3 middle cells alternate a / b every frame (palette rewritten in VBlank).
  1 DEGRADE    grey ramp: top = 16 static levels (SCR1), bottom = 31 levels (SCR2): every
               cell = level c (static, left half) + level c+1/2 shown as c / c+1 in turn.
  2 PLANS      SCR1 and SCR2 filled with two different colours (4 column groups: grey 7/8,
               grey 4/11, red/blue, green/magenta); the plane in FRONT changes (0x8030 bit 7,
               "from the next line"). Top half: the whole half swaps every frame. Bottom half:
               line by line in opposition (odd lines SCR1 in front while even lines show SCR2,
               then the reverse) - by micro-DMA ch0 on HBlank, a 152-byte table per frame.
Writes src/image.h and build/convert.json (expected frames, phase 0 and phase 1).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
W, H, ROWS, COLS = 160, 152, 19, 20
FONT_BASE = 448
GAPS = (1, 2, 4, 8)
# tiles: 1 solid index 1, 2 solid index 2, 3 solid index 3, 4 = left 4 px index 1 | right index 2
TILE_IDX = {0: [0] * 64, 1: [1] * 64, 2: [2] * 64, 3: [3] * 64,
            4: [1, 1, 1, 1, 2, 2, 2, 2] * 8}


def word(c):
    return (int(c[2]) << 8) | (int(c[1]) << 4) | int(c[0])


def pair(row, gap):
    """Colours a, b of a square: grey / red / blue, mean ~7.5."""
    lo = 8 - (gap + 1) // 2
    hi = lo + gap
    if row == 0:
        return (lo, lo, lo), (hi, hi, hi)
    if row == 1:
        return (lo, 2, 2), (hi, 2, 2)
    return (2, 2, lo), (2, 2, hi)


def screens():
    """Per mode: maps SCR1/SCR2 (19x20 entries), palettes SCR1/SCR2 for phase 0 and 1
    (16 x 4 colours each), backdrop, priority table per phase (152 values) or None."""
    out = []
    black = (0, 0, 0)
    # 0 AMPLITUDE
    m1 = [[0] * COLS for _ in range(ROWS)]; m2 = [[0] * COLS for _ in range(ROWS)]
    p2 = [[[black] * 4 for _ in range(16)] for _ in range(2)]
    for r in range(3):
        for k, g in enumerate(GAPS):
            pal = r * 4 + k
            a, b = pair(r, g)
            for ph in range(2):
                p2[ph][pal] = [black, a if ph == 0 else b, a, b]
            for y in range(5):
                for x in range(5):
                    tile = 2 if x == 0 else 3 if x == 4 else 1
                    m2[r * 6 + y][k * 5 + x] = tile | (pal << 9)
    out.append(dict(name='AMPLITUDE', map1=m1, map2=m2, pal1=[[[black] * 4] * 16] * 2, pal2=p2,
                    bg=black, prio=None))
    # 1 DEGRADE
    m1 = [[0] * COLS for _ in range(ROWS)]; m2 = [[0] * COLS for _ in range(ROWS)]
    p1 = [[[black] * 4 for _ in range(16)] for _ in range(2)]
    p2 = [[[black] * 4 for _ in range(16)] for _ in range(2)]
    for c in range(16):
        g = (c, c, c); h = (min(c + 1, 15),) * 3
        for ph in range(2):
            p1[ph][c] = [black, g, black, black]
            p2[ph][c] = [black, g, g if ph == 0 else h, black]
        for y in range(1, 8):
            m1[y][2 + c] = 1 | (c << 9)
        for y in range(10, 17):
            m2[y][2 + c] = 4 | (c << 9)
    out.append(dict(name='DEGRADE', map1=m1, map2=m2, pal1=p1, pal2=p2, bg=black, prio=None))
    # 2 PLANS
    pairs = [((7, 7, 7), (8, 8, 8)), ((4, 4, 4), (11, 11, 11)), ((15, 0, 0), (0, 0, 15)),
             ((0, 15, 0), (15, 0, 15))]
    m1 = [[0] * COLS for _ in range(ROWS)]; m2 = [[0] * COLS for _ in range(ROWS)]
    p1 = [[[black] * 4 for _ in range(16)] for _ in range(2)]
    p2 = [[[black] * 4 for _ in range(16)] for _ in range(2)]
    for gi, (x, y_) in enumerate(pairs):
        for ph in range(2):
            p1[ph][gi] = [black, x, black, black]
            p2[ph][gi] = [black, y_, black, black]
        for r in range(17):
            for cc in range(5):
                m1[r][gi * 5 + cc] = 1 | (gi << 9)
                m2[r][gi * 5 + cc] = 1 | (gi << 9)
    prio = []
    for ph in range(2):
        t = []
        for line in range(152):
            if line < 68:
                front2 = ph == 1
            else:
                front2 = ((line & 1) ^ ph) == 1
            t.append(0x80 if front2 else 0x00)
        prio.append(t)
    out.append(dict(name='PLANS', map1=m1, map2=m2, pal1=p1, pal2=p2, bg=black, prio=prio))
    return out


def render(scr, ph, prio_offset=0):
    """Expected 160x152 frame (SCR1 + SCR2 + backdrop) for phase ph. prio_offset: the line a
    table entry j lands on is j + prio_offset (the bench tries 0 and 1)."""
    img = np.zeros((H, W), int)
    for y in range(H):
        if scr['prio']:
            j = min(max(y - prio_offset, 0), 151)
            front2 = scr['prio'][ph][j] & 0x80
        else:
            front2 = 0
        r = y // 8
        for x in range(W):
            c = x // 8
            cols = []
            for plane in (1, 2):
                e = (scr['map1'] if plane == 1 else scr['map2'])[r][c]
                idx = TILE_IDX[e & 0x1FF][(y % 8) * 8 + (x % 8)] if e & 0x1FF else 0
                pal = (scr['pal1'] if plane == 1 else scr['pal2'])[ph][(e >> 9) & 15]
                cols.append(word(pal[idx]) if idx else None)
            order = (cols[1], cols[0]) if front2 else (cols[0], cols[1])
            v = order[0] if order[0] is not None else order[1]
            img[y, x] = v if v is not None else word(scr['bg'])
    return img


def c_array(name, data, per=16, typ='u16'):
    fmt = (lambda v: f'0x{v:04X}') if typ == 'u16' else (lambda v: f'0x{v:02X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};\n'


def main():
    scr = screens()
    tiles = []
    for t in range(1, 5):
        idx = TILE_IDX[t]
        tiles += [sum(idx[y * 8 + x] << (14 - 2 * x) for x in range(8)) for y in range(8)]
    out = ['/* Generated by convert.py - do not edit. */', f'#define FONT_BASE {FONT_BASE}',
           '#define NTILES 4', '#define NMODES 3']
    out.append(c_array('TILES', tiles))
    maps1, maps2, pal1, pal2, prio = [], [], [], [], []
    for s in scr:
        maps1 += [v for row in s['map1'] for v in row]
        maps2 += [v for row in s['map2'] for v in row]
        for ph in range(2):
            pal1 += [word(c) for p in s['pal1'][ph] for c in p]
            pal2 += [word(c) for p in s['pal2'][ph] for c in p]
    out.append(c_array('MAP1', maps1)); out.append(c_array('MAP2', maps2))
    out.append(c_array('PAL1', pal1)); out.append(c_array('PAL2', pal2))   # [mode][phase][64]
    out.append(c_array('PRIO', scr[2]['prio'][0] + scr[2]['prio'][1], typ='u8'))
    (HERE / 'src').mkdir(exist_ok=True)
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build').mkdir(exist_ok=True)
    exp = {s['name']: {f'{ph}_{off}': render(s, ph, off).tolist() for ph in range(2)
                       for off in ((0, 1) if s['prio'] else (0,))} for s in scr}
    (HERE / 'build/convert.json').write_text(json.dumps(exp), encoding='ascii')
    for s in scr:                                    # reference pictures: phase 0, 1, and mean
        f0, f1 = render(s, 0), render(s, 1)
        rgb = lambda f: np.stack([(f & 15), (f >> 4) & 15, (f >> 8) & 15], -1).astype(float)
        mean = (rgb(f0) + rgb(f1)) / 2
        strip = np.concatenate([rgb(f0), np.full((H, 4, 3), 15.0), rgb(f1), np.full((H, 4, 3), 15.0), mean], 1)
        Image.fromarray(np.rint(strip * 17).astype(np.uint8)).resize(
            (strip.shape[1] * 2, H * 2), Image.NEAREST).save(HERE / f"build/mire_{s['name'].lower()}.png")
    print('modes', [s['name'] for s in scr])


if __name__ == '__main__':
    main()
