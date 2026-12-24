"""z80-sand. Falling sand SIMULATED BY THE Z80 in its own 4 KiB, while it plays
the music; the TLCS-900 only copies the changed chunks to the screen. Same simulation in C on the
TLCS-900 for comparison (mode TLCS). The Python twin is sand.py (same bytes).

Z80 memory (the TLCS-900 sees it at 0x7000 + address):
  0x0000..0x02FF code        0x0300 BITT[x] = 1 << (x >> 3)   0x0340 MSK3[x] (chunks of x-1, x, x+1)
  0x0380 ACTC[40] active chunks of this pass   0x03A8 ACTN[40] of the next pass
  0x03D0 CHG[40] chunks changed since the TLCS-900 last copied them (it clears them)
  0x0400..0x0DFF GRID 64 x 40 cells (cell (x, y) at 0x0400 + y * 64 + x)
  0x0E00 music ring   0x0F00 shared variables   0x0F40 LOG: 8 passes x (pass, 7 inputs)
  0x0F80..0x0FFF stack
Protocol: the Z80 runs a pass when RACK == DONE (and ENABLE), then increments DONE and waits; the
TLCS-900, at the next VBlank, copies the CHG chunks to the tiles, writes the inputs IN of the
next pass, then sets RACK = DONE (so the grid never changes while it is copied, and at most one
pass per frame). The Z80 looks at TICK (music) every chunk of 8 cells and every flipped row.
Writes src/image.h and build/generated.json.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402
import sand  # noqa: E402

CODE_END, ACTC_A, ACTN_A, CHG_A = 0x0380, 0x0380, 0x03A8, 0x03D0
GRID_A, RING_A, VARS_A, LOG_A, STACK_TOP, TAB_A, IMAGE_END = 0x0400, 0x0E00, 0x0F00, 0x0F28, 0x0F80, 0x0F80, 0x1000
W, H = sand.W, sand.H
FIELD_TILE0 = 256          # 16 x 10 tiles of the field
SPRITE_TILE0 = 416         # cursor

MUSIC_SRC = """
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
"""

SCAN8 = "".join("""    ld a, (hl)
    and 0xaa
    call nz, grain
    inc l
""" for _ in range(8))

Z80_SRC = f"""
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
ENABLE equ 0x0f06
LATE equ 0x0f0c
LASTT equ 0x0f0d
SKIP equ 0x0f0f
DONE equ 0x0f10
RACK equ 0x0f11
PASSL equ 0x0f12
GRAINS equ 0x0f14
MOVED equ 0x0f16
ROWY equ 0x0f19
ROWB equ 0x0f1a
IN equ 0x0f20
LOG equ {LOG_A}
ACTC equ {ACTC_A}
ACTN equ {ACTN_A}
CHG equ {CHG_A}
GRID equ {GRID_A}
    org 0
    di
    ld sp, {STACK_TOP}
    ld a, (TICK)
    ld (LASTT), a
    ld (pc_cp + 1), a
    ld (pf_cp + 1), a
    ld (pr_cp + 1), a
main:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    call nz, frame_work
    ld a, (ENABLE)
    or a
    jr z, zidle
    ld a, (RACK)
    ld hl, DONE
    cp (hl)
    jr nz, zidle
    call do_pass
    ld hl, DONE
    inc (hl)
    jr main
zidle:
    ld hl, (IDLE)
    inc hl
    ld (IDLE), hl
    jr main

; a = the new TICK: count the music frames we would have missed, play one. The polls inside the
; simulation compare TICK with an immediate operand (pc_cp, pf_cp) kept equal to LASTT here.
frame_work:
    ld (pc_cp + 1), a
    ld (pf_cp + 1), a
    ld (pr_cp + 1), a
    ld hl, LASTT
    ld b, a
    sub (hl)
    ld (hl), b
    cp 1
    jr z, fw_ok
    ld hl, LATE
    inc (hl)
fw_ok:
    jp music
