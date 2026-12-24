"""RAYONS - generator: the 32 x 32 maze, the 4 textures 16 x 16 (3 colours), the 16 palettes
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
TCOL = np.zeros((4, 16, 16), np.uint8)                 # [type][u][v] = colour x 0x55 (4 pixels)
for k in range(4):
    for u in range(16):
        for v in range(16): TCOL[k, u, v] = TEX[k, v, u] * 0x55
# ------------------------------------------------------------------ palettes: tint (brick/wood = 0, stone/metal = 1)
TEINTE = (0, 1, 0, 1)
BASE = (((0.78, 0.42, 0.25), (0.55, 0.27, 0.15), (0.95, 0.80, 0.62)),   # brick / wood: browns
        ((0.55, 0.62, 0.72), (0.30, 0.34, 0.42), (0.85, 0.90, 0.95)))   # stone / metal: blue grey
FOG = (1.0, 0.72, 0.5, 0.32)
NOIR = (0.04, 0.04, 0.10)
def c12(r, g, b): return min(15, round(r * 15)) | min(15, round(g * 15)) << 4 | min(15, round(b * 15)) << 8
PAL = []
for t in range(2):
    for side in range(2):
        for f in range(4):
            p = [0]
            mid, dark, light = BASE[t]
            for c in (dark, mid, light):
                k = FOG[f] * (0.68 if side else 1.0)
                p.append(c12(*[NOIR[i] + (c[i] - NOIR[i]) * k for i in range(3)]))
            PAL += p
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
Y0T, V0T, DVT, FOGT = [], [], [], []
for i in range(4096):
    pc = max(8, 2 * i); hh = 12288 // pc; dv = 4096 // (2 * hh)
    if hh > 48: y0, v0 = 0, (hh - 48) * dv
    else: y0, v0 = 48 - hh, 0
    n = 96 - 2 * y0; assert (v0 + (n - 1) * dv) >> 8 <= 15, i
    Y0T.append(y0); V0T.append(v0); DVT.append(dv); FOGT.append(0 if pc < 640 else 1 if pc < 1280 else 2 if pc < 2304 else 3)
# ------------------------------------------------------------------ the start position
SX, SY, SA = 1 * 256 + 128, 1 * 256 + 128, 0
def s16(v): return v & 0xFFFF
PUB = ('DLT', 'PT')   # read by ray.asm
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
for i in range(4096): PT += [Y0T[i], FOGT[i], V0T[i] & 255, V0T[i] >> 8, DVT[i] & 255, DVT[i] >> 8, 0, 0]
out += arr('PT', 'u8', PT)
out += 'static const u8 __far TEINTE[4] = {' + ','.join(map(str, TEINTE)) + '};\n'
(H / 'src').mkdir(exist_ok=True); (H / 'build').mkdir(exist_ok=True)
tmp = H / 'src/gen.h.tmp'; tmp.write_text(out, newline='\r\n'); tmp.replace(H / 'src/gen.h')
np.savez(H / 'build/gen.npz', MAP=T, TCOL=TCOL, PAL=np.array(PAL), GRAD=np.array(GRAD), RX0=np.array(RX0), RY0=np.array(RY0),
         DRX=np.array(DRX), DRY=np.array(DRY), MCOS=np.array(MCOS), MSIN=np.array(MSIN), DLT=np.array(DLT), Y0T=np.array(Y0T), V0T=np.array(V0T), DVT=np.array(DVT), FOGT=np.array(FOGT), TEINTE=np.array(TEINTE))
print('murs', int((T > 0).sum()), 'vides', int((T == 0).sum()), 'gen.h', len(out))
