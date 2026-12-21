"""PLEIN GAZ - copie du generateur du labo labs/6-audio/full-mix-racer, adaptee au jeu :
kart du concept ComfyUI g1 (joueur 32x24 en sprites, rivaux = la meme image zoomee), circuit en
DISTANCE, table distance -> rangee de profondeur, plus de musique de test (musique = common/son.py).

full-mix-racer - R&D 20/12/2026. MIX: z80-road-rivals (Z80 road + 2 zoomed rivals) + ../mixeur_pcm
moved to micro-DMA CHANNEL 2 (Timer2, 8 kHz): EVERY timer and 3 DMA channels at once.
  Sounds mixed by the TLCS-900 in its main loop (before the rivals' zoom), driven by the race:
  - ENGINE: a 256-byte waveform (2 firings per turn) read at a PITCH (phase 8.8 += step):
    step glides (+/- ENG_GLIDE per block) towards engine_target(curve, hill, segment):
    idle at ARRET, strains uphill, revs in dips, drops in bends; both sides;
  - SKID: a 1024-sample screech loop while |CURVE| >= SKID_MIN, on the OUTER side of the bend;
  - WHOOSH: one-shot when a rival comes close (row crosses WHOOSH_ROW), on ITS side.
  Every block carries a 16-byte record (0x5100 + (k & 3) * 16) of what it was mixed with;
  block_model() rebuilds it sample for sample.

z80-road-rivals - R&D 20/12/2026. z80-road + two RIVAL karts placed on the road (bends AND
crests) and ZOOMED in real time by the TLCS-900, left free by the Z80 road:
  - the Z80 also stores, for each depth row, the screen line where it lands (ROWLINE, after the
    4 parameter bytes of each buffer); the TLCS-900 reads 3 bytes per rival: the line, its V
    (the row is visible iff that line shows it: hidden behind a crest otherwise) and its H;
  - zm.asm: ZOOM ONLY (no rotation) of a 32x32 kart from a 256x256 ROM texture (0x230000):
    5 instructions per pixel (rz.asm: 7), rows above the kart written as zeros without
    sampling: the cost follows the size on screen. zoom_model() = its Python twin.

z80-road - R&D 20/12/2026. An arcade PSEUDO-3D ROAD (bends, crests, dips, kerb and lane stripes
that rush past) at ~0 % of the TLCS-900: a COMBINATION of
  - ../z80_copro      the Z80 computes, every frame, a 152-line scroll table (H, V of plane 2) in
                      ITS OWN RAM; micro-DMA channel 0 (H-blank) pours it into 0x8034/0x8035;
  - ../couleurs_2dma  a SECOND channel (Timer1 in cascade on Timer0): 2 bytes per line into the
                      BACKDROP (0x83E0) from a fixed ROM table: sky gradient + haze beyond crests;
  - ../z80_ultraleger the same Z80 still plays the music.
New tricks:
  * STRIPES WITHOUT PALETTE WRITES: plane 2 holds the road twice: depth rows 0..103 "light"
    (palette 0: light grass, white kerb, grey road, white centre dash) and rows 128..231 "dark"
    (palette 1: dark grass, red kerb, grey road, no dash). Rows 104..127 / 232..255 are
    transparent. For each screen line the Z80 picks the row of the right depth AND the right
    variant through V alone: parity = ((ZT[r] + POS) & 4).
  * CRESTS AND DIPS: road row r (depth z = ZT[r]) is drawn at line 48 + r +/- (|HILL| * ZQ[r]) >> 4
    (ZQ = z >> 2; the products come from a 33-entry table M rebuilt once per frame). Lines are
    filled from the bottom up; a row that lands below the lines already filled is HIDDEN (behind
    the crest); a row spread over several lines is stretched (dip). Lines left above = a
    transparent row (V = 112 - y) -> the backdrop (haze).
  * BENDS: x += dx, dx += CURVE per line from the bottom (as z80-scroll-tables); H = 48 + x >> 8.
The TLCS-900 only writes CURVE / HILL / SPEED (from a ROM track), re-arms the 2 DMA channels,
feeds the music ring and sets plane 1 (mountains) H scroll from the Z80's SKYX.

Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..0x04FF program
  0x0500 BUF0: 152 x (H, V), then 4 bytes: CURVE, HILL, POS, SKYX used for it (for the bench)
  0x0700 BUF1 (same)
  0x0880 ROWTAB: for r = 103 .. 0, 4 bytes (ZQ[r], 0x0D, 0, ZT[r]): read by POP DE / POP AF
  0x0D00 M[33]                  stack below 0x0E00
SPEED-UP (first version: 95 % of the Z80, late frames): M by one add per entry, rows read with
POP, sign and POS patched into the code once per frame, H merged into the line loop, no wrap test
(a row never lands above line 16). H of the lines above the road (transparent row) is not written.
  0x0E00 music ring             0x0F00.. shared variables
"""
import json
import math
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
BUF0, BUF1, ROWTAB, M_A = 0x0500, 0x0700, 0x08A0, 0x0D00
CODE_MAX = 0x0500
IMAGE_END = ROWTAB + 4 * 104
NROWS, TOP = 104, 48
EMPTY_ROW = 112
FONT_BASE, ROAD_BASE = 128, 256