; called by a poll site when TICK moved: keeps every register but a and the flags
on_tick:
    push bc
    push de
    push hl
    call frame_work
    pop hl
    pop de
    pop bc
    ret
{MUSIC_SRC}
pass_code:
; ---------------- one pass of the simulation ----------------
do_pass:
    ld a, (PASSL)                  ; LOG[pass & 7] = pass, the 7 inputs
    and 7
    rlca
    rlca
    rlca
    add a, {LOG_A & 255}
    ld e, a
    ld d, {LOG_A >> 8}
    ld a, (PASSL)
    ld (de), a
    inc e
    ld hl, IN
    ld bc, 7
    ldir
    ld a, (IN + 6)
    or a
    call nz, flip
    ld hl, IN
    ld b, 3
sp_lp:
    ld a, (hl)
    or a
    call nz, spawn
    inc hl
    djnz sp_lp
    ld a, (IN + 4)
    or a
    call nz, dig
; registers of the scan: hl = cell, d = high byte of the row below, e = scratch, b = table page,
; c = scratch ; second set: e' = chunk mask of the row, d' = marks of row y+1 (active + changed),
; c' = changed row y, b' = active row y-1, h' = scratch ; ix = moves ; iy = ACTC + y
    ld ix, 0
    ld iy, ACTC + 38
    ld hl, {GRID_A + 38 * 64}
    ld (ROWB), hl
    ld a, 38
    ld (ROWY), a
    ld b, {TAB_A >> 8}
rowlp:
    ld a, (iy + 0)
    or a
    jp z, rownext
    exx
    ld e, a
    ld bc, 0
    ld d, b
    exx
    ld a, (ROWY)                   ; side tried first: (pass + y) & 1 -> patch the jr of grain
    ld hl, PASSL
    add a, (hl)
    rrca
    ld a, g_left - g_jr - 2
    jr nc, dir_ok
    ld a, g_right - g_jr - 2
dir_ok:
    ld (g_jr + 1), a
    ld hl, (ROWB)
    ld d, h
    ld a, l
    cp 192
    jr c, chlp
    inc d
chlp:
    exx
    srl e
    exx
    jr nc, chskip
pc_cp_site:
    ld a, (TICK)
pc_cp:
    cp 0
    call nz, on_tick
{SCAN8}    jr chtest
chskip:
    ld a, l
    add a, 8
    ld l, a
chtest:
    exx
    ld a, e
    exx
    or a
    jp nz, chlp
    exx                            ; flush the marks if a grain moved in this row
    ld a, c
    or a
    jr z, nofl
    ld a, (iy + 41)
    or d
    ld (iy + 41), a
    ld a, (iy + 81)
    or d
    ld (iy + 81), a
    ld a, (iy + 80)
    or c
    ld (iy + 80), a
    ld a, (iy + 39)
    or b
    ld (iy + 39), a
nofl:
    exx
rownext:
pr_site:
    ld a, (TICK)
pr_cp:
    cp 0
    call nz, on_tick
    dec iy
    ld hl, (ROWB)
    ld a, l
    sub 64
    ld l, a
    jr nc, rn1
    dec h
rn1:
    ld (ROWB), hl
    ld hl, ROWY
    dec (hl)
    jp nz, rowlp
    ld hl, ACTN                    ; ACTC = ACTN ; ACTN = 0
    ld de, ACTC
    ld bc, 40
    ldir
    ld hl, ACTN
    ld de, ACTN + 1
    ld (hl), 0
    ld bc, 39
    ldir
    ld (MOVED), ix
    ld hl, (PASSL)
    inc hl
    ld (PASSL), hl
    ret

; hl = a sand cell, d = row below: fall down, else diagonally (diagonal and side empty).
; Keeps hl, b, d.
grain:
    ld a, l
    add a, 64
    ld e, a
    ld a, (de)
    or a
    jr z, g_down
g_jr:
    jr g_left
g_left:
    dec e
    ld a, (de)
    or a
    jr nz, g_l2
    dec l
    ld a, (hl)
    inc l
    or a
    jr z, g_diag
