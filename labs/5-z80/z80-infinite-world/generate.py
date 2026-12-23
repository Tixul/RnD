"""z80-infinite-world: an INFINITE top-down world (65536 x 65536 tiles, a torus,
= 524288 pixels a side) GENERATED ON DEMAND by the Z80 while it plays the music: the TLCS-900 asks
for a STRIP of N = 26 tiles (a column or a row of the window kept in the 32 x 32 plane) entering
the margin around the camera, the Z80 computes it from the world function (world.py) and the
TLCS-900 copies it into the map through a table (biome, code) -> map word. Nothing is stored.

Speed: 0.74..0.80 Z80 frame per strip (measured by sampling the Z80 program counter; a first
straightforward version took 1.52), so a camera at 6 pixels per frame never waits: grid specialised per octave and orientation with
SELF-MODIFYING code (hash constants of the strip and the k slots "add hl, de / nop" of a Horner
multiply, which also does ha << k), steps computed in the grid (the first one keeps the start
value), climate merged into the class loop, classes stored x 16 (code = min | mask), tiles reuse
the 2 corners shared with the previous tile, flat tiles skip min/mask, window 26 instead of 32,
and a LINE CACHE per strip type (line A+1 of strip A = line A of strip A+1).

Z80 memory (the TLCS-900 sees it at 0x7000 + address):
  0x0000..0x06FF  code 1     0x0700 PERM 256   0x0800 CT 256   0x0900 CLASS (class x 16) 256
  0x0A00 DENS[class * 16 + biome] ; 0x0A64.. step arrays S16, SC, S4 (2 lines each, [-1] = start)
  0x0AA4..0x0AFF  code 3 (line cache check)
  0x0B00 ENTS: 2 requests x 128 bytes: +0 type (0 column, 1 row), +1 A (column x / row y),
         +3 B (first row / first column), +8.. the N codes, +40.. the N biomes ;
         +0x42.. (holes) the LINE CACHE of type 0 (0x0B42) and of type 1 (0x0BC2)
  0x0C00 L0 (line A), 0x0C40 L1 (line A+1), 0x0C80 B0 (biomes of L0), 0x0CC0 B1 (of L1)
  0x0CE0..0x0DCF  code 2 (music, cache use/store, small routines)   0x0DD0..0x0DFF stack
  0x0E00 music ring   0x0F00 shared variables   0x0F60..0x0FFF code 4 (row-strip tiles)
Protocol: the TLCS-900 fills entry REQW & 1 then increments REQW; the Z80 serves REQD & 1, writes
codes and biomes, then increments REQD. The Z80 looks at TICK every grid point, every 16 vertices,
between steps and every 4 tiles (at most ~3 400 cycles apart): the music frame is never late.
Writes src/image.h and build/generated.json.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402
import world  # noqa: E402
import tiles  # noqa: E402

CODE_MAX, PERM_A, CT_A, CLASS_A, DENS_A, ENTS_A = 0x0700, 0x0700, 0x0800, 0x0900, 0x0A00, 0x0B00
DENS_LEN = 100             # DENS[class * 16 + biome]
# step arrays: [-1] = first grid value << sh_step (the "dummy" step), then npts - 1 steps
S16_0D, S16_1D, SC_0D, SC_1D, S4_0D, S4_1D = 0x0A64, 0x0A6C, 0x0A74, 0x0A7A, 0x0A80, 0x0A92
CODE3_A, CODE3_END = 0x0AA4, 0x0B00     # 3rd code area
L0_A, L1_A, B0_A = 0x0C00, 0x0C40, 0x0C80   # B0 = L0 + 0x80 (set 7, l) = L1 + 0x40 (ix + 64)
B1_A = 0x0CC0              # biomes of line A+1 (L1 + 0x80), for the line cache
CACHE0_A, CACHE1_A = 0x0B42, 0x0BC2   # line cache of each strip type, in the holes of ENTS
CODE2_A, CODE2_END = 0x0CE0, 0x0DD0     # stack 0x0DD0..0x0DFF (deepest use ~20 bytes)     # 2nd code area; stack 0x0DA0..0x0DFF
CODE4_A, CODE4_END = 0x0F60, 0x1000     # 4th code area, after the shared variables
IMAGE_END = CODE4_END
WORLD_TILE0 = 256          # world tiles in tile RAM
SPRITE_TILE0 = 384         # balloon (4 tiles)
NCODES = 112
N = world.STRIP           # tiles per strip (= window kept in the plane)
NV = N + 1                # vertices per line

POLL = """    call poll
"""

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


def shr16(k):
    return 'srl h\n    rr l\n    ' * k


# raw hash in a -> value of the octave (V16, V4, VC) ; t = a free register
VF = {0: lambda t: f"    srl a\n    ld {t}, a\n    srl a\n    add a, {t}\n",
      1: lambda t: "    srl a\n    srl a\n",
      2: lambda t: "    rrca\n    rrca\n    rrca\n    rrca\n    and 15\n"}


def octave(n, k, salt, vm, npts, s0d, s1d, sh):
    """Grid points of one octave for both vertex lines (world.grid_octave), and their STEPS.
    One body per orientation for the hash, one shared tail. Self-modifying code: the prologue
    patches the hash constants of the strip and the k slots of the multiply (add hl, de or nop).
    e0 = (ha << k) + (hb - ha) * fw by Horner (hl = ha ; k x (hl = 2 hl [+ d])) ; e1 = e0 + d.
    Steps (e - previous e) << sh go to s0d / s1d ; the first one ("dummy", previous = 0) keeps
    the first grid value << sh for the start of the accumulators."""
    s = 1 << k
    mhi = (0xFFFF >> k) >> 8
    patch = ''.join(f"""    xor a
    bit {i}, c
    jr z, {n}_p{i}
    ld a, 0x19
{n}_p{i}:
    ld ({n}_h{i}), a
