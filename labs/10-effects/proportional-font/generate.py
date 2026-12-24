"""proportional-font. A proportional (variable-width) font with French accents, drawn to
the pixel into tiles, with automatic kerning, word wrap and paging done BY THE CONSOLE, typewriter style.

Why: an 8x8 tile font gives 18 to 20 characters a line and no room for accents; text translated into French
is longer than the Japanese or English original. Here a glyph is 1 to 7 pixels wide, 12 rows tall (capital
accents rows 0-1, capitals rows 2-8, x-height rows 4-8, descenders rows 9-10, row 11 for the shadow), and is
OR-ed at ANY pixel x into a "canvas" of tiles (each cell of the text box has its own tile): glyph pixels =
colour 3, drop shadow (1 right, 1 down) = colour 1. OR over {0, 1, 3} = max, so the order of drawing never
matters. Kerning: for every pair of glyphs, the gap between their ink (right profile of a, left profile of
b dilated by one row) gives how much to tighten (0, 1 or 2 pixels) -> table of pairs, computed here.
Word wrap and paging: the console measures each word (widths + kerning) when it reaches it.

This file: the font (ASCII art), the accents, the kerning table, the texts, the plane-2 box, the assets,
and the EXACT model of the console's layout (measure.py uses it, pixel by pixel).
"""
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT_BASE = 448
GH = 12                                   # glyph rows
LINE_H = 12
CW = 18                                   # canvas width in cells (144 px)
BOX_LINES = 4                             # 4 lines of 12 px = 48 px = 6 cell rows
XSTART = 2
XLIM = 143                                # ink AND its shadow must stay in 0..143
SPACE_ADV = 3
HB = 64                                   # header canvas: tiles HB .. HB + 71 (18 x 4 cells)
CB = 136                                  # box canvas: tiles CB .. CB + 107 (18 x 6 cells)
ARROW = 250                               # sprite tile of the "next page" arrow
BG_BASE = 1
NL, FF, END, NBSP = 10, 12, 0, 31         # control codes of the text

