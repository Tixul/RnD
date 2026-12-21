"""Writes build/*.bin (maps, projection + rays) and src/data.h (gradients, glyphs, sprite, sines)."""
import math, re, runpy
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
G = runpy.run_path(str(HERE / 'generate.py'), run_name='gen'); T = G['T']
F = runpy.run_path(str(HERE / 'tools/make_font.py'), run_name='gen')['GLYPHS']
F = dict(F, **{'%': ['11001', '11001', '00010', '00100', '01000', '10011', '10011']})
B = HERE / 'build'
(B / 'frames.bin').write_bytes(b''.join(G['pack16'](F_[k, z]) for F_ in G['ALLFRAMES'] for k in range(len(G['KINDS'])) for z in range(13)))
(B / 'worlds.bin').write_bytes(b''.join(w[n].tobytes() for w in G['WORLDS'] for n in ('hm', 'near', 'far')))
(B / 'boss.bin').write_bytes(b''.join(G['pack16'](q[:, 16 * i:16 * i + 16]) for w in G['BOSSES'] for p in w for q in p for i in range(3)))
(B / 'ramps.bin').write_bytes(G['WEDGE'])
for n in ('page', 'rows'):
    (B / f'{n}.bin').write_bytes(T[n].tobytes())
def tile(rows, bg=0):                     # rows of 8 digits
    out = []
    for r in rows:
        w = 0
        for ch in r: w = w << 2 | (int(ch) or bg)
        out += [w & 255, w >> 8]
    return out
F['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
CHARS = ' 0123456789'
LETTERS = ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ!/-'
glyph = lambda c: tile([''.join(F[c][y]).ljust(8, '0') if c != ' ' and y < 7 else '0' * 8 for y in range(8)], 2)
def ship(deg):
    """The plane from behind, 24 x 16 px, banked: vector shape, 5 x 5 samples per pixel, dark outline."""
    ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg)); px = [[0] * 24 for _ in range(16)]
    def at(x, y):
        x, y = x * ca + y * sa, -x * sa + y * ca; a = abs(x)
        if math.hypot((a - 1.7) / 1.25, (y - .9) / 1.25) < 1: return 3                     # two hot engines
        if math.hypot(x / 1.5, (y + 2.4) / 1.6) < 1: return 1                              # canopy
        if abs(a - 3.6 - (-y) * .28) < .62 and -5.6 < y < 0: return 3 if y < -4.2 else 2   # fins
        if math.hypot(x / 3.6, y / 2.6) < 1: return 2
        if a < 10.6 and abs(y - 1.4 + a * .06) < 1.25 - a * .06: return 3 if a > 8.6 else 2
        return 0
    for j in range(16):
        for i in range(24):
            c = [at(i + (u + .5) / 5 - 12, j + (v + .5) / 5 - 8.5) for u in range(5) for v in range(5)]; nz = [k for k in c if k]
            if len(nz) >= 9: px[j][i] = max(set(nz), key=nz.count)
    out = [[px[j][i] or (1 if any(0 <= i + a < 24 and 0 <= j + b < 16 and px[j + b][i + a] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) else 0) for i in range(24)] for j in range(16)]
    return sum((tile([''.join(map(str, out[r + y][c:c + 8])) for y in range(8)]) for r in (0, 8) for c in (0, 8, 16)), [])
