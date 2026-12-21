"""TRAQUE - programme Z80 : musique + CHEMINS des champis (labo labs/5-z80/z80-pathfinding,
repris tel quel, seules les dimensions changent : niveau de 10 x 8 cases + bordure = 12 x 10).

Le Z80 calcule sans arret le parcours en largeur (BFS) depuis la case du heros et ecrit dans
chaque case de sol la direction a prendre (1 gauche, 2 droite, 3 haut, 4 bas, 5 = case du
heros). Un champi au centre d'une case lit UN octet. Triple tampon (READY / ACK / le 3e).
Entre chaque case et chaque rangee de murs copiee, le Z80 regarde le TICK : la musique (lecteur
ultraleger, meme format que ..\\son.py) part toujours a l'heure.

Memoire Z80 (vue du TLCS-900 en 0x7000 + adresse) :
  0x0000..0x01BF programme ; 0x01C0 ROWOFS (10 mots) ; 0x0200 MURS (120 octets, ecrits par
  le TLCS a chaque niveau) ; 0x0400 / 0x0600 / 0x0800 cartes de directions ; 0x0A00 file ;
  0x0D80 pile ; 0x0E00 anneau musique ; 0x0F00 variables (WR RD TICK UND ... comme le labo).
Ecrit src/z80img.h (Z80_IMAGE = programme + ROWOFS, Z_* = adresses vues du TLCS-900).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
from z80asm import assemble  # noqa: E402

MW, MH = 10, 8
W, H = MW + 2, MH + 2
NCELLS = W * H
ROWOFS_A, WALLS_A, QUEUE_A = 0x01C0, 0x0200, 0x0A00
BUFS = (0x0400, 0x0600, 0x0800)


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


MUSIC_SRC = """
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

Z80_SRC = f"""
RING equ 0x0e00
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
BASE equ 0x0f14
GXT equ 0x0f16
GYT equ 0x0f17
GOALS equ 0x0f20
QUEUE equ {QUEUE_A:#06x}
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld (LASTT), a
main:
    ld a, (ENABLE)
    or a
    jr nz, bfs_start
    ld bc, 0
idlelp:
    inc bc
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr z, idlelp
    ld (IDLE), bc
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
fw_keep:
    push de
    call frame_work
    pop de
    ret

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
    add a, a
    add a, 4
    ld d, a
    ld e, 0
    ld (BASE), de
    ld hl, {WALLS_A:#06x}
copy:
    ld bc, {W}
    ldir
    ld a, (TICK)
    push hl
    ld hl, LASTT
    cp (hl)
    call nz, fw_keep
    pop hl
    ld a, l
    cp {(WALLS_A + NCELLS) & 0xFF}
    jr nz, copy
    ld a, (PX)
    ld (GXT), a
    ld a, (PY)
    ld (GYT), a
    inc a
    add a, a
    add a, {ROWOFS_A & 0xFF}
    ld l, a
    ld h, {ROWOFS_A >> 8}
    ld e, (hl)
    inc l
    ld d, (hl)
    ld hl, (BASE)
    add hl, de
    ld a, (GXT)
    inc a
    ld e, a
    ld d, 0
    add hl, de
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
{MUSIC_SRC}
"""


def bfs(walls, gx, gy):
    """jumeau Python (meme ordre que le Z80) pour les bancs"""
    d = bytearray(walls)
    goal = (gy + 1) * W + gx + 1
    d[goal] = 5
    q, h = [goal], 0
    while h < len(q):
        c = q[h]; h += 1
        for n, code in ((c - 1, 2), (c + 1, 1), (c - W, 4), (c + W, 3)):
            if not d[n]:
                d[n] = code; q.append(n)
    return bytes(d)


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= ROWOFS_A, len(code)
    assert [WALLS_A + W * k for k in range(1, H + 1)].count(WALLS_A + NCELLS) == 1
    assert all((WALLS_A + W * k) & 0xFF != (WALLS_A + NCELLS) & 0xFF for k in range(1, H))
    image = bytearray(ROWOFS_A + 2 * H)
    image[:len(code)] = code
    for y in range(H):
        image[ROWOFS_A + 2 * y:ROWOFS_A + 2 * y + 2] = (y * W).to_bytes(2, 'little')
    body = ',\n'.join(','.join(str(v) for v in image[i:i + 24]) for i in range(0, len(image), 24))
    out = ['/* Genere par z80_traque.py - ne pas editer. */',
           f'#define MAPW {W}', f'#define NCELLS {NCELLS}', f'#define Z80_IMAGE_LEN {len(image)}',
           '#define Z_WALLS 0x7200', '#define Z_BUF0 0x7400', '#define Z_ENABLE 0x7F06', '#define Z_PX 0x7F07',
           '#define Z_PY 0x7F08', '#define Z_READY 0x7F09', '#define Z_ACK 0x7F0A', '#define Z_MAPS 0x7F0B',
           '#define Z_LATE 0x7F0C', '#define Z_GOALS 0x7F20',
           f'static const u8 __far Z80_IMAGE[{len(image)}] = {{\n{body}\n}};']
    p = HERE / 'src' / 'z80img.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)
    print(f'Z80 : programme {len(code)} octets, image {len(image)}')


if __name__ == '__main__':
    main()
