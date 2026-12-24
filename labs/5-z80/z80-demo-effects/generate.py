"""z80-demo-effects. Three "demo" effects (PLASMA, TUNNEL, BARRES = colour bars + a wavy
scroller) computed by the Z80 while it plays the music; the TLCS-900 only copies 48 palette
words, re-arms the 2 micro-DMA channels and loads a scene's tiles when it changes.

Every frame the Z80 writes, into the buffer the DMA is NOT reading (double buffer):
  scroll   152 x (H, V) of plane 2 (channel 0, H-blank -> 0x8034/0x8035):
             H(y) = BX + PGH[(PHA + y * KA) >> 8],  V(y) = BY + PGV[(PHC + y * KC) >> 8]
           (PGH / PGV = a sine page, +-40 or +-10; PHA += WA, PHC += WC every frame). Written from
           line 151 up by PUSH, 8 lines unrolled, the page and BX / BY patched into the code once
           per frame (100 cycles a line).
  palette  16 x 3 colours (copied by the TLCS-900 into plane 2's palettes): colour (p, j) =
           TAB[(p * PA + (j * PB + CYC) mod M) mod 48]; CYC += 1 every PDM + 1 frames (colour
           cycling). PLASMA: TAB = HUE48 (a loop of 48 colours), the 18 plasma levels are p + j;
           TUNNEL: TAB = SHADE (16 bands x 3 ring colours), M = 3: the rings move towards you;
           BARRES: TAB = HUE48, one palette per letter column: rainbow letters.
  colours  (BARRES only) 152 backdrop words (channel 1, Timer1 cascade -> 0x83E0): background
           (filled by PUSH: LDIR took 6 300 cycles), then 3 bars of 16 lines at BARY + SIN40[PHB + 85 k] (PHB += BW).
Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..0x037F program    0x0380 BUF0 / 0x0660 BUF1, each: +0x000 scroll, +0x130 palette,
  +0x190 tail = the 32 parameter bytes it was made with, +0x1B0 colours (152 words)
  0x0940..0x097F stack      0x0980 BARS (3 x 16 words), 0x0A00 HUE48, 0x0B00 SHADE (page aligned)
  0x0C00 SIN40, 0x0D00 SIN10   0x0E00 music ring   0x0F00.. shared variables, 0x0F20 PARAMS
"""
import json
import math
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fx_art as F  # noqa: E402

BUF = (0x0380, 0x0660)
O_PAL, O_TAIL, O_COL = 0x130, 0x190, 0x1B0
HUE_A, SHADE_A, BARS_A = 0x0A00, 0x0B00, 0x0980
SIN40_A, SIN10_A = 0x0C00, 0x0D00
CODE_MAX = 0x0380
IMAGE_END = 0x0E00
FONT_BASE = 448
UNROLL = 8
# parameter offsets (PARAMS = 0x0F20, copied to the tail)
P = dict(SCENE=0, BX=1, BY=2, PGH=3, PGV=4, KA=5, KC=7, WA=9, WC=11, PA=13, PB=14, M=15, PT=16,
         PDM=18, BARS=19, BW=20, BARY=21, BGC=22, T=24, PHA=26, PHC=28, CYC=30, PHB=31)


def rgb(c):
    r, g, b = c
    return (b << 8) | (g << 4) | r


def sin_page(amp):
    return [round(amp * math.sin(2 * math.pi * a / 256)) & 255 for a in range(256)]


SIN40, SIN10 = sin_page(40), sin_page(10)
HUE48 = [rgb(c) for c in F.HUE48]
SHADE = [rgb(c) for row in F.SHADE for c in row]
BAR_HUES = [(15, 3, 3), (3, 15, 6), (5, 8, 15)]
BARS = [rgb(tuple(round(v * (1 - abs(i - 7.5) / 8.5) ** 0.7) for v in h)) for h in BAR_HUES for i in range(16)]


def line_block(k):
    return f"""    exx
    ld c, h
    add hl, de
    ld a, (bc)
by{k}:
    add a, 0
    exx
    ex af, af'
    ld c, h
    add hl, de
pg{k}:
    ld b, 0x0c
    ld a, (bc)
bx{k}:
    add a, 0
    ld c, a
    ex af, af'
    ld b, a
    push bc"""


def patches():
    out = []
    for name, field in (('by', 'BY'), ('pg', 'PGH'), ('bx', 'BX')):
        out.append(f"    ld a, (ix+{P[field]})")
        out += [f"    ld ({name}{k}+1), a" for k in range(UNROLL)]
    return '\n'.join(out)


