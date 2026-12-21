"""Z80_COPRO - the Z80 as a RASTER COPROCESSOR (and still the music player).

The Z80 cannot see the video chip. But the TLCS-900's micro-DMA can READ the Z80's RAM: so the
Z80 computes, live, one table of 152 words per frame (SCR2 scroll H/V for every line) into its
own RAM, and the micro-DMA (HBlank, channel 0) pours it into 0x8034/0x8035 line by line.
The TLCS-900 only re-arms the DMA in VBlank. The same Z80 still replays the ultralight music.

Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..        program (music player + 3 effects)
  0x0300..0x03FF  SIN   sine, amplitude 32 (signed)
  0x0400..0x043F  LENS  V offsets of the magnifier, k = line - centre + 32
  0x0440..0x04A7  PERSP V offsets of the road floor, lines 48..151
  0x0500..0x062F  BUF0  table, 152 x (H, V)
  0x0700..0x082F  BUF1  table
  0x0830..0x0DF9  FREE (~1.5 KB)            stack below 0x0E00
  0x0E00..0x0EFF  music ring                0x0F00.. shared variables (see Z80_SRC)
"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parents[2] / 'common/art'
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402

FONT_BASE, BG_BASE = 128, 192
SIN_A, LENS_A, PERSP_A, BUF0, BUF1, IMAGE_END = 0x0300, 0x0400, 0x0440, 0x0500, 0x0700, 0x04A8
HORIZON = 48

Z80_SRC = """
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
EFFECT equ 0x0f06
P1 equ 0x0f07
P2 equ 0x0f08
READY equ 0x0f09
SKIP equ 0x0f0a
PHASE equ 0x0f0b
POS equ 0x0f0c
SKYX equ 0x0f0d
BACK equ 0x0f0e
UEFF equ 0x0f0f
UP1 equ 0x0f10
UP2 equ 0x0f11
DONE equ 0x0f12
LATE equ 0x0f13
PERSP equ 0x0440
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

; ---- raster table of the next frame, into the buffer the DMA is NOT reading ----
fx:
    ld a, (EFFECT)
    cp 3
    ret nc
    ld (UEFF), a
    ld b, a
    ld a, (P1)
    ld (UP1), a
    ld a, (P2)
    ld (UP2), a
    ld a, (READY)
    xor 1
    ld (BACK), a
    add a, a
    add a, 0x05
    ld h, a
    ld l, 0
    ld a, b
    or a
    jr z, wave
    dec a
    jp z, road
    jp lens
publish:
    ld a, (BACK)
    ld (READY), a
    ld hl, DONE
    inc (hl)
    ret

; WAVE: H = sin >> (3 - amp), V = POS. The amplitude is set by SELF-MODIFYING code:
; the jr skips amp of the three 'sra a'.
wave:
    ld a, (POS)
    inc a
    ld (POS), a
    ld a, (UP1)
    and 3
    add a, a
    ld (wjr+1), a
    ld a, (UP2)
    ld c, a
    ld a, (PHASE)
    add a, 3
    ld (PHASE), a
    ld e, a
    ld d, 0x03
    ld b, 152
wloop:
    ld a, (de)
wjr:
    jr wsh
wsh:
    sra a
    sra a
    sra a
    ld (hl), a
    inc hl
    ld a, (POS)
    ld (hl), a
    inc hl
    ld a, e
    add a, c
    ld e, a
    djnz wloop
    jp publish

; ROAD: sky (lines 0..47) scrolls against the bend; floor (48..151) built from the bottom up:
; dx += curve, x += dx, H = x >> 8 (16-bit wrap = 256-pixel plane wrap), V = PERSP + POS.
road:
    ld a, (POS)
    add a, 2
    ld (POS), a
    ld a, (UP1)
    sra a
    ld c, a
    ld a, (SKYX)
    sub c
    ld (SKYX), a
    ld c, a
    ld b, 48
sky:
    ld (hl), c
    inc hl
    ld (hl), 0
    inc hl
    djnz sky
    ld de, 207
    add hl, de
    exx
    ld hl, 0
    ld de, 0
    ld a, (UP1)
    ld c, a
    rla
    sbc a, a
    ld b, a
    exx
    ld de, PERSP+103
    ld a, (POS)
    ld c, a
    ld b, 104
floor:
    ld a, (de)
    add a, c
    ld (hl), a
    dec hl
    exx
    ex de, hl
    add hl, bc
    ex de, hl
    add hl, de
    ld a, h
    exx
    ld (hl), a
    dec hl
    dec de
    djnz floor
    jp publish

; LENS: H = POS, V = LENS[line - centre + 32] inside the 64-line window, else 0.
lens:
    ld a, (POS)
    inc a
    ld (POS), a
    ld c, a
    ld a, (UP1)
    neg
    add a, 32
    ld e, a
    ld d, 0x04
    ld b, 152
lloop:
    ld (hl), c
    inc hl
    ld a, e
    cp 64
    jr nc, lzero
    ld a, (de)
    jr lput
lzero:
    xor a
lput:
    ld (hl), a
    inc hl
    inc e
    djnz lloop
    jp publish
