"""Z80_CHEMINS - R&D 20/12/2026 The Z80 as a GAMEPLAY coprocessor:
it computes, again and again, the breadth-first DISTANCE MAP of a maze towards the player and
keeps, in every floor cell, the DIRECTION to take (1 left, 2 right, 3 up, 4 down, 5 = the player's
cell). Every enemy reads ONE byte (its cell) to chase the player along a shortest path, while the
same Z80 plays the music (ultralight baked PSG stream of ../../5-z80/z80-scroll-tables).

Maze: 20 x 17 cells (rows 17-18 of the screen = text), stored with a wall border as 22 x 19 =
418 bytes, row-major; cell (x, y) at index (y + 1) * 22 + x + 1. Wall = 0x80, floor = 0.

Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..0x01BF  program (music player + BFS; the walls are copied row by row, the TICK
                  polled between rows and between cells: the music is never late)
  0x01C0..0x01E5  ROWOFS  19 little-endian words (y * 22)
  0x0200..0x03A1  WALLS   the maze (0x80 / 0)
  0x0400, 0x0600, 0x0800  DIR buffers 0, 1, 2 (418 bytes each; triple buffer)
  0x0A00..0x0D03  QUEUE   BFS queue of 16-bit cell addresses (+ a sentinel: high byte 0)
  0x0D80..0x0DFF  stack   0x0E00.. music ring   0x0F00.. shared variables (below)
Triple buffer: READY = last finished buffer, ACK = the one the TLCS-900 uses this frame; the
Z80 always writes the third one. GOALS[i] = the (x, y) buffer i was computed for.
BFS order (the Python twin bfs() below and the C one in main.c do the same): FIFO; neighbours
of c in the order c-1 (gets 2 = go right), c+1 (1), c-22 (4 = go down), c+22 (3).
Writes src/image.h and build/generated.json.
"""
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402

MW, MH = 20, 17
W, H = MW + 2, MH + 2
NCELLS = W * H
ROWOFS_A, WALLS_A, QUEUE_A, IMAGE_END = 0x01C0, 0x0200, 0x0A00, 0x0A00
BUFS = (0x0400, 0x0600, 0x0800)
WALL = 0x80