Z80_SRC = f"""
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
READY equ 0x0f09
SKIP equ 0x0f0a
BACK equ 0x0f0d
DONE equ 0x0f0e
LATE equ 0x0f0f
RUN equ 0x0f13
SAVESP equ 0x0f14
CNT equ 0x0f16
OFF equ 0x0f17
BBASE equ 0x0f1a
PARAMS equ 0x0f20
S_T equ {0x0F20 + P['T']}
S_PHA equ {0x0F20 + P['PHA']}
S_PHC equ {0x0F20 + P['PHC']}
S_CYC equ {0x0F20 + P['CYC']}
S_PHB equ {0x0F20 + P['PHB']}
    org 0
    di
    ld sp, 0x0980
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

; ---- the effect of the next frame, into the buffer the DMA is NOT reading ----
fx:
    ld a, (RUN)
    or a
    ret z
; state: T += 1, PHA += WA, PHC += WC, PHB += BW, CYC (colour cycling)
    ld hl, (S_T)
    inc hl
    ld (S_T), hl
    ld hl, (S_PHA)
    ld de, ({0x0F20 + P['WA']})
    add hl, de
    ld (S_PHA), hl
    ld hl, (S_PHC)
    ld de, ({0x0F20 + P['WC']})
    add hl, de
    ld (S_PHC), hl
    ld a, ({0x0F20 + P['BW']})
    ld b, a
    ld a, (S_PHB)
    add a, b
    ld (S_PHB), a
    ld a, ({0x0F20 + P['PDM']})
    ld b, a
    ld a, (S_T)
    and b
    ld a, (S_CYC)
    jr nz, noinc
    inc a
noinc:
    ld b, a
    ld a, ({0x0F20 + P['M']})
    ld c, a
    ld a, b
    cp c
    jr c, cyok
    xor a
cyok:
    ld (S_CYC), a
; back buffer and its tail (a copy of the 32 parameter bytes, used from there)
    ld a, (READY)
    xor 1
    ld (BACK), a
    ld hl, {BUF[0]}
    or a
    jr z, b0
    ld hl, {BUF[1]}
b0:
    ld (BBASE), hl
    ld de, {O_TAIL}
    add hl, de
    push hl
    ex de, hl
    ld hl, PARAMS
    ld bc, 32
    ldir
    pop ix
{patches()}
; V (alternate set): HL' = PHC + 151 * KC, DE' = -KC, B' = PGV
    ld e, (ix+{P['KC']})
    ld d, (ix+{P['KC'] + 1})
    ld l, (ix+{P['PHC']})
    ld h, (ix+{P['PHC'] + 1})
    call start
    push hl
    push de
    ld e, (ix+{P['KA']})
    ld d, (ix+{P['KA'] + 1})
    ld l, (ix+{P['PHA']})
    ld h, (ix+{P['PHA'] + 1})
    call start
    exx
    pop de
    pop hl
    ld b, (ix+{P['PGV']})
    exx
    ld a, {152 // UNROLL}
    ld (CNT), a
    ld (SAVESP), sp
    push hl
    ld hl, (BBASE)
    ld bc, 304
    add hl, bc
    pop bc
    ld sp, hl
    ld h, b
    ld l, c
lines:
{chr(10).join(line_block(k) for k in range(UNROLL))}
    ld a, (CNT)
    dec a
    ld (CNT), a
    jp nz, lines
    ld sp, (SAVESP)
    call pal
    ld a, (ix+{P['BARS']})
    or a
    call nz, bars
    ld a, (BACK)
    ld (READY), a
    ld hl, DONE
    inc (hl)
    ret

; DE = K, HL = PH -> HL = PH + 151 * K, DE = -K
start:
    push hl
    ld hl, 0
    ld a, 151
    ld b, 8
mul:
    add hl, hl
    rla
    jr nc, mul2
    add hl, de
mul2:
    djnz mul
    pop bc
    add hl, bc
    xor a
    sub e
    ld e, a
    ld a, 0
    sbc a, d
    ld d, a
    ret

; palette: colour (p, j) = TAB[(p * PA + OFF[j]) mod 48], OFF[j] = (j * PB + CYC) mod M; TAB is
; page aligned: the 3 offsets and the page are written into the code, each colour = 2 LDI
pal:
    ld a, (ix+{P['PT'] + 1})
    ld (tp0+1), a
    ld (tp1+1), a
    ld (tp2+1), a
    ld a, (ix+{P['PA']})
    ld (pastep+1), a
    ld a, (ix+{P['CYC']})
    ld (of0+1), a
    add a, (ix+{P['PB']})
    cp (ix+{P['M']})
    jr c, o1
    sub (ix+{P['M']})
o1:
    ld (of1+1), a
    add a, (ix+{P['PB']})
    cp (ix+{P['M']})
    jr c, o2
    sub (ix+{P['M']})
o2:
    ld (of2+1), a
    ld hl, (BBASE)
    ld de, {O_PAL}
    add hl, de
    ex de, hl
    ld c, 0
    ld b, 16
pp:
    ld a, c
of0:
    add a, 0
    cp 48
    jr c, pk0
    sub 48
pk0:
    add a, a
    ld l, a
tp0:
    ld h, 0
    ld a, (hl)
    ld (de), a
    inc l
    inc de
    ld a, (hl)
    ld (de), a
    inc de
    ld a, c
of1:
    add a, 0
    cp 48
    jr c, pk1
    sub 48
pk1:
    add a, a
    ld l, a
tp1:
    ld h, 0
    ld a, (hl)
    ld (de), a
    inc l
    inc de
    ld a, (hl)
    ld (de), a
    inc de
    ld a, c
of2:
    add a, 0
    cp 48
    jr c, pk2
    sub 48
pk2:
    add a, a
    ld l, a
tp2:
    ld h, 0
    ld a, (hl)
    ld (de), a
    inc l
    inc de
    ld a, (hl)
    ld (de), a
    inc de
    ld a, c
pastep:
    add a, 0
    cp 48
    jr c, pq
    sub 48
pq:
    ld c, a
    djnz pp
    ret

; colour bars: fill the 152 backdrop words with BGC, then 3 bars of 16 lines
bars:
    ld hl, (BBASE)
    ld de, {O_COL}
    add hl, de
    push hl
    ld de, 304
    add hl, de
    ld (SAVESP), sp
    ld sp, hl
    ld l, (ix+{P['BGC']})
    ld h, (ix+{P['BGC'] + 1})
    ld b, 19
bfill:
    push hl
    push hl
    push hl
    push hl
    push hl
    push hl
    push hl
    push hl
    djnz bfill
    ld sp, (SAVESP)
    pop iy
    ld c, (ix+{P['PHB']})
    ld de, {BARS_A}
    ld b, 3
bk:
    push bc
    push de
    ld h, {SIN40_A >> 8}
    ld l, c
    ld a, (hl)
    add a, (ix+{P['BARY']})
    inc a
    ld l, a
    ld h, 0
    add hl, hl
    push iy
    pop bc
    add hl, bc
    ex de, hl
    ld bc, 32
    ldir
    pop de
    ld hl, 32
    add hl, de
    ex de, hl
    pop bc
    ld a, c
    add a, 85
    ld c, a
    djnz bk
    ret
"""


