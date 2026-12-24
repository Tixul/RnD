"""water-reflection. A landscape MIRRORED in a lake that ripples, line by line, by the
Z80, which also plays the music: the TLCS-900 is left free. Base: z80-road (two micro-DMA
channels on the H-blank, the Z80 computes the table in its own RAM, double buffered).

Picture:
  plane 2 (behind)  the sunset panorama, map rows 0..9 (lines 0..79), H scroll = PAN for the frame;
  plane 1 (front)   the SAME tiles, darker and bluer palettes (0x8280), STORED UPSIDE DOWN in map
                    rows 10..19 (tile rows reversed, V flip bit set): plane row 80 + j = scene row
                    79 - j. Rows 0..9 are empty. So with V = 0 the plane already shows the mirror
                    image below line 80 and nothing above: a ripple is V = -dv, no per-line base.
                    Per line (channel 0, H-blank -> 0x8032/0x8033): lines 0..79 (0, 0) fixed;
                    lines 80..151: H = PAN + dh(i), V = -dv(i)  (i = line - 80).
  backdrop          channel 1 (Timer1 cascade -> 0x83E0), FIXED ROM table: sky gradient above,
                    the tinted mirrored sky below.
Ripples: one 16-bit accumulator per axis, R(i) = ((PH & 0xF8) << 8) + (i + 1) * (K << 8 | S):
its HIGH byte is directly the table index (angle & 0xF8) | amplitude, because K is a multiple of
8 and (i + 1) * S < 0x800 (S <= 28): amplitude = (i + 1) * S >> 8 grows towards the viewer.
dh = SINH[idx], -dv = SINVN[idx] (32 angles x 8 amplitudes in one 256-byte page each).
The lines are written from 151 up to 80 by PUSH (Z80 interrupts are off), fully unrolled:
    exx / ld c,h / add hl,de / ld a,(bc) / exx / ex af,af' / ld c,h / add hl,de / ld b,SINH /
    ld a,(bc) / add a,(ix+6) / ld c,a / ex af,af' / ld b,a / push bc       (105 cycles a line)
First version (kept in the doc): plane 1 NOT flipped, V = src - line computed per line, amplitude
accumulators clamped, colour table per line from the Z80: 478 cycles a line, Z80 77 % at worst.

Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..0x07FF program (the unrolled line code is 72 x 18 bytes)
  0x0800 BUF0: 152 x (H, V); +0x130 tail = the 10 parameters it was made with
               (PHH PHV KH KV SH SV PAN - WH WV)
  0x0A00 BUF1 (same)          stack below 0x0A00 (0x0940..0x09FF)
  0x0C00 SINH, 0x0D00 SINVN   0x0E00 music ring   0x0F00.. shared variables
"""
import json
import math
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scene as S  # noqa: E402

HOR = S.HOR
NL = 152 - HOR
BUF = (0x0800, 0x0A00)
SINH_A, SINV_A = 0x0C00, 0x0D00
CODE_MAX = 0x0800
IMAGE_END = SINV_A + 256
FONT_BASE = 448
BOAT_BASE = 440
AMP_H = [0, 0.7, 1.4, 2.1, 2.9, 3.7, 4.6, 5.5]
AMP_V = [0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]

LINE = f"""    exx
    ld c, h
    add hl, de
    ld a, (bc)
    exx
    ex af, af'
    ld c, h
    add hl, de
    ld b, {SINH_A >> 8}
    ld a, (bc)
    add a, (ix+6)
    ld c, a
    ex af, af'
    ld b, a
    push bc"""