""" for i in range(k))
    horner = ''.join(f"    add hl, hl\n{n}_h{i}:\n    nop\n" for i in reversed(range(k)))
    shl = '    add hl, hl\n' * sh
    return f"""
{n}:
    ld hl, (SA)
    ld a, l
    and {s - 1}
    ld c, a
{patch}    {shr16(k)}ld a, (COLF)
    or a
    jr z, {n}_pr
    push hl
    ld e, {salt}
    call a0of
    ld ({n}_ca+1), a
    pop hl
    inc hl
    ld a, h
    and {mhi}
    ld h, a
    call a0of
    ld ({n}_cb+1), a
    ld hl, {n}_c
    jr {n}_go
{n}_pr:
    ld a, l
    ld ({n}_r0+1), a
    ld a, h
    ld ({n}_r1+1), a
    inc hl
    ld a, h
    and {mhi}
    ld h, a
    ld a, l
    ld ({n}_r2+1), a
    ld a, h
    ld ({n}_r3+1), a
    ld hl, {n}_r
{n}_go:
    ld ({n}_jp+1), hl
    push hl
    ld hl, (SB)
    {shr16(k)}ld (GA), hl
    ld hl, 0
    ld (P0), hl
    ld (P1), hl
    ld a, {npts}
    ld (GCNT), a
    ld ix, {s0d}
    ld iy, {s1d}
    ret
{n}_c:
    ld de, (GA)
    ld h, {PERM_A >> 8}
{n}_ca:
    ld a, 0
    xor e
    ld l, a
    ld a, (hl)
    add a, d
    ld l, a
    ld a, (hl)
{VF[vm]('b')}    ld c, a
{n}_cb:
    ld a, 0
    xor e
    ld l, a
    ld a, (hl)
    add a, d
    ld l, a
    ld a, (hl)
{VF[vm]('b')}    jr {n}_m
{n}_r:
    ld de, (GA)
    ld h, {PERM_A >> 8}
    ld a, e
    add a, {salt}
    ld l, a
    ld a, (hl)
    add a, d
    ld l, a
    ld a, (hl)
    ld b, a
{n}_r0:
    xor 0
    ld l, a
    ld a, (hl)
{n}_r1:
    add a, 0
    ld l, a
    ld a, (hl)
{VF[vm]('c')}    ld c, a
    ld a, b
{n}_r2:
    xor 0
    ld l, a
    ld a, (hl)
{n}_r3:
    add a, 0
    ld l, a
    ld a, (hl)
{VF[vm]('b')}{n}_m:
    sub c
    ld e, a
    sbc a, a
    ld d, a
    ld l, c
    ld h, 0
{horner}    ld b, h
    ld c, l
    add hl, de
    ld de, (P1)
    ld (P1), hl
    or a
    sbc hl, de
{shl}    ld (iy+0), l
    ld (iy+1), h
    inc iy
    inc iy
    ld h, b
    ld l, c
    ld de, (P0)
    ld (P0), hl
    or a
    sbc hl, de
{shl}    ld (ix+0), l
    ld (ix+1), h
    inc ix
    inc ix
    ld hl, (GA)
    inc hl
    ld a, h
    and {mhi}
    ld h, a
    ld (GA), hl
{POLL}    ld hl, GCNT
    dec (hl)
{n}_jp:
    jp nz, 0
    ret