Z80_SRC = """
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
CURVE equ 0x0f06
HILL equ 0x0f07
SPEED equ 0x0f08
READY equ 0x0f09
SKIP equ 0x0f0a
POS equ 0x0f0b
SKYX equ 0x0f0c
BACK equ 0x0f0d
DONE equ 0x0f0e
LATE equ 0x0f0f
UCURVE equ 0x0f10
UHSGN equ 0x0f11
UHILL equ 0x0f12
RUN equ 0x0f13
SAVESP equ 0x0f14
ROWTAB equ 0x08a0
MTAB equ 0x0d00
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld e, a
    ld ix, 0
wait:
    inc ix
    ld a, (TICK)
    cp e
    jr z, wait
    ld e, a
    ld (IDLE), ix
    push de
    call music
    call fx
    pop de
    ld a, (TICK)
    cp e
    jr z, ontime
    ld hl, LATE
    inc (hl)
ontime:
    ld ix, 0
    jr wait

; ---- ultralight music: one frame of the baked PSG stream ----
music:
    ld h, 0x0e
    ld a, (RD)
    ld l, a
    ld a, (SKIP)
    or a
    jr z, seg
    dec a
    ld (SKIP), a
    ret
seg:
    call getb
    or a
    jr z, mdone
    bit 7, a
    jr nz, mskip
    ld b, a
    and 0x3f
    ld c, a
    bit 6, b
    jr nz, right
left:
    call getb
    ld (0x4001), a
    dec c
    jr nz, left
    jr seg
right:
    call getb
    ld (0x4000), a
    dec c
    jr nz, right
    jr seg
mskip:
    and 0x7f
    ld (SKIP), a
mdone:
    ld a, l
    ld (RD), a
    ret
getb:
    ld a, (WR)
    cp l
    jr z, under
    ld a, (hl)
    inc l
    ret
under:
    ld a, 1
    ld (UND), a
    jr getb

; ---- the road table of the next frame, into the buffer the DMA is NOT reading ----
fx:
    ld a, (RUN)
    or a
    ret z
    ld a, (CURVE)
    ld (UCURVE), a
    ld a, (HILL)
    ld (UHILL), a
; sign of HILL -> self-modified 'nop nop' (crest) or 'neg' (dip) in the row loop; A = |HILL|
    ld hl, 0
    bit 7, a
    jr z, hpos
    neg
    ld hl, 0x44ed
hpos:
    ld (smcneg), hl
; M[q] = (|HILL| * q) >> 4 = high byte of q * (|HILL| << 4), q = 0..32
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ex de, hl
    ld hl, 0
    ld bc, MTAB
mloop:
    ld a, h
    ld (bc), a
    add hl, de
    inc c
    ld a, c
    cp 33
    jr nz, mloop
; position (self-modified into the row loop) and sky
    ld a, (SPEED)
    ld b, a
    ld a, (POS)
    add a, b
    ld (POS), a
    ld (smcpos+1), a
    ld a, (UCURVE)
    sra a
    sra a
    ld c, a
    ld a, (SKYX)
    sub c
    ld (SKYX), a
; back buffer: its tail (base + 0x130) gets the parameters it is made with
    ld a, (READY)
    xor 1
    ld (BACK), a
    add a, a
    add a, 0x06
    ld h, a
    ld l, 0x30
    ld a, (UCURVE)
    ld (hl), a
    inc l
    ld a, (UHILL)
    ld (hl), a
    inc l
    ld a, (POS)
    ld (hl), a
    inc l
    ld a, (SKYX)
    ld (hl), a
    inc l
    push hl
    pop iy
    ld l, 0x2f
; alternate set: HL' = x, DE' = dx, BC' = CURVE (sign-extended)
    exx
    ld hl, 0
    ld de, 0
    ld a, (UCURVE)
    ld c, a
    rla
    sbc a, a
    ld b, a
    exx
; rows r = 103 (near) .. 0 (far), read with POP from ROWTAB: (ZQ, page of M), (0, ZT).
; C = highest line not yet filled; HL -> its V byte. Interrupts are off: SP is free to walk.
    ld (SAVESP), sp
    ld sp, ROWTAB
    ld c, 151
    ld b, 104
rowloop:
    pop de
    ld a, (de)
smcneg:
    nop
    nop
    add a, b
    add a, 47
    ld e, a
    ld (iy+0), e
    inc iy
    ld d, b
    dec d
    pop af
smcpos:
    add a, 0
    and 4
    jr z, fill
    set 7, d
; lines C down to E get row D: V = D - line, H = 48 + (x >> 8) with dx += CURVE, x += dx
fill:
    ld a, c
    cp e
    jr c, rownext
    ld a, d
    sub c
    ld (hl), a
    dec hl
    exx
    ex de, hl
    add hl, bc
    ex de, hl
    add hl, de
    ld a, h
    exx
    add a, 48
    ld (hl), a
    dec hl
    dec c
    jr fill
rownext:
    djnz rowloop
    ld sp, (SAVESP)
; lines left above: a transparent row (H not written)
rest:
    ld a, 112
    sub c
    ld (hl), a
    dec hl
    dec hl
    dec c
    ld a, c
    inc a
    jr nz, rest
    ld a, (BACK)
    ld (READY), a
    ld hl, DONE
    inc (hl)
    ret
"""


