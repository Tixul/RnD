"""STATION - programme Z80 : musique (anneau 0x0E00) + chemins (parcours en largeur, salle 16 x 13).
Code issu des travaux R&D de Tixul.
La salle est bordee de murs : pas de bordure ajoutee, adresse d'une case = page + y*16 + x.
  0x0000 programme   0x0400 MURS (208)   0x0500/0600/0700 cartes de directions   0x0800 file
  0x0E00 anneau de musique   0x0F00.. variables. Libre : 0x09A8..0x0DBF."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'outils'))
from z80asm import assemble  # noqa: E402
W, H = 16, 13
N = W * H


def check(code, label):
    return f"""    ld a, (hl)
    or a
    jr nz, {label}
    ld (hl), {code}
    ld a, l
    ld (de), a
    inc de
    ld a, h
    ld (de), a
    inc de
    inc de
    xor a
    ld (de), a
    dec de
{label}:
"""


SRC = f"""
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
ENABLE equ 0x0f06
PX equ 0x0f07
PY equ 0x0f08
READY equ 0x0f09
ACK equ 0x0f0a
MAPS equ 0x0f0b
LATE equ 0x0f0c
LASTT equ 0x0f0d
BACK equ 0x0f0e
SKIP equ 0x0f0f
SAVSP equ 0x0f10
QSP equ 0x0f12
GXT equ 0x0f16
GYT equ 0x0f17
GOALS equ 0x0f20
QUEUE equ 0x0800
    org 0
    di
    ld sp, 0x0e00
    ld a, (TICK)
    ld (LASTT), a
main:
    ld a, (ENABLE)
    or a
    jr nz, bfs_start
idlelp:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr z, idlelp
    call frame_work
    jr main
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
bfs_start:
    ld a, (READY)
    ld b, a
    ld a, (ACK)
    ld c, a
    xor a
pick:
    cp b
    jr z, pnext
    cp c
    jr nz, picked
pnext:
    inc a
    jr pick
picked:
    ld (BACK), a
    add a, 5
    ld d, a
    ld e, 0
    ld hl, 0x0400
copy:
    ld bc, {W}
    ldir
    ld a, (TICK)
    push hl
    push de
    ld hl, LASTT
    cp (hl)
    call nz, frame_work
    pop de
    pop hl
    ld a, l
    cp {N}
    jr nz, copy
    ld a, (PX)
    ld (GXT), a
    ld b, a
    ld a, (PY)
    ld (GYT), a
    add a, a
    add a, a
    add a, a
    add a, a
    add a, b
    ld l, a
    ld a, (BACK)
    add a, 5
    ld h, a
    ld (hl), 5
    ld de, QUEUE
    ld a, l
    ld (de), a
    inc de
    ld a, h
    ld (de), a
    inc de
    inc de
    xor a
    ld (de), a
    dec de
    ld (SAVSP), sp
    ld sp, QUEUE
bfs:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr nz, bfs_frame
bfs_go:
    pop hl
    ld a, h
    or a
    jr z, bfs_done
    dec hl
{check(2, 'n0')}    inc hl
    inc hl
{check(1, 'n1')}    ld bc, {(-(W + 1)) & 0xFFFF:#06x}
    add hl, bc
{check(4, 'n2')}    ld bc, {2 * W}
    add hl, bc
{check(3, 'n3')}    jp bfs
bfs_frame:
    ld (QSP), sp
    ld sp, (SAVSP)
    push de
    call frame_work
    pop de
    ld sp, (QSP)
    jp bfs_go
bfs_done:
    ld sp, (SAVSP)
    ld a, (BACK)
    add a, a
    ld l, a
    ld h, 0
    ld bc, GOALS
    add hl, bc
    ld a, (GXT)
    ld (hl), a
    inc hl
    ld a, (GYT)
    ld (hl), a
    ld a, (BACK)
    ld (READY), a
    ld hl, MAPS
    inc (hl)
    jp main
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


def bfs(murs, gx, gy):
    """jumeau Python (meme ordre que le Z80)"""
    d = bytearray(murs)
    g = gy * W + gx
    d[g] = 5
    q = [g]
    for c in q:
        for n, code in ((c - 1, 2), (c + 1, 1), (c - W, 4), (c + W, 3)):
            if not d[n]:
                d[n] = code; q.append(n)
    return bytes(d)


def main():
    code, _ = assemble(SRC)
    assert len(code) <= 0x400
    body = ',\n'.join(','.join(str(v) for v in code[i:i + 24]) for i in range(0, len(code), 24))
    out = ['/* Genere par z80_station.py - ne pas editer. */', f'#define Z80_IMAGE_LEN {len(code)}',
           '#define Z_WALLS 0x7400', '#define Z_CARTE0 0x7500', '#define Z_ENABLE 0x7F06', '#define Z_PX 0x7F07',
           '#define Z_PY 0x7F08', '#define Z_READY 0x7F09', '#define Z_ACK 0x7F0A', '#define Z_MAPS 0x7F0B',
           '#define Z_GOALS 0x7F20', f'static const u8 __far Z80_IMAGE[{len(code)}] = {{\n{body}\n}};']
    p = HERE / 'src/z80img.h'
    tmp = p.with_suffix('.tmp'); tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(p)
    print(f'Z80 : programme {len(code)} octets')


if __name__ == '__main__':
    main()
