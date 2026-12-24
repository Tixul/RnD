"""SECTEURS - generator: the map (convex sectors, walls, portals), the 3 wall textures (16 x 64), the palette,
the background gradient (ceiling / floor), the sine table, the demo path.
Writes src/gen.h and build/gen.npz (read back by modele.py and the test bench).
World: y points UP, polygons turned CLOCKWISE (a wall seen from inside goes left to right); 64 units = 16 texels; walls <= 256 long."""
import math
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
SN = [round(math.sin(2 * math.pi * i / 1024) * 16384) for i in range(1024)]       # 1.14
def c12(r, g, b): return min(15, round(r * 15)) | min(15, round(g * 15)) << 4 | min(15, round(b * 15)) << 8
PAL = [0, c12(.13, .10, .09), c12(.52, .40, .30), c12(.88, .74, .54)] + [0] * 60

# ------------------------------------------------------------------ the LEVELS
# a level: its sectors (name, polygon, floor, ceiling, texture 0 brick / 1 stone / 2 metal), then:
# textures: 0 brick, 1 stone, 2 metal, 3 wood
#   portes (doors): [(sector, x, y, key)]: a DOOR sector (moving ceiling in RAM) that opens when you come near (centre x, y)
#            if you hold the key (bits: 1 red, 2 blue, 4 yellow; 0 = free); the demo opens them all
#   sombre (dark): {sector: light 0..2}; effets: {sector: 'pulse' | 'vacille' (flicker) | ('phare', i) (beacon)} (main.c lights)
#   sortie: the EXIT sector (entering it = next level; you can always fall into it)
#   depart: (x, y, angle 0..1023); demo: the demo path (at its end: the next level)
#   ascenseurs (lifts): [(sector, low, high)]: its FLOOR (in RAM) rises when entered from below, goes down when entered from
#            above (the sector you come from); outside it, it returns to the player's side (main.c)
#   metal: the rectangles whose solid walls get the metal texture (pillars); objets: [(type, x, y)] (TYPES)
TYPES = {'cle_rouge': 1, 'cle_bleue': 2, 'cle_jaune': 3, 'soin': 8, 'munitions': 9, 'fusil': 11, 'cartouches': 12, 'garde': 16, 'chien': 17, 'tourelle': 18, 'spectre': 19}
def octo(c, k=1):
    return [(c[0] + a * k // 2, c[1] + b * k // 2) for a, b in ((80, 193), (193, 80), (193, -80), (80, -193), (-80, -193), (-193, -80), (-193, 80), (-80, 193))]
def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
NIVEAUX = []
# ---- 1: THE FORT (the original map): door D is locked with the red key (in room Be, to the east); behind it,
#      the beacon ring and the pit: the EXIT (you jump into it)
D0 = (0, -353)
OUT = octo(D0, 2); INN = octo(D0, 1)
NIVEAUX.append(dict(nom='LE FORT', sect=[
    ('A',  rect(0, 0, 512, 384), 0, 192, 0),
    ('S1', rect(512, 128, 560, 256), 16, 192, 1),
    ('S2', rect(560, 128, 608, 256), 32, 208, 1),
    ('S3', rect(608, 128, 656, 256), 48, 224, 1),
    ('S4', rect(656, 128, 704, 256), 64, 240, 1),
    ('Bs', rect(704, 0, 1024, 160), 64, 256, 0),
    ('Bn', rect(704, 224, 1024, 384), 64, 256, 0),
    ('Bw', rect(704, 160, 832, 224), 64, 256, 0),
    ('Be', rect(896, 160, 1024, 224), 64, 256, 0),
    ('W',  rect(192, 384, 320, 400), 64, 128, 2),
    ('C',  rect(128, 400, 384, 640), -32, 192, 1),
    ('E',  [(-80, -160), (80, -160), (196, -15), (36, -15)], 0, 160, 2),
    ('D',  [(36, -15), (196, -15), (208, 0), (48, 0)], 0, 128, 2),
] + [(f'R{i}', [OUT[i], OUT[(i + 1) % 8], INN[(i + 1) % 8], INN[i]], 0, 160, 1) for i in range(8)] + [
    ('P',  INN[:], -64, 160, 1)],
    portes=[('D', 122, -8, 1)], sombre={f'R{i}': 1 for i in range(8)} | {'P': 1},
    effets={f'R{i}': ('phare', i) for i in range(8)} | {'P': 'pulse'}, sortie='P', depart=(100, 192, 0),
    metal=[(832, 160, 896, 224)],
    objets=[('cle_rouge', 960, 192), ('soin', 300, 300), ('munitions', 860, 320), ('garde', 860, 80), ('garde', 400, 100),
            ('chien', 0, -200), ('munitions', 130, -353)],
    demo=[(100, 192), (256, 320), (420, 192), (540, 192), (690, 192), (760, 100), (980, 90), (980, 300), (760, 300),
          (720, 192), (560, 192), (300, 100), (128, 40), (64, -80), (0, -200), (130, -300), (130, -420), (0, -500),
          (-130, -420), (-130, -300), (0, -200), (64, -80), (128, 60)]))
# ---- 2: THE CISTERNS: an entrance hall, a gallery going down into the CISTERN (3 x 3 cells around a big
#      pillar, flickering lights), the blue key on the platform to the west, the blue door to the east, the exit behind
NIVEAUX.append(dict(nom='LES CITERNES', sect=[
    ('H',  rect(0, 0, 384, 256), 0, 176, 1),
    ('M1', rect(-64, 64, 0, 192), 0, 192, 2),            # the LIFT (0 -> 96)
    ('M2', rect(-256, 64, -64, 192), 96, 224, 3),        # the balcony of the blue key
    ('N',  rect(128, 256, 256, 416), 0, 128, 0),
    ('T',  rect(128, 416, 256, 448), -24, 128, 1),
] + [(f'K{i}{j}', rect(x0, y0, x1, y1), -48, 192, 1)
     for i, (x0, x1) in enumerate(((-64, 96), (96, 256), (256, 448)))
     for j, (y0, y1) in enumerate(((448, 576), (576, 704), (704, 832))) if (i, j) != (1, 1)] + [
    ('D1', rect(448, 704, 480, 768), -48, 48, 2),
    ('X',  rect(480, 672, 672, 800), -48, 128, 2),
    ('XE', rect(672, 704, 736, 768), -48, 64, 2)],
    portes=[('D1', 464, 736, 2)], ascenseurs=[('M1', 0, 96)], sombre={'K00': 1, 'K02': 1, 'K20': 1, 'K22': 1, 'K01': 1, 'K21': 1, 'K10': 1, 'K12': 1, 'X': 1},
    effets={'K00': 'vacille', 'K21': 'vacille', 'K12': 'vacille', 'XE': 'pulse'}, sortie='XE', depart=(192, 96, 256),
    metal=[(96, 576, 256, 704)],
    objets=[('cle_bleue', -192, 128), ('soin', 320, 40), ('garde', 176, 380), ('garde', 0, 780), ('chien', 380, 500),
            ('munitions', 380, 800), ('tourelle', 600, 736), ('soin', 30, 640)],
    demo=[(192, 96), (-150, 128), (100, 128), (192, 200), (192, 400), (176, 512), (360, 512), (360, 736), (470, 736),
          (560, 736), (700, 736)]))
# ---- 3: THE TOWER: a spiral staircase of 8 steps around a column (beacon light), you enter from the east,
#      you climb one full turn; at the top, the footbridge and the exit; the entrance door opens without a key
OUT3 = octo((0, 0), 2); INN3 = octo((0, 0), 1)
FL3 = {1: 0, 2: 16, 3: 32, 4: 48, 5: 64, 6: 80, 7: 96, 0: 112}
NIVEAUX.append(dict(nom='LA TOUR', sect=[
    ('S',  rect(449, -192, 705, 192), 0, 224, 3),
    ('DP', rect(417, -64, 449, 64), 0, 96, 2),
    ('E',  rect(193, -80, 417, 80), 0, 160, 1),
] + [(f'R{i}', [OUT3[i], OUT3[(i + 1) % 8], INN3[(i + 1) % 8], INN3[i]], FL3[i], FL3[i] + 160, 1) for i in range(8)] + [
    ('B',  [(80, 193), (193, 80), (273, 160), (160, 273)], 112, 240, 2),
    ('XE', [(160, 273), (273, 160), (305, 192), (192, 305)], 112, 176, 2)],
    portes=[('DP', 433, 0, 0)], sombre={f'R{i}': 1 for i in range(8)},
    effets={f'R{i}': ('phare', i) for i in range(8)} | {'XE': 'pulse'}, sortie='XE', depart=(600, 0, 512),
    metal=[],
    objets=[('soin', 300, 0), ('garde', 0, -150), ('garde', -150, 0), ('chien', -88, 138), ('munitions', 200, 200),
            ('tourelle', 180, 180), ('fusil', 600, -140), ('cartouches', 640, 140)],
    demo=[(600, 0), (300, 0), (150, -20), (110, -110), (0, -150), (-110, -110), (-150, 0), (-110, 110), (0, 150),
          (110, 110), (200, 200), (230, 230)]))
# ---- 4: THE MINE: a timbered entrance, a long tunnel, the winch room (flickering light); the LIFT goes down
#      by 128 into the deep gallery (yellow key); the yellow door to the east, the exit behind
NIVEAUX.append(dict(nom='LA MINE', sect=[
    ('E0', rect(0, 0, 256, 192), 0, 160, 3),
    ('T1', rect(256, 64, 640, 128), 0, 112, 3),
    ('H',  rect(640, -64, 896, 256), 0, 192, 1),
    ('L',  rect(704, 256, 832, 320), -128, 120, 2),          # the LIFT (-128 <-> 0)
    ('G',  rect(640, 320, 896, 576), -128, 32, 1),
    ('DJ', rect(896, 64, 928, 128), 0, 96, 2),
    ('X',  rect(928, 0, 1120, 192), 0, 160, 3),
    ('XE', rect(1120, 64, 1184, 128), 0, 96, 2)],
    portes=[('DJ', 912, 96, 4)], ascenseurs=[('L', -128, 0)], sombre={'T1': 1, 'G': 2, 'L': 1},
    effets={'H': 'vacille', 'G': 'vacille', 'XE': 'pulse'}, sortie='XE', depart=(128, 96, 0), metal=[],
    objets=[('cle_jaune', 860, 540), ('soin', 200, 160), ('garde', 768, 100), ('chien', 450, 96), ('garde', 700, 500),
            ('tourelle', 860, 360), ('munitions', 1000, 160), ('garde', 1050, 40), ('spectre', 690, 380), ('spectre', 980, 60),
            ('cartouches', 830, 460), ('cartouches', 1080, 150)],
    demo=[(128, 96), (300, 96), (600, 96), (768, 96), (768, 288), (768, 400), (860, 520), (768, 400), (768, 288),
          (768, 128), (912, 96), (1024, 96), (1150, 96)]))
# ---- 5: THE TEMPLE: a courtyard of 3 x 3 cells around the altar (the 8 cells as a BEACON), a lift to the west
#      balcony (red key), the east room (blue key); the red door to the north, the corridor, the sanctuary, the blue door,
#      the exit = the END of the game (main.c gagne)
CASES = [(0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0), (0, 0), (0, 1)]          # the round of the courtyard
GX = [0, 192, 320, 512]
NIVEAUX.append(dict(nom='LE TEMPLE', sect=[
    (f'C{i}{j}', rect(GX[i], GX[j], GX[i + 1], GX[j + 1]), 0, 240, 0) for (i, j) in CASES] + [
    ('AU', rect(192, 192, 320, 320), 24, 240, 2),         # the altar
    ('L1', rect(-64, 192, 0, 320), 0, 192, 2),            # the LIFT (0 -> 96)
    ('B1', rect(-256, 128, -64, 384), 96, 224, 3),
    ('ER', rect(512, 192, 704, 320), 24, 160, 3),
    ('DR', rect(192, 512, 320, 544), 0, 128, 2),
    ('N',  rect(224, 544, 288, 736), 0, 128, 0),
    ('S',  rect(128, 736, 384, 928), 0, 224, 1),
    ('DB', rect(224, 928, 288, 960), 0, 96, 2),
    ('XE', rect(224, 960, 288, 1024), 0, 128, 2)],
    portes=[('DR', 256, 528, 1), ('DB', 256, 944, 2)], ascenseurs=[('L1', 0, 96)], sombre={'N': 1, 'S': 1, 'B1': 1},
    effets={f'C{i}{j}': ('phare', k) for k, (i, j) in enumerate(CASES)} | {'S': 'pulse', 'XE': 'pulse'},
    sortie='XE', depart=(256, 96, 256), metal=[],
    objets=[('cle_rouge', -192, 256), ('cle_bleue', 660, 256), ('soin', 450, 450), ('munitions', 60, 60), ('garde', 100, 450),
            ('garde', 420, 100), ('chien', 600, 220), ('tourelle', 256, 880), ('garde', 160, 800), ('garde', 350, 800),
            ('spectre', -120, 170), ('spectre', 400, 380), ('cartouches', 620, 290), ('cartouches', 256, 650)],
    demo=[(256, 96), (256, 256), (96, 256), (-32, 256), (-160, 256), (-32, 256), (96, 256), (256, 430), (256, 528),
          (256, 640), (256, 800), (256, 944), (256, 990)]))
EYE = 40

def aire(p): return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
def sur(a, b, p):                      # p strictly inside segment ab
    if p in (a, b): return False
    if (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]): return False
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])
def convexe(p):
    n = len(p)
    return all((p[(i + 1) % n][0] - p[i][0]) * (p[(i + 2) % n][1] - p[i][1]) - (p[(i + 1) % n][1] - p[i][1]) * (p[(i + 2) % n][0] - p[i][0]) <= 0 for i in range(n))