def z_tables():
    zt = [min(255, round(1024 / (r + 8))) for r in range(NROWS)]
    zq = [z >> 2 for z in zt]
    return zt, zq


ZT, ZQ = z_tables()


def s8(v):
    return v - 256 if v & 0x80 else v


def model(curve, hill, pos):
    """(304 bytes, first line NOT filled by a road row): the H bytes of lines <= that one are not
    written by the Z80 (transparent row) and must not be compared."""
    buf = [0] * 304
    c = s8(curve) & 0xFFFF
    x = dx = 0
    for y in range(151, -1, -1):
        dx = (dx + c) & 0xFFFF
        x = (x + dx) & 0xFFFF
        buf[2 * y] = (48 + (x >> 8)) & 255
    h = s8(hill)
    ah, dip = abs(h), h < 0
    m = [((ah * q) & 0xFFFF) >> 4 for q in range(33)]
    ytop = 151
    rowline = []
    for b in range(NROWS, 0, -1):
        r = b - 1
        off = m[ZQ[r]]
        yr = (b + 47 - off) & 255 if dip else (b + 47 + off) & 255
        rowline.append(yr)
        d = r | (0x80 if (pos + ZT[r]) & 4 else 0)
        while ytop >= yr:
            buf[2 * ytop + 1] = (d - ytop) & 255
            ytop -= 1
    assert ytop >= 15
    for y in range(ytop, -1, -1):
        buf[2 * y + 1] = (EMPTY_ROW - y) & 255
    return buf, ytop, rowline


