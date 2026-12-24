"""RAYONS_PORTES - generator (+ objects, + sliding doors): the 32 x 32 maze, the 4 textures 16 x 16 (3 colours), the 16 palettes
(2 tints x 2 faces x 4 fogs), the ray-casting tables, the background gradient (sky / floor).
Writes src/gen.h and build/gen.npz (read back by the test bench)."""
import math, random
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
NA = 1024            # angles per turn
NR = 40              # rays (4 px each: 160 px)
FOV = 0.66           # camera half-plane (66 degrees)
random.seed(35)

# ------------------------------------------------------------------ the maze
N = 32
M = np.ones((N, N), np.uint8)
def maze():
    seen = set(); st = [(1, 1)]; seen.add((1, 1)); M[1, 1] = 0
    while st:
        x, y = st[-1]; nb = [(x + dx, y + dy, dx, dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                              if 1 <= x + dx < N - 1 and 1 <= y + dy < N - 1 and (x + dx, y + dy) not in seen]
        if not nb: st.pop(); continue
        nx, ny, dx, dy = random.choice(nb); M[y + dy // 2, x + dx // 2] = 0; M[ny, nx] = 0; seen.add((nx, ny)); st.append((nx, ny))
maze()
for _ in range(70):                                  # loops: walls opened at random
    x, y = random.randrange(1, N - 2), random.randrange(1, N - 2)
    if M[y, x] and ((M[y, x - 1] == 0 and M[y, x + 1] == 0) or (M[y - 1, x] == 0 and M[y + 1, x] == 0)): M[y, x] = 0
for (x0, y0, w, h) in ((3, 3, 5, 5), (17, 9, 7, 5), (9, 21, 5, 7), (23, 23, 5, 5), (13, 13, 3, 3)):   # rooms
    M[y0:y0 + h, x0:x0 + w] = 0
for (x0, y0, w, h) in ((4, 4, 3, 3), (24, 24, 3, 3)):                   # columns in two rooms
    M[y0 + 1, x0 + 1] = 1
M[0, :] = M[-1, :] = M[:, 0] = M[:, -1] = 1
# the wall types: brick (0), stone (1), wood (2), metal (3) per quarter, stone border
T = np.zeros((N, N), np.uint8)
for y in range(N):
    for x in range(N):
        if M[y, x]:
            q = (x >= 16) + 2 * (y >= 16)
            t = (0, 2, 3, 1)[q]
            if x in (0, N - 1) or y in (0, N - 1): t = 1
            if random.random() < .08: t = (t + 2) & 3
            T[y, x] = t + 1
# the DOORS: corridor cells (2 walls facing each other, 2 free sides), far from the rooms and from each other.
# Orientation 0: east-west corridor, the door = the plane x = cell + 1/2 (crossed by the x steps); 1: north-south.
# In the map: 0x80 | orientation << 6 | number; the opening (0 closed .. 255) is in RAM (C).
cand = []
for y in range(2, N - 2):
    for x in range(2, N - 2):
        if M[y, x]: continue
        ew = M[y, x - 1] == 0 and M[y, x + 1] == 0 and M[y - 1, x] and M[y + 1, x]
        ns = M[y - 1, x] == 0 and M[y + 1, x] == 0 and M[y, x - 1] and M[y, x + 1]
        if ew or ns: cand.append((x, y, 0 if ew else 1))
random.shuffle(cand); PORTES = []
for (x, y, o) in cand:
    if (x, y) in ((1, 1), (2, 1), (1, 2), (3, 1), (1, 3)): continue
    if all(abs(x - a) + abs(y - b) >= 6 for a, b, _ in PORTES): PORTES.append((x, y, o))
    if len(PORTES) == 12: break
assert len(PORTES) == 12, len(PORTES)
for i, (x, y, o) in enumerate(PORTES): T[y, x] = 0x80 | o << 6 | i
print('portes', PORTES)
# ------------------------------------------------------------------ the textures (indices 1..3)
def tex(k):
    a = np.zeros((16, 16), np.uint8)
    for v in range(16):
        for u in range(16):
            if k == 0:                                # brick: light joints
                row = v // 4; off = 4 if row & 1 else 0
                c = 3 if v % 4 == 3 or (u + off) % 8 == 7 else (2 if (u * 7 + v * 13 + row) % 5 else 1)
                if c == 2 and (u + off) % 8 == 0: c = 1
            elif k == 1:                              # stone: big irregular blocks
                bx = (u + (5 if v >= 8 else 0)) % 16
                c = 1 if v % 8 == 7 or bx % 11 == 10 or bx == 15 else (3 if (u * 5 + v * 3) % 7 == 0 else 2)
            elif k == 2:                              # wood: vertical planks
                c = 1 if u % 4 == 3 else (3 if (v + u * 3) % 9 == 0 or (v + u * 5) % 13 == 0 else 2)
            else:                                     # metal: panel and rivets
                c = 2
                if u in (0, 15) or v in (0, 15): c = 1
                if (u, v) in ((2, 2), (13, 2), (2, 13), (13, 13)): c = 3
                if 5 <= u <= 10 and 5 <= v <= 10: c = 3 if (u + v) % 2 else 2
            a[v, u] = c
    return a
TEX = np.array([tex(k) for k in range(4)])            # [type][v][u]
def tporte(k):                                        # 0 = the door (metal: 2 grooved leaves, a handle), 1 = the frame
    a = np.zeros((16, 16), np.uint8)
    for v in range(16):
        for u in range(16):
            if k == 0:                                # 2 panels with light edges, a dark groove, a handle
                c = 2
                if u in (0, 15) or v in (0, 15): c = 1
                elif u in (1, 14) or v in (1, 7, 9, 14): c = 3
                elif v == 8: c = 1
                elif u in (11, 12) and 3 <= v <= 5: c = 1 if u == 12 else 3
                elif (u + 2 * v) % 11 == 0: c = 3
            else:
                c = 1 if u in (0, 1, 14, 15) else (3 if u in (2, 13) else (1 if v % 4 == 0 else 2))
            a[v, u] = c
    return a
DTEX = np.array([tporte(k) for k in range(2)])
DCOL = np.zeros((2, 16, 16), np.uint8)
for k in range(2):
    for u in range(16):
        for v in range(16): DCOL[k, u, v] = DTEX[k, v, u] * 0x55
TCOL = np.zeros((4, 16, 16), np.uint8)                 # [type][u][v] = colour x 0x55 (4 pixels)
for k in range(4):
    for u in range(16):
        for v in range(16): TCOL[k, u, v] = TEX[k, v, u] * 0x55
# ------------------------------------------------------------------ palettes: tint (brick/wood = 0, stone/metal = 1)
TEINTE = (0, 1, 0, 1)
BASE = (((0.78, 0.42, 0.25), (0.55, 0.27, 0.15), (0.95, 0.80, 0.62)),   # brick / wood: browns
        ((0.55, 0.62, 0.72), (0.30, 0.34, 0.42), (0.85, 0.90, 0.95)))   # stone / metal: blue grey
FOG = (1.0, 0.65, 0.38)                                # walls: 3 fogs (12 palettes), objects: 4 (palettes 12..15)
OFOG = (1.0, 0.72, 0.5, 0.32)
NOIR = (0.04, 0.04, 0.10)
def c12(r, g, b): return min(15, round(r * 15)) | min(15, round(g * 15)) << 4 | min(15, round(b * 15)) << 8
PAL = []
for t in range(2):
    for side in range(2):
        for f in range(3):
            p = [0]
            mid, dark, light = BASE[t]
            for c in (dark, mid, light):
                k = FOG[f] * (0.68 if side else 1.0)
                p.append(c12(*[NOIR[i] + (c[i] - NOIR[i]) * k for i in range(3)]))
            PAL += p
OBASE = ((0.95, 0.42, 0.18), (0.30, 0.10, 0.32), (1.0, 0.95, 0.55))   # objects: orange, dark purple, yellow
for f in range(4):
    p = [0]
    mid, dark, light = OBASE
    for c in (dark, mid, light): p.append(c12(*[NOIR[i] + (c[i] - NOIR[i]) * OFOG[f] for i in range(3)]))
    PAL += p
assert len(PAL) == 64
# ------------------------------------------------------------------ the objects: 4 textures 16 x 16 (0 = transparent)
def otex(k):
    a = np.zeros((16, 16), np.uint8)
    for v in range(16):
        for u in range(16):
            x = u - 7.5; y = v - 7.5
            if k < 2:                                  # the flying eye (2 frames): a ball with beating spikes, a big eye
                r2 = x * x + y * y; ang = math.atan2(y, x)
                pic = 7.4 if (k == 0) else 6.6
                if r2 < 5.6 ** 2: c = 2 if r2 > 2.4 ** 2 else 3
                elif r2 < pic ** 2 and abs(math.sin(ang * 4 + k * 0.4)) > 0.6: c = 1
                else: c = 0
                if r2 < 1.1 ** 2: c = 1
                if 5.0 ** 2 <= r2 < 5.6 ** 2: c = 1
                if c == 2 and y < -2.5 and abs(x + 1.5) < 1: c = 3
                a[v, u] = c
            elif k == 2:                               # the barrel: low, dark hoops
                if v >= 7 and abs(x) < 4.6 - (0.7 if v in (7, 15) else 0):
                    c = 1 if v in (8, 14) else (3 if abs(x + 2) < 0.8 else 2)
                    if abs(x) > 3.8: c = 1
                    a[v, u] = c
            else:                                      # the brazier: stand + flame
                if v >= 9 and abs(x) < (1.2 if v < 14 else 3.2): a[v, u] = 1
                elif 6 <= v < 9 and abs(x) < 3.5 - (v - 6) * 0.5: a[v, u] = 1 if v == 8 else 2
                elif 1 <= v < 6 and abs(x) < (v - 0.5) * 0.6 and (u + v * 3) % 7 != 0: a[v, u] = 3 if abs(x) < (v - 1) * 0.35 else 2
    return a
OTEX = np.array([otex(k) for k in range(4)])
OCOL = np.zeros((4, 16, 16), np.uint8)
ORNG = []                                             # per object texture column: first opaque row, last + 1
for k in range(4):
    for u in range(16):
        r = [v for v in range(16) if OTEX[k, v, u]]
        ORNG += [r[0], r[-1] + 1] if r else [16, 16]
for k in range(4):
    for u in range(16):
        for v in range(16): OCOL[k, u, v] = OTEX[k, v, u] * 0x55
# the objects: 4 flying eyes (type 0/1, they wander), 6 barrels (2), 6 braziers (3), on random empty cells
libres = [(x, y) for y in range(N) for x in range(N) if M[y, x] == 0 and T[y, x] == 0 and (x, y) not in ((1, 1), (2, 1), (1, 2), (3, 1), (1, 3))]
random.shuffle(libres)
# barrels and braziers: SOLID, at the end of dead ends (a single free neighbouring cell: they block no passage,
# and the camera stays at least 0.75 cell away); the eyes elsewhere
impasse = [c for c in libres if sum(M[c[1] + dy, c[0] + dx] == 0 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) == 1]
assert len(impasse) >= 12, len(impasse)
fixes = impasse[:12]; yeux = [c for c in libres if c not in impasse][:4]
OBJ = [(x * 256 + 128, y * 256 + 128, t) for (x, y), t in zip(yeux + fixes, [0] * 4 + [2] * 6 + [3] * 6)]
OSOL = np.zeros((N, N), np.uint8)
for (x, y) in fixes: OSOL[y, x] = 1
print('impasses', len(impasse))
# ------------------------------------------------------------------ the background, line by line (DMA to 0x83E0)
VY = 28                                               # the view: lines 28..123
GRAD = []
for y in range(152):
    v = y - VY
    if v < 0 or v >= 96: GRAD.append(0); continue
    if v < 48:                                         # ceiling: dark at the top, a little less towards the horizon
        k = v / 47; GRAD.append(c12(0.05 + 0.20 * k, 0.05 + 0.17 * k, 0.12 + 0.20 * k))
    else:                                              # floor: dark at the horizon, light at the bottom
        k = (v - 48) / 47; GRAD.append(c12(0.10 + 0.35 * k, 0.08 + 0.25 * k, 0.05 + 0.12 * k))
GRAD = [(g // 1) & 0xFFF for g in GRAD]
# quantised in bands of 2 lines (the gradient shows better at 12 bits): none, each line has its colour
# ------------------------------------------------------------------ ray tables
RX0, RY0, DRX, DRY, MCOS, MSIN = [], [], [], [], [], []
for a in range(NA):
    t = a * 2 * math.pi / NA
    dx, dy = math.cos(t), math.sin(t)
    plx, ply = -dy * FOV, dx * FOV
    RX0.append(round((dx - plx * (1 - 1 / NR)) * 4096)); RY0.append(round((dy - ply * (1 - 1 / NR)) * 4096))
    DRX.append(round(2 * plx / NR * 4096)); DRY.append(round(2 * ply / NR * 4096))
    MCOS.append(round(dx * 256)); MSIN.append(round(dy * 256))
DLT = [32767 if r == 0 else min(32767, 65536 // r) for r in range(512)]
# per distance (perp 8.8, index i = perp >> 1): wall top, start texel, texel step, fog
Y0T, V0T, DVT, FOGT, OFT = [], [], [], [], []
for i in range(4096):
    pc = max(8, 2 * i); hh = 12288 // pc; dv = 4096 // (2 * hh)
    if hh > 48: y0, v0 = 0, (hh - 48) * dv
    else: y0, v0 = 48 - hh, 0
    n = 96 - 2 * y0; assert (v0 + (n - 1) * dv) >> 8 <= 15, i
    Y0T.append(y0); V0T.append(v0); DVT.append(dv); FOGT.append(0 if pc < 900 else 1 if pc < 2000 else 2); OFT.append(0 if pc < 640 else 1 if pc < 1280 else 2 if pc < 2304 else 3)
# ------------------------------------------------------------------ the start position
SX, SY, SA = 1 * 256 + 128, 1 * 256 + 128, 0
def s16(v): return v & 0xFFFF
PUB = ('DLT', 'PT', 'OCOL', 'ORNG', 'PORTX', 'PORTY')   # read by ray.asm
def arr(name, typ, vals, n=24):
    s = f'{"" if name in PUB else "static "}const {typ} __far {name}[{len(vals)}] = {{\n'
    for i in range(0, len(vals), n): s += ','.join(str(v) for v in vals[i:i + n]) + ',\n'
    return s + '};\n'
out = '/* gen.h - generated by gen.py (RAYONS). Do not edit. */\n'
out += f'#define NA {NA}\n#define NR {NR}\n#define VY {VY}\n#define SX {SX}\n#define SY {SY}\n#define SA {SA}\n'
out += arr('MAP', 'u8', [int(v) for v in T.flatten()])
out += arr('TCOL', 'u8', [int(v) for v in TCOL.flatten()])
out += arr('PALS', 'u16', PAL)
out += arr('GRAD', 'u16', GRAD)
out += arr('RX0', 's16', RX0) + arr('RY0', 's16', RY0) + arr('DRX', 's16', DRX) + arr('DRY', 's16', DRY)
out += arr('MCOS', 's16', MCOS) + arr('MSIN', 's16', MSIN)
out += arr('DLT', 'u16', DLT)
PT = []                                               # the 4 tables in one: 8 bytes per distance (y0, fog, v0, dv, 0, 0)
for i in range(4096): PT += [Y0T[i], FOGT[i], V0T[i] & 255, V0T[i] >> 8, DVT[i] & 255, DVT[i] >> 8, OFT[i], 0]
out += arr('PT', 'u8', PT)
out += arr('OCOL', 'u8', [int(v) for v in OCOL.flatten()]) + arr('ORNG', 'u8', ORNG)
out += f'#define NOBJ {len(OBJ)}\n#define NEYE 4\n' + arr('OBJX', 'u16', [o[0] for o in OBJ]) + arr('OBJY', 'u16', [o[1] for o in OBJ]) + arr('OBJT', 'u8', [o[2] for o in OBJ]) + arr('OSOL', 'u8', OSOL.flatten().tolist())
out += arr('DCOL', 'u8', [int(v) for v in DCOL.flatten()])
out += f'#define NPORTE {len(PORTES)}\n' + arr('PORTX', 'u8', [p[0] for p in PORTES]) + arr('PORTY', 'u8', [p[1] for p in PORTES])
out += 'static const u8 __far TEINTE[4] = {' + ','.join(map(str, TEINTE)) + '};\n'
(H / 'src').mkdir(exist_ok=True); (H / 'build').mkdir(exist_ok=True)
tmp = H / 'src/gen.h.tmp'; tmp.write_text(out, newline='\r\n'); tmp.replace(H / 'src/gen.h')
np.savez(H / 'build/gen.npz', MAP=T, TCOL=TCOL, PAL=np.array(PAL), GRAD=np.array(GRAD), RX0=np.array(RX0), RY0=np.array(RY0),
         DRX=np.array(DRX), DRY=np.array(DRY), MCOS=np.array(MCOS), MSIN=np.array(MSIN), DLT=np.array(DLT), Y0T=np.array(Y0T), V0T=np.array(V0T), DVT=np.array(DVT), FOGT=np.array(FOGT), OFT=np.array(OFT), OCOL=OCOL, OBJ=np.array(OBJ), TEINTE=np.array(TEINTE), DCOL=DCOL, PORTES=np.array(PORTES))
print('murs', int(((T > 0) & (T < 0x80)).sum()), 'vides', int((T == 0).sum()), 'gen.h', len(out))
