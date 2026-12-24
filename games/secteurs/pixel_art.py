"""SECTEURS: the enemies and pickups, drawn by hand in pixel art (after concepts made with an image generator).
. = transparent, 1 = dark (outline), 2 = the wall's grey, 3 = the type's colour (obj_gen.py: TYPES).
A texel is about twice as WIDE as tall on screen (columns of 4 px): draw narrow.
A row shorter than the width is centred; the drawing sits at the BOTTOM (feet on the floor)."""

PIX = {
    'garde': """
1111
133331
13333331
13333331
11111111
13111131
13333331
133331
1113333111
133333333331
13333333333321
13331333313321
13333333333321
11111111111111
13333333312221
11111111111111
13333333333321
133333333321
133313333321
133333333321
11111111111
13333333331
.133331133331.
.133331133331.
.133331133331.
.133331133331.
.133331133331.
.113311113311.
.133331133331.
.133331133331.
.133331133331.
.133331133331.
.133331133331.
11333311333311
11333311333311
11111111111111
""",
    'chien': """
11111
1333331
133333331
133333331
133333331
131131131
131131131
131131131
133313331
133333331
.1313131.
..11111..
...1112222111...
..133121211331..
.133..1212..331.
.133..1212..331.
133...1221...331
13....1111....31
13...133331...31
13..13311331..31
13.133....331.31
13.133....331.31
13133......33131
13133......33131
1133........3311
133..........331
11............11
""",
    'tourelle': """
1111
11333311
.1333333321.
.1333333321.
133333333321
133333333321
133333233321
133332333321
133333333221
133333333221
122233222221
131112311121
131112311121
131112311121
133123331221
133333333221
133332333221
133332233221
133333333221
133333333221
133111111221
133333333221
133333333221
.13333333221
.1333333221.
..13333221..
..11333211..
....1111....
....11......
............
............
............
""",
    'spectre': """
1111
11333311
.1333333321.
133333333321
133333333321
133333333321
133113311321
133113311321
133113311321
133333333321
133333333321
133331133321
133333333321
133333333321
133333333321
133333333321
133332233221
133321123221
133311113221
133312213221
133313313221
133312213221
133311113221
133333333221
133333333221
133333333221
133333333221
133333333221
133333332221
133333332221
133333332221
133333332221
133313331321
131311313131
1.1.11.1.1.1
""",
    'fusil': """
........111.
111111111331
133333333331
111111112331
.......13331
......133331
......11111.
""",
    'cartouches': """
11111111
13311331
13311331
13311331
13311331
11111111
12211221
11111111
""",
    'cle': """
..1111..
.133331.
.13..31.
.13..31.
.133331.
..1111..
...131..
...131..
...131..
...1331.
...131..
...1331.
...131..
...111..
""",
    'soin': """
..1111..
..1221..
..1331..
..1331..
.133331.
13333321
13133321
13333321
13333321
13333321
13333221
.133221.
..1111..
""",
    'munitions': """
11111111
12323231
12323231
11111111
13333331
13111131
13333331
13333321
12222221
11111111
""",
}


def grille(nom, tw, th):
    """the drawing -> a list of th rows of tw integers (0..3)"""
    lignes = [l for l in PIX[nom].strip('\n').split('\n')]
    assert len(lignes) <= th, (nom, len(lignes), th)
    out = []
    for l in lignes:
        assert len(l) <= tw, (nom, l, len(l), tw)
        g = (tw - len(l)) // 2
        l = '.' * g + l + '.' * (tw - len(l) - g)
        out.append([0 if c == '.' else int(c) for c in l])
    return [[0] * tw for _ in range(th - len(out))] + out


# ------------------------------------------------------------------ the 2nd pose (obj.c dessine: walking, or eyes lit)
def _monte(g, r0, c0, c1, k):
    """columns [c0, c1) of the rows >= r0 (from the top) moved up by k: the raised leg"""
    g = [r[:] for r in g]
    for c in range(c0, c1):
        col = [g[r][c] for r in range(r0, len(g))]; col = col[k:] + [0] * k
        for i, r in enumerate(range(r0, len(g))): g[r][c] = col[i]
    return g


def variante(nom, tw, th):
    """the 2nd pose of nom, same size as grille(nom, tw, th)"""
    g = grille(nom, tw, th); haut = th - len(PIX[nom].strip('\n').split('\n'))   # first row of the drawing
    if nom == 'garde': return _monte(g, haut + 22, 0, 7, 2)            # the left leg raised
    if nom == 'chien':                                                  # crouched: 2 repeated rows fewer
        assert g[haut + 20] == g[haut + 21] and g[haut + 22] == g[haut + 23]
        return [[0] * tw, [0] * tw] + g[:haut + 21] + g[haut + 22:haut + 23] + g[haut + 24:]
    if nom == 'spectre':                                                # the fringe waves
        for k, l in enumerate(('133133313321', '113131131311', '.1.1.11.1.1.')):
            g[th - 3 + k] = [0 if c == '.' else int(c) for c in l]
        return g
    if nom == 'tourelle':                                               # the eyes light up (it just fired)
        for r in (11, 12, 13): g[haut + r][3] = g[haut + r][8] = 3
        return g
    raise KeyError(nom)