def s8(v):
    return v - 256 if v & 0x80 else v


def u16(t, k):
    return t[k] | (t[k + 1] << 8)


def model(t):
    """t = the 32 tail bytes -> (scroll 304 bytes, palette 48 words, colours 152 words or None)."""
    pages = {SIN40_A >> 8: SIN40, SIN10_A >> 8: SIN10}
    pgh, pgv = pages[t[P['PGH']]], pages[t[P['PGV']]]
    ka, kc, pha, phc = u16(t, P['KA']), u16(t, P['KC']), u16(t, P['PHA']), u16(t, P['PHC'])
    scroll = [0] * 304
    for y in range(152):
        scroll[2 * y] = (t[P['BX']] + pgh[((pha + y * ka) & 0xFFFF) >> 8]) & 255
        scroll[2 * y + 1] = (t[P['BY']] + pgv[((phc + y * kc) & 0xFFFF) >> 8]) & 255
    tab = {HUE_A: HUE48, SHADE_A: SHADE}[u16(t, P['PT'])]
    cyc, pa, pb, m = t[P['CYC']], t[P['PA']], t[P['PB']], t[P['M']]
    off = [cyc]
    for _ in range(2):
        v = off[-1] + pb
        off.append(v - m if v >= m else v)
    pal = []
    for p in range(16):
        bp = (p * pa) % 48
        for j in range(3):
            pal.append(tab[(bp + off[j]) % 48])
    col = None
    if t[P['BARS']]:
        col = [u16(t, P['BGC'])] * 152
        for k in range(3):
            y = (s8(SIN40[(t[P['PHB']] + 85 * k) & 255]) + t[P['BARY']] + 1) & 255
            for i in range(16):
                if y + i < 152:
                    col[y + i] = BARS[16 * k + i]
    return scroll, pal, col


