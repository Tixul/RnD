"""The fine texture of an island: 512 x 512 bytes, one byte = 4 pixels wide (2 bits each) = half a texel of the map.
The grain lives in the pattern of the byte; the shapes (furrows, hedges, lines, strata) in the layout of the bytes.
peint(w, e) adds to the world: tex (512 x 512), loin (256 x 256, 4 pixels plain or of medium grain), fam (0 / 32)."""
import numpy as np
import generate as G
N, K = 256, 2; n = N * K; W = lambda a: (a + 128) % N - 128
def B(s): return sum(int(c) << (6 - 2 * i) for i, c in enumerate(s))
def semis(pas, g, x, y):                         # one random point per cell: distance to the nearest
    P = np.random.default_rng(g).random((n // pas, n // pas, 2)); best = np.full((n, n), 99.); ou = np.zeros((n, n)); m = n // pas
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            cj, ci = (y // pas + j) % m, (x // pas + i) % m; d = np.hypot(x - (x // pas + i + P[cj, ci, 0]) * pas, y - (y // pas + j + P[cj, ci, 1]) * pas); t = d < best; best = np.where(t, d, best); ou = np.where(t, cj * m + ci, ou)
    return best, ou.astype(int)
def peint(w, e):
    y, x = np.mgrid[0:n, 0:n]; r = np.random.default_rng(3); u, v = (x + .5) / K, (y + .5) / K; f = lambda p, a: a * G.noise(r, p, x / K, y / K); al = r.random((n, n)); hm = w['hm'].astype(int)
    dx, dy = f(64, 1.3) + f(128, .7), f(64, 1.3) + f(128, .7); m = w['near'][np.floor(v + dy).astype(int) % N, np.floor(u + dx).astype(int) % N].astype(int)   # edges softened by noise
    hh = hm[y // K, x // K]; m = np.where((m == 0) & (hh > 0), 3, m); o = np.zeros((n, n), int); fam = m >> 2
    choix = lambda L, q: np.array([B(s) for s in L])[np.minimum((q * len(L)).astype(int), len(L) - 1)]
    ombre = (np.roll(hm, 1, 1) + np.roll(hm, 1, 0) - 2 * hm)[y // K, x // K] > 2        # slope facing away from the sun
    # forest: round tree crowns, light in the sun, dark in between
    d, ou = semis(4, 1, x, y); cime = d < 1.15; o = np.where(m == 1, np.where(cime, choix(['1221', '1212', '2121'], al), choix(['1111', '1111', '1111', '1121'], al)), o)
    # grass: plain, tufts, a few flowers
    d2, _ = semis(8, 2, x, y); prairie = G.noise(np.random.default_rng(8), 10, x / K, y / K) > .22
    o = np.where(m == 2, np.where(d2 < .8, choix(['1212', '2112', '1121'], al), np.where(al > .985, B('2322'), np.where(prairie & (al < .35), choix(['2221', '2122'], al / .35), B('2222')))), o)
    o = np.where(m == 3, np.where(al > .95, B('3323'), np.where(np.sin((u * .8 + v * .6 + .6 * np.sin(u * .4)) * 1.9) > .95, B('3232'), B('3333'))), o)
    # rock: strata follow the altitude, cracks, scree
    st = np.sin(hh * .75 + 1.5 * np.sin(u * .45) + 1.5 * np.sin(v * .4)); fis, _ = semis(10, 7, x, y); q, _ = semis(10, 6, x, y); crac = np.abs(fis - q) < .35
    o = np.where(m == 5, np.where(crac, B('1111'), np.where(st > .62, choix(['2122', '2221', '2222'], al), np.where(al > .9, B('1211'), B('1111')))), o)
    o = np.where(m == 6, np.where(crac, choix(['1111', '1121'], al), np.where(st > .8, choix(['2122', '1221'], al), np.where(al > .94, B('2322'), B('2222')))), o)
    o = np.where(m == 7, np.where(crac & ombre, B('2222'), np.where(al > .95, B('3323'), B('3333'))), o)
    gr = (np.roll(hm, 1, 1) - np.roll(hm, -1, 1)) + (np.roll(hm, 1, 0) - np.roll(hm, -1, 0)); gr = G.M.blur(gr.astype(float), 1)[y // K, x // K] + 2.5 * np.sin(hh * .8 + 2 * np.sin(u * .35))    # snow: bluish hollows, white ridges
    o = np.where((m == 7) & (gr > 5), choix(['2222', '2223', '2322'], al), np.where((m == 7) & (gr > 3), choix(['3233', '3323', '3333'], al), o))
    # fields: plots of four crops, fine furrows, hedges
    PU, PV = 16, 12; dec = (v // PV).astype(int) % 2 * 8; cu, cv = ((u + dec) // PU).astype(int) % 16, (v // PV).astype(int) % 21; q = (cu * 7 + cv * 13 + cu * cv) % 8; plat = (m == 2) & (hh > 2) & (hh < 15) & (q < 6); s = np.where(cu + cv & 1, x, y)
    cult = np.select([q == 0, q == 1, q == 2, q == 3, q == 4], [np.where(s % 4 < 1, B('3232'), B('3333')), np.where(s % 4 < 1, B('1212'), B('2222')), np.where(s % 4 < 2, B('2323'), B('2222')), np.where((x % 4 < 2) & (y % 4 < 2), B('1111'), B('2222')), np.where(s % 6 < 1, B('2222'), B('3332'))], B('2222'))
    o = np.where(plat, cult, o); uu, vv = (u + dec) % PU, v % PV; haie = plat & ((uu < .9) | (vv < .9)) & (al < .86); o = np.where(haie, choix(['1111', '1112', '1211'], al / .86), o)
    # paths: sand with a shaded edge; shore: a line of foam
    # runway and target, to half a texel
    pu, pv, _ = e['piste']; tu, tv, _ = e['cible']; a, b = W(u - pu - .5), W(v - pv - .5); z = (np.abs(a) < 5) & (np.abs(b) < 25)
    axe = (np.abs(a) < .5) & (b % 6 < 3); bord = (np.abs(a) > 4.4) | (np.abs(b) > 24.4); seuil = (np.abs(np.abs(b) - 21.5) < 2) & (np.floor((a + 8) * 2) % 2 < 1) & (np.abs(a) < 3.6)
    o = np.where(z, np.where(axe | bord | seuil, B('3333'), np.where(al > .93, B('1211'), B('1111'))), o); fam = np.where(z, 1, fam)
    rr = np.hypot(W(u - tu - .5), W(v - tv - .5)); z = rr < 8.5; o = np.where(z, np.where((rr < 1.5) | (np.abs(rr - 4) < .8) | (rr > 7.2), B('3333'), B('1111')), o); fam = np.where(z, 1, fam)
    o = np.where(hh == 0, 0, o); w['tex'] = o.astype(np.uint8); w['loin'], fl = lointain(w, hm)
    # family of the tile: that of the texture seen from near
    q4 = sum((fam[j::2, i::2] * (o[j::2, i::2] > 0)) for j in (0, 1) for i in (0, 1)); q4 = np.where(q4 >= 2, 1, 0); mer = hm == 0
    for _ in range(4):                           # the edge of the sea takes the family of its shore
        k = sum(np.roll(q4 * ~mer, d, (0, 1)) for d in ((0, 1), (1, 0), (0, -1), (-1, 0))); c = sum(np.roll(~mer, d, (0, 1)).astype(int) for d in ((0, 1), (1, 0), (0, -1), (-1, 0))); q4 = np.where(mer & (c > 0), k * 2 >= c, q4); mer = mer & (c == 0)
    w['fam'] = (q4 * 32 + fl * 64).astype(np.uint8); return w
def lointain(w, hm):
    """The ground beyond 50 texels, 256 x 256: the light is already painted in. Slopes in sun and shade, snow on the ridges."""
    y, x = np.mgrid[0:N, 0:N]; r = np.random.default_rng(12); far = w['far'].astype(int); z = lambda p: G.noise(r, p, x, y); h = hm.astype(float); rug = h + (h > 10) * (5 * z(20) + 3 * z(40)); b = G.M.blur(rug, 1)
    s = (np.roll(b, 1, 1) - np.roll(b, -1, 1)) * .8 + (np.roll(b, 1, 0) - np.roll(b, -1, 0)) * .6; c = far & 3; roc = far > 3        # s > 0: faces north-west, in the shade
    neige = roc & (h + 5 * z(14) + s * .5 > 50); tr = lambda v, L, q: np.array([B(k) for k in L])[np.digitize(v, q)]
    haut = np.maximum.reduce([np.roll(h, (i, j), (0, 1)) for i in range(-12, 13, 3) for j in range(-12, 13, 3) if i * i + j * j < 150]); mont = haut > 27; roc = mont; neige &= mont      # the whole massif is mineral: no green tile on its sides
    c = np.where(~mont & (far > 3) & (far < 7), 1 + (far == 6), c); o = np.array([0, B('1111'), B('2222'), B('3333')])[c]; o = np.where((far == 1), tr(s, ['1212', '1111'], [-.8]), o)
    o = np.where(roc, tr(s + 1.2 * z(34) + (h % 9 < 2) * .9, ['2322', '2222', '1212', '1111'], [-3.6, .1, 1.7]), o); o = np.where(neige, tr(s + 1.5 * z(30), ['3333', '3232', '2222'], [1.2, 3.4]), o)
    al = r.random((N, N))
    for a, L in (('1212', ['1212', '2121', '1221', '1121']), ('3232', ['3232', '2323', '3323', '2332']), ('2322', ['2222', '2222', '2232', '2322'])):      # same tone, the grain changes from cell to cell
        o = np.where(o == B(a), np.array([B(s) for s in L])[(al * 4).astype(int)], o)
    return np.where(hm > 0, o, 0).astype(np.uint8), mont.astype(int)
PIX = lambda o: np.stack([o >> 6 & 3, o >> 4 & 3, o >> 2 & 3, o & 3], -1)
