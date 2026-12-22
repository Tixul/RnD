"""Data of the demo: build/ile0.bin, ile1.bin (3 pages), page1/2.bin (PROJ + rays), rows.bin (2 views), objets.bin, joueur.bin; src/data.h."""
import math, runpy, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]; B = HERE / 'build'; sys.path.insert(0, str(HERE)); import generate as G, epreuves as EP
def tile(px): return b''.join(int(sum(int(px[y][x]) << (14 - 2 * x) for x in range(8))).to_bytes(2, 'little') for y in range(8))
def tiles(a): a = np.asarray(a); return b''.join(tile(a[r:r + 8, c:c + 8]) for r in range(0, a.shape[0], 8) for c in range(0, a.shape[1], 8))
def sample(f, ww, hh, sx, sy, n=4, need=.5, edge=False):   # f(x, y) in pixels around the centre
    o = np.zeros((hh, ww), int)
    for y in range(hh):
        for x in range(ww):
            c = [f((x + (i + .5) / n - ww / 2) * sx, (y + (j + .5) / n - hh / 2) * sy) for i in range(n) for j in range(n)]; nz = [v for v in c if v]
            if len(nz) >= need * n * n: o[y, x] = max(set(nz), key=nz.count)
    if edge: P = np.pad(o, 1); o = np.where((o == 0) & ((P[1:-1, :-2] > 0) | (P[1:-1, 2:] > 0) | (P[:-2, 1:-1] > 0) | (P[2:, 1:-1] > 0)), 1, o)
    return o
def balloon(x, y):
    a = math.hypot(x / .74, (y + .24) / .74); t = (y - .30) / .32
    if .74 < y < .98 and abs(x) < .17: return 1
    if .5 < y <= .74 and abs(abs(x) - .15) < .035: return 1
    if a < 1 or (0 <= t < 1 and abs(x) < .55 * (1 - t) + .14):
        s = x / max(.12, math.sqrt(max(.02, 1 - ((y + .24) / .74) ** 2)) * .74 if y < .3 else .55 * (1 - t) + .14)
        return 1 if s > .82 or a > .97 and y < .3 else 3 if abs(s) < .22 or -.8 < s < -.55 else 2
    return 0
def ring(x, y):
    r = math.hypot(x, y)
    return 0 if r > .99 or r < .70 else 1 if r > .93 or r < .76 else 3 if (x + y < -.2 or r > .87 and y < .2) else 2
def thermal(x, y):                              # three white chevrons going up
    for k in (-.62, 0, .62):
        d = y - k - abs(x) * .75 + .18
        if abs(d) < .17 and abs(x) < .72: return 3 if abs(d) < .10 else 1
    return 0
SIZES = [9, 10, 12, 14, 16, 18, 20, 23, 26, 29, 32]
def cristal(x, y):                              # VOXEL_HORIZON: the crystal lying on the ground (replaces the balloon), tip up
    y = y * 1.02; w = .46 * (1 - (-.35 - y) / .6) if y < -.35 else .46 * (1 - (y + .35) / 1.3)
    if abs(x) > w or y < -.95 or y > .95: return 0
    if abs(x) > w - .11 or y > .86: return 1
    return 3 if (x < -.05 and y < .3) or abs(y + .35) < .05 else 2
(B / 'objets.bin').write_bytes(b''.join(tiles(sample(f, 32, 32, 2 / s, 2 / s)) for f in (ring, cristal, thermal) for s in SIZES))
def turned(f, deg, cy=0):
    ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return lambda x, y: f(x * ca + (y - cy) * sa, -x * sa + (y - cy) * ca)
def plane(x, y):                                # biplane seen from behind
    a = abs(x)
    if a < .8 and -6.5 < y < -1: return 3
    if a < 4.6 and abs(y + 1.6) < .8: return 3 if a > 3.4 else 2
    if math.hypot(x / 2.6, (y - .8) / 3) < 1: return 1 if y < -.9 else 2
    if a < 13 and abs(y - 2 + a * .10) < 1.05: return 3 if a > 9.6 else 2
    return 1 if abs(a - 3) < .6 and 2.6 < y < 6 else 0