# ---------------------------------------------------------------- graphics
def rgb(r, g, b):
    return (b << 8) | (g << 4) | r


ROAD_PAL = [0, rgb(4, 10, 2), 0xFFF, rgb(8, 8, 8),          # light: grass, white kerb, road
            0, rgb(3, 7, 1), rgb(14, 2, 2), rgb(7, 7, 7)]    # dark: grass, red kerb, road
MOUNT_PAL = [0, 0, 0x845, 0xCBB]
SKY_TOP, HAZE = (2, 4, 11), (12, 13, 15)


def road_row(r, light):
    """256 colour indices of depth row r (plane x, road centred between 127 and 128)."""
    w = 74 * (r + 8) / 111
    kw = max(1.0, w * 0.12)
    dw = w * 0.035
    out = []
    for x in range(256):
        d = abs(x + 0.5 - 128)
        if light and d < max(0.5, dw):
            out.append(2)
        elif d < w - kw:
            out.append(3)
        elif d < w:
            out.append(2)
        else:
            out.append(1)
    return out


def plane():
    """256 x 256 colour indices of plane 2 + the palette of each 8-row band."""
    rows = [[0] * 256 for _ in range(256)]
    for r in range(NROWS):
        rows[r] = road_row(r, True)
        rows[128 + r] = road_row(r, False)
    pal_of_trow = [0 if tr < 16 else 1 for tr in range(32)]
    return rows, pal_of_trow


def tiles_and_map(rows, pal_of_trow):
    tiles, index, pmap = [], {}, []
    for tr in range(32):
        for tc in range(32):
            pix = [rows[tr * 8 + y][tc * 8:tc * 8 + 8] for y in range(8)]
            key = tuple(tuple(p) for p in pix)
            flip = tuple(tuple(reversed(p)) for p in pix)
            if key in index:
                t, hf = index[key], 0
            elif flip in index:
                t, hf = index[flip], 1
            else:
                t, hf = len(tiles), 0
                index[key] = t
                tiles.append([sum(p[x] << (14 - 2 * x) for x in range(8)) for p in pix])
            pmap.append((ROAD_BASE + t) | (pal_of_trow[tr] << 9) | (hf << 15))
    return tiles, pmap


def tile(rows_):
    return [sum(int(ch) << (14 - 2 * i) for i, ch in enumerate(r)) for r in rows_]


def mountain_tiles():
    left = tile(['00000002', '00000022', '00000222', '00002222', '00022222', '00222222', '02222222', '22222222'])
    right = tile(['20000000', '22000000', '22200000', '22220000', '22222000', '22222200', '22222220', '22222222'])
    body = tile(['22222222', '22232222', '22222222', '22222232', '22222222', '23222222', '22222222', '22222222'])
    return left + right + body


KART = ['0000003333000000', '0000033333300000', '0000033223300000', '0000003333000000',
        '0000011111100000', '0000111111110000', '2201111111111022', '2211111111111122',
        '2211111111111122', '2201112222111022', '0001111111111000', '0111111111111110',
        '2211113333111122', '2211111111111122', '2201111111111022', '0000000000000000']