def make_maze(seed=7):
    """Braided maze: DFS on the even lattice, then most dead ends opened (loops = real choices)."""
    rnd = random.Random(seed)
    g = [[1] * MW for _ in range(MH)]
    cells = [(x, y) for y in range(0, MH, 2) for x in range(0, MW - 1, 2)]
    start = cells[0]
    g[start[1]][start[0]] = 0
    stack, seen = [start], {start}
    while stack:
        x, y = stack[-1]
        nb = [(x + dx, y + dy, dx, dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
              if 0 <= x + dx < MW - 1 and 0 <= y + dy < MH and (x + dx, y + dy) not in seen]
        if not nb:
            stack.pop(); continue
        nx, ny, dx, dy = rnd.choice(nb)
        g[y + dy // 2][x + dx // 2] = 0; g[ny][nx] = 0
        seen.add((nx, ny)); stack.append((nx, ny))
    for y in range(MH):                                  # last column: a corridor every 4 rows
        g[y][MW - 1] = 0 if y % 4 == 0 or g[y][MW - 2] == 0 and y % 2 == 0 else 1
    for y in range(MH):
        g[y][MW - 1] = 0                                 # ...in fact a full corridor (loops)
    for _ in range(3):                                   # braid: open walls next to dead ends
        for y in range(0, MH, 2):
            for x in range(0, MW - 1, 2):
                walls = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                         if 0 <= x + dx < MW and 0 <= y + dy < MH and g[y + dy][x + dx] == 1]
                if len(walls) >= 3 and rnd.random() < 0.7:
                    wx, wy = rnd.choice(walls); g[wy][wx] = 0
    walls = bytearray([WALL] * NCELLS)
    for y in range(MH):
        for x in range(MW):
            if not g[y][x]:
                walls[(y + 1) * W + x + 1] = 0
    return walls


def bfs(walls, gx, gy):
    d = bytearray(walls)
    goal = (gy + 1) * W + gx + 1
    assert d[goal] == 0
    d[goal] = 5
    q, h = [goal], 0
    while h < len(q):
        c = q[h]; h += 1
        for n, code in ((c - 1, 2), (c + 1, 1), (c - W, 4), (c + W, 3)):
            if not d[n]:
                d[n] = code; q.append(n)
    return bytes(d)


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
ROWOFS equ {ROWOFS_A:#06x}
WALLS equ {WALLS_A:#06x}
QUEUE equ {QUEUE_A:#06x}
NCELLS equ {NCELLS}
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
    ld hl, WALLS
copy:
    ld bc, 22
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
{check(1, 'n1')}    ld bc, 0xffe9
    add hl, bc
{check(4, 'n2')}    ld bc, 44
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


def c_array(name, typ, data, per=24):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};'


def tile(rows):
    """8 strings of 8 chars '0'..'3' -> 8 words, leftmost pixel in the high bits."""
    out = []
    for r in rows:
        v = 0
        for ch in r:
            v = (v << 2) | int(ch)
        out.append(v)
    return out


TILES = {
    'FLOOR': ['00000000', '00000000', '00000000', '00011000', '00011000', '00000000', '00000000', '00000000'],
    'WALL': ['33333333', '32222223', '32222223', '32222223', '32222223', '32222223', '32222223', '33333333'],
    'PLAYER': ['00111100', '01111110', '11111111', '11111111', '11111111', '11111111', '01111110', '00111100'],
    'ENEMY': ['00111100', '01111110', '12211221', '13211321', '11111111', '11111111', '11111111', '10100101'],
}


def main():
    walls = make_maze()
    floor = [i for i in range(NCELLS) if walls[i] == 0]
    # connected?
    some = floor[0]
    m = bfs(walls, some % W - 1, some // W - 1)
    assert all(m[i] for i in floor), 'maze not connected'
    code, sym = assemble(Z80_SRC)
    assert len(code) <= ROWOFS_A, len(code)
    assert (ROWOFS_A & 0xFF) + 2 * H <= 0x100
    assert [WALLS_A + 22 * k for k in range(1, H + 1)].count(WALLS_A + NCELLS) == 1
    assert all((WALLS_A + 22 * k) & 0xFF != (WALLS_A + NCELLS) & 0xFF for k in range(1, H))
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    for y in range(H):
        image[ROWOFS_A + 2 * y:ROWOFS_A + 2 * y + 2] = (y * W).to_bytes(2, 'little')
    image[WALLS_A:WALLS_A + NCELLS] = walls
    for b in BUFS:
        image[b:b + NCELLS] = walls                     # no direction yet: enemies wait
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define MW {MW}', f'#define MH {MH}', f'#define MAPW {W}', f'#define NCELLS {NCELLS}',
           '#define FONT_BASE 128', '#define T_FLOOR 1', '#define T_WALL 2', '#define T_PLAYER 3', '#define T_ENEMY 4',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}',
           f'#define NFLOOR {len(floor)}']
    out.append(c_array('TILES', 'u16', sum((tile(TILES[k]) for k in ('FLOOR', 'WALL', 'PLAYER', 'ENEMY')), [])))
    far = [i for i in floor if (i // W - 1) + (i % W - 1) >= 8]
    spawn = [far[(k * len(far)) // 32] for k in range(32)]
    out.append(c_array('SPAWN', 'u16', spawn))
    out.append(c_array('WALLS', 'u8', list(walls)))
    out.append(c_array('ROWOFS', 'u16', [y * W for y in range(H)]))
    out.append(c_array('Z80_IMAGE', 'u8', list(image)))
    out.append(c_array('SONG', 'u8', list(song)))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(code), 'z80_image_bytes': len(image), 'bufs': BUFS, 'walls': walls.hex(),
         'nfloor': len(floor), 'w': W, 'h': H,
         'intro_frames': stream['intro_frames'], 'loop_frames': stream['loop_frames'],
         'song_sha': hashlib.sha256(song).hexdigest()}, indent=1), encoding='ascii')
    for y in range(H):
        print(''.join('#' if walls[y * W + x] else '.' for x in range(W)))
    print(f'Z80 code {len(code)} bytes, floor cells {len(floor)}, song {len(song)} bytes')


if __name__ == '__main__':
    main()