"""


def acc_start(sd, k, acc):
    """acc = (dummy << k) + f * S[0], f = SB & (2^k - 1) (Horner on the k bits of f)."""
    return f"""    ld a, (SB)
{'    rrca' + chr(10)}""".replace('    rrca\n', '    rrca\n' * k) + f"""    ld ix, {sd}
    ld b, {k}
    call mkacc
    ld ({acc}), hl
"""


def vline(n, a16, s16d, a4, s4d, out):
    return f"""
{n}:
    ld hl, ({a4})
    ld de, ({s4d + 2})
    ld bc, {out}
    exx
    ld hl, ({a16})
    ld de, ({s16d + 2})
    ld ix, {s4d + 2}
    ld iy, {s16d + 2}
    ld a, (SB)
    ld c, a
    ld b, {NV}
    jp vloop
"""


def classes(n, store):
    """Climate (second register set: hl = accumulator, de = step, bc -> next step), CT, cap, class.
    hl -> the 33 heights (class * 16 in place), c = coordinate, b = 33. store: biome to B0."""
    keep = """    ld e, a
    rlca
    rlca
    and 3
    set 7, l
    ld (hl), a
    res 7, l
    ld a, e
""" if store else ''
    return f"""
{n}:
    exx
    ld a, h
    add hl, de
    exx
    ld e, a
    ld d, {CT_A >> 8}
    ld a, (de)
{keep}    and 63
    cp 63
    jr z, {n}_n
    add a, a
    add a, a
    cp (hl)
    jr nc, {n}_n
    ld (hl), a
{n}_n:
    ld e, (hl)
    ld d, {CLASS_A >> 8}
    ld a, (de)
    ld (hl), a
    inc l
    inc c
    ld a, c
    and 15
    jr z, {n}_x
{n}_d:
    djnz {n}
    ret
{n}_x:
    push hl
{POLL}    pop hl
    ld a, c
    and 63
    jr nz, {n}_d
    exx
    ld a, (bc)
    ld e, a
    inc bc
    ld a, (bc)
    ld d, a
    inc bc
    exx
    jr {n}_d
"""


def cells(n, column):
    """The 32 tiles of a strip from the two vertex lines (classes x 16). ix -> L1[j] ; L0[j] =
    (ix-64), B0[j] = (ix+64). b, c, d, e = corners tl, tr, bl, br ; the 2 corners shared with the
    next tile are kept. Second set: hl = the varying coordinate, d = count, b, c = table pointer."""
    if column:      # tile j: tl L0[j], tr L1[j], bl L0[j+1], br L1[j+1] ; x = SA, y = SB + j
        setup = f"""    ld hl, (SA)
    ld e, SALTD
    call a0of
    ld ({n}_ad+1), a
"""
        first = "    ld b, (ix-64)\n    ld c, (ix+0)\n"
        load = "    ld d, (ix-63)\n    ld e, (ix+1)\n"
        nxt = "    ld b, d\n    ld c, e\n"
        hsh = f"""{n}_ad:
    ld a, 0
    xor l
    ld c, a
    ld a, (bc)
    add a, h
    ld c, a
    ld a, (bc)
"""
    else:           # tile j: tl L0[j], tr L0[j+1], bl L1[j], br L1[j+1] ; x = SB + j, y = SA
        setup = f"""    ld hl, (SA)
    ld a, l
    ld ({n}_y0+1), a
    ld a, h
    ld ({n}_y1+1), a