def construit(L):
    """a level -> its tables (the same as the old single map)"""
    SECT = list(L['sect']); noms = [s[0] for s in SECT]
    for k, s in enumerate(SECT):
        if aire(s[1]) > 0: SECT[k] = (s[0], s[1][::-1]) + s[2:]
        assert s[3] - s[2] <= 252, s[0]
        assert convexe(SECT[k][1]), ('secteur non convexe', L['nom'], s[0])
    TOUS = sorted({p for s in SECT for p in s[1]})
    # edge -> pieces: cut at the vertices of the other sectors (no T junction), then into equal parts <= 256
    MURS = []                              # (sector, a, b, u offset)
    for k, (nom, poly, fl, ce, tx) in enumerate(SECT):
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            pts = sorted([p for p in TOUS if sur(a, b, p)], key=lambda p: abs(p[0] - a[0]) + abs(p[1] - a[1]))
            pts = [a] + pts + [b]; cum = 0.0
            for j in range(len(pts) - 1):
                p, q = pts[j], pts[j + 1]; Ln = math.dist(p, q); n = math.ceil(Ln / 256)
                for m in range(n):
                    r = (p[0] + (q[0] - p[0]) * m // n, p[1] + (q[1] - p[1]) * m // n)
                    t = (p[0] + (q[0] - p[0]) * (m + 1) // n, p[1] + (q[1] - p[1]) * (m + 1) // n)
                    MURS.append((k, r, t, round(cum) % 64)); cum += math.dist(r, t)
    V = sorted({m[1] for m in MURS} | {m[2] for m in MURS}); VI = {p: i for i, p in enumerate(V)}
    COTE = {(m[1], m[2]): m[0] for m in MURS}
    portes = {p[0] for p in L['portes']}
    W1, W2, WN, WT, WU, WL, SW0, SNW, SFL, SCE = [], [], [], [], [], [], [], [], [], []
    for k, (nom, poly, fl, ce, tx) in enumerate(SECT):
        SW0.append(len(W1)); SFL.append(fl); SCE.append(ce)
        for (s, a, b, uo) in MURS:
            if s != k: continue
            nx = COTE.get((b, a), 255); t = tx
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if nx == 255 and any(r[0] <= mx <= r[2] and r[1] <= my <= r[3] for r in L['metal']): t = 2
            if nx != 255 and (nom in portes or SECT[nx][0] in portes or 'W' in (nom, SECT[nx][0])): t = 2
            Ln = round(math.dist(a, b)); assert 0 < Ln <= 256
            W1.append(VI[a]); W2.append(VI[b]); WN.append(nx); WT.append(t); WU.append(uo); WL.append(Ln)
        SNW.append(len(W1) - SW0[-1])
    for i in range(len(W1)):              # every portal has its way back
        if WN[i] != 255: assert (V[W2[i]], V[W1[i]]) in COTE
    assert len(W1) < 255 and len(V) < 128 and len(SECT) < 64, L['nom']
    SLT = [L['sombre'].get(n, 0) for n in noms]
    SFX = [0] * len(SECT)                  # 0 fixed, 1 pulse, 2 flicker, 8 + i: beacon (rank i of 8)
    for n, e in L['effets'].items():
        SFX[noms.index(n)] = 1 if e == 'pulse' else 2 if e == 'vacille' else 8 + e[1]
    def ou(x, y):                          # the sector of the point
        for k, s in enumerate(SECT):
            p = s[1]
            if all((p[(i + 1) % len(p)][0] - p[i][0]) * (y - p[i][1]) - (p[(i + 1) % len(p)][1] - p[i][1]) * (x - p[i][0]) <= 0 for i in range(len(p))): return k
        raise AssertionError(('point hors de la carte', L['nom'], x, y))
    for (x, y) in L['demo']: ou(x, y)
    OBJ = []
    for (t, x, y) in L['objets']: OBJ += [TYPES[t], x, y, ou(x, y)]
    for i in range(0, len(OBJ), 4):        # an enemy closer than 24 to a solid wall never moves (ou_va: r = 20)
        t, x, y, k = OBJ[i:i + 4]
        if t < 16: continue
        for w in range(SW0[k], SW0[k] + SNW[k]):
            if WN[w] != 255: continue
            (x1, y1), (x2, y2) = V[W1[w]], V[W2[w]]
            L2 = (x2 - x1) ** 2 + (y2 - y1) ** 2; u = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L2))
            assert (x - x1 - u * (x2 - x1)) ** 2 + (y - y1 - u * (y2 - y1)) ** 2 >= 24 * 24, ('ennemi colle a un mur', L['nom'], t, x, y)
    PO = [(noms.index(s), x, y, c) for (s, x, y, c) in L['portes']]
    LI = [(noms.index(s), b, h) for (s, b, h) in L.get('ascenseurs', [])]
    for (k, b, h) in LI: assert SFL[k] == b and SCE[k] - h >= 64 and h > b, ('ascenseur', L['nom'], k)
    return dict(nom=L['nom'], SECT=SECT, V=V, W1=W1, W2=W2, WN=WN, WT=WT, WU=WU, WL=WL, SW0=SW0, SNW=SNW, SFL=SFL, SCE=SCE,
                SLT=SLT, SFX=SFX, OBJ=OBJ, PO=PO, LI=LI, SORTIE=noms.index(L['sortie']), DEP=L['depart'],
                DEP_S=ou(*L['depart'][:2]), DEMO=L['demo'])