def glider(x, y):                               # hang glider: big wing, pilot lying underneath
    a = abs(x); up = -6 + a * .42
    if a < 15.4 and up < y < up + 3.4 - a * .13: return 3 if int(a / 3.2) % 2 else 2
    if a < .5 and -3 < y < 3: return 1
    if abs(a - (y + 3) * .62) < .45 and -3 < y < 4: return 1
    return 1 if math.hypot(x / 2.2, (y - 4.6) / 1.9) < 1 and y > 3.4 else 2 if math.hypot(x / 1.5, (y - 2.7) / 1.5) < 1 else 0
def jet(fl):
    def f(x, y):                                # rocket man from behind: helmet, suit, two tanks, flames
        a = abs(x)
        if math.hypot(x / 2.7, (y + 8.2) / 2.8) < 1: return 3 if y < -8.6 and x < .6 else 2
        if .5 < a < 3.1 and -5.2 < y < 2: return 3 if a < 1.2 or y < -4.4 else 1
        if a < 3.6 and -5.6 < y < 2.6: return 2
        if 3.4 < a < 5.2 and -4.8 < y < .8: return 2
        if .5 < a < 3 and 2.4 <= y < 8.6: return 2 if y < 7.2 else 1
        if fl and 3.2 < a < 4.8 - (y - 1) * .12 and 1 < y < 5 + fl * 3.4: return 3
        return 0
    return f
def freefall(k):
    def f(x, y):                                # skydiver lying flat, arms and legs spread
        a = abs(x)
        if math.hypot(x / 2.2, (y + 4.4) / 2.2) < 1: return 3
        if a < 2.9 and -3 < y < 3.4: return 1 if a < 1.8 and y < 2 else 2
        if 2 < a < 8.4 and abs(y + 2 + (a - 2) * (.55 + .08 * k)) < 1.15: return 3 if a > 7 else 2
        return (3 if y > 8.4 else 2) if 2.8 < y < 9.8 and abs(a - 1.6 - (y - 2.8) * (.5 + .06 * k)) < 1.15 else 0
    return f
def chute(x, y):                                # canopy and parachutist
    a = abs(x)
    if y < -2.2 and math.hypot(x / 13.5, (y + 1.8) / 9.4) < 1 and y < -3.4 + 1.1 * abs(math.sin(x * .7)): return (3 if int((x + 13.5) / 4.5) % 2 else 2) if y > -10.4 or a > 6 else 3
    if -3.4 < y < 5 and abs(a - 11 * (5 - y) / 8.4) < .38: return 1
    if math.hypot(x / 1.6, (y - 5.4) / 1.6) < 1: return 3
    return 1 if a < 1.8 and 6.4 < y < 11 else 0