"""
        first = "    ld b, (ix-64)\n    ld d, (ix+0)\n"
        load = "    ld c, (ix-63)\n    ld e, (ix+1)\n"
        nxt = "    ld b, c\n    ld d, e\n"
        hsh = f"""    ld a, l
    add a, SALTD
    ld c, a
    ld a, (bc)
    add a, h
    ld c, a
    ld a, (bc)
{n}_y0:
    xor 0
    ld c, a
    ld a, (bc)
{n}_y1:
    add a, 0
    ld c, a
    ld a, (bc)
"""
    return f"""
{n}:
{setup}    ld hl, (SB)
    push hl
    exx
    pop hl
    ld d, {N}
    exx
    ld ix, {L1_A}
    ld iy, (ENT)
{first}{n}_c:
{load}    ld a, b
    cp c
    jr nz, {n}_g
    cp d
    jr nz, {n}_g
    cp e
    jr nz, {n}_g
    ld h, a
    jr {n}_f
{n}_g:
    cp c
    jr c, {n}_m1
    ld a, c
{n}_m1:
    cp d
    jr c, {n}_m2
    ld a, d
{n}_m2:
    cp e
    jr c, {n}_m3
    ld a, e
{n}_m3:
    ld h, a
    cp e
    rl l
    cp d
    rl l
    cp c
    rl l
    cp b
    rl l
    ld a, l
    and 15
    jr nz, {n}_st
{n}_f:
    ld a, (ix+64)
    or h
    exx
    ld e, a
    ld b, {PERM_A >> 8}
{hsh}    ld c, e
    ld b, {DENS_A >> 8}
    ld e, a
    ld a, (bc)
    ld c, a
    ld a, e
    cp c
    exx
    ld a, 0
    jr nc, {n}_st
    ld a, 15
{n}_st:
    or h
    ld (iy+8), a
{nxt}    inc ix
    inc iy
    exx
    inc hl
    dec d
    ld a, d
    exx
    jp z, cells_end
    and 3
    jp nz, {n}_c
{POLL}    jp {n}_c
"""


Z80_SRC = f"""
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
ENABLE equ 0x0f06
LATE equ 0x0f0c
LASTT equ 0x0f0d
SKIP equ 0x0f0f
REQW equ 0x0f10
REQD equ 0x0f11
NSTRIP equ 0x0f12
COLF equ 0x0f20
GCNT equ 0x0f27
GA equ 0x0f2e
A16A equ 0x0f38
A16B equ 0x0f3a
A4A equ 0x0f3c
A4B equ 0x0f3e
ENT equ 0x0f46
SA equ 0x0f48
SB equ 0x0f4a
ACA equ 0x0f4c
ACB equ 0x0f4e
P0 equ 0x0f52
P1 equ 0x0f54
CH equ 0x0f56
HIT0 equ 0x0f58
HIT1 equ 0x0f59
CMIN equ 0x0f5a
SALTD equ {world.SALT_DECO}
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld (LASTT), a
main:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    call nz, frame_work
    ld a, (ENABLE)
    or a
    jr z, zidle
    ld a, (REQW)
    ld hl, REQD
    cp (hl)
    jr z, zidle
    ld a, (hl)
    and 1
    rrca
    ld l, a
    ld h, {ENTS_A >> 8}
    ld (ENT), hl
    call do_strip
    ld hl, REQD
    inc (hl)
    ld hl, NSTRIP
    inc (hl)
    jr main
zidle:
    ld hl, (IDLE)
    inc hl
    ld (IDLE), hl
    jr main

; a = the new TICK: count the music frames we would have missed, play one
frame_work:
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
; the music frame if TICK moved (clobbers a, hl ; keeps bc, de, ix, iy, the second set)
poll:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    ret z
    push bc
    push de
    call frame_work
    pop de
    pop bc
    ret