ship = sum((ship(d) for d in (-34, -17, 0, 17, 34)), [])
# the panel: colour 1 = ink, 2 = panel, 3 = light edge
EDGE = tile(["33333333", "33333333", "11111111", "22222222", "22222222", "22222222", "22222222", "22222222"])
CELL = tile(["22222222", "21111122", "21333122", "21333122", "21131122", "22111222", "22212222", "22222222"])
FOE = tile(["22222222", "21222122", "21121122", "22131222", "21111122", "21212122", "22222222", "22222222"])
ALT = tile(["22222222", "22232222", "22333222", "23232322", "22232222", "22212222", "21111122", "11111112"])
IPS = tile(["22222222", "23333322", "23222322", "23212322", "23222322", "23333322", "22222222", "22222222"])
def radar():
    q = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            r = math.hypot(15.5 - x, 15.5 - y); q[y][x] = 2 if r > 15.6 else 1 if r > 14.4 else 1 if 7 < r < 7.8 or ((x == 15 or y == 15) and (x + y) % 2) else 3
    return sum((tile([''.join(map(str, q[r + y][c:c + 8])) for y in range(8)]) for r in (0, 8) for c in (0, 8)), [])
CROSS = tile(["03330000", "30000000", "30000000", "30000000", "00000000", "00000000", "00000000", "00000001"])
DOT = tile(["33000000", "33000000"] + ["00000000"] * 6)
SHOT = tile(["00000000", "00033000", "00333300", "00333300", "00333300", "00033000", "00033000", "00000000"])
fars = []                                                    # per world: tiles (mirror images shared), map
for w in G['WORLDS']:
    tiles2 = []; map2 = []; fp = w['FP']
    for r in range(8):
        for c in range(32):
            cell = fp[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
            if not cell.any(): map2.append(0); continue
            t, t2 = (tile([''.join(map(str, row)) for row in q]) for q in (cell, cell[:, ::-1]))
            if t in tiles2: map2.append(1 + tiles2.index(t))
            elif t2 in tiles2: map2.append(129 + tiles2.index(t2))
            else: tiles2.append(t); map2.append(len(tiles2))
    fars.append((tiles2, map2)); print(w['name'], len(tiles2), 'far tiles')
NFAR = max(len(t) for t, _ in fars)
nxt = 1; base = {}
for name, n in (('FONT', len(CHARS)), ('MSG', 8), ('SHIP', 6), ('CROSS', 1), ('DOT', 1), ('SHOT', 1), ('EDGE', 1), ('CELL', 1), ('FOE', 1), ('ALT', 1), ('IPS', 1), ('RADAR', 4), ('DYN', 16), ('FAR', NFAR)):
    base[name] = nxt; nxt += n
print('tiles used', nxt, 'of 72')
assert nxt <= 72, nxt
ent = lambda t: [t[0]] + t[:151]                              # entry k -> line k - 1
def arr(t, n, v): return f'static const {t} __far {n}[] = {{\n' + ',\n'.join(','.join(str(x) for x in v[i:i + 24]) for i in range(0, len(v), 24)) + '\n};\n'
idx = [LETTERS.index(chr(c)) if chr(c) in LETTERS else 0 for c in range(32, 96)]
segk = [0]; segz = [G['Z0']]
for n_, _ in G['SEGS']: segk.append(segk[-1] + n_); segz.append(segz[-1] + n_ * _)
s = '/* GENERATED by tools/make_data.py */\n'
D = dict(NWORLD=len(G['WORLDS']), WORLD0='0x210000UL', PROJ='0x2D0000UL', ROWS_ROM='0x2E0000UL', FRAMES='0x2E2000UL', BOSSF='0x320000UL', FRAME_LEN=len(G['KINDS']) * 13 * 64, CLOCK0=(152 - G['POST'] - 11 * G['PAIR']) & 255, FAR_LEN=NFAR * 16, ROWS=f"{G['ROWS']}u", KER=f"{G['KER']}UL",
         REC=f"{G['REC']}u", LINE=G['LINE'], STR=G['STR'], NSEG=len(G['SEGS']), VIEW_H=G['H'], TOPL=G['TOPL'], HOR=G['HOR'], HZ=G['HZ'],
         Z8MIN=G['Z8MIN'], Z8MAX=G['Z8MAX'], SETA=72, SETB=72 + 20 * (G['H'] // 8))
for k, v in base.items(): D[k + '_BASE'] = v
s += ''.join(f'#define {k} {v}\n' for k, v in D.items())
s += arr('u8', 'GLYPH', sum((glyph(c) for c in CHARS), [])) + arr('u8', 'LETTRE', sum((glyph(c) for c in LETTERS), [])) + arr('u8', 'CIDX', idx) + arr('u8', 'SHIP', ship)
s += arr('u8', 'MISC', CROSS + DOT + SHOT + EDGE + CELL + FOE + ALT + IPS + radar()) + arr('u8', 'FARTILES', sum(((sum(t, []) + [0] * 999)[:NFAR * 16] for t, _ in fars), [])) + arr('u8', 'FARMAP', sum((m for _, m in fars), []))
sky, ter = [], []
for k in range(len(G['LIGHTS'])):
    G['use'](k); sky += sum((ent(G['backdrop'](p)) for p in range(8)), []); ter += [x for e in ent(G['pal_lines']()) for x in e]
s += arr('u16', 'NOIR', [0] * 304)
dim = lambda c, f: sum(min(15, int((c >> s & 15) * f + .5)) << s for s in (0, 4, 8))
fsky, fter, fpal = [], [], []                 # the fade: 3 darker levels (0.72, 0.45, 0.2) then black
for k, w in enumerate(G['LIGHTS']):
    G['use'](k); a, b = ent(G['backdrop'](0)), [x for e in ent(G['pal_lines']()) for x in e]
    for f in (.72, .45, .2): fsky += [dim(c, f) for c in a]; fter += [dim(c, f) for c in b]
    for f in (1, .72, .45, .2, 0): fpal += [dim(c, f) for c in (w['LIT'], *w['HAZY'])]
blob, at = b'', 0x2F2000                      # the tables of the 8 lights, outside the 64 KiB of the code
for n, t in (('SKYDMA', sky), ('TERDMA', ter), ('FSKY', fsky), ('FTER', fter)):
    s += f'#define {n} ((const u16 __far *)0x{at + len(blob):X}UL)\n'; blob += b''.join(int(x).to_bytes(2, 'little') for x in t)
assert at + len(blob) <= 0x300000; (B / 'light.bin').write_bytes(blob); print('lights', len(blob), 'bytes')
s += arr('u16', 'FPAL', fpal)
refl, wet = [], []                            # the reflection: 3 colours x 5 fades per light ; which lights have water
for k, w in enumerate(G['LIGHTS']):
    G['use'](k); wet.append(int(w['WATERY'])); refl += [dim(c, f) for f in (1, .72, .45, .2, 0) for c in G['mirror_colours']()]
s += arr('u16', 'REFL', refl) + arr('u8', 'WET', wet)
s += arr('u16', 'WHUD', sum(([*w['HUD'], w['DUST']] for w in G['LIGHTS']), []))
W = G['LIGHTS']                               # 12 words: dark, 3 of plane 2, 3 of the enemies, summit, start u, v, angle, 0
s += arr('u16', 'WPAR', sum(([w['LIT'], *w['HAZY'], *w['FOE'], int(w['hm'].max()), *w['START'], G['BIND'][w['TOWN']]] for w in W), []))
s += arr('short', 'SIN', G['SINT']) + arr('u16', 'INV', G['INV']) + arr('u8', 'SIZE_OF', G['SIZE_OF']) + arr('u8', 'KOF', G['KOF']) + arr('u8', 'SEGK', segk) + arr('u16', 'SEGZ', segz) + arr('u16', 'SEGS_', [st for _, st in G['SEGS']])
full = lambda o: sum(3 << (30 - 2 * p) for p in range(max(0, o), min(16, o + 4)))      # 4 pixels from o, 16 px = 32 bits
s += arr('u16', 'KEEPL', [~(full(o) >> 16) & 0xFFFF for o in range(-3, 16)]) + arr('u16', 'KEEPR', [~full(o) & 0xFFFF for o in range(-3, 16)])
(HERE / 'src/data.h').write_text(s)