def state_step(st, prm):
    """The Z80's per-frame state update (T, PHA, PHC, PHB, CYC) for the bench."""
    st = dict(st)
    st['T'] = (st['T'] + 1) & 0xFFFF
    st['PHA'] = (st['PHA'] + prm['WA']) & 0xFFFF
    st['PHC'] = (st['PHC'] + prm['WC']) & 0xFFFF
    st['PHB'] = (st['PHB'] + prm['BW']) & 255
    c = st['CYC'] + (0 if st['T'] & prm['PDM'] else 1)
    st['CYC'] = c if c < prm['M'] else 0
    return st


# ---------------------------------------------------------------- scenes
MESSAGE = ('     Z80 DEMO ON THE NGPC  -  THE Z80 COMPUTES THE EFFECTS AND PLAYS THE MUSIC  -  '
           'THE TLCS-900 RESTS  -  PLASMA  TUNNEL  BARS  -  RESEARCH AND DEVELOPMENT  ')
# kind 0 plasma, 1 tunnel, 2 text. (frames, kind, PGH, PGV, KA, KC, WA, WC, PA, PB, M, PT, PDM, BARS, BW, BARY, BGC, name)
SCENES = [(120, 0, SIN10_A, SIN10_A, 0x0300, 0x0200, 0x0200, 0x0180, 2, 2, 48, HUE_A, 1, 0, 0, 0, 0, 'ARRET'),
          (480, 0, SIN10_A, SIN10_A, 0x0300, 0x0200, 0x0200, 0x0180, 2, 2, 48, HUE_A, 1, 0, 0, 0, 0, 'PLASMA'),
          (480, 1, SIN10_A, SIN10_A, 0x0280, 0x0200, 0x0300, 0x0200, 3, 1, 3, SHADE_A, 1, 0, 0, 0, 0, 'TUNNEL'),
          (600, 2, SIN10_A, SIN10_A, 0x0400, 0x0300, 0x0400, 0x0300, 3, 6, 48, HUE_A, 0, 1, 2, 60, rgb((1, 0, 3)), 'BARRES'),
          (360, 0, SIN40_A, SIN10_A, 0x0180, 0x0380, 0x0280, 0x0100, 2, 2, 48, HUE_A, 0, 0, 0, 0, 0, 'PLASMA 2')]


def scene_params(s):
    """24 parameter bytes (SCENE..BGC) without BX / BY (written by the TLCS-900 every frame)."""
    _n, kind, pgh, pgv, ka, kc, wa, wc, pa, pb, m, pt, pdm, bars, bw, bary, bgc, _name = s
    b = [0] * 24
    b[P['SCENE']] = kind
    b[P['PGH']], b[P['PGV']] = pgh >> 8, pgv >> 8
    for key, v in (('KA', ka), ('KC', kc), ('WA', wa), ('WC', wc), ('PT', pt), ('BGC', bgc)):
        b[P[key]], b[P[key] + 1] = v & 255, v >> 8
    b[P['PA']], b[P['PB']], b[P['M']], b[P['PDM']] = pa, pb, m, pdm
    b[P['BARS']], b[P['BW']], b[P['BARY']] = bars, bw, bary
    return b


# big font: the 5x7 glyphs x2 in 16 x 16 cells, colour 1 (top) / 2 (bottom), outline 3
def big_font():
    sys.path.insert(0, str(HERE / 'tools'))
    src = (HERE / 'tools/make_font.py').read_text()
    glyphs = eval(src[src.index('GLYPHS = ') + 9:src.index('\n}\n') + 2])
    chars = sorted(set(MESSAGE))
    tiles = [[[0] * 8 for _ in range(8)]]
    index = {}
    for ch in chars:
        g = glyphs.get(ch, ['00000'] * 7)
        cell = [[0] * 16 for _ in range(16)]
        for y in range(7):
            for x in range(5):
                if g[y][x] == '1':
                    for dy in range(2):
                        for dx in range(2):
                            cell[1 + 2 * y + dy][3 + 2 * x + dx] = 1 if y < 4 else 2
        for y in range(16):                          # outline
            for x in range(16):
                if cell[y][x] == 0 and any(0 <= y + a < 16 and 0 <= x + b < 16 and cell[y + a][x + b] in (1, 2)
                                           for a in (-1, 0, 1) for b in (-1, 0, 1)):
                    cell[y][x] = 3
        index[ch] = len(tiles)
        for ty in (0, 8):
            for tx in (0, 8):
                tiles.append([cell[ty + r][tx:tx + 8] for r in range(8)])
    return tiles, index