def kart_image():
    """Concept ComfyUI kart_g1 -> 32 x 26, indices 0 (transparent) .. 3 : 1 carrosserie, 2 sombre, 3 clair."""
    from PIL import Image
    import numpy as np
    from scipy import ndimage
    a = np.asarray(Image.open(HERE / 'concepts' / 'kart_g1.png').convert('RGB')).astype(int)
    lab, _ = ndimage.label(a.max(-1) < 14)
    bord = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1]); bord.discard(0)
    fond = ~ndimage.binary_fill_holes(~np.isin(lab, list(bord)))
    ys, xs = np.where(~fond)
    bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    im = np.asarray(Image.fromarray(a.astype(np.uint8)).crop(bb).resize((32, 26), Image.BOX)).astype(float)
    m = np.asarray(Image.fromarray((~fond * 255).astype(np.uint8)).crop(bb).resize((32, 26), Image.BOX)) > 100
    out = [[0] * 32 for _ in range(26)]
    for y in range(26):
        for x in range(32):
            if not m[y, x]:
                continue
            r, g, b = im[y, x]
            lum = 0.3 * r + 0.59 * g + 0.11 * b
            if r > 1.6 * g and r > 90:
                out[y][x] = 3 if lum > 150 else 1
            else:
                out[y][x] = 3 if lum > 140 else 2
    for y in range(1, 25):                        # cou du pilote : trou d'une ligne entre casque et corps
        for x in range(32):
            if out[y][x] == 0 and out[y - 1][x] and out[y + 1][x]:
                out[y][x] = 2
    return out


KIMG = kart_image()
KART_PAL = [0, rgb(14, 1, 1), rgb(2, 2, 3), rgb(15, 12, 12)]


def kart_tiles():
    """Joueur : 32 x 24 (les 24 premieres lignes de l'image), 4 x 3 cases."""
    out = []
    for ty in range(3):
        for tx in range(4):
            out += tile([''.join(str(KIMG[ty * 8 + r][tx * 8 + c]) for c in range(8)) for r in range(8)])
    return out


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def backdrop_line(y):
    return rgb(*mix(SKY_TOP, HAZE, min(1.0, y / 47))) if y < TOP else rgb(*HAZE)


def backdrop_table():
    """Entry e lands at the start of line e - 1 (entry 0 during line 198): line y shows entry y + 1."""
    return [backdrop_line(max(0, e - 1)) for e in range(152)]


# Track: (frames, CURVE target, HILL target, phase name). CURVE moves 1 step every 4 frames,
# HILL 1 step every 2 frames, towards the target.
# Circuit du jeu : (DISTANCE en unites de profondeur, CURVE cible, HILL cible, nom). CURVE avance d'un
# pas toutes les 4 images, HILL toutes les 2, vers la cible du troncon ou se trouve le joueur.
TRACK = [(500, 0, 0, 'DEPART'), (700, 3, 0, 'VIRAGE D'), (300, 0, 0, 'DROIT'), (600, 0, 13, 'BOSSE'),
         (300, 0, 0, 'DROIT'), (700, -4, 0, 'VIRAGE G'), (500, 0, -13, 'CREUX'), (600, 4, 6, 'VIRAGE D'),
         (400, 0, 0, 'DROIT'), (700, -3, 12, 'COL'), (600, 3, -12, 'DESCENTE'), (500, -2, 0, 'VIRAGE G'),
         (300, 0, 0, 'ARRIVEE')]
LAP = sum(t[0] for t in TRACK)


def track_params():
    """CURVE, HILL (signed) for every frame of one lap, as main.c computes them."""
    out = []
    c = h = 0
    f = 0
    for n, ct, ht, _name in TRACK:
        for _ in range(n):
            if f % 4 == 0 and c != ct:
                c += 1 if ct > c else -1
            if f % 2 == 0 and h != ht:
                h += 1 if ht > h else -1
            out.append((c, h))
            f += 1
    return out


# ---------------------------------------------------------------- rivals
TEX_OFS = 0x30000
RIVAL_PERIOD = 600
RIVAL_MIN_R = 9                     # farther: hidden (zoom footprint would exceed 256 texels)
RIVAL_PAL = [[0, rgb(2, 6, 15), rgb(2, 2, 3), rgb(12, 14, 15)], [0, rgb(2, 13, 4), rgb(2, 2, 3), rgb(14, 15, 10)]]