NV = [construit(L) for L in NIVEAUX]
NSMAX = max(len(n['SECT']) for n in NV); NVMAX = max(len(n['V']) for n in NV); NPMAX = 4; NLMAX = 4
assert NSMAX <= 32, 'obj.c : vus (u32) = un bit par secteur'
assert max(len(n['PO']) for n in NV) <= NPMAX and max(len(n['LI']) for n in NV) <= NLMAX

# ------------------------------------------------------------------ the textures: [t][column u 16][row v 64]
def brique(u, v):
    r = v % 8
    if r == 0: return 1
    off = 0 if (v // 8) % 2 == 0 else 8
    if (u + off) % 16 == 0: return 1
    if r == 1: return 3
    return 2 if (u * 7 + v * 3) % 11 else 3
def pierre(u, v):
    r = v % 16
    if r == 0 or u == 0: return 1
    if r == 1 or u == 1: return 3
    return 1 if (u * 5 + v * 11) % 23 == 0 else 2
def metal(u, v):
    if u in (0, 15) or v % 32 == 0: return 1
    if u in (1, 14) and v % 8 == 4: return 3
    if v % 32 in (1, 2): return 3
    return 2 if (v // 4 + u) % 9 else 3
def bois(u, v):                        # vertical planks of 8 texels, staggered joints, grain and knots
    pu, pl = u % 8, u // 8
    if pu == 0: return 1
    if (v + pl * 23) % 48 == 0: return 1
    if pu == 1: return 3
    if (u * 3 + v // 4 + pl * 5) % 9 == 0: return 1
    return 2 if (v // 2 + pu) % 5 else 3
TEX = np.zeros((4, 16, 64), np.uint8)
for t, f in enumerate((brique, pierre, metal, bois)):
    for u in range(16):
        for v in range(64): TEX[t, u, v] = f(u, v) * 0x55
# lighting (Doom style): level 0..3 = distance (iz > 1365, 682, 409: z < 192, 384, 640) + the sector light;
# each level = the same textures with colours shifted towards dark (0x2300 + level x 64 = its 1st page; 4 textures of 16 pages)
# the FLOOR (sol.asm, Doom-style visplanes): tiles of 16 texels (1 texel = 8 units), dark joints, light bevel, a few
# stains; the tile body = colour 0: the line GRADIENT (DMA, grey stone below) shows through
# (floor colour without touching the wall palette, and fog in the distance); [v][u] 64 x 64
def dalle(u, v):
    lu, lv = u % 16, v % 16
    if lu == 0 or lv == 0: return 1
    if lu == 1 or lv == 1: return 3
    if (u * 13 + v * 7 + (u * v) % 5) % 23 == 0: return 1
    return 0
FLAT = np.array([[dalle(u, v) for u in range(64)] for v in range(64)], np.uint8)
REMAP = [(0, 1, 2, 3), (0, 1, 2, 2), (0, 1, 1, 2), (0, 1, 1, 1)]
VY = 28
# the COLOURS of each level: the 3 wall ones (dark, mid, light); the ceiling gradient (a + b k, k = 1 at the top)
# and the floor one (a + b k, k = 1 at the bottom)
def degrade(haut, bas):
    g = []
    for y in range(152):
        v = y - VY
        if v < 0 or v >= 96: g.append(0); continue
        a, b = (haut, (48 - v) / 48) if v < 48 else (bas, (v - 47) / 48)
        g.append(c12(*(a[0][i] + a[1][i] * b for i in range(3))))
    return g
for L, (pal, haut, bas) in zip(NIVEAUX, (
        (((.13, .10, .09), (.52, .40, .30), (.88, .74, .54)), ((.03, .03, .06), (.10, .10, .16)), ((.04, .04, .05), (.36, .36, .40))),
        (((.06, .11, .11), (.24, .42, .40), (.50, .74, .66)), ((.02, .04, .05), (.04, .12, .14)), ((.02, .05, .06), (.18, .34, .36))),
        (((.14, .07, .09), (.52, .25, .22), (.86, .56, .44)), ((.04, .02, .06), (.30, .14, .30)), ((.05, .04, .04), (.36, .30, .27))),
        (((.12, .08, .04), (.45, .30, .16), (.80, .60, .36)), ((.03, .02, .01), (.10, .07, .04)), ((.04, .03, .02), (.30, .24, .16))),
        (((.20, .12, .07), (.72, .52, .28), (1.0, .90, .60)), ((.01, .02, .06), (.08, .10, .30)), ((.05, .05, .06), (.40, .38, .34))))):
    L['PAL'] = [0] + [c12(*p) for p in pal] + [0] * 60; L['GRAD'] = degrade(haut, bas)
PAL = NIVEAUX[0]['PAL']; GRAD = NIVEAUX[0]['GRAD']          # (level 1: hud_gen.py, modele.vue)

# the wall records of render.asm (18 bytes, in ROM, one table per level): 0 A = X2-X1, 2 B = Y2-Y1, 4 C = A Y1 - B X1
# (32 bits), 8 2 W1, 10 2 W2, 12 WU + WL, 14 WN, 15 WU, 16 the 1st page of the texture (0x2300 + 16 WT); the same computations
# (and overflows) as the old rinit
def fiches(nv):
    o = bytearray(); V, W1, W2, WN, WU, WL, WT = (nv[k] for k in ('V', 'W1', 'W2', 'WN', 'WU', 'WL', 'WT'))
    for i in range(len(W1)):
        x1, y1 = V[W1[i]]; x2, y2 = V[W2[i]]
        a = (x2 - x1) & 0xFFFF; b = (y2 - y1) & 0xFFFF
        sa = a - 65536 if a >= 32768 else a; sb = b - 65536 if b >= 32768 else b
        c = (y1 * sa - x1 * sb) & 0xFFFFFFFF
        o += a.to_bytes(2, 'little') + b.to_bytes(2, 'little') + c.to_bytes(4, 'little')
        o += (2 * W1[i]).to_bytes(2, 'little') + (2 * W2[i]).to_bytes(2, 'little') + ((WU[i] + WL[i]) & 0xFFFF).to_bytes(2, 'little')
        o += bytes([WN[i], WU[i]]) + ((0x2300 + 16 * WT[i]) & 0xFFFF).to_bytes(2, 'little')
    return list(o)
def arr(name, typ, vals, n=24, pub=False):
    s = f'{"" if pub else "static "}const {typ} __far {name}[{max(1, len(vals))}] = {{\n'
    if not vals: vals = [0]
    for i in range(0, len(vals), n): s += ','.join(str(int(v)) for v in vals[i:i + n]) + ',\n'
    return s + '};\n'
out = f'/* gen.h - generated by gen.py (SECTEURS). Do not edit. */\n#define VY {VY}\n#define EYE {EYE}\n#define NNIV {len(NV)}\n'
out += f'#define NSMAX {NSMAX}\n#define NVMAX {NVMAX}\n#define NPMAX {NPMAX}\n#define NLMAX {NLMAX}\n'
out += '''/* one level (gen.py: NIVEAUX); po: (sector, x, y, key) per door; obj: (type, x, y, sector) per object
 * (types: 1..3 red / blue / yellow keys, 8 health, 9 ammo, 16 guard, 17 dog, 18 turret);
 * li: (sector, low, high) per lift; sfx: the light effect of the sector (0 fixed, 1 pulse, 2 flicker, 8 + i: beacon, rank i of 8) */
typedef struct {
    const u32 __far *rtab;
    const s16 __far *vx, *vy; const u8 __far *w1, *w2, *wn; const u16 __far *wl;
    const u8 __far *sw0, *snw; const s16 __far *sfl, *sce; const u8 __far *slt, *sfx;
    const s16 __far *dx, *dy, *po, *obj; const u16 __far *pal, *grad; const s16 __far *li;
    u16 nsect, nvert, ndemo, npo, nobj, nli, sortie, dsec; s16 x0, y0, a0;
} NIV;
extern s16 sce[], sfl[]; extern u8 slt[];
'''
out += arr('SN', 's16', SN, pub=True)
for n, nv in enumerate(NV):
    out += f'/* ---- level {n + 1} : {nv["nom"]} */\n'
    out += arr(f'VX_{n}', 's16', [p[0] for p in nv['V']]) + arr(f'VY_{n}', 's16', [p[1] for p in nv['V']])
    for k, t in (('W1', 'u8'), ('W2', 'u8'), ('WN', 'u8'), ('WT', 'u8'), ('WU', 'u8'), ('WL', 'u16'), ('SW0', 'u8'), ('SNW', 'u8'),
                 ('SFL', 's16'), ('SCE', 's16'), ('SLT', 'u8'), ('SFX', 'u8'), ('OBJ', 's16')):
        out += arr(f'{k}_{n}', t, nv[k])
    out += arr(f'PO_{n}', 's16', [v for p in nv['PO'] for v in p]) + arr(f'LI_{n}', 's16', [v for p in nv['LI'] for v in p])
    out += arr(f'WRT_{n}', 'u8', fiches(nv)) + arr(f'PAL_{n}', 'u16', NIVEAUX[n]['PAL']) + arr(f'GRAD_{n}', 'u16', NIVEAUX[n]['GRAD'])
    out += arr(f'DX_{n}', 's16', [p[0] for p in nv['DEMO']]) + arr(f'DY_{n}', 's16', [p[1] for p in nv['DEMO']])
    out += (f'static const u32 __far RTAB_{n}[15] = {{ (u32)SN, (u32)VX_{n}, (u32)VY_{n}, (u32)W1_{n}, (u32)W2_{n}, (u32)WN_{n}, '
            f'(u32)WT_{n}, (u32)WU_{n}, (u32)WL_{n},\n    (u32)SW0_{n}, (u32)SNW_{n}, (u32)sfl, (u32)sce, (u32)WRT_{n}, (u32)slt }};\n')
out += 'const NIV __far NIVS[NNIV] = {\n'
for n, nv in enumerate(NV):
    out += (f'  {{ RTAB_{n}, VX_{n}, VY_{n}, W1_{n}, W2_{n}, WN_{n}, WL_{n}, SW0_{n}, SNW_{n}, SFL_{n}, SCE_{n}, SLT_{n}, SFX_{n}, DX_{n}, DY_{n}, '
            f'PO_{n}, OBJ_{n}, PAL_{n}, GRAD_{n}, LI_{n},\n    {len(nv["SECT"])}, {len(nv["V"])}, {len(nv["DEMO"])}, {len(nv["PO"])}, {len(nv["OBJ"]) // 4}, {len(nv["LI"])}, {nv["SORTIE"]}, '
            f'{nv["DEP_S"]}, {nv["DEP"][0]}, {nv["DEP"][1]}, {nv["DEP"][2]} }},\n')
out += '};\n'
(H / 'src').mkdir(exist_ok=True); (H / 'build').mkdir(exist_ok=True)
tmp = H / 'src/gen.h.tmp'; tmp.write_text(out, newline='\r\n'); tmp.replace(H / 'src/gen.h')
# the textures in ROM (0x230000, ngpc.lcf: f_tex): one PAGE of 256 bytes per column (texture t, column u = page t 16 + u),
# the 64-texel column repeated 4 times: the low byte of the address = (v >> 8) & 0xFF reads texel (v >> 8) & 63
ta = '; tex.asm - genere par gen.py (SECTEURS). Ne pas editer.\n        module tex\n        public _TEXP\nf_tex section romdata large align=1,1\n_TEXP:\n'
for lv in range(4):
  for t in range(4):
    for u in range(16):
        pg = [REMAP[lv][int(TEX[t, u, i & 63]) & 3] * 0x55 for i in range(256)]
        for i in range(0, 256, 32): ta += '        db ' + ','.join(str(b) for b in pg[i:i + 32]) + '\n'
ta += '        end\n'
tmp = H / 'src/tex.asm.tmp'; tmp.write_text(ta, newline='\r\n'); tmp.replace(H / 'src/tex.asm')
# the floor in ROM (0x240000, ngpc.lcf: f_sol): 3 lights x 64 KiB (level 3 is never drawn: fog; the
# ROM stays at 512 KiB, its last 64 KiB = the save); the byte at (0x24 + level) << 16 | v << 8 | u = the texel
# (v & 63, u & 63) x 0x55: U and V (8.8) advance on 16 bits without a mask, the texture repeats by itself
sa = ['; sol_tex.asm - genere par gen.py (SECTEURS). Ne pas editer.\n        module sol_tex\nf_sol section romdata large align=1,1\n']
for lv in range(3):
    for v in range(256):
        row = [REMAP[lv][int(FLAT[v & 63, u & 63])] * 0x55 for u in range(256)]
        for i in range(0, 256, 64): sa.append('        db ' + ','.join(str(b) for b in row[i:i + 64]) + '\n')
sa.append('        end\n')
tmp = H / 'src/sol_tex.asm.tmp'; tmp.write_text(''.join(sa), newline='\r\n'); tmp.replace(H / 'src/sol_tex.asm')
G = dict(SN=np.array(SN), TEX=TEX, PAL=np.array(PAL), GRAD=np.array(GRAD), FLAT=FLAT, REMAP=np.array(REMAP), NNIV=len(NV))
for n, nv in enumerate(NV):
    G |= {f'VX_{n}': np.array([p[0] for p in nv['V']]), f'VY_{n}': np.array([p[1] for p in nv['V']]),
          f'DX_{n}': np.array([p[0] for p in nv['DEMO']]), f'DY_{n}': np.array([p[1] for p in nv['DEMO']]), f'PAL_{n}': np.array(NIVEAUX[n]['PAL']), f'GRAD_{n}': np.array(NIVEAUX[n]['GRAD']),
          f'PO_{n}': np.array(nv['PO']).reshape(-1, 4), f'LI_{n}': np.array(nv['LI']).reshape(-1, 3), f'SORTIE_{n}': nv['SORTIE']}
    for k in ('W1', 'W2', 'WN', 'WT', 'WU', 'WL', 'SW0', 'SNW', 'SFL', 'SCE', 'SLT', 'SFX', 'OBJ'): G[f'{k}_{n}'] = np.array(nv[k])
np.savez(H / 'build/gen.npz', **G)
for nv in NV: print(nv['nom'], 'secteurs', len(nv['SECT']), 'murs', len(nv['W1']), 'sommets', len(nv['V']), 'portails', sum(n != 255 for n in nv['WN']))
print('gen.h', len(out))
