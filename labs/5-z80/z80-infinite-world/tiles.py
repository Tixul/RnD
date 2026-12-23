"""z80-infinite-world: tiles and palettes of the world, 4 biomes.

Only PAIR palettes: palette (A, B) = [-, colour of A, colour of B, contour of the pair]. The 16
palettes of the plane hold the 4 biomes because the pairs are shared (deep/water and water/sand
everywhere; forest/rock and rock/snow between temperate and tundra):
  every tile of a biome uses the palette of a pair of levels:
    transition L/L+1 (mask 1..14)   pair (L, L+1), tile TR[mask]: 1 = L, 2 = L+1, 3 = contour
    full tile of level c            c = 0: pair (0, 1) colour 1 ; c >= 1: pair (c-1, c) colour 2
    decoration on level c           the same palette; drawn with the other colour and the contour
So the 14 transition tiles and the 2 full tiles serve every biome; only decorations are per biome.
Plain flat colours + pixel contours: what read well on the console screen.
"""
from world import NCLASS, NBIOME

MAT = {   # 12-bit colours (r, g, b nibbles)
    'deep': (1, 3, 8), 'water': (2, 6, 12), 'sand': (14, 13, 8),
    'grass': (7, 12, 3), 'forest': (3, 8, 2), 'rock': (8, 7, 6), 'snow': (15, 15, 15),
    'dunes': (15, 11, 5), 'scrub': (10, 10, 4), 'redrock': (12, 5, 3), 'plateau': (15, 8, 4),
    'tundra': (10, 12, 9),
    'ash': (7, 7, 7), 'burnt': (4, 3, 3), 'basalt': (2, 2, 3), 'lava': (15, 6, 1),
}
LEVELS = (   # biome -> material of levels 0..6
    ('deep', 'water', 'sand', 'ash', 'burnt', 'basalt', 'lava'),          # 0 volcano
    ('deep', 'water', 'sand', 'dunes', 'scrub', 'redrock', 'plateau'),    # 1 desert
    ('deep', 'water', 'sand', 'grass', 'forest', 'rock', 'snow'),         # 2 temperate
    ('deep', 'water', 'sand', 'tundra', 'forest', 'rock', 'snow'),        # 3 tundra
)
CONTOUR = {   # contour drawn on the upper side of each pair
    ('deep', 'water'): (5, 9, 14), ('water', 'sand'): (15, 15, 15),
    ('sand', 'grass'): (10, 11, 4), ('grass', 'forest'): (2, 5, 1), ('forest', 'rock'): (4, 4, 3),
    ('rock', 'snow'): (9, 10, 12),
    ('sand', 'dunes'): (12, 8, 3), ('dunes', 'scrub'): (6, 6, 2), ('scrub', 'redrock'): (6, 3, 2),
    ('redrock', 'plateau'): (8, 3, 2),
    ('sand', 'tundra'): (7, 8, 6), ('tundra', 'forest'): (2, 5, 1),
    ('sand', 'ash'): (4, 4, 4), ('ash', 'burnt'): (2, 2, 2), ('burnt', 'basalt'): (1, 1, 1),
    ('basalt', 'lava'): (15, 14, 6),
}
# decorations: '.' = the tile's own material, 'o' = the other material of the palette, 'k' = contour
DECO = {
    'deep': ['........', '........', '........', '...ooo..', '..o...o.', '........', '........', '........'],
    'water': ['........', '........', '.kk.....', 'k..kk...', '.....kk.', '........', '........', '........'],
    'sand': ['........', '........', '...kk...', '..kook..', '..kook..', '...kk...', '........', '........'],
    'grass': ['........', '..o.....', '.oko....', '..k..o..', '..k.oko.', '..k..k..', '..k..k..', '........'],
    'forest': ['...kk...', '..kook..', '.kooook.', 'kooooook', 'kooooook', '.kooook.', '..kkkk..', '...kk...'],
    'rock': ['........', '...kkk..', '..kooo k'.replace(' ', '.'), '.kooo.ok', '.kooo..k', '.k....kk',
             '..kkkkk.', '........'],
    'snow': ['........', '........', '...kk...', '..kook..', '.kooook.', '.kkkkkk.', '........', '........'],
    'dunes': ['........', '.oooo...', 'k....oo.', '.kkk....', '....oooo', '.oo.k...', 'k..k.kk.', '........'],
    'scrub': ['...k....', '...k..k.', 'k..k..k.', 'k.kk.kk.', 'kkk.kk..', '..kkk...', '...k....', '...k....'],
    'redrock': ['........', '...kkk..', '..k...k.', '.k.....k', '.k...k.k', '.k....kk', '..kkkkk.', '........'],
    'plateau': ['........', '.k......', '..k.....', '..kk....', '....k...', '....kk..', '......k.', '........'],
    'tundra': ['........', '........', '..k.....', '........', '.....k..', '...k....', '........', '........'],
    'ash': ['........', '........', '..k.....', '.kok....', '..k...k.', '.....kok', '......k.', '........'],
    'burnt': ['...k....', '.k.k.k..', '..kkk...', '...k....', '...k..k.', '...k.k..', '...kk...', '...k....'],
    'basalt': ['........', '.kkk....', '....k...', '....k...', '...k.kk.', '..k.....', '..k.....', '........'],
    'lava': ['........', '..ooo...', '.okkko..', '.okkko..', '..ooo...', '......o.', '.....oko', '......o.'],
}
DECO['forest_tundra'] = ['...k....', '..kok...', '..kok...', '.koook..', '.koook..', 'kooooook', '...k....',
                         '...k....']