"""


def tables():
    sin = [round(32 * math.sin(2 * math.pi * i / 256)) & 255 for i in range(256)]
    lens = []
    for k in range(64):
        d = k - 32
        f = d * (0.5 + 0.5 * (d / 32) ** 2)          # magnify x2 at the centre, x1 at the edge
        lens.append(round(f - d) & 255)
    persp = []
    for i in range(152 - HORIZON):
        y = HORIZON + i
        row = int(2048 / (i + 8))                    # texture row seen at that depth
        persp.append((row - y) & 255)
    return sin, lens, persp


def arrays(name):
    text = (SG / name).read_text(encoding='utf-8', errors='replace')
    out = {}
    for m in re.finditer(r'const u(?:8|16) (\w+)\[\] = \{([^}]*)\}', text):
        out[m.group(1)] = [int(v, 0) for v in re.findall(r'0x[0-9A-Fa-f]+|\d+', m.group(2))]
    return out


def c_array(name, typ, data, per=24):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};\n'


SKY_BASE = 208


def tile_rows(pix):
    """8x8 pixels (colour 0..3) -> 8 words, pixel 0 in bits 15-14."""
    return [sum(pix[y][x] << (14 - 2 * x) for x in range(8)) for y in range(8)]


def texture():
    """A plane made to SHOW the effects: 16x16 checker, 1-pixel white grid, green and blue
    bands of 32 rows (two palettes). 8 tiles: colour 1/2 x top edge x left edge."""
    tiles = []
    for c in (1, 2):
        for top in (0, 1):
            for left in (0, 1):
                pix = [[3 if (top and y == 0) or (left and x == 0) else c for x in range(8)] for y in range(8)]
                tiles += tile_rows(pix)
    pmap = []
    for r in range(32):
        for col in range(32):
            c = 1 + (((r >> 1) + (col >> 1)) & 1)
            idx = (c - 1) * 4 + (2 if r % 2 == 0 else 0) + (1 if col % 2 == 0 else 0)
            pal = (r >> 2) & 1
            pmap.append(BG_BASE + idx + (pal << 9))
    pal = [0, 0x0262, 0x04A4, 0x0FFF, 0, 0x0731, 0x0B63, 0x0FFF]
    sky = []
    for c in (1, 2, 3):
        sky += tile_rows([[c] * 8 for _ in range(8)])
    # SCR1 palettes 1 and 2: 6 sky colours, dark at the top, light at the horizon
    sky_pal = [0, 0x0400, 0x0611, 0x0822, 0, 0x0A43, 0x0C75, 0x0EA9]
    return tiles, pmap, pal, sky, sky_pal


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= SIN_A, len(code)
    sin, lens, persp = tables()
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    image[SIN_A:SIN_A + 256] = bytes(sin)
    image[LENS_A:LENS_A + 64] = bytes(lens)
    image[PERSP_A:PERSP_A + len(persp)] = bytes(persp)

    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop

    tex_tiles, tex_map, tex_pal, sky_tiles, sky_pal = texture()
    (HERE / 'src/z80prog.h').write_text(
        '/* Generated by generate.py: Z80 program + tables (0x0000..IMAGE_END). */\n'
        f'#define Z80_IMAGE_LEN {len(image)}\n' + c_array('Z80_IMAGE', 'u8', image), encoding='ascii')
    (HERE / 'src/song.h').write_text(
        f'/* Generated: baked PSG stream. */\n#define SONG_LEN {len(song)}\n#define SONG_LOOP {len(intro)}\n'
        + c_array('SONG', 'u8', song), encoding='ascii')
    (HERE / 'src/assets.h').write_text(
        '/* Generated: checker texture, sky, and the same tables for the TLCS-900 version. */\n'
        f'#define FONT_BASE {FONT_BASE}\n#define BG_BASE {BG_BASE}\n#define HORIZON {HORIZON}\n'
        f'#define BG_TILES {len(tex_tiles) // 8}\n#define BG_PALS {len(tex_pal) // 4}\n#define SKY_BASE {SKY_BASE}\n'
        + c_array('BG_TILE_DATA', 'u16', tex_tiles, 16) + c_array('BG_MAP', 'u16', tex_map, 16)
        + c_array('BG_PAL', 'u16', tex_pal, 16) + c_array('SKY_TILE_DATA', 'u16', sky_tiles, 16)
        + c_array('SKY_PAL', 'u16', sky_pal, 16)
        + c_array('C_SIN', 'u8', sin) + c_array('C_LENS', 'u8', lens) + c_array('C_PERSP', 'u8', persp),
        encoding='ascii')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(code), 'z80_image_hex': image.hex(), 'sin': sin, 'lens': lens, 'persp': persp,
         'horizon': HORIZON, 'buf': [BUF0, BUF1], 'intro_frames': stream['intro_frames'],
         'loop_frames': stream['loop_frames'], 'song_sha': hashlib.sha256(song).hexdigest(),
         'symbols': {k: v for k, v in sym.items()} if isinstance(sym, dict) else None}, indent=1),
        encoding='ascii')
    print(f'Z80 code {len(code)} bytes, image {len(image)} bytes; used RAM ~'
          f'{len(code) + 256 + 64 + len(persp) + 2 * 304 + 256 + 20 + 8} of 4096; song {len(song)} bytes')


if __name__ == '__main__':
    main()