def words_of(tiles):
    return [sum(px << (14 - 2 * x) for x, px in enumerate(row)) for t in tiles for row in t]


def back_table():
    """ROM backdrop for PLASMA / TUNNEL: entry e -> line e - 1 (the tunnel's far end)."""
    return [rgb((round(4 * (1 - abs(e - 77) / 77)), 0, round(2 + 5 * (1 - abs(e - 77) / 77)))) for e in range(152)]


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ in ('u8', 's8') else (lambda v: f'0x{v:04X}')
    ctyp = 'signed char' if typ == 's8' else typ
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {ctyp} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= CODE_MAX, len(code)
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    for addr, words in ((HUE_A, HUE48), (SHADE_A, SHADE), (BARS_A, BARS)):
        for k, w in enumerate(words):
            image[addr + 2 * k:addr + 2 * k + 2] = w.to_bytes(2, 'little')
    image[SIN40_A:SIN40_A + 256] = bytes(SIN40)
    image[SIN10_A:SIN10_A + 256] = bytes(SIN10)
    ul_stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(ul_stream['intro']), bytes.fromhex(ul_stream['loop'])
    song = intro + loop
    _q, (pt_tiles, pt_qmap) = F.plasma()
    _q, (tu_tiles, tu_qmap) = F.tunnel()
    bf_tiles, bf_index = big_font()
    assert max(len(pt_tiles), len(tu_tiles), len(bf_tiles)) <= FONT_BASE
    msg = [bf_index[c] for c in MESSAGE]
    names = [s[17] for s in SCENES]
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define FONT_BASE {FONT_BASE}', f'#define Z80_IMAGE_LEN {len(image)}',
           f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}', f'#define NSCENE {len(SCENES)}',
           f'#define PLASMA_TILES {len(pt_tiles)}', f'#define TUNNEL_TILES {len(tu_tiles)}',
           f'#define BIG_TILES {len(bf_tiles)}', f'#define MSG_LEN {len(msg)}',
           c_array('Z80_IMAGE', 'u8', list(image), 24),
           c_array('SONG', 'u8', list(song), 24),
           c_array('PLASMA_TILE_DATA', 'u16', words_of(pt_tiles)),
           c_array('PLASMA_MAP', 'u16', F.full_map(pt_qmap)),
           c_array('TUNNEL_TILE_DATA', 'u16', words_of(tu_tiles)),
           c_array('TUNNEL_MAP', 'u16', F.full_map(tu_qmap)),
           c_array('BIG_TILE_DATA', 'u16', words_of(bf_tiles)),
           c_array('MSG', 'u8', msg),
           c_array('SIN40T', 's8', [s8(v) for v in SIN40]),
           c_array('BACKT', 'u16', back_table()),
           c_array('SC_LEN', 'u16', [s[0] for s in SCENES]),
           c_array('SC_KIND', 'u8', [s[1] for s in SCENES]),
           c_array('SC_PRM', 'u8', [v for s in SCENES for v in scene_params(s)])]
    out.append('static const char __far *const NAMES[%d] = {%s};' % (len(names), ','.join(f'"{(n + "        ")[:8]}"' for n in names)))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(code), 'back': back_table(),
         'plasma': [pt_tiles, F.full_map(pt_qmap)], 'tunnel': [tu_tiles, F.full_map(tu_qmap)],
         'big': bf_tiles, 'msg': msg, 'clamped_plasma_pixels': F.plasma.clamped,
         'intro_frames': ul_stream['intro_frames'], 'loop_frames': ul_stream['loop_frames']}), encoding='ascii')
    print(f'Z80 code {len(code)} bytes; tiles plasma {len(pt_tiles)} tunnel {len(tu_tiles)} font {len(bf_tiles)}; '
          f'loop {sum(s[0] for s in SCENES)} frames')


if __name__ == '__main__':
    main()