def word(rgb):
    r, g, b = rgb
    return r | g << 4 | b << 8


def pairs():
    """Ordered list of the distinct pairs (16) and, per biome, the palette of each level pair."""
    lst = []
    for b in range(NBIOME):
        for lo in range(NCLASS - 1):
            p = (LEVELS[b][lo], LEVELS[b][lo + 1])
            if p not in lst:
                lst.append(p)
    assert len(lst) <= 16, lst
    pal_of = [[lst.index((LEVELS[b][lo], LEVELS[b][lo + 1])) for lo in range(NCLASS - 1)] for b in range(NBIOME)]
    return lst, pal_of


def palettes():
    lst, _ = pairs()
    return [[0, word(MAT[a]), word(MAT[b]), word(CONTOUR[(a, b)])] for a, b in lst]


def transition(mask):
    """8x8 indices for the L/L+1 transition: 1 = L, 2 = L+1, 3 = contour (upper side)."""
    c = [(mask >> i) & 1 for i in range(4)]            # tl, tr, bl, br

    def f(px, py):
        u, v = (px + 0.5) / 8, (py + 0.5) / 8
        return c[0] * (1 - u) * (1 - v) + c[1] * u * (1 - v) + c[2] * (1 - u) * v + c[3] * u * v

    out = []
    for y in range(8):
        row = []
        for x in range(8):
            if f(x, y) <= 0.5:
                row.append(1)
            elif any(f(x + dx, y + dy) <= 0.5 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                row.append(3)
            else:
                row.append(2)
        out.append(row)
    return out


def deco_pixels(pattern, own):
    other = 2 if own == 1 else 1
    return [[{'.': own, 'o': other, 'k': 3}[ch] for ch in r] for r in pattern]


def tile_list():
    """-> lut[biome][code] = (tile index among the world tiles, palette), tile pixel arrays."""
    tiles, index = [], {}

    def add(px):
        key = tuple(map(tuple, px))
        if key not in index:
            index[key] = len(tiles); tiles.append(px)
        return index[key]

    full1, full2 = add([[1] * 8 for _ in range(8)]), add([[2] * 8 for _ in range(8)])
    tr = {m: add(transition(m)) for m in range(1, 15)}
    _, pal_of = pairs()
    lut = []
    for b in range(NBIOME):
        d = {}
        for lo in range(NCLASS):
            own_pal, own = (pal_of[b][0], 1) if lo == 0 else (pal_of[b][lo - 1], 2)
            mat = LEVELS[b][lo]
            pat = DECO['forest_tundra'] if (b == 3 and mat == 'forest') else DECO[mat]
            d[lo * 16] = (full1 if own == 1 else full2, own_pal)
            d[lo * 16 + 15] = (add(deco_pixels(pat, own)), own_pal)
            if lo < NCLASS - 1:
                for m in range(1, 15):
                    d[lo * 16 + m] = (tr[m], pal_of[b][lo])
        lut.append(d)
    return lut, tiles


def tile_words(t):
    """8 words, leftmost pixel in the high bits (NGPC 2bpp)."""
    out = []
    for row in t:
        v = 0
        for p in row:
            v = (v << 2) | p
        out.append(v)
    return out


def render(cells_rows, scale=1):
    """cells_rows: rows of (code, biome) -> PIL image (previews)."""
    from PIL import Image
    lut, tl = tile_list()
    pals = palettes()
    h, w = len(cells_rows), len(cells_rows[0])
    img = Image.new('RGB', (w * 8, h * 8))
    px = img.load()
    for ty, row in enumerate(cells_rows):
        for tx, (cd, b) in enumerate(row):
            n, pal = lut[b][cd]
            for y in range(8):
                for x in range(8):
                    v = pals[pal][tl[n][y][x]]
                    px[tx * 8 + x, ty * 8 + y] = ((v & 15) * 17, (v >> 4 & 15) * 17, (v >> 8 & 15) * 17)
    if scale > 1:
        img = img.resize((w * 8 * scale, h * 8 * scale), Image.NEAREST)
    return img
