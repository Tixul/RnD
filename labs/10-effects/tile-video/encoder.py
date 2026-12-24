"""tile-video - the tile codec (encoder). Full-screen 160 x 152 video = 20 x 19 cells.

Display: two planes take turns. Video image n is drawn on plane n & 1 while the other plane shows
image n - 1; at a VBlank the priority bit (0x8030 bit 7) swaps them. Every tile is OPAQUE (pixel
indices 1..3 only) so the front plane hides the back one completely. Each plane has its own 16
palettes: palette words are rewritten on the hidden plane only. Tear-free by construction.

Tiles: S slots (0..S-1) shared by both planes. A slot holds a PATTERN (64 indices 1..3); the colour
comes from the palette in the map word, so one pattern serves any colours (every flat cell = the
same "all 1" pattern). A new pattern can only be written into a slot NOT used by the image on
screen (n - 1); patterns already resident are reused freely (also mirrored: map flip bits).
When the free slots run out the cells with the largest gain get new slots, the others take the
best resident pattern (lossy). Least recently used slots are recycled first.

Per image n the stream holds:
  u16 number of tiles, then (u16 slot, 16 bytes pattern) each
  u16 number of map words, then (u16 map byte offset, u16 word) each   (only the words that differ from what
                                                            that plane held, i.e. image n - 2)
  48 words: 16 palettes x 3 colours (12-bit) of the hidden plane
Colour of each cell: k-means 3 colours per cell, then 16 palettes for the image by Lloyd
iterations over all pixels."""
import numpy as np

COLS, ROWS = 20, 19
NCELL = COLS * ROWS
S = 448                         # tile slots (448..511: HUD font)


def cells_of(img):
    """(152, 160, 3) 0..15 -> (380, 64, 3)."""
    return img.reshape(ROWS, 8, COLS, 8, 3).transpose(0, 2, 1, 3, 4).reshape(NCELL, 64, 3)