def rival_tex():
    """256 x 256, 1 octet par texel (couleur 0..3) : l'image du kart 32 x 26 en u = 112..143,
    v = 118..143 (le bas du kart sur le bas du cadre)."""
    t = bytearray(65536)
    for y in range(26):
        for x in range(32):
            t[(118 + y) * 256 + 112 + x] = KIMG[y][x]
    return bytes(t)


def zoom_params(r):
    """U0, DU, V0, DV, first drawn row of the 32x32 frame for depth row r (scale (r+8)/111,
    kart bottom on the frame's bottom row, centred)."""
    du = round(256 * 111 / (r + 8))
    u0 = round(128 * 256 - 15.5 * du) & 0xFFFF
    v0 = round(144 * 256 - 31.5 * du) & 0xFFFF
    y0 = 32
    for y in range(32):
        if 112 <= ((v0 + y * du) & 0xFFFF) >> 8 <= 143:
            y0 = y
            break
    return u0, du, v0, du, y0


def zoom_model(tex, r):
    """The 256 bytes of the 16 tiles as zm.asm writes them (tile t = ty * 4 + tx)."""
    u0, du, v0, dv, y0 = zoom_params(r)
    out = bytearray(256)
    for y in range(32):
        if y < y0:
            continue
        v = (v0 + y * dv) & 0xFFFF
        u = u0
        for g in range(4):
            px = []
            for _ in range(8):
                px.append(tex[(v >> 8) * 256 + (u >> 8)])
                u = (u + du) & 0xFFFF
            hi = (px[0] << 6) | (px[1] << 4) | (px[2] << 2) | px[3]
            lo = (px[4] << 6) | (px[5] << 4) | (px[6] << 2) | px[7]
            base = ((y >> 3) * 4 + g) * 16 + (y & 7) * 2
            out[base + 1] = hi; out[base] = lo
    return bytes(out)


def rival_rows():
    """Depth row of each rival for each frame of a 600-frame cycle (255 = too far, hidden)."""
    out = [[], []]
    for k in range(RIVAL_PERIOD):
        for i in range(2):
            d = 38 + 26 * math.sin(2 * math.pi * (k / RIVAL_PERIOD * (1 + i)) + i * 2.1)
            r = round(1024 / d) - 8
            out[i].append(255 if r < RIVAL_MIN_R else min(r, NROWS - 1))
    return out


# ---------------------------------------------------------------- sound (full-mix-racer)
RATE, PCM_TREG, BLOCK = 8000, 6, 160
ENG_AMP, SKID_AMP, WHOOSH_AMP = 18, 14, 20
ENG_IDLE, ENG_RUN, ENG_GLIDE = 420, 860, 12
SKID_MIN, SKID_LEN = 3, 1024
WHOOSH_ROW = 64
REC_BASE = 0x5100


def s16(v):
    return v - 65536 if v & 0x8000 else v


def engine_wave():
    """256 signed samples = one engine turn: 2 firings (the 2nd weaker), each a decaying low
    harmonic with a rough edge."""
    out = []
    for j in range(256):
        v = 0.0
        for start, amp in ((0, 1.0), (128, 0.75)):
            t = (j - start) % 256 / 128.0
            v += amp * math.exp(-3.5 * t) * (math.sin(2 * math.pi * 1.5 * t) + 0.35 * math.sin(2 * math.pi * 4.5 * t))
        out.append(v)
    m = max(abs(x) for x in out)
    return [max(-ENG_AMP, min(ENG_AMP, round(ENG_AMP * x / m))) for x in out]