# ------------------------------------------------------------------ the font: (top row, rows); '#' = ink
G = {
 'a': (4, ['.##.', '...#', '.###', '#..#', '.###']),
 'b': (2, ['#...', '#...', '###.', '#..#', '#..#', '#..#', '###.']),
 'c': (4, ['.##', '#..', '#..', '#..', '.##']),
 'd': (2, ['...#', '...#', '.###', '#..#', '#..#', '#..#', '.###']),
 'e': (4, ['.##.', '#..#', '####', '#...', '.###']),
 'f': (2, ['.##', '.#.', '###', '.#.', '.#.', '.#.', '.#.']),
 'g': (4, ['.###', '#..#', '#..#', '#..#', '.###', '...#', '.##.']),
 'h': (2, ['#...', '#...', '###.', '#..#', '#..#', '#..#', '#..#']),
 'i': (2, ['#', '.', '#', '#', '#', '#', '#']),
 'j': (2, ['.#', '..', '.#', '.#', '.#', '.#', '.#', '.#', '#.']),
 'k': (2, ['#...', '#...', '#..#', '#.#.', '##..', '#.#.', '#..#']),
 'l': (2, ['#.', '#.', '#.', '#.', '#.', '#.', '.#']),
 'm': (4, ['##.#.', '#.#.#', '#.#.#', '#.#.#', '#.#.#']),
 'n': (4, ['###.', '#..#', '#..#', '#..#', '#..#']),
 'o': (4, ['.##.', '#..#', '#..#', '#..#', '.##.']),
 'p': (4, ['###.', '#..#', '#..#', '#..#', '###.', '#...', '#...']),
 'q': (4, ['.###', '#..#', '#..#', '#..#', '.###', '...#', '...#']),
 'r': (4, ['#.#', '##.', '#..', '#..', '#..']),
 's': (4, ['.###', '#...', '.##.', '...#', '###.']),
 't': (3, ['.#.', '###', '.#.', '.#.', '.#.', '..#']),
 'u': (4, ['#..#', '#..#', '#..#', '#..#', '.###']),
 'v': (4, ['#...#', '#...#', '.#.#.', '.#.#.', '..#..']),
 'w': (4, ['#...#', '#...#', '#.#.#', '#.#.#', '.#.#.']),
 'x': (4, ['#...#', '.#.#.', '..#..', '.#.#.', '#...#']),
 'y': (4, ['#..#', '#..#', '#..#', '#..#', '.###', '...#', '.##.']),
 'z': (4, ['####', '..#.', '.#..', '#...', '####']),
 'A': (2, ['..#..', '.#.#.', '#...#', '#...#', '#####', '#...#', '#...#']),
 'B': (2, ['####.', '#...#', '#...#', '####.', '#...#', '#...#', '####.']),
 'C': (2, ['.###.', '#...#', '#....', '#....', '#....', '#...#', '.###.']),
 'D': (2, ['####.', '#...#', '#...#', '#...#', '#...#', '#...#', '####.']),
 'E': (2, ['####', '#...', '#...', '###.', '#...', '#...', '####']),
 'F': (2, ['####', '#...', '#...', '###.', '#...', '#...', '#...']),
 'G': (2, ['.###.', '#...#', '#....', '#.###', '#...#', '#...#', '.###.']),
 'H': (2, ['#...#', '#...#', '#...#', '#####', '#...#', '#...#', '#...#']),
 'I': (2, ['###', '.#.', '.#.', '.#.', '.#.', '.#.', '###']),
 'J': (2, ['..##', '...#', '...#', '...#', '...#', '#..#', '.##.']),
 'K': (2, ['#...#', '#..#.', '#.#..', '##...', '#.#..', '#..#.', '#...#']),
 'L': (2, ['#...', '#...', '#...', '#...', '#...', '#...', '####']),
 'M': (2, ['#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#', '#...#']),
 'N': (2, ['#...#', '##..#', '#.#.#', '#.#.#', '#..##', '#...#', '#...#']),
 'O': (2, ['.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.']),
 'P': (2, ['####.', '#...#', '#...#', '####.', '#....', '#....', '#....']),
 'Q': (2, ['.###.', '#...#', '#...#', '#...#', '#.#.#', '#..#.', '.##.#']),
 'R': (2, ['####.', '#...#', '#...#', '####.', '#.#..', '#..#.', '#...#']),
 'S': (2, ['.###.', '#...#', '#....', '.###.', '....#', '#...#', '.###.']),
 'T': (2, ['#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..']),
 'U': (2, ['#...#', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.']),
 'V': (2, ['#...#', '#...#', '#...#', '.#.#.', '.#.#.', '..#..', '..#..']),
 'W': (2, ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '#.#.#', '.#.#.']),
 'X': (2, ['#...#', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '#...#']),
 'Y': (2, ['#...#', '#...#', '.#.#.', '..#..', '..#..', '..#..', '..#..']),
 'Z': (2, ['#####', '....#', '...#.', '..#..', '.#...', '#....', '#####']),
 '0': (2, ['.##.', '#..#', '#.##', '##.#', '#..#', '#..#', '.##.']),
 '1': (2, ['.#.', '##.', '.#.', '.#.', '.#.', '.#.', '###']),
 '2': (2, ['.##.', '#..#', '...#', '..#.', '.#..', '#...', '####']),
 '3': (2, ['###.', '...#', '...#', '.##.', '...#', '...#', '###.']),
 '4': (2, ['..#.', '.##.', '#.#.', '#.#.', '####', '..#.', '..#.']),
 '5': (2, ['####', '#...', '###.', '...#', '...#', '#..#', '.##.']),
 '6': (2, ['.##.', '#...', '#...', '###.', '#..#', '#..#', '.##.']),
 '7': (2, ['####', '...#', '..#.', '..#.', '.#..', '.#..', '.#..']),
 '8': (2, ['.##.', '#..#', '#..#', '.##.', '#..#', '#..#', '.##.']),
 '9': (2, ['.##.', '#..#', '#..#', '.###', '...#', '...#', '.##.']),
 '.': (8, ['#']),
 ',': (8, ['.#', '#.']),
 '!': (2, ['#', '#', '#', '#', '#', '.', '#']),
 '?': (2, ['.##.', '#..#', '...#', '..#.', '.#..', '....', '.#..']),
 "'": (2, ['#', '#']),
 '-': (6, ['###']),
 ':': (5, ['#', '.', '.', '#']),
 ';': (5, ['.#', '..', '..', '.#', '#.']),
 '(': (2, ['.#', '#.', '#.', '#.', '#.', '#.', '.#']),
 ')': (2, ['#.', '.#', '.#', '.#', '.#', '.#', '#.']),
 '"': (2, ['#.#', '#.#']),
 '/': (2, ['..#', '..#', '.#.', '.#.', '.#.', '#..', '#..']),
 '«': (5, ['.#.#', '#.#.', '.#.#']),
 '»': (5, ['#.#.', '.#.#', '#.#.']),
 '…': (8, ['#.#.#']),
 'œ': (4, ['.##.##.', '#..#..#', '#..####', '#..#...', '.##.###']),
 'æ': (4, ['.##.##.', '...#..#', '.######', '#..#...', '.##.###']),
}
# accents: (rows, width); lowercase rows 1-2 (x-height starts row 4), capitals rows 0-1
ACC = {'aigu': ['.#', '#.'], 'grave': ['#.', '.#'], 'circ': ['.#.', '#.#'], 'trema': ['#.#']}
ACCENTED = {
 'à': ('a', 'grave'), 'â': ('a', 'circ'), 'ä': ('a', 'trema'), 'é': ('e', 'aigu'), 'è': ('e', 'grave'),
 'ê': ('e', 'circ'), 'ë': ('e', 'trema'), 'î': ('ı', 'circ'), 'ï': ('ı', 'trema'), 'ô': ('o', 'circ'),
 'ö': ('o', 'trema'), 'ù': ('u', 'grave'), 'û': ('u', 'circ'), 'ü': ('u', 'trema'), 'ÿ': ('y', 'trema'),
 'À': ('A', 'grave'), 'Â': ('A', 'circ'), 'É': ('E', 'aigu'), 'È': ('E', 'grave'), 'Ê': ('E', 'circ'),
 'Î': ('I', 'circ'), 'Ô': ('O', 'circ'), 'Ù': ('U', 'grave'), 'Û': ('U', 'circ'),
}
G['ı'] = (4, ['#', '#', '#', '#', '#'])   # dotless i, base of î ï (not in the code table)


def bitmap(ch):
    """12 rows of '.'/'#' strings of the glyph width."""
    if ch in ACCENTED:
        base, acc = ACCENTED[ch]
        top, rows = G[base]
        a = ACC[acc]
        w = max(len(rows[0]), len(a[0]))
        bo, ao = (w - len(rows[0])) // 2, (w - len(a[0])) // 2
        grid = [['.'] * w for _ in range(GH)]
        for r, s in enumerate(rows):
            for c, p in enumerate(s):
                if p == '#': grid[top + r][bo + c] = '#'
        arow = 0 if base.isupper() else (3 - len(a))
        for r, s in enumerate(a):
            for c, p in enumerate(s):
                if p == '#': grid[arow + r][ao + c] = '#'
        return [''.join(r) for r in grid]
    if ch == 'ç' or ch == 'Ç':
        g = bitmap(ch.lower() == 'ç' and ('c' if ch == 'ç' else 'C'))
        w = len(g[0])
        g = [list(r) for r in g]
        g[9][1] = '#'; g[10][0] = '#'
        return [''.join(r) for r in g]
    top, rows = G[ch]
    w = len(rows[0])
    grid = [['.'] * w for _ in range(GH)]
    for r, s in enumerate(rows):
        assert len(s) == w, (ch, s)
        for c, p in enumerate(s):
            if p == '#': grid[top + r][c] = '#'
    return [''.join(r) for r in grid]


# ------------------------------------------------------------------ the code table (one byte per character)
CHARS = [chr(c) for c in range(33, 127) if chr(c) in G]
EXTRA = ['«', '»', '…', 'œ', 'æ', 'ç', 'Ç'] + list(ACCENTED)
CODE = {}
for ch in CHARS:
    CODE[ch] = ord(ch)
for i, ch in enumerate(EXTRA):
    CODE[ch] = 128 + i
CODE["’"] = CODE["'"]
W = [0] * 256                              # ink width of each code (0 = no glyph)
GL = [[0] * GH for _ in range(256)]        # 12 row bytes, bit 7 = left pixel
for ch, c in CODE.items():
    if ch == '’': continue
    bm = bitmap(ch)
    W[c] = len(bm[0])
    assert W[c] <= 7, ch
    GL[c] = [sum(1 << (7 - i) for i, p in enumerate(r) if p == '#') for r in bm]
    assert GL[c][11] == 0, ch
W[NBSP] = 1                                # non-breaking space: an empty glyph INSIDE a word

# ------------------------------------------------------------------ kerning from the profiles
KMAX = 2


def profiles(c):
    right, left = [None] * GH, [None] * GH
    for r in range(GH):
        b = GL[c][r]
        if b:
            cols = [i for i in range(8) if b & (1 << (7 - i))]
            left[r], right[r] = cols[0], cols[-1]
    return left, right


PROF = {c: profiles(c) for c in set(CODE.values())}


def kern_pair(a, b):
    la, ra = PROF[a]
    lb, _ = PROF[b]
    gap = None
    for r in range(GH):
        if ra[r] is None:
            continue
        near = [lb[q] for q in (r - 1, r, r + 1) if 0 <= q < GH and lb[q] is not None]
        if not near:
            continue
        g = (W[a] - 1 - ra[r]) + 1 + min(near)      # empty columns between the two inks on this row
        gap = g if gap is None else min(gap, g)
    if gap is None:
        return 0
    return max(0, min(KMAX, gap - 1))


KERN = {}
codes = sorted(set(CODE.values()))
for a in codes:
    for b in codes:
        k = kern_pair(a, b)
        if k:
            KERN[(a, b)] = k


def kern(a, b):
    return KERN.get((a, b), 0)


# ------------------------------------------------------------------ the texts (original, French typography)
HEADER = ['Police à chasse variable', 'éèêëàâçùûôîïœ «»… ÀÉÇ']
STORY = (
 "Le gardien du phare monta les cent douze marches, comme chaque soir. « Encore une nuit sans bateau », "
 "murmura-t-il en essuyant la lentille. Au loin, la mer s’agitait sous un ciel d’été couleur d’ardoise.\f"
 "Soudain, une lueur vacilla près des récifs. Était-ce un navire ? Une barque égarée ? Il saisit sa "
 "longue-vue, retint son souffle… et aperçut une voile déchirée qui dérivait vers les rochers.\f"
 "« Tiens bon ! » cria-t-il, bien qu’aucune voix ne pût porter si loin. Il fit tourner le grand miroir "
 "à la main, deux fois, trois fois, pour tracer dans la brume un chemin de lumière.\f"
 "La barque vira de bord. Lentement, très lentement, elle contourna l’écueil et glissa vers la crique. "
 "À l’aube, un vieux pêcheur frappa à sa porte, trempé jusqu’aux os mais vivant.\f"
 "« Où ai-je déjà vu ce visage ? » se demanda le gardien. Le pêcheur sourit : « Il y a quarante ans, "
 "c’est moi qui t’ai appris à allumer ce phare. Ce soir, tu m’as rendu la pareille. »\f"
 "Ils burent un café brûlant, sans un mot de plus. Dehors, les mouettes criaient ; la mer, calmée, "
 "brillait comme une pièce neuve.\nFin de l’histoire… et l’on recommence !"
)                                                     # the END code is the last page break


def french_spaces(s):
    for p in ('!', '?', ':', ';', '»'):
        s = s.replace(' ' + p, '\u00a0' + p)
    return s.replace('« ', '«\u00a0')


def encode(s):
    out = []
    for ch in french_spaces(s):
        if ch == '\f': out.append(FF)
        elif ch == '\n': out.append(NL)
        elif ch == ' ': out.append(32)
        elif ch == '\u00a0': out.append(NBSP)
        elif ch in CODE: out.append(CODE[ch])
        else: raise SystemExit(f'character without glyph: {ch!r}')
    return out


def delay_after(c):
    if c in (CODE['.'], CODE['!'], CODE['?'], CODE['…']): return 14
    if c in (CODE[','], CODE[';'], CODE[':']): return 7
    return 2


# ------------------------------------------------------------------ the EXACT layout the console runs
class Layout:
    """State machine of the console (main.c step()): one call = one glyph drawn, or the page full."""
    def __init__(self, text, pos=0):
        self.t, self.pos = text, pos
        self.x, self.line, self.prev, self.full = XSTART, 0, 0, 0
        self.drawn = []                    # (code, x, y)

    def word_width(self, p):
        w, prev = 0, 0
        while self.t[p] not in (32, NL, FF, END):
            c = self.t[p]
            if prev:
                w += W[prev] + 1 - kern(prev, c)
            prev = c; p += 1
        return w + (W[prev] if prev else 0)

    def step(self):
        while True:
            c = self.t[self.pos]
            if c == END:
                self.pos = 0; self.full = 1; return
            if c == FF:
                self.pos += 1; self.full = 1; return
            if c == NL:
                self.pos += 1; self.line += 1; self.x = XSTART; self.prev = 0
                if self.line == BOX_LINES: self.full = 1; return
                continue
            if c == 32:
                self.pos += 1
                if self.x != XSTART: self.x += SPACE_ADV
                self.prev = 0
                continue
            if not self.prev:                                  # start of a word: does it fit?
                if self.x != XSTART and self.x + self.word_width(self.pos) > XLIM:
                    self.line += 1; self.x = XSTART
                    if self.line == BOX_LINES: self.full = 1; return
            else:
                self.x -= kern(self.prev, c)
            self.drawn.append((c, self.x, self.line * LINE_H))
            self.x += W[c] + 1
            self.prev = c; self.pos += 1
            return


def render(drawn, wcells, hcells):
    """canvas of colour indices (0, 1 = shadow, 3 = ink), OR = max."""
    img = [[0] * (wcells * 8) for _ in range(hcells * 8)]
    for c, x, y in drawn:
        for r in range(GH):
            b = GL[c][r]
            for i in range(8):
                if b & (1 << (7 - i)):
                    xx, yy = x + i, y + r
                    if 0 <= xx < wcells * 8 and yy < hcells * 8:
                        img[yy][xx] = 3
                    if 0 <= xx + 1 < wcells * 8 and yy + 1 < hcells * 8:
                        img[yy + 1][xx + 1] = max(img[yy + 1][xx + 1], 1)
    return img


def header_drawn():
    out = []
    for li, s in enumerate(HEADER):
        x, prev = XSTART, 0
        for c in encode(s):
            if c in (32,):
                x += SPACE_ADV; prev = 0; continue
            if prev: x -= kern(prev, c)
            out.append((c, x, 3 + li * 14))
            x += W[c] + 1; prev = c
        assert x - 1 <= XLIM, s
    return out


# ------------------------------------------------------------------ plane 2: header band, sunset, the text box
def rgb12(c):
    return c[0] | (c[1] << 4) | (c[2] << 8)


BG_PAL = [
    [(0, 0, 0), (3, 1, 5), (0, 0, 0), (0, 0, 0)],              # 0 header band
    [(0, 0, 0), (1, 2, 6), (11, 12, 15), (0, 0, 2)],           # 1 the box: interior, light border, dark border
    [(0, 0, 0), (4, 2, 8), (0, 0, 0), (0, 0, 0)],
    [(0, 0, 0), (7, 3, 9), (0, 0, 0), (0, 0, 0)],
    [(0, 0, 0), (11, 4, 8), (0, 0, 0), (0, 0, 0)],
    [(0, 0, 0), (14, 7, 5), (0, 0, 0), (0, 0, 0)],
    [(0, 0, 0), (15, 11, 4), (0, 0, 0), (0, 0, 0)],
]
BACK = (15, 13, 7)                                            # background colour (below the sunset, around the box)
TXT_PAL = [[(0, 0, 0), (1, 1, 3), (0, 0, 0), (15, 15, 14)],    # plane 1 palette 0: box text, dark shadow
           [(0, 0, 0), (1, 0, 2), (0, 0, 0), (15, 13, 5)]]     # plane 1 palette 1: header, gold
BOX = (2, 90, 157, 149)                                       # outer rectangle of the box, pixels
RAD = 4


def box_index(x, y):
    x0, y0, x1, y1 = BOX
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return 0
    dx, dy = min(x - x0, x1 - x), min(y - y0, y1 - y)
    d = min(dx, dy)
    if dx < RAD and dy < RAD:
        dist = math.hypot(RAD - dx - 0.5, RAD - dy - 0.5)
        if dist > RAD: return 0
        d = int(RAD - dist)
    return {0: 3, 1: 2, 2: 3}.get(d, 1)


def plane2():
    tiles, tidx, bgmap = [], {}, []

    def tile_of(rows):
        key = tuple(tuple(r) for r in rows)
        if key not in tidx:
            tidx[key] = BG_BASE + len(tiles); tiles.append(rows)
        return tidx[key]
    solid = [[1] * 8 for _ in range(8)]
    for cy in range(19):
        for cx in range(32):
            if cx >= 20: bgmap.append(0); continue
            if cy <= 5:
                bgmap.append(tile_of(solid) | (0 << 9))
            elif cy <= 10:
                bgmap.append(tile_of(solid) | ((cy - 4) << 9))
            else:
                rows = [[box_index(cx * 8 + i, cy * 8 + r) for i in range(8)] for r in range(8)]
                bgmap.append(tile_of(rows) | (1 << 9))
    words = []
    for t in tiles:
        for r in t:
            words.append(sum(v << (14 - 2 * i) for i, v in enumerate(r)))
    assert BG_BASE + len(tiles) <= HB
    return words, bgmap, len(tiles)


def plane2_colour(x, y):
    """the colour plane 2 shows at screen pixel (x, y) (for the reference picture)."""
    cy = y // 8
    if cy <= 5: return BG_PAL[0][1]
    if cy <= 10: return BG_PAL[cy - 4][1]
    i = box_index(x, y)
    return BACK if i == 0 else BG_PAL[1][i]


ARROW_TILE = ['..3333..', '..3113..', '33311333', '31111113', '.311113.', '..3113..', '...33...', '........']


def main():
    text = encode(STORY) + [END]
    for p, c in enumerate(text):                               # every word must fit on one line
        if c not in (32, NL, FF, END) and (p == 0 or text[p - 1] in (32, NL, FF)):
            assert XSTART + Layout(text).word_width(p) <= XLIM, p
    words, bgmap, nbg = plane2()
    # statistics: pages, characters per line
    lay, pages, lines = Layout(text), 0, []
    while True:
        lay.step()
        if lay.full:
            pages += 1
            if lay.pos == 0: break
            lay = Layout(text, lay.pos)
    hd = header_drawn()
    o = []
    o.append('/* Generated by generate.py (proportional-font). */')
    o.append(f'#define CB {CB}\n#define HB {HB}\n#define CW {CW}\n#define ARROW {ARROW}\n#define XSTART {XSTART}')
    o.append(f'#define XLIM {XLIM}\n#define SPACE_ADV {SPACE_ADV}\n#define LINE_H {LINE_H}\n#define BOX_LINES {BOX_LINES}')
    o.append(f'#define NBG {nbg}\n#define NL {NL}\n#define FF {FF}\n#define CEND {END}')
    o.append(f'#define CDOT {CODE["."]}\n#define CBANG {CODE["!"]}\n#define CQUE {CODE["?"]}\n#define CELL {CODE["…"]}')
    o.append(f'#define CCOM {CODE[","]}\n#define CSEMI {CODE[";"]}\n#define CCOL {CODE[":"]}')

    def arr(t, name, vals, per=16):
        o.append(f'const {t} {name}[{len(vals)}] = {{')
        for i in range(0, len(vals), per):
            o.append('  ' + ', '.join(str(v) for v in vals[i:i + per]) + ',')
        o.append('};')
    exp = [sum(3 << (14 - 2 * i) for i in range(8) if b & (1 << (7 - i))) for b in range(256)]
    arr('u8', 'GW', W)
    arr('u8', 'GL', [v for c in range(256) for v in GL[c]])
    # kerning: a dense square table (glyphs x glyphs, 1 byte) -> O(1) in the VBlank; index 0 = no glyph
    dense = [0] + sorted(c for c in range(256) if W[c])
    gi = [0] * 256
    for i, c in enumerate(dense): gi[c] = i
    ng = len(dense)
    o.append(f'#define NG {ng}')
    arr('u8', 'GI', gi)
    arr('u16', 'KRO', [gi[c] * ng for c in range(256)])      # start of the kerning row of c in KT
    arr('u16', 'PSO', [gi[c] * 8 * 24 for c in range(256)])  # its pre-shifted glyphs in PS (words)
    arr('u8', 'KT', [kern(a, b) if a and b else 0 for a in dense for b in dense], 32)
    # every glyph pre-shifted by 0..7 pixels, shadow included: 12 rows x (left tile word, right tile word)
    ps = []
    for c in dense:
        for p in range(8):
            prv = 0
            for r in range(GH):
                cu = GL[c][r]
                mg, ms = (cu << 8) >> p, (prv << 7) >> p
                ps.append(exp[mg >> 8] | (exp[ms >> 8] & 0x5555))
                ps.append(exp[mg & 255] | (exp[ms & 255] & 0x5555))
                prv = cu
    arr('u16', 'PS', ps)
    # rows actually touched (ink or shadow) of each glyph: the blit skips the empty ones
    r0, rn = [0] * 256, [0] * 256
    for c in range(256):
        rows = [r for r in range(GH) if GL[c][r] or (r and GL[c][r - 1])]
        if rows: r0[c], rn[c] = rows[0], rows[-1] - rows[0] + 1
    arr('u8', 'GR0', r0); arr('u8', 'GRN', rn)
    arr('u8', 'TEXT', text)
    hcodes = []
    for c, x, y in hd: hcodes += [c, x, y]
    arr('u8', 'HDR', hcodes)
    o.append(f'#define NHDR {len(hd)}')
    arr('u16', 'BGTILES', words)
    arr('u16', 'BGMAP', bgmap)
    arr('u16', 'BGPAL', [rgb12(c) for p in BG_PAL for c in p])
    arr('u16', 'TXTPAL', [rgb12(c) for p in TXT_PAL for c in p])
    o.append(f'#define BACKCOL {rgb12(BACK)}')
    arr('u16', 'ARRTILE', [sum(int(v.replace('.', '0')) << (14 - 2 * i) for i, v in enumerate(r)) for r in ARROW_TILE])
    o.append('')
    p = HERE / 'src/assets.h'
    p.with_suffix('.tmp').write_bytes('\r\n'.join(o).encode('ascii'))
    p.with_suffix('.tmp').replace(p)
    print(f'[generate] glyphs {sum(1 for c in range(256) if W[c])}, kerning pairs {len(KERN)}, text {len(text)} bytes, '
          f'{pages} pages, plane-2 tiles {nbg}')


if __name__ == '__main__':
    main()