g_l2:
    inc e
    inc e
    ld a, (de)
    or a
    ret nz
    inc l
    ld a, (hl)
    dec l
    or a
    ret nz
    jr g_diag
g_right:
    inc e
    ld a, (de)
    or a
    jr nz, g_r2
    inc l
    ld a, (hl)
    dec l
    or a
    jr z, g_diag
g_r2:
    dec e
    dec e
    ld a, (de)
    or a
    ret nz
    dec l
    ld a, (hl)
    inc l
    or a
    ret nz
g_diag:
    ld a, (hl)
    rlca
    rlca
    rlca
    rlca
    ld (de), a
    ld (hl), 0
    inc ix
    ld a, e                        ; d' |= BITT[xd]
    and 63
    or 0x80
    ld c, a
    ld a, (bc)
    exx
    or d
    ld d, a
    exx
    ld a, l                        ; c' |= BITT[x]
    and 63
    or 0x80
    ld c, a
    ld a, (bc)
    exx
    or c
    ld c, a
    exx
    set 6, c                       ; b' |= MSK3[x]
    ld a, (bc)
    exx
    or b
    ld b, a
    exx
    ret
g_down:
    ld a, (hl)
    ld (de), a
    ld (hl), 0
    inc ix
    ld a, l                        ; xd = x: d' and c' |= BITT[x]
    and 63
    or 0x80
    ld c, a
    ld a, (bc)
    exx
    ld h, a
    or d
    ld d, a
    ld a, h
    or c
    ld c, a
    exx
    set 6, c
    ld a, (bc)
    exx
    or b
    ld b, a
    exx
    ret

; a = x of a spout: a grain at (x, 1) if empty. Keeps hl, b.
spawn:
    push hl
    push bc
    add a, 64
    ld e, a
    ld d, {(GRID_A + 64) >> 8}
    ld a, (de)
    or a
    jr nz, sp_end
    ld a, (IN + 3)
    ld l, a
    add a, a
    add a, a
    add a, l
    bit 0, e
    jr nz, sp_odd
    rlca
    rlca
    rlca
    rlca
sp_odd:
    ld (de), a
    ld hl, (GRAINS)
    inc hl
    ld (GRAINS), hl
    ld a, e
    and 63
    or 0x80
    ld c, a
    ld b, {TAB_A >> 8}
    ld a, (bc)
    ld l, a
    ld a, (ACTC + 1)
    or l
    ld (ACTC + 1), a
    ld a, (CHG + 1)
    or l
    ld (CHG + 1), a
sp_end:
    pop bc
    pop hl
    ret

; dig: the sand of the 4 x 4 cells around (IN+4, IN+5) removed
dig:
    ld a, (IN + 5)
    sub 2
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    add hl, hl
    ld de, {GRID_A - 2}
    add hl, de
    ld a, (IN + 4)
    ld e, a
    ld d, 0
    add hl, de
    ld c, 4
dg_row:
    ld b, 4
    push hl
dg_cell:
    ld a, (hl)
    and 0xaa
    jr z, dg_n
    ld (hl), 0
    push hl
    ld hl, (GRAINS)
    dec hl
    ld (GRAINS), hl
    pop hl
dg_n:
    inc hl
    djnz dg_cell
    pop hl
    ld de, 64
    add hl, de
    dec c
    jr nz, dg_row
    ld a, (IN + 5)
    sub 3
    ld e, a
    ld d, 0
    ld hl, ACTC
    add hl, de
    ld b, 5
dg_a:
    ld (hl), 0xff
    inc hl
    djnz dg_a
    ld a, (IN + 5)
    sub 2
    ld e, a
    ld hl, CHG
    add hl, de
    ld b, 4
dg_c:
    ld (hl), 0xff
    inc hl
    djnz dg_c
    ret

; flip: rows 1..38 reversed, everything active and changed (marks first: the row loop polls)
flip:
    ld hl, ACTC + 1
    ld b, 38