Z80_SRC = f"""
RING equ 0x0e00
STACK_TOP equ 0x0a00
SAVESP equ 0x0f30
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
PARAMS equ 0x0f20
PHH equ 0x0f20
PHV equ 0x0f21
WH equ 0x0f28
WV equ 0x0f29
    org 0
    di
    ld sp, STACK_TOP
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

; ---- the reflection table of the next frame, into the buffer the DMA is NOT reading ----
; ---- the reflection table of the next frame, into the buffer the DMA is NOT reading ----
fx:
    ld a, (RUN)
    or a
    ret z
    ld a, (WH)
    ld b, a
    ld a, (PHH)
    add a, b
    ld (PHH), a
    ld a, (WV)
    ld b, a
    ld a, (PHV)
    add a, b
    ld (PHV), a
; back buffer: page 0x08 or 0x0A; its tail gets a copy of the parameters, used from there
    ld a, (READY)
    xor 1
    ld (BACK), a
    add a, a
    add a, 0x08
    ld (bpage), a
    ld d, a
    inc d
    ld e, 0x30
    push de
    ld hl, PARAMS
    ld bc, 10
    ldir
    pop ix
; V (alternate set): DE' = -(KV << 8 | SV), HL' = ((PHV & 0xF8) << 8) + {NL} * (KV << 8 | SV)
    ld d, (ix+3)
    ld e, (ix+5)
    ld a, (ix+1)
    and 0xf8
    call start
    exx
    ld b, {SINV_A >> 8}
    exx
; H (main set)
    ld d, (ix+2)
    ld e, (ix+4)
    ld a, (ix+0)
    and 0xf8
    call start
    ld (SAVESP), sp
    ld a, (bpage)
    ld h, a
    ld l, 0
    ld bc, {2 * 152}
    add hl, bc
    ld sp, hl
    exx
    ld hl, (RV0)
    ld de, (DV0)
    exx
    ld hl, (RV1)
    ld de, (DV1)
{{LINES}}
    ld sp, (SAVESP)
    ld a, (BACK)
    ld (READY), a
    ld hl, DONE
    inc (hl)
    ret
; DE = K << 8 | S, A = PH & 0xF8 -> HL = (A << 8) + {NL} * DE, DE = -DE; first call stores them
; for V (RV0 / DV0), the second for H (RV1 / DV1)
start:
    push af
    ld h, d
    ld l, e
    add hl, hl
    add hl, hl
    add hl, hl
    push hl
    add hl, hl
    add hl, hl
    add hl, hl
    pop bc
    add hl, bc
    pop af
    add a, h
    ld h, a
    xor a
    sub e
    ld e, a
    ld a, 0
    sbc a, d
    ld d, a
    ld a, (which)
    xor 1
    ld (which), a
    jr z, st_h
    ld (RV0), hl
    ld (DV0), de
    ret
st_h:
    ld (RV1), hl
    ld (DV1), de
    ret
which:
    db 0
bpage:
    db 0
RV0:
    dw 0
DV0:
    dw 0
RV1:
    dw 0
DV1:
    dw 0
"""
Z80_SRC = Z80_SRC.replace("{LINES}", "\n".join([LINE] * NL))


def sin_page(amps, sign=1):
    page = []
    for ang in range(256):
        a, k = ang & 7, ang >> 3
        page.append((sign * round(amps[a] * math.sin(2 * math.pi * k / 32))) & 255)
    return page


SINH, SINVN = sin_page(AMP_H), sin_page(AMP_V, -1)


def model(params):
    """params = the tail bytes (PHH PHV KH KV SH SV PAN - WH WV) -> the 304 scroll bytes."""
    phh, phv, kh, kv, sh, sv, pan = params[:7]
    scroll = [0] * 304
    for i in range(NL):
        y = HOR + i
        ih = ((((phh & 0xF8) << 8) + (i + 1) * (kh << 8 | sh)) & 0xFFFF) >> 8
        iv = ((((phv & 0xF8) << 8) + (i + 1) * (kv << 8 | sv)) & 0xFFFF) >> 8
        scroll[2 * y] = (SINH[ih] + pan) & 255
        scroll[2 * y + 1] = SINVN[iv]
    return scroll


WCOL = [S.c12(S.water(S.sky_line(y))) for y in range(HOR)]
SKYCOL = [S.c12(S.sky_line(y)) for y in range(HOR)]


def backdrop_table():
    """Entry e lands at the start of line e - 1 (entry 0 during line 198): line y shows entry y + 1."""
    def line(y):
        return SKYCOL[y] if y < HOR else WCOL[2 * HOR - 1 - y]
    return [line(max(0, e - 1)) for e in range(152)]


# Phases: (frames, WH, WV, KH, KV, SH, SV, name). ARRET: the Z80 stops computing (reference).
# K: multiple of 8; S <= 28 (see the docstring).
PHASES = [(120, 0, 0, 0, 0, 0, 0, 'ARRET'),
          (240, 0, 0, 0, 0, 0, 0, 'MIROIR'),
          (300, 3, 0, 40, 0, 12, 0, 'CALME'),
          (300, 5, 2, 56, 16, 20, 12, 'BRISE'),
          (300, 8, 3, 72, 24, 28, 28, 'VAGUES'),
          (300, 2, 2, 16, 8, 18, 28, 'HOULE')]
for _p in PHASES:
    assert _p[3] % 8 == 0 and _p[4] % 8 == 0 and _p[5] <= 28 and _p[6] <= 28, _p
# the mirrored row never climbs above the horizon: |dv(i)| <= i for every angle
for _i in range(NL):
    for _s in range(29):
        assert round(AMP_V[((_i + 1) * _s) >> 8]) <= _i, (_i, _s)