do_strip:
    ld ix, (ENT)
    ld a, (ix+0)
    xor 1
    ld (COLF), a
    ld l, (ix+1)
    ld h, (ix+2)
    ld (SA), hl
    ld l, (ix+3)
    ld h, (ix+4)
    ld (SB), hl
    call ccheck
    call oct16
    call oct4
    call octc
{acc_start(S16_0D, 4, 'A16A')}{acc_start(S16_1D, 4, 'A16B')}{acc_start(S4_0D, 2, 'A4A')}{acc_start(S4_1D, 2, 'A4B')}{POLL}{acc_start(SC_0D, 6, 'ACA')}{acc_start(SC_1D, 6, 'ACB')}{POLL}    ld a, (HIT0)
    or a
    jr nz, ds_u0
    call line0
{POLL}    exx
    ld hl, (ACA)
    ld de, ({SC_0D + 2})
    ld bc, {SC_0D + 4}
    exx
    ld hl, {L0_A}
    ld a, (SB)
    ld c, a
    ld b, {NV}
    call clsa
    jr ds_l1
ds_u0:
    call cuse0
ds_l1:
{POLL}    ld a, (HIT1)
    or a
    jr nz, ds_u1
    call line1
{POLL}    exx
    ld hl, (ACB)
    ld de, ({SC_1D + 2})
    ld bc, {SC_1D + 4}
    exx
    ld hl, {L1_A}
    ld a, (SB)
    ld c, a
    ld b, {NV}
    ld a, (CMIN)
    or a
    jr z, ds_nb
    call clsa
    jr ds_c
ds_nb:
    call clsb
    jr ds_c
ds_u1:
    call cuse1
ds_c:
{POLL}    call cstore
{POLL}    ld a, (COLF)
    or a
    jp z, cells_row
    jp cells_col

; 33 heights: main hl = acc16, de = its step, iy -> steps16 ; second set: hl = acc4, de = its
; step, bc = output ; ix -> steps4 ; c = coordinate (low byte), b = count
vloop:
    ld a, l
    exx
    add a, l
    exx
    ld a, h
    exx
    adc a, h
    ld (bc), a
    inc c
    add hl, de
    exx
    add hl, de
    inc c
    ld a, c
    and 3
    jr z, vl_b
vl_n:
    djnz vloop
    ret
vl_b:
    exx
    inc ix
    inc ix
    ld e, (ix+0)
    ld d, (ix+1)
    exx
    ld a, c
    and 15
    jr nz, vl_n
    inc iy
    inc iy
    ld e, (iy+0)
    ld d, (iy+1)
    push hl
    push bc
{POLL}    pop bc
    pop hl
    jr vl_n
{octave('oct16', 4, world.SALT16, 0, world.npts(4), S16_0D, S16_1D, 0)}
{octave('oct4', 2, world.SALT4, 1, world.npts(2), S4_0D, S4_1D, 4)}
{octave('octc', 6, world.SALTC, 2, world.npts(6), SC_0D, SC_1D, 0)}
{vline('line0', 'A16A', S16_0D, 'A4A', S4_0D, L0_A)}
{vline('line1', 'A16B', S16_1D, 'A4B', S4_1D, L1_A)}
{classes('clsa', True)}
{classes('clsb', False)}
{cells('cells_col', True)}
cells_end:
    ld hl, {B0_A}
    ld de, (ENT)
    ld a, e
    add a, 40
    ld e, a
    ld bc, {N}
    ldir
    ret