def palettes_for(cells, rng, iters=4, prev=None, swaps=0):
    """16 palettes x 3 colours (float 0..15) and, per cell, its palette and pixel indices 0..2.
    prev = the previous image's palettes: start from them (stable colours, stable map words)."""
    lum = cells @ np.array([0.3, 0.55, 0.15])
    order = np.argsort(lum, axis=1)
    trip = np.stack([cells[np.arange(NCELL), order[:, k]] for k in (0, 32, 63)], 1)    # dark, mid, light
    vec = trip.reshape(NCELL, 9)
    cent = (prev.reshape(16, 9).astype(float) if prev is not None
            else vec[rng.choice(NCELL, 16, replace=False)].copy())
    for _ in range(3 if prev is not None else 8):                                # k-means on the cells' colour triplets
        d = ((vec[:, None, :] - cent[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for k in range(16):
            if (lab == k).any():
                cent[k] = vec[lab == k].mean(0)
            else:                                     # an empty palette takes the worst cell
                cent[k] = vec[d.min(1).argmax()]
    pal = lloyd(cells, cent.reshape(16, 3, 3), iters)
    best = total_error(cells, pal)
    for _ in range(swaps):                            # local search: re-seed the least useful palette
        pal_q = np.clip(np.round(pal), 0, 15)
        e = per_cell_pal_error(cells, pal_q)          # cell, pal
        own = e.argmin(1)
        first = e.min(1)
        second = np.sort(e, 1)[:, 1]
        cost = np.array([(second - first)[own == k].sum() for k in range(16)])
        worst = int(first.argmax())
        trial = pal.copy()
        k = int(cost.argmin())
        c = cells[worst]
        lum = c @ np.array([0.3, 0.55, 0.15]); o = np.argsort(lum)
        trial[k] = c[[o[0], o[32], o[63]]]
        trial = lloyd(cells, trial, 2)
        te = total_error(cells, trial)
        if te < best:
            pal, best = trial, te
    pal_q = np.clip(np.round(pal), 0, 15).astype(int)
    d = ((cells[:, None, :, None, :] - pal_q[None, :, None, :, :]) ** 2).sum(-1)
    best_j = d.argmin(-1)
    p = d.min(-1).sum(-1).argmin(1)
    return pal_q, p, best_j[np.arange(NCELL), p]


def per_cell_pal_error(cells, pal_q):
    d = ((cells[:, None, :, None, :] - pal_q[None, :, None, :, :]) ** 2).sum(-1)
    return d.min(-1).sum(-1)


def total_error(cells, pal):
    return float(per_cell_pal_error(cells, np.clip(np.round(pal), 0, 15)).min(1).sum())


def lloyd(cells, pal, iters):
    """Assign every cell to its best palette and every pixel to its best colour, then refit."""
    pal = pal.copy()
    for _ in range(iters):
        pal_q = np.clip(np.round(pal), 0, 15)
        d = ((cells[:, None, :, None, :] - pal_q[None, :, None, :, :]) ** 2).sum(-1)
        best_j = d.argmin(-1)
        p = d.min(-1).sum(-1).argmin(1)
        idx = best_j[np.arange(NCELL), p]
        for k in range(16):
            for j in range(3):
                m = (p[:, None] == k) & (idx == j)
                if m.any():
                    pal[k, j] = cells[m].mean(0)
    return pal


def word12(c):
    return int(c[0]) | int(c[1]) << 4 | int(c[2]) << 8


def flips(pat):
    """pattern (64,) values 1..3 -> [(bytes key, hflip, vflip)] for the 4 orientations."""
    a = pat.reshape(8, 8)
    out = []
    for hf in (0, 1):
        for vf in (0, 1):
            b = a[:, ::-1] if hf else a
            b = b[::-1, :] if vf else b
            out.append((b.astype(np.uint8).tobytes(), hf, vf))
    return out


def tile_bytes(pat):
    a = pat.reshape(8, 8)
    out = bytearray()
    for row in a:
        w = 0
        for x in range(8):
            w |= int(row[x]) << (14 - 2 * x)
        out += bytes((w & 255, w >> 8))
    return bytes(out)


class Encoder:
    def __init__(self, seed=1):
        self.rng = np.random.default_rng(seed)
        self.slot_pat = [None] * S                    # pattern bytes (unflipped orientation) per slot
        self.lookup = {}                              # pattern bytes (any orientation) -> (slot, hf, vf)
        self.last_use = np.full(S, -1)
        self.used_prev = set()                        # slots used by the image on screen
        self.plane_map = [[None] * NCELL, [None] * NCELL]
        self.n = 0
        self.prev_pal = None

    def _set_slot(self, s, pat):
        old = self.slot_pat[s]
        if old is not None:
            for key, _h, _v in flips(np.frombuffer(old, np.uint8)):
                if self.lookup.get(key, (None,))[0] == s:
                    del self.lookup[key]
        key0 = pat.astype(np.uint8).tobytes()
        self.slot_pat[s] = key0
        for key, hf, vf in flips(pat):
            self.lookup.setdefault(key, (s, hf, vf))

    def encode(self, img):
        """img (152, 160, 3) uint8 0..255 -> (stream bytes, shown image (152,160) 12-bit words, stats)."""
        n = self.n
        plane = n & 1
        cells = cells_of(np.round(img.astype(float) * 15 / 255))
        pal, p, idx = palettes_for(cells, self.rng, prev=self.prev_pal)
        self.prev_pal = pal
        pats = idx + 1                                # (380, 64) values 1..3
        pal_col = pal[p]                              # (380, 3, 3)
        want = [None] * NCELL                         # (slot, hf, vf)
        need = {}                                     # pattern bytes -> [cells]
        for c in range(NCELL):
            key = pats[c].astype(np.uint8).tobytes()
            hit = self.lookup.get(key)
            if hit is not None:
                want[c] = hit
            else:
                need.setdefault(key, []).append(c)
        used_now = {w[0] for w in want if w is not None}
        blocked = self.used_prev | used_now
        free = [s for s in np.argsort(self.last_use, kind='stable') if s not in blocked]
        # gain of a new slot for each needed pattern = error of the best resident pattern instead
        res_slots = [s for s in range(S) if self.slot_pat[s] is not None]
        res_pats = (np.array([np.frombuffer(self.slot_pat[s], np.uint8) for s in res_slots]) if res_slots
                    else np.zeros((0, 64), np.uint8))
        best_res = {}
        gains = []
        for key, cl in need.items():
            g = 0.0
            for c in cl:
                if len(res_slots):
                    col_px = cells[c]                                  # (64, 3)
                    cand = pal_col[c][res_pats.astype(int) - 1]        # (R, 64, 3)
                    e = ((cand - col_px[None]) ** 2).sum((1, 2))
                    k = int(e.argmin())
                    exact = ((pal_col[c][pats[c] - 1] - col_px) ** 2).sum()
                    best_res[c] = (res_slots[k], float(e[k]))
                    g += float(e[k]) - float(exact)
                else:
                    g += 1e9
            gains.append((g, key))
        gains.sort(key=lambda t: -t[0])
        new_tiles = []
        rest = []
        for g, key in gains:
            if free:
                s = int(free.pop(0))
                pat = np.frombuffer(key, np.uint8)
                self._set_slot(s, pat)
                new_tiles.append((s, tile_bytes(pat)))
                for c in need[key]:
                    want[c] = (s, 0, 0)
            else:
                rest += need[key]
        if rest:                                      # no slot left: best pattern now in memory
            all_slots = [s for s in range(S) if self.slot_pat[s] is not None]
            all_pats = np.array([np.frombuffer(self.slot_pat[s], np.uint8) for s in all_slots]).astype(int) - 1
            for c in rest:
                e = ((pal_col[c][all_pats] - cells[c][None]) ** 2).sum((1, 2))
                want[c] = (all_slots[int(e.argmin())], 0, 0)
        used = {w[0] for w in want}
        for s in used:
            self.last_use[s] = n
        # map words of the hidden plane
        words = [w[0] | int(p[c]) << 9 | w[1] << 15 | w[2] << 14 for c, w in enumerate(want)]
        delta = [(c, words[c]) for c in range(NCELL) if self.plane_map[plane][c] != words[c]]
        self.plane_map[plane] = words
        out = bytearray()
        out += len(new_tiles).to_bytes(2, 'little')
        for s, tb in new_tiles:
            out += s.to_bytes(2, 'little') + tb
        out += len(delta).to_bytes(2, 'little')
        for c, w in delta:                            # byte offset in the 32 x 32 map
            out += ((c // COLS * 32 + c % COLS) * 2).to_bytes(2, 'little') + w.to_bytes(2, 'little')
        for k in range(16):
            for j in range(3):
                out += word12(pal[k, j]).to_bytes(2, 'little')
        # what the screen shows: from the slots' patterns, flips and palettes
        shown = np.zeros((152, 160), int)
        err = 0.0
        exact_cells = 0
        for c, (s, hf, vf) in enumerate(want):
            a = np.frombuffer(self.slot_pat[s], np.uint8).reshape(8, 8)
            a = a[:, ::-1] if hf else a
            a = a[::-1, :] if vf else a
            cols = pal_col[c][a.astype(int) - 1]                     # (8, 8, 3)
            r, q = divmod(c, COLS)
            shown[r * 8:r * 8 + 8, q * 8:q * 8 + 8] = cols[..., 0] | cols[..., 1] << 4 | cols[..., 2] << 8
            err += ((cols.reshape(64, 3) - cells[c]) ** 2).sum()
            exact_cells += bool((a.reshape(64) == pats[c]).all())
        self.used_prev = used
        self.n += 1
        mse = err / (NCELL * 64 * 3)
        psnr = 10 * np.log10(225 / mse) if mse else 99.0
        return bytes(out), shown, dict(new=len(new_tiles), needed=len(need), map=len(delta), bytes=len(out),
                                      used=len(used), exact_cells=exact_cells, psnr=round(float(psnr), 2))


if __name__ == '__main__':
    import json
    import time
    from pathlib import Path
    here = Path(__file__).resolve().parent
    src = np.load(here / 'build/source.npy')
    enc = Encoder()
    stream, shown, stats = [], [], []
    t0 = time.time()
    for k, img in enumerate(src):
        b, sh, st = enc.encode(img)
        stream.append(b); shown.append(sh); stats.append(st)
        if k % 40 == 0:
            print(k, st, round(time.time() - t0, 1), flush=True)
    np.save(here / 'build/shown.npy', np.array(shown, np.uint16))
    (here / 'build/stream_frames.json').write_text(json.dumps([b.hex() for b in stream]))
    (here / 'build/encode_stats.json').write_text(json.dumps(stats))
    for part in range(3):
        st = stats[part * 120:(part + 1) * 120]
        print(part, 'psnr', round(sum(s['psnr'] for s in st) / 120, 2), 'bytes/img', sum(s['bytes'] for s in st) // 120,
              'new', sum(s['new'] for s in st) // 120, 'needed', sum(s['needed'] for s in st) // 120,
              'exact', sum(s['exact_cells'] for s in st) // 120)
    print('total bytes', sum(len(b) for b in stream))