def skid_loop():
    """1024 signed samples: tyre screech = noise ring-modulated by a wavering 1.6-2.2 kHz tone,
    ends faded so the loop does not click."""
    import random
    rnd = random.Random(7)
    out, ph, lp = [], 0.0, 0.0
    for i in range(SKID_LEN):
        f = 1900 + 300 * math.sin(2 * math.pi * i / SKID_LEN * 4)
        ph += f / RATE
        lp += 0.6 * (rnd.uniform(-1, 1) - lp)
        out.append((0.55 * math.sin(2 * math.pi * ph) + 0.45 * lp) * (1 if (ph % 1) < 0.5 else 0.6))
    m = max(abs(x) for x in out)
    return [max(-SKID_AMP, min(SKID_AMP, round(SKID_AMP * x / m))) for x in out]


def whoosh():
    """0.4 s: low-passed noise whose cutoff and level rise then fall (a kart passing)."""
    import random
    rnd = random.Random(11)
    n = int(0.4 * RATE)
    out, lp = [], 0.0
    for i in range(n):
        x = i / n
        env = math.sin(math.pi * x) ** 2
        lp += (0.05 + 0.4 * env) * (rnd.uniform(-1, 1) - lp)
        out.append(lp * env)
    m = max(abs(x) for x in out)
    return [max(-WHOOSH_AMP, min(WHOOSH_AMP, round(WHOOSH_AMP * x / m))) for x in out]


def engine_target(curve, hill, seg):
    """The pitch (step 8.8) the engine heads for, as main.c computes it (curve, hill signed)."""
    if seg == 0:
        return ENG_IDLE
    return ENG_RUN - 6 * hill - 12 * abs(curve)


def approach(step, target):
    d = max(-ENG_GLIDE, min(ENG_GLIDE, target - step))
    return step + d


def parse_record(rec):
    """The 16-byte block record: step, phase, curve, hill, seg, skid pan, skid pos, whoosh 0/1
    positions (0xFFFF = silent), block number."""
    w = lambda o: rec[o] | (rec[o + 1] << 8)  # noqa: E731
    return dict(step=w(0), phase=w(2), curve=s8(rec[4]), hill=s8(rec[5]), seg=rec[6], skid=rec[7],
                skid_pos=w(8), wpos=[w(10), w(12)], k=w(14))