fl_a:
    ld (hl), 0xff
    inc hl
    djnz fl_a
    ld hl, CHG
    ld b, 40
fl_c:
    ld (hl), 0xff
    inc hl
    djnz fl_c
    ld hl, {GRID_A + 64}
    ld de, {GRID_A + 38 * 64}
    ld a, 19
    ld (ROWY), a
fl_row:
    ld a, (TICK)
pf_cp:
    cp 0
    call nz, on_tick
    ld b, 64
fl_b:
    ld c, (hl)
    ld a, (de)
    ld (hl), a
    ld a, c
    ld (de), a
    inc hl
    inc de
    djnz fl_b
    ex de, hl
    ld bc, -128
    add hl, bc
    ex de, hl
    push hl
    ld hl, ROWY
    dec (hl)
    pop hl
    jr nz, fl_row
    ret
code_end:
"""


def build_image():
    code, sym = assemble(Z80_SRC)
    assert sym['code_end'] <= CODE_END, hex(sym['code_end'])
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    image[TAB_A:TAB_A + 64] = bytes(sand.BIT)            # BITT[x] at TAB_A + 0x00 + x ...
    image[TAB_A + 64:TAB_A + 128] = bytes(sand.MSK3)      # ... MSK3[x] at TAB_A + 0x40 + x
    s = sand.Sim()
    image[ACTC_A:ACTC_A + H] = bytes(s.actc)
    image[GRID_A:GRID_A + W * H] = s.g
    return code, sym, image


def c_array(name, typ, data, per=24):
    fmt = (lambda v: str(v)) if typ in ('u8', 's8') else (lambda v: f'0x{v & 0xFFFF:04X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};'


CURSOR = [   # 8 x 8: a small spout / shovel marker, 1 light, 2 dark
    '02222220',
    '21111112',
    '21111112',
    '02111120',
    '00211200',
    '00211200',
    '00022000',
    '00000000',
]


def tile_words(rows):
    out = []
    for r in rows:
        v = 0
        for ch in r:
            v = (v << 2) | int(ch)
        out.append(v)
    return out


def main():
    code, sym, image = build_image()
    script = sand.script()
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    out = ['/* Generated by generate.py - do not edit. */',
           '#define FONT_BASE 128', f'#define FIELD_TILE0 {FIELD_TILE0}', f'#define SPRITE_TILE0 {SPRITE_TILE0}',
           f'#define GW {W}', f'#define GH {H}', f'#define P_TOTAL {sand.P_TOTAL}',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}',
           f'#define Z_GRID {0x7000 + GRID_A}', f'#define Z_ACTC {0x7000 + ACTC_A}', f'#define Z_ACTN {0x7000 + ACTN_A}',
           f'#define Z_CHG {0x7000 + CHG_A}']
    out.append(c_array('BITT', 'u8', sand.BIT))
    out.append(c_array('MSK3', 'u8', sand.MSK3))
    out.append(c_array('INIT', 'u8', list(sand.scene())))
    out.append(c_array('SCRIPT', 'u8', [v for inp in script for v in inp], per=28))
    out.append(c_array('CURSOR_T', 'u16', tile_words(CURSOR)))
    out.append(c_array('Z80_IMAGE', 'u8', list(image)))
    out.append(c_array('SONG', 'u8', list(song)))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    gen = {'z80_code_bytes': len(code), 'pass_code': sym['pass_code'], 'code_end': sym['code_end'],
           'intro_frames': stream['intro_frames'], 'loop_frames': stream['loop_frames'],
           'song_sha': hashlib.sha256(song).hexdigest()}
    tmp = HERE / 'build/generated.json.tmp'
    tmp.write_text(json.dumps(gen, indent=1), encoding='ascii'); tmp.replace(HERE / 'build/generated.json')
    print(f'Z80 code {len(code)} bytes (pass code from 0x{sym["pass_code"]:04X}), song {len(song)} bytes')


if __name__ == '__main__':
    main()
