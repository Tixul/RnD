"""hud_gen.py - SECTEURS, part E: the PISTOL (in the centre, seen from behind and a little from above, in the fist),
the muzzle flash, the HUD icons and the tables of the shot flash (lightened gradient and palettes).
Reads build/gen.npz (GRAD, PAL from gen.py); writes src/hud.h (the tiles, AND the list of chained sprites: tile, offset
from the previous sprite, palette; computed here from the layers, never by hand).
    python -B hud_gen.py
Drawing: 3 colours + transparent per 8x8 tile (one palette per tile); two layers, the fist (in front) then the
pistol; only non-empty tiles become sprites. Back view wanted by Tixul (he did not like the profile):
slide as a straight block (no point = shell, no band = helmet). Light from the top; cold metal; flame -> white image -> nothing."""
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent
g = np.load(H / 'build/gen.npz')
GRAD = [int(v) for v in g['GRAD']]; PAL = [int(v) for v in g['PAL']]

def c(r, gg, b): return b << 8 | gg << 4 | r
def comp(v): return v & 15, v >> 4 & 15, v >> 8 & 15
def plus(v, n):
    r, gg, b = comp(v); return c(min(15, r + n), min(15, gg + n), min(15, b + n))

WX, WY = 64, 92                    # the pistol, 32 x 32: its top left at rest (centre x 80, down to line 123)
# --- the palettes of the sprites (0 = the peer's digits)
SPAL = {1: [0, c(1, 1, 2), c(5, 6, 7), c(10, 11, 12)],     # the gun: dark, base, light (cold metal)
        2: [0, c(5, 2, 2), c(11, 7, 5), c(14, 11, 8)],     # the hand
        3: [0, c(12, 3, 0), c(15, 9, 1), c(15, 15, 9)],    # the muzzle flame ; the cartridge (brass)
        4: [0, c(5, 1, 2), c(12, 2, 3), c(15, 9, 9)],      # the heart
        5: [0, c(15, 15, 12), c(15, 15, 15), c(15, 15, 15)]}  # the flame, white image

def rows(spec, w=32, h=32):
    out = [('.' * a + s).ljust(w, '.') for a, s in spec] + ['.' * w] * (h - len(spec))
    assert len(out) == h and all(len(r) == w for r in out), [len(r) for r in out]
    return out
# the pistol from behind and a little above, in the middle: the slide (a straight block, its top lit at the left, the
# sight rib in the middle, the front sight), its rear face (the notch of the rear sight), the hammer
GUN = rows([(15, 'dd'), (11, 'dddddddddd'), (11, 'dllldmmmmd'), (11, 'dllldmmmmd'), (11, 'dllldmmmmd'),
            (11, 'dllldmmmmd'), (11, 'dllldmmmmd'), (10, 'dlllldmmmmmd'), (10, 'dlllldmmmmmd'), (10, 'dlllldmmmmmd'),
            (10, 'dlllldmmmmmd'), (10, 'dlllldmmmmmd'), (10, 'dlllldmmmmmd'),
            (10, 'ddddd..ddddd'), (10, 'dmmmd..dmmmd'), (10, 'dmmmmddmmmmd'), (10, 'dmmmmmmmmmmd'),
            (10, 'dmmmmmmmmmmd'), (10, 'dddddmmddddd'), (14, 'dmmd')])
# the fist: the thumb up along the slide at the left, the fingers wrapped at the right, the wrist
HAND = rows([(0, '')] * 14 + [(6, 'DDD'), (5, 'DLLD'), (5, 'DLMD'), (5, 'DLMMD'), (5, 'DLMMMD' + '.' * 11 + 'DDDD'),
             (5, 'DLMMMMDDDDDDDDDDDMMMD'), (4, 'DLL' + 'M' * 19 + 'D'), (4, 'DL' + 'M' * 19 + 'DMD'),
             (4, 'DL' + 'M' * 20 + 'DMD'), (4, 'DL' + 'M' * 19 + 'DMMD'), (5, 'DL' + 'M' * 18 + 'DMD'),
             (5, 'DL' + 'M' * 17 + 'DMMD'), (6, 'DL' + 'M' * 18 + 'D'), (6, 'DL' + 'M' * 17 + 'D'),
             (7, 'DL' + 'M' * 15 + 'D'), (8, 'DL' + 'M' * 13 + 'D'), (8, 'DL' + 'M' * 13 + 'D'), (8, 'DL' + 'M' * 13 + 'D')])
# the muzzle flame, 16 x 8, above the front sight
FLAME = ["....D..DD..D....", ".D..DMDMMDMD..D.", "..DDMMLLLLMMDD..", "DDMMLLLLLLLLMMDD",
         "..DMMLLLLLLMMD..", "...DMMLLLLMMD...", "....DDMLLMDD....", "......DMMD......"]
