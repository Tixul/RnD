"""LANTERNE_Z80 - R&D 20/12/2026. The lantern of ../../1-per-line/window-mask computed by the Z80 (as in
../../5-z80/z80-scroll-tables), while the Z80 plays the music (ultralight baked PSG stream).
The Z80 writes the 152 window entries (WBA.H, WBA.V, WSI.H, WSI.V) of the next frame into ITS
RAM; the micro-DMA (HBlank, channel 0, long) pours them from there into 0x8002..0x8005.

Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..        program (music player + lantern)
  0x0300..0x07C8  HW   half-widths of a disc, triangular, radius 0..48 (row r at OFS[r])
  0x07D0..0x0831  OFS  49 little-endian words
  0x0900..0x0B5F  BUF0 152 x (WBA.H, 0, WSI.H, 152)   - constants preset in the image
  0x0B80..0x0DDF  BUF1 same                            stack below 0x0E00 (32 bytes)
  0x0E00..0x0EFF  music ring        0x0F00.. shared variables (see Z80_SRC)
Entry k lands on line k - 1 (measured in fenetre_ligne): entry 0 stays closed, entry y + 1 =
line y. Lines 136..150 always open (HUD band: the text sprites sit there).
Writes src/image.h (scene of ../../2-colours/palette-bands-scrolling P2_*, tables of ../../1-per-line/window-mask, Z80 image,
song) and build/generated.json.
"""
import hashlib
import json
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402

FL = runpy.run_path(str(HERE.parents[1] / '1-per-line/window-mask/convert.py'))   # tables + Python twin
T, table = FL['T'], FL['table']
SRC_H = HERE.parents[1] / '2-colours/palette-bands-scrolling/src/image.h'
HW_A, OFS_A, BUF0, BUF1, IMAGE_END = 0x0300, 0x07D0, 0x0900, 0x0B80, 0x0DE0
ZR = 48

Z80_SRC = """
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
EFFECT equ 0x0f06
CX equ 0x0f07
CY equ 0x0f08
RR equ 0x0f09
READY equ 0x0f0a
SKIP equ 0x0f0b
BACK equ 0x0f0c
DONE equ 0x0f0d
LATE equ 0x0f0e
UCX equ 0x0f10
UCY equ 0x0f11
UR equ 0x0f12
HWB equ 0x0f14
HW equ 0x0300
OFS equ 0x07d0
BUF0 equ 0x0904
BUF1 equ 0x0b84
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

; ---- ultralight music: one frame of the baked PSG stream (z80_copro, unchanged) ----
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

; ---- lantern: window entries of the next frame, into the buffer the DMA is NOT reading ----
fx:
    ld a, (EFFECT)
    cp 1
    ret nz
    ld a, (CX)
    ld (UCX), a
    ld a, (CY)
    ld (UCY), a
    ld a, (RR)
    ld (UR), a
    ld l, a
    ld h, 0
    add hl, hl
    ld de, OFS
    add hl, de
    ld e, (hl)
    inc hl
    ld d, (hl)
    ld hl, HW
    add hl, de
    ld (HWB), hl
    ld a, (READY)
    xor 1
    ld (BACK), a
    ld hl, BUF0
    or a
    jr z, buf_ok
    ld hl, BUF1
buf_ok:
    ld c, 0
line:
    ld a, c
    cp 136
    jr nc, open
    ld a, (UCY)
    ld b, a
    ld a, c
    sub b
    jr nc, dpos
    neg
dpos:
    ld b, a
    ld a, (UR)
    cp b
    jr c, closed
    push hl
    ld hl, (HWB)
    ld e, b
    ld d, 0
    add hl, de
    ld b, (hl)
    pop hl
    ld a, (UCX)
    sub b
    jr nc, lok
    xor a
lok:
    ld d, a
    ld a, (UCX)
    add a, b
    inc a
    cp 161
    jr c, rok
    ld a, 160
rok:
    sub d
    ld (hl), d
    inc hl
    inc hl
    ld (hl), a
    inc hl
    inc hl
    jr next
open:
    ld (hl), 0
    inc hl
    inc hl
    ld (hl), 160
    inc hl
    inc hl
    jr next
closed:
    ld (hl), 0
    inc hl
    inc hl
    ld (hl), 0
    inc hl
    inc hl
next:
    inc c
    ld a, c
    cp 151
    jr nz, line
    ld a, (BACK)
    ld (READY), a
    ld hl, DONE
    inc (hl)
    ret
"""


def c_array(name, typ, data, per=24):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};'


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= HW_A, len(code)
    ofs, hw = T['OFS'][:ZR + 1], T['HW'][:T['OFS'][ZR] + ZR + 1]
    assert max(T['FLK']) <= ZR
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    image[HW_A:HW_A + len(hw)] = bytes(hw)
    assert HW_A + len(hw) <= OFS_A
    for i, v in enumerate(ofs):
        image[OFS_A + 2 * i:OFS_A + 2 * i + 2] = v.to_bytes(2, 'little')
    for base in (BUF0, BUF1):
        for k in range(152):
            image[base + 4 * k:base + 4 * k + 4] = bytes([0, 0, 0, 152])
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    src = (SRC_H).read_text(encoding='ascii')
    out = ['/* Generated by generate.py - do not edit. Scene = P2_* of bandes_defilement. */',
           '#define TILE_BASE 1', '#define FONT_BASE 448', '#define MAP_W 32', f'#define RMAX {T["OFS"].__len__() - 1}',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}']
    for d in ('P2_NT', 'P2_BG'):
        out.append(re.search(rf'^#define {d} .*$', src, re.M).group(0))
    for a in ('P2_TILES', 'P2_MAP', 'P2_MAP1', 'P2_PAL', 'P2_PAL1'):
        out.append(re.search(rf'^static const u16 __far {a}\[\d+\] = \{{.*?\}};', src, re.M | re.S).group(0))
    out.append(c_array('OFS', 'u16', T['OFS']))
    for name in ('HW', 'PX', 'PY', 'FLK'):
        out.append(c_array(name, 'u8', T[name]))
    out.append(c_array('Z80_IMAGE', 'u8', list(image)))
    out.append(c_array('SONG', 'u8', list(song)))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(code), 'z80_image_bytes': len(image), 'buf': [BUF0, BUF1],
         'intro_frames': stream['intro_frames'], 'loop_frames': stream['loop_frames'],
         'song_sha': hashlib.sha256(song).hexdigest()}, indent=1), encoding='ascii')
    print(f'Z80 code {len(code)} bytes, image {len(image)} bytes, HW {len(hw)} bytes; song {len(song)} bytes')


if __name__ == '__main__':
    main()