# ---------------------------------------------------------------- sprites: a little sailing boat
BOAT = ['0000000300000000', '0000000310000000', '0000003311000000', '0000003311100000',
        '0000033311110000', '0000033311111000', '2222222222222222', '0222222222222220']


def tile(rows_):
    return [sum(int(ch) << (14 - 2 * i) for i, ch in enumerate(r)) for r in rows_]


def boat_tiles():
    return tile([r[:8] for r in BOAT]) + tile([r[8:] for r in BOAT])


BOAT_PAL = [0, S.c12((15, 15, 14)), S.c12((3, 1, 2)), S.c12((14, 4, 3))]   # sail, hull, mast/flag


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ in ('u8', 's8') else (lambda v: f'0x{v:04X}')
    ctyp = 'signed char' if typ == 's8' else typ
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {ctyp} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def build():
    img = S.draw()
    tiles, tmap, pals, rep = S.cut(img)
    assert len(tiles) <= BOAT_BASE, len(tiles)
    code, sym = assemble(Z80_SRC)
    assert len(code) <= CODE_MAX, len(code)
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    image[SINH_A:SINH_A + 256] = bytes(SINH)
    image[SINV_A:SINV_A + 256] = bytes(SINVN)
    words = [sum(px << (14 - 2 * x) for x, px in enumerate(row)) for t in tiles for row in t]
    pmap = [t | (p << 9) | (hf << 15) for t, p, hf in tmap]
    rows = HOR // 8                                  # plane 1: rows 0..9 empty, 10..19 the scene upside down
    pmap1 = [0] * (rows * 32) + [w ^ 0x4000 for r in range(rows - 1, -1, -1) for w in pmap[r * 32:r * 32 + 32]]
    pal_scene = [0] * 64
    pal_water = [0] * 64
    for k, p in enumerate(pals):
        for j, c in enumerate(p):
            pal_scene[k * 4 + 1 + j] = S.c12(c)
            pal_water[k * 4 + 1 + j] = S.c12(S.water(c))
    return dict(code=code, sym=sym, image=image, tiles=tiles, tmap=tmap, pals=pals, rep=rep,
                words=words, pmap=pmap, pmap1=pmap1, pal_scene=pal_scene, pal_water=pal_water)


def main():
    b = build()
    ul_stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(ul_stream['intro']), bytes.fromhex(ul_stream['loop'])
    song = intro + loop
    names = [p[7] for p in PHASES]
    prm = [v for p in PHASES for v in p[1:7]]
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define HOR {HOR}', f'#define FONT_BASE {FONT_BASE}', f'#define BOAT_BASE {BOAT_BASE}',
           f'#define SCENE_TILES {len(b["tiles"])}', f'#define SCENE_ROWS {HOR // 8}',
           f'#define Z80_IMAGE_LEN {len(b["image"])}', f'#define SONG_LEN {len(song)}',
           f'#define SONG_LOOP {len(intro)}', f'#define NPHASE {len(PHASES)}',
           c_array('Z80_IMAGE', 'u8', list(b['image']), 24),
           c_array('SONG', 'u8', list(song), 24),
           c_array('SCENE_TILE_DATA', 'u16', b['words']),
           c_array('SCENE_MAP', 'u16', b['pmap']),
           c_array('MIRROR_MAP', 'u16', b['pmap1']),
           c_array('BACKDROP', 'u16', backdrop_table()),
           c_array('PAL_SCENE', 'u16', b['pal_scene']), c_array('PAL_WATER', 'u16', b['pal_water']),
           c_array('BOAT', 'u16', boat_tiles()), c_array('BOAT_PAL', 'u16', BOAT_PAL),
           c_array('BOAT_PAL_W', 'u16', [0] + [S.c12(S.water(((v & 15), (v >> 4) & 15, v >> 8))) for v in BOAT_PAL[1:]]),
           c_array('PH_LEN', 'u16', [p[0] for p in PHASES]),
           c_array('PH_PRM', 'u8', prm)]
    out.append('static const char __far *const NAMES[%d] = {%s};' % (len(names), ','.join(f'"{(n + "        ")[:8]}"' for n in names)))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    shown = S.shown(b['tiles'], b['tmap'], b['pals'])
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(b['code']), 'scene': [[None if c is None else S.c12(c) for c in r] for r in shown],
         'water': [[None if c is None else S.c12(S.water(c)) for c in r] for r in shown],
         'backdrop': backdrop_table(), 'report': b['rep'],
         'intro_frames': ul_stream['intro_frames'], 'loop_frames': ul_stream['loop_frames']}), encoding='ascii')
    print(f'Z80 code {len(b["code"])} bytes; scene {b["rep"]}; lap {sum(p[0] for p in PHASES)} frames')


if __name__ == '__main__':
    main()