CODE1_END:
    org {CODE3_A:#06x}
; LINE CACHE: a vertex line is the same for the strip A (its line A+1) and the strip
; A+1 (its line A). Each strip type keeps ONE line: +0 its coordinate, +2 B, +4 the last A,
; +6 valid, +8 the {NV} classes, +8+NV the {NV} biomes. Line A+1 is kept when the camera goes
; up the coordinate (or by default), line A when it goes down (CMIN = 0).
ccheck:
    ld ix, (ENT)
    ld a, (ix+0)
    rrca
    or {CACHE0_A & 255}
    ld l, a
    ld h, {CACHE0_A >> 8}
    ld (CH), hl
    push hl
    pop ix
    xor a
    ld (HIT0), a
    ld (HIT1), a
    ld hl, (SA)
    ld e, (ix+4)
    ld d, (ix+5)
    ld (ix+4), l
    ld (ix+5), h
    or a
    sbc hl, de
    inc hl
    ld a, h
    or l
    ld (CMIN), a
    ld a, (ix+6)
    or a
    ret z
    ld hl, (SB)
    ld e, (ix+2)
    ld d, (ix+3)
    or a
    sbc hl, de
    ret nz
    ld hl, (SA)
    ld e, (ix+0)
    ld d, (ix+1)
    or a
    sbc hl, de
    ld a, h
    or l
    jp nz, cc1
    inc a
    ld (HIT0), a
    ret
CODE3_END_L:
    org {CODE2_A:#06x}
{MUSIC_SRC}
cc1:
    inc hl
    ld a, h
    or l
    ret nz
    inc a
    ld (HIT1), a
    ret
; the cached line -> line A (classes L0, biomes B0) or line A+1 (L1, B1)
cuse0:
    ld de, {L0_A}
    jr cuse
cuse1:
    ld de, {L1_A}
cuse:
    ld hl, (CH)
    ld a, l
    add a, 8
    ld l, a
    push de
    ld bc, {NV}
    ldir
    pop de
    set 7, e
    ld bc, {NV}
    ldir
    ret
; keep line A (CMIN = 0) or line A+1 of this strip in the cache of its type
cstore:
    ld ix, (CH)
    ld hl, (SB)
    ld (ix+2), l
    ld (ix+3), h
    ld (ix+6), 1
    ld hl, (SA)
    ld de, {L0_A}
    ld a, (CMIN)
    or a
    jr z, cs0
    inc hl
    ld de, {L1_A}
cs0:
    ld (ix+0), l
    ld (ix+1), h
    ex de, hl
    ld de, (CH)
    ld a, e
    add a, 8
    ld e, a
    push hl
    ld bc, {NV}
    ldir
    pop hl
    set 7, l
    ld bc, {NV}
    ldir
    ret
; hl = gx, e = salt -> a = P[(P[(l + e) & 255] + h) & 255] (first half of the hash ; keeps e)
a0of:
    ld b, h
    ld a, l
    add a, e
    ld l, a
    ld h, {PERM_A >> 8}
    ld a, (hl)
    add a, b
    ld l, a
    ld a, (hl)
    ret

; ix -> dummy step, a = f in its top bits, b = k -> hl = (dummy << k) + f * S[0]
mkacc:
    ld l, (ix+0)
    ld h, (ix+1)
    ld e, (ix+2)
    ld d, (ix+3)
ma1:
    add hl, hl
    rlca
    jr nc, ma2
    add hl, de
ma2:
    djnz ma1
    ret

CODE2_END_L:
    org {CODE4_A:#06x}
{cells('cells_row', False)}
CODE4_END_L:
"""


def c_array(name, typ, data, per=24):
    fmt = (lambda v: str(v)) if typ in ('u8', 's8') else (lambda v: f'0x{v & 0xFFFF:04X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};'


BALLOON = [   # 16 x 16, 1 envelope, 2 light, 3 dark/basket
    '0000033333300000',
    '0003311111133000',
    '0031121111111300',
    '0311211111111130',
    '0312111111111130',
    '3121111111111113',
    '3121111111111113',
    '3111111111111113',
    '0311111111111130',
    '0031111111111300',
    '0003111111113000',
    '0000311111130000',
    '0000030000300000',
    '0000003003000000',
    '0000003333000000',
    '0000003333000000',
]


def sprite_tiles():
    out = []
    for ty in range(2):
        for tx in range(2):
            out += tiles.tile_words([[int(BALLOON[ty * 8 + y][tx * 8 + x]) for x in range(8)] for y in range(8)])
    return out


def lut_words():
    lut, tl = tiles.tile_list()
    words = [0] * (world.NBIOME * NCODES)
    for b in range(world.NBIOME):
        for cd, (n, pal) in lut[b].items():
            words[b * NCODES + cd] = (WORLD_TILE0 + n) | pal << 9
    return words, tl


def build_image():
    code, sym = assemble(Z80_SRC)
    assert sym['code1_end'] <= CODE_MAX, hex(sym['code1_end'])
    assert sym['code3_end_l'] <= CODE3_END, hex(sym['code3_end_l'])
    assert sym['code2_end_l'] <= CODE2_END, hex(sym['code2_end_l'])
    assert sym['code4_end_l'] <= CODE4_END, hex(sym['code4_end_l'])
    assert DENS_A + DENS_LEN <= S16_0D and S16_0D + 8 <= S16_1D and S16_1D + 8 <= SC_0D
    assert SC_0D + 6 <= SC_1D and SC_1D + 6 <= S4_0D and S4_0D + 2 * world.npts(2) <= S4_1D and S4_1D + 2 * world.npts(2) <= CODE3_A
    assert N <= 32 and world.npts(4) <= 4 and world.npts(2) <= 10 and world.npts(6) <= 3
    assert L0_A + NV <= L1_A and L1_A + NV <= B0_A and B0_A + NV <= B1_A and B1_A + NV <= CODE2_A
    assert ENTS_A + 40 + N <= CACHE0_A and CACHE0_A + 8 + 2 * NV <= ENTS_A + 128 and CACHE1_A == CACHE0_A + 128 and B0_A == L0_A + 0x80
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    tables = bytearray(IMAGE_END)
    tables[PERM_A:PERM_A + 256] = world.P
    tables[CT_A:CT_A + 256] = world.CT
    tables[CLASS_A:CLASS_A + 256] = bytes(c << 4 for c in world.CLASS)      # class x 16
    for b in range(world.NBIOME):
        for c in range(world.NCLASS):
            tables[DENS_A + c * 16 + b] = world.DENSITY[b][c]
    for i in range(CODE_MAX, CODE3_A):                     # tables live where no code is
        assert image[i] == 0 or i >= len(code), hex(i)
        if i < len(image):
            image[i] = tables[i]
    return code, sym, image


def main():
    code, sym, image = build_image()
    lutw, tl = lut_words()
    tw = sum((tiles.tile_words(t) for t in tl), [])
    pals = sum(tiles.palettes(), [])
    cos = [round(127 * math.cos(2 * math.pi * a / 256)) for a in range(256)]
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    out = ['/* Generated by generate.py - do not edit. */',
           '#define FONT_BASE 128', f'#define WORLD_TILE0 {WORLD_TILE0}', f'#define SPRITE_TILE0 {SPRITE_TILE0}',
           f'#define NWTILES {len(tl)}', f'#define NPALS {len(tiles.palettes())}', f'#define NCODES {NCODES}', f'#define WIN {N}', f'#define NP16 {world.npts(4)}',
           f'#define NP4 {world.npts(2)}', f'#define NPC {world.npts(6)}',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}',
           f'#define SALT16 {world.SALT16}', f'#define SALT4 {world.SALT4}', f'#define SALTC {world.SALTC}',
           f'#define SALTD {world.SALT_DECO}']
    out.append(c_array('PERM', 'u8', list(world.P)))
    out.append(c_array('CT', 'u8', list(world.CT)))
    out.append(c_array('CLASS', 'u8', list(world.CLASS)))
    out.append(c_array('DENS', 'u8', [d for b in range(world.NBIOME) for d in list(world.DENSITY[b]) + [0]]))
    out.append(c_array('LUT', 'u16', lutw))
    out.append(c_array('WTILES', 'u16', tw))
    out.append(c_array('WPALS', 'u16', pals))
    out.append(c_array('STILES', 'u16', sprite_tiles()))
    out.append(c_array('COSB', 's8', cos))
    out.append(c_array('Z80_IMAGE', 'u8', list(image)))
    out.append(c_array('SONG', 'u8', list(song)))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    gen = {'z80_code_bytes': len(code), 'z80_image_bytes': len(image), 'lut': lutw, 'world_tiles': len(tl),
           'intro_frames': stream['intro_frames'], 'loop_frames': stream['loop_frames'],
           'song_sha': hashlib.sha256(song).hexdigest()}
    tmp = HERE / 'build/generated.json.tmp'
    tmp.write_text(json.dumps(gen, indent=1), encoding='ascii'); tmp.replace(HERE / 'build/generated.json')
    print(f'Z80 code {sym["code1_end"]} + {sym["code2_end_l"] - CODE2_A} bytes, world tiles {len(tl)}, palettes {len(tiles.palettes())}, song {len(song)} bytes')


if __name__ == '__main__':
    main()