FLX, FLY = 8, -8
HEART = [".DD.DD..", "DMLDMMD.", "DLMMMMD.", "DMMMMMD.", ".DMMMD..", "..DMD...", "...D....", "........"]
BULLET = ["...DD...", "..DLMD..", "..DLMD..", "..DMMD..", "..DDDD..", "..DLMD..", "..DLMD..", "..DDDD.."]
for r_, w in ((FLAME, 16), (HEART, 8), (BULLET, 8)):
    assert all(len(x) == w for x in r_), r_

IDX = {'.': 0, 'd': 1, 'm': 2, 'l': 3, 'D': 1, 'M': 2, 'L': 3}
def tile(rws, x0, y0):
    out = []
    for y in range(8):
        w = 0
        for x in range(8): w |= IDX[rws[y0 + y][x0 + x]] << (14 - 2 * x)
        out.append(w)
    return out
# --- the 2nd weapon: the SCATTERGUN (fusil a eclats), from behind like the pistol (concept atelier/ia/a1/a2_fusil_g3) :
# two barrels with their round muzzles up, the receiver, the left fist on the barrels (its first tile at the SAME place
# as the pistol's first sprite: hudv.asm moves sprite 8 the same way for both), the right fist on the grip
def place(segs, w=32, h=32):
    g = [['.'] * w for _ in range(h)]
    for y, x, s in segs:
        for i, ch in enumerate(s):
            if ch != ' ': g[y][x + i] = ch
    return [''.join(r) for r in g]
# the SAME fist as the pistol (its first sprite at the same place), on a canvas 8 lines taller (FOY = 8): above it the
# two barrels side by side, seen from behind, going away up the view (a little narrower at their end), the rib between
# them lit, the bead at its end ; the receiver in the fist. The muzzles face away: they are not seen.
FOX, FOY = 0, 8
def canon():
    g = [['.'] * 32 for _ in range(40)]
    for y in range(0, 24):                              # down into the fist (it hides the receiver): tiles rows 0..2
        hw = 5 + (y * 3) // 24                          # half width 5 (far) .. 7 (near)
        for l, r in ((16 - hw, 15), (16, 15 + hw)):     # each barrel a tube: outline, its own highlight, mid
            for x in range(l, r + 1):
                ch = 'd' if x in (l, r) else 'l' if x <= l + 2 else 'm'
                if y == 0: ch = 'd' if l < x < r else '.'                  # the rounded end
                g[y][x] = ch
    return [''.join(r) for r in g]
FGUN = canon()
FHAND = ['.' * 32] * 8 + HAND
SHELL = [".DDDDDD.", ".DLMMMD.", ".DLMMMD.", ".DLMMMD.", ".DLMMMD.", ".DDDDDD.", ".DLLLLD.", ".DDDDDD."]