S = lambda f: sample(f, 32, 24, 1, 1, 4, .36, True); T0 = (-32, -16, 0, 16, 32)
# VOXEL_HORIZON: the adventurer of the tile bank (p02_aventurier.py), FROM BEHIND: idle 2 + walk 4 frames, 3 layers.
# joueur.bin: 6 frames of 336 bytes (21 tiles); JSPR: per frame 23 slots (12 of layer A, 11 of layers B then C):
# tile 0..20 or 255 (empty), x, y in the 24 x 32 square.
import p02_aventurier as AV
jb, jspr = b'', []
for g, _ in AV.POSES['attente_haut'] + AV.POSES['marche_haut']:
    cs = [c[:32, :24] for c in AV.calques(g)]; ent = [[], []]; tl = []
    for li, c in enumerate(cs):
        for ty in range(4):
            for tx in range(3):
                a = c[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
                if a.any(): ent[min(li, 1)].append((len(tl), tx * 8, ty * 8 | li << 6)); tl.append(tile(a))
    assert len(ent[0]) <= 12 and len(ent[1]) <= 11 and len(tl) <= 21, (len(ent[0]), len(ent[1]))
    jb += b''.join(tl) + bytes(336 - 16 * len(tl))
    for e, n in ((ent[0], 12), (ent[1], 11)): jspr += [v for q in e + [(255, 0, 0)] * (n - len(e)) for v in q]
(B / 'joueur.bin').write_bytes(jb)
NB_A = [sum(1 for k in range(12) if jspr[i * 69 + k * 3] != 255) for i in range(6)]
FR = []
def cloud():
    px = np.zeros((16, 32), int); bl = ((6, 11.5, 3.6), (11, 10.5, 4.6), (16, 8, 6.6), (21, 10.5, 4.6), (26, 11.5, 3.6))   # symmetrical: half the tiles
    for y in range(16):
        for x in range(32):
            if min(math.hypot((x - bx) * .8, (y - by) * 1.25) - br * .8 for bx, by, br in bl) < 0 and y < 14: px[y, x] = 3 if min(math.hypot((x - bx + 1.5) * .8, (y - by + 2) * 1.25) - br * .62 for bx, by, br in bl) < 0 else 2
    return tiles(np.maximum(px, px[:, ::-1])[:, :16])
D8 = lambda *r: tile([[int(c) for c in s] for s in r])
MISC = D8('00011000', '01133110', '01200210', '13000021', '13000021', '01200210', '01122110', '00011000') + D8('00010000', '00131000', '01323100', '13322310', '13322210', '01322100', '00121000', '00010000') + D8('00011000', '00133100', '01311310', '13100131', '11033011', '01300310', '13000031', '10000001') \
    + D8('00000000', '00011000', '00133100', '01333310', '01333310', '00133100', '00011000', '00000000') + D8('00010000', '00131000', '01333100', '13333310', '11333110', '00131000', '00131000', '00111000') + D8('11111110', '13333310', '01333310', '00133310', '01333310', '13331110', '01310010', '00100000') + D8('00010000', '00011000', '11113100', '13333310', '11113100', '00011000', '00010000', '00000000') \
    + D8('00000000', '00000001', '00000111', '01111111', '11111111', '00001111', '00000011', '00000000')
FONT = runpy.run_path(str(HERE / 'tools/make_font.py'), run_name='gen')['GLYPHS']
def glyph(ch, bg): return tile([[3 * int(c) or bg for c in '0' + r + '00'] for r in FONT.get(ch, ['00000'] * 7) + ['00000']])
def logo(word):                                 # double-size letters, dark outline, gradient
    px = np.zeros((24, 160), int); x = 80 - len(word) * 9
    for ch in word:
        for r, row in enumerate(FONT[ch]):
            for c, b in enumerate(row):
                if b == '1': px[4 + r * 2:6 + r * 2, x + c * 3:x + c * 3 + 3] = 3 if r < 4 else 2
        x += 18
    P = np.pad(px, 1); return tiles(np.where((px == 0) & (sum((np.roll(np.roll(P, i, 0), j, 1)[1:-1, 1:-1] > 0) for i in (-1, 0, 1) for j in (-1, 0, 1)) > 0), 1, px))
def arr(t, n, v): v = list(v); return f'static const {t} __far {n}[] = {{\n' + ',\n'.join(','.join(str(x) for x in v[i:i + 24]) for i in range(0, len(v), 24)) + '\n};\n'
rows = b''.join(t['rows'].tobytes() for t in (G.T, G.T2)); (B / 'rows.bin').write_bytes(rows); [(B / f'page{i + 1}.bin').write_bytes(t['page'].tobytes()) for i, t in enumerate((G.T, G.T2))]
mini, depart, sites, iles = b'', [], [], []
for n in (0, 1):
    w, E = EP.ile(n); (B / f'ile{n}.bin').write_bytes(b''.join(w[k].tobytes() for k in ('hm', 'fam', 'loin'))); (B / f'tex{n}.bin').write_bytes(b''.join(w['tex'][j:j + 256, i:i + 256].tobytes() for j in (0, 256) for i in (0, 256))); q = np.zeros((24, 24), int)
    iles.append((w, E))
    for y in range(24):
        for x in range(24): h = w['hm'][y * 256 // 24:(y + 1) * 256 // 24, x * 256 // 24:(x + 1) * 256 // 24]; q[y, x] = 1 if (h == 0).mean() > .5 else 3 if h.mean() > 26 else 2
    mini += tiles(q); sites += [*E['piste'], *E['cible']]
    for k in ('AVION', 'DELTA', 'JET', 'PARA'): o = E[k]['obj']; assert len(o) <= 6; depart += [*E[k]['depart'], len(o), *(v for t in o for v in t), *[0] * (24 - 3 * len(o))]
o = np.full((8, 256, 256), 255, np.uint8)
for i in range(len(G.J)): o[i // 3, :, 80 * (i % 3):80 * (i % 3) + 80] = np.frombuffer(G.PAS[:, :, i].astype('<u4').tobytes(), np.uint8).reshape(256, 80)
(B / 'pas.bin').write_bytes(o[:7].tobytes()); (B / 'pas2.bin').write_bytes(o[7].tobytes())
import decor as DC; DC.ecrit(iles, B / 'decor.bin')
pals = [v for p in G.palettes() + G.palettes(**G.SOIR) for v in p]; ciel = [v for kw in ({}, G.CIEL2) for h in (G.HOR, G.HOR2) for v in G.backdrop(**kw, HOR=h)[:112] + [0x311] * 8]
vag = np.array([(G.backdrop(**kw, HOR=h, h=n, phase=f * G.VAGUE / G.PHASES)[:112] + [0x311] * 8) for kw in ({}, G.CIEL2) for h in (G.HOR, G.HOR2) for n in G.NIV for f in range(G.PHASES)], '<u2'); (B / 'vagues.bin').write_bytes(vag.tobytes()); assert vag.nbytes <= 0x50000
kpal = [(((f >> 1 if k > G.KT else f & 1) << 3 | G.BAND[min(max(k - 1, 0), G.NZ - 1)]) << 1) | s for s in (0, 1) for f in range(4) for k in range(32)]
s = '/* written by tools/make_data.py */\n' + arr('u16', 'PALS', pals) + arr('u16', 'CIEL', ciel) + arr('u8', 'KPAL', kpal) + arr('u8', 'KSOL', [v for K in (G.KFLAT, G.KFLAT2) for t in K for v in t]) \
  + arr('u8', 'NUAGE', cloud()) + arr('u8', 'MINI', mini) + arr('u8', 'DIVERS', MISC) + arr('u8', 'CHIFFRES', b''.join(glyph(c, 0) for c in '0123456789/:')) + arr('u8', 'POLICE', b''.join(glyph(chr(c), 2) for c in range(32, 96))) + arr('u8', 'LOGO', logo('HORIZON')) \
  + arr('u8', 'DECOTUILE', b''.join(tile(t) for t in DC.TUILES)) + arr('u16', 'DECOPAL', [v for i in DC.PALS for p in i for v in (0, *p)]) \
  + arr('u8', 'JSPR', jspr) + arr('u16', 'APAL', [*AV.PAL_A, *AV.PAL_B, *AV.PAL_C]) + arr('u16', 'DEPART', depart) + arr('u16', 'SITES', sites) + arr('short', 'SIN', [round(256 * math.sin(i * math.pi / 128)) for i in range(256)]) + arr('u16', 'INV', [0] * 16 + [min(32000, round(131072 / z)) for z in range(16, 1281)]) \
  + arr('u8', 'TAILLE', [sum(512 / max(z / 2, .5) >= t for t in SIZES) for z in range(0, 324)]) \
  + arr('u32', 'PASTAB', [G.ou_pas(i) for m in range(1, G.MT + 1) for i in (G.JN[2 * m], G.JN[m])]) \
  + arr('u16', 'MINFS', [32 * v for v in G.MINFS]) \
  + f"#define HMAX {max(int(w['hm'].max()) for w, _ in iles)}\n#define MT {G.MT}\n#define MINF {G.MINF}\n#define NIVEAUX {len(G.NIV)}\n#define PHASES {G.PHASES}\n#define TOPL {G.TOPL}\n#define VUE {G.H}\n#define HZ1 {G.TOPL + G.H - G.HOR}\n#define HZ2 ({G.TOPL + G.H - G.HOR2})\n#define SETA {G.SETA}\n#define SETB {G.SETB}\n#define ROWS 0x{G.ROWS:X}\n"
(HERE / 'src/data.h').write_text(s)