def block_model(r, wave, skid, wh):
    """The 160 words (low byte -> 0xA2, high byte -> 0xA3) of the block mixed with record r."""
    a2 = [0] * BLOCK; a3 = [0] * BLOCK
    ph = r['phase']
    for i in range(BLOCK):
        x = wave[ph >> 8]
        a2[i] += x; a3[i] += x
        ph = (ph + r['step']) & 0xFFFF
    if r['skid']:
        for i in range(BLOCK):
            x = skid[(r['skid_pos'] + i) % SKID_LEN]
            if r['skid'] & 1:
                a2[i] += x
            if r['skid'] & 2:
                a3[i] += x
    for v in range(2):
        p = r['wpos'][v]
        if p == 0xFFFF:
            continue
        pan = 2 if v == 0 else 1                      # rival 0 on the left (0xA3), 1 on the right
        for i in range(min(BLOCK, len(wh) - p)):
            if pan & 1:
                a2[i] += wh[p + i]
            else:
                a3[i] += wh[p + i]
    assert all(-128 <= x <= 127 for x in a2 + a3)
    return [((x + 128) & 255) | (((y + 128) & 255) << 8) for x, y in zip(a2, a3)]


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ in ('u8', 's8') else (lambda v: f'0x{v:04X}')
    ctyp = 'signed char' if typ == 's8' else typ
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {ctyp} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    code, _sym = assemble(Z80_SRC)
    assert len(code) <= CODE_MAX, len(code)
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    for k, r in enumerate(range(NROWS - 1, -1, -1)):
        image[ROWTAB + 4 * k:ROWTAB + 4 * k + 4] = bytes([ZQ[r], M_A >> 8, 0, ZT[r]])
    rows, pal_of_trow = plane()
    tiles, pmap = tiles_and_map(rows, pal_of_trow)
    assert ROAD_BASE + len(tiles) <= 512, len(tiles)
    names = sorted({t[3] for t in TRACK})
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define FONT_BASE {FONT_BASE}', f'#define ROAD_BASE {ROAD_BASE}', f'#define ROAD_TILES {len(tiles)}',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define LAP {LAP}u',
           f'#define NSEG {len(TRACK)}',
           c_array('Z80_IMAGE', 'u8', list(image), 24),
           c_array('ROAD_TILE_DATA', 'u16', [w for t in tiles for w in t]),
           c_array('ROAD_MAP', 'u16', pmap),
           c_array('ROAD_PAL', 'u16', ROAD_PAL), c_array('MOUNT_PAL', 'u16', MOUNT_PAL),
           c_array('MOUNT_TILES', 'u16', mountain_tiles()), c_array('KART', 'u16', kart_tiles()), c_array('KART_PAL', 'u16', KART_PAL),
           c_array('BACKDROP', 'u16', backdrop_table()),
           c_array('SEG_LEN', 'u16', [t[0] for t in TRACK]),
           c_array('SEG_CURVE', 's8', [t[1] for t in TRACK]),
           c_array('SEG_HILL', 's8', [t[2] for t in TRACK]),
           c_array('SEG_NAME', 'u8', [names.index(t[3]) for t in TRACK])]
    out.append('static const char __far *const NAMES[%d] = {%s};' % (len(names), ','.join(f'"{(n + "        ")[:8]}"' for n in names)))
    zp = [zoom_params(r) for r in range(NROWS)]
    rr = rival_rows()
    (HERE / 'build/tex.bin').write_bytes(rival_tex())
    out += [f'#define TEX_ADDR 0x{0x200000 + TEX_OFS:06X}UL', f'#define RIVAL_PERIOD {RIVAL_PERIOD}',
            c_array('Z_U0', 'u16', [p[0] for p in zp]), c_array('Z_DU', 'u16', [p[1] for p in zp]),
            c_array('Z_V0', 'u16', [p[2] for p in zp]), c_array('Z_Y0', 'u8', [p[4] for p in zp]),
            c_array('ROW_OF_D', 'u8', [255 if d < 7 or d > 60 else min(NROWS - 1, round(1024 / max(d, 1)) - 8) for d in range(64)]),
            c_array('RIVAL_PAL', 'u16', RIVAL_PAL[0] + RIVAL_PAL[1])]
    wave, sk, wh = engine_wave(), skid_loop(), whoosh()
    out += [f'#define PCM_TREG {PCM_TREG}', f'#define BLOCK {BLOCK}', f'#define ENG_IDLE {ENG_IDLE}',
            f'#define ENG_RUN {ENG_RUN}', f'#define ENG_GLIDE {ENG_GLIDE}', f'#define SKID_MIN {SKID_MIN}',
            f'#define SKID_LEN {SKID_LEN}', f'#define WHOOSH_ROW {WHOOSH_ROW}', f'#define WHOOSH_LEN {len(wh)}',
            f'#define REC_BASE 0x{REC_BASE:04X}UL',
            c_array('ENG_WAVE', 'u8', [x & 255 for x in wave]), c_array('SKID_DATA', 'u8', [x & 255 for x in sk]),
            c_array('WHOOSH_DATA', 'u8', [x & 255 for x in wh])]
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(code), 'zt': ZT, 'zq': ZQ, 'road_pal': ROAD_PAL, 'pal_of_trow': pal_of_trow,
         'rows': rows, 'backdrop': backdrop_table(), 'road_tiles': len(tiles),
         'kart': KIMG, 'lap': LAP}), encoding='ascii')
    print(f'Z80 code {len(code)} bytes; road tiles {len(tiles)}; tour {LAP} unites')


if __name__ == '__main__':
    main()