# --- the sprites, in OAM order: the fist (in front), the weapon, (empty ones: both weapons the same count), the flame ;
# (tile, x, y from the weapon's top left, pal). The ammunition's icon (bullet / shell) belongs to the weapon's tiles.
def sprites(hand, gun, ox=0, oy=0):                    # (ox, oy): the canvas point at the weapon's top left
    s = []
    for rws, pal in ((hand, 2), (gun, 1)):
        for ty in range(len(rws) // 8):
            for tx in range(len(rws[0]) // 8):
                tt = tile(rws, tx * 8, ty * 8)
                if any(tt): s.append((tt, tx * 8 - ox, ty * 8 - oy, pal))
    return s
ARMES = [(sprites(HAND, GUN), BULLET), (sprites(FHAND, FGUN, FOX, FOY), SHELL)]
FL0 = max(len(s) for s, _ in ARMES)
for k, (s, _) in enumerate(ARMES):
    fy = FLY - 8 * k                                                       # the scattergun's barrels end 8 lines higher
    assert (s[0][1], s[0][2]) == (ARMES[0][0][0][1], ARMES[0][0][0][2]), 'the first sprite: the same place for both'
    while len(s) < FL0: s.append(([0] * 8, s[-1][1], s[-1][2], 0))          # empty (transparent tile)
    s += [(tile(FLAME, 0, 0), FLX, fy, 3), (tile(FLAME, 8, 0), FLX + 8, fy, 3)]
NW = FL0 + 2
SETS = [[x[0] for x in s] + [tile(HEART, 0, 0), tile(icon, 0, 0)] for s, icon in ARMES]
TILES = SETS[0]
assert 491 + len(TILES) <= 512, len(TILES)                       # tiles 491.. (the peer's digits: 481..490)
assert 8 + NW + 7 <= 64
SPR = ARMES[0][0]
X0, Y0 = SPR[0][1], SPR[0][2]
def offs(s):
    return ([s[0][1] & 255] + [(s[i][1] - s[i - 1][1]) & 255 for i in range(1, NW)],
            [s[0][2] & 255] + [(s[i][2] - s[i - 1][2]) & 255 for i in range(1, NW)], [x[3] for x in s])
OFS = [offs(s) for s, _ in ARMES]

# --- the flash of the shot: the gradient and the walls' palettes lighter (the view's lines only ; colour 0 stays)
# (one set per level: each has its colours, gen.py NIVEAUX ; hud.c picks it with niv)
NNIV = int(g['NNIV']); FLASH = []
for n in range(NNIV):
    GRn = [int(v) for v in g[f'GRAD_{n}']]; PAn = [int(v) for v in g[f'PAL_{n}']]
    GF1 = [plus(v, 7) if v else 0 for v in GRn]; GF2 = [plus(v, 3) if v else 0 for v in GRn]
    for y in range(28, 28 + 96): GF1[y] = GF1[y] or c(7, 7, 7); GF2[y] = GF2[y] or c(3, 3, 3)
    PF1 = [v if i % 4 == 0 else plus(v, 5) for i, v in enumerate(PAn)]
    PF2 = [v if i % 4 == 0 else plus(v, 2) for i, v in enumerate(PAn)]
    FLASH.append((GF1, GF2, PAn, PF1, PF2))
# --- the walk: the pistol sways (x) and bobs (y), 32 steps ; the recoil after the shot (hfire 12 .. 0): down and back
BX = [int(round(3 * np.sin(2 * np.pi * t / 32))) for t in range(32)]
BY = [int(round(2 * abs(np.sin(2 * np.pi * t / 32)))) for t in range(32)]
REC = [0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 3, 4, 5] + [5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9, 9]
CAD = (12, 30)                     # hfire at the shot: the pistol, the scattergun (hud.c hcad ; RECUL[hfire])

def arr(name, typ, vals, n=16, pub=False):
    s = f'{"" if pub else "static "}const {typ} __far {name}[{len(vals)}] = {{\n'
    for i in range(0, len(vals), n): s += ','.join(str(int(v)) for v in vals[i:i + n]) + ',\n'
    return s + '};\n'
out = '/* hud.h - generated by hud_gen.py (SECTEURS, part E). Do not edit. */\n#define T_HUD 491\n'
out += f'#define NHT {len(TILES)}\n#define WX {WX}\n#define WY {WY}\n#define NHPAL {len(SPAL)}\n'
out += f'#define NW {NW}            /* the pistol\'s chained sprites (8 .. 8 + NW - 1), the flame included */\n'
out += f'#define FL0 {FL0}           /* the flame: sprites 8 + FL0, 8 + FL0 + 1 */\n#define X0 {X0}\n#define Y0 {Y0}\n'
# the flash rewrites only the palettes in use (the last non-empty one + 1): 4 words a plane today, not 64
NPF = max(i // 4 for i, v in enumerate(PAL) if v) + 1
out += f'#define HPALN {NPF}\n'
out += arr('HTILES', 'u16', [w for t in SETS[0] for w in t]) + arr('HTILES2', 'u16', [w for t in SETS[1] for w in t])
out += f'#define CAD1 {CAD[0]}\n#define CAD2 {CAD[1]}\n'
out += arr('HPAL', 'u16', [v for p in sorted(SPAL) for v in SPAL[p]])
for k, (ox, oy, op) in enumerate(OFS):
    sfx = '' if k == 0 else '2'
    out += arr('OFX' + sfx, 'u8', ox, 32) + arr('OFY' + sfx, 'u8', oy, 32) + arr('OPAL' + sfx, 'u8', op, 32)
out += f'#define NNIVH {NNIV}\n'
for n, (GF1, GF2, PAn, PF1, PF2) in enumerate(FLASH):
    out += arr(f'GRADF1_{n}', 'u16', GF1) + arr(f'GRADF2_{n}', 'u16', GF2)
    out += arr(f'PALN_{n}', 'u16', PAn) + arr(f'PALF1_{n}', 'u16', PF1) + arr(f'PALF2_{n}', 'u16', PF2)
for k in ('GRADF1', 'GRADF2', 'PALN', 'PALF1', 'PALF2'):     # per level: the address of its table (index niv)
    out += f'static const u32 __far L{k}[{NNIV}] = {{ ' + ', '.join(f'(u32){k}_{n}' for n in range(NNIV)) + ' };\n'
# hudv.asm: sprite 8's place (x | y << 8) per step of the walk ; the recoil is added to y
out += arr('BXY', 'u16', [(WX + X0 + BX[t]) | (WY + Y0 + BY[t]) << 8 for t in range(32)], pub=True)
out += arr('RECUL', 'u8', REC, pub=True)
p = H / 'src/hud.h'; t = p.with_suffix('.tmp'); t.write_bytes(out.replace('\n', '\r\n').encode()); t.replace(p)
print('src/hud.h :', len(TILES), 'tuiles,', NW, 'sprites chaines (flamme comprise),', len(GRAD), 'lignes de degrade')
