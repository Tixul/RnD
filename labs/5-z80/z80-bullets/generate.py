"""Z80_BALLES - R&D 20/12/2026. The Z80 as a PHYSICS coprocessor for a
shmup: it moves 63 bullets (8.8 fixed point), kills those that leave the screen, spawns 2 per
frame from an emitter turning in a spiral, tests every bullet against the player (hit counter),
and writes the SPRITE TABLE itself (4 bytes per sprite, the TLCS-900's OAM format) into its own
RAM. The TLCS-900 only copies 252 bytes (ldirw) into 0x8804 in VBlank. Music on the same Z80.

Z80 memory (TLCS-900 sees it at 0x7000 + address):
  0x0000..0x02FF  program (music player + physics)
  0x0300..0x03FF  TABLE   64 angles x (vx, vy) signed 16-bit, 8.8 (speed SPEED / 256 px)
  0x0400..0x05F7  STATE   63 bullets x (x, y, vx, vy) 16-bit each; dead = high byte of y 0xFF
  0x0600, 0x0700  BUF0, BUF1: 63 OAM entries (tile, attribute, x, y) - double buffer
  0x0E00 music ring, 0x0F00 shared variables (see Z80_SRC)
One step per frame (TICK): 1) every live bullet moves; out (x >= 160 or y >= 152) = dead;
2) up to 2 dead slots (lowest index first) respawn at (80, 72) with TABLE[ANG], ANG += ANGSTEP.
OAM of a dead bullet = (x 0, y 0xC0): hidden. The Python twin step() below does the same.
Writes src/image.h and build/generated.json.
"""
import hashlib
import json
import math
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402

CH = runpy.run_path(str(HERE.parents[1] / '5-z80/z80-pathfinding/generate.py'))      # its music player
NB, SPEED, ANGSTEP, SPAWN = 63, 384, 5, 2
TABLE_A, STATE_A, BUFS, IMAGE_END = 0x0300, 0x0400, (0x0600, 0x0700), 0x0800
T_BULLET, T_PLAYER = 1, 2
ATTR = 0x18                       # in front of both planes


def table():
    out = []
    for a in range(64):
        out.append((round(math.cos(2 * math.pi * a / 64) * SPEED) & 0xFFFF,
                    round(math.sin(2 * math.pi * a / 64) * SPEED) & 0xFFFF))
    return out


TAB = table()


def new_state():
    return dict(s=[[0, 0xFF00, 0, 0] for _ in range(NB)], ang=0, step=0)


def step(st):
    """One frame of physics; returns the 63 OAM (x, y) pairs after it."""
    oam = []
    for b in st['s']:
        if b[1] >> 8 == 0xFF:
            oam.append((0, 0xC0)); continue
        x, y = (b[0] + b[2]) & 0xFFFF, (b[1] + b[3]) & 0xFFFF
        if x >> 8 >= 160 or y >> 8 >= 152:
            b[1] = (b[1] & 0xFF) | 0xFF00
            oam.append((0, 0xC0)); continue
        b[0], b[1] = x, y
        oam.append((x >> 8, y >> 8))
    n = 0
    for i, b in enumerate(st['s']):
        if n == SPAWN:
            break
        if b[1] >> 8 == 0xFF:
            b[0], b[1] = 80 << 8, 72 << 8
            b[2], b[3] = TAB[st['ang']]
            st['ang'] = (st['ang'] + ANGSTEP) & 63
            oam[i] = (80, 72); n += 1
    st['step'] += 1
    return oam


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
HITS equ 0x0f0a
LATE equ 0x0f0c
LASTT equ 0x0f0d
BACKI equ 0x0f0e
SKIP equ 0x0f0f
ANG equ 0x0f10
RUN equ 0x0f11
STEP equ 0x0f12
BACKP equ 0x0f14
STEPB equ 0x0f20
TABLE equ {TABLE_A:#06x}
STATE equ {STATE_A:#06x}
BUF0 equ {BUFS[0]:#06x}
BUF1 equ {BUFS[1]:#06x}
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld (LASTT), a
loop:
    ld bc, 0
waitt:
    inc bc
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr z, waitt
    ld (IDLE), bc
    ld b, a
    sub (hl)
    ld (hl), b
    cp 1
    jr z, ontime
    ld hl, LATE
    inc (hl)
ontime:
    call music
    ld a, (ENABLE)
    or a
    jr nz, enabled
    xor a
    ld (RUN), a
    jr loop
enabled:
    ld a, (RUN)
    or a
    call z, reset
    ld a, 1
    ld (RUN), a
    call physics
    jr loop

reset:
    ld hl, STATE + 3
    ld b, {NB}
    ld de, 8
rst1:
    ld (hl), 0xff
    add hl, de
    djnz rst1
    xor a
    ld (ANG), a
    ld hl, 0
    ld (STEP), hl
    ret

physics:
    ld a, (READY)
    xor 1
    ld (BACKI), a
    ld iy, BUF0 + 2
    or a
    jr z, ph0
    ld iy, BUF1 + 2
ph0:
    ld (BACKP), iy
    ld hl, STATE
    ld b, {NB}
upd:
    push bc
    push hl
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld c, (hl)
    inc hl
    ld b, (hl)
    inc hl
    ld a, b
    inc a
    jr z, hide
    ld a, (hl)
    inc hl
    add a, e
    ld e, a
    ld a, (hl)
    inc hl
    adc a, d
    ld d, a
    ld a, (hl)
    inc hl
    add a, c
    ld c, a
    ld a, (hl)
    adc a, b
    ld b, a
    pop hl
    push hl
    ld a, d
    cp 160
    jr nc, kill
    ld a, b
    cp 152
    jr nc, kill
    ld (hl), e
    inc hl
    ld (hl), d
    inc hl
    ld (hl), c
    inc hl
    ld (hl), b
    ld (iy+0), d
    ld (iy+1), b
    ld a, (PX)
    sub d
    jr nc, hx
    neg
hx:
    cp 6
    jr nc, nexb
    ld a, (PY)
    sub b
    jr nc, hy
    neg
hy:
    cp 6
    jr nc, nexb
    ld hl, HITS
    inc (hl)
    jr nexb
kill:
    inc hl
    inc hl
    inc hl
    ld (hl), 0xff
hide:
    ld (iy+0), 0
    ld (iy+1), 0xc0
nexb:
    pop hl
    ld bc, 8
    add hl, bc
    ld bc, 4
    add iy, bc
    pop bc
    djnz upd
; spawn up to {SPAWN} dead slots, lowest index first
    ld iy, (BACKP)
    ld hl, STATE + 3
    ld b, {NB}
    ld c, {SPAWN}
spl:
    ld a, (hl)
    inc a
    jr nz, spn
    dec hl
    dec hl
    dec hl
    ld (hl), 0
    inc hl
    ld (hl), 80
    inc hl
    ld (hl), 0
    inc hl
    ld (hl), 72
    inc hl
    push hl
    ex de, hl
    ld a, (ANG)
    add a, a
    add a, a
    ld l, a
    ld h, {TABLE_A >> 8}
    ld a, (hl)
    ld (de), a
    inc hl
    inc de
    ld a, (hl)
    ld (de), a
    inc hl
    inc de
    ld a, (hl)
    ld (de), a
    inc hl
    inc de
    ld a, (hl)
    ld (de), a
    pop hl
    dec hl
    ld (iy+0), 80
    ld (iy+1), 72
    ld a, (ANG)
    add a, {ANGSTEP}
    and 63
    ld (ANG), a
    dec c
    jr z, spd
spn:
    ld de, 8
    add hl, de
    ld de, 4
    add iy, de
    djnz spl
spd:
    ld hl, (STEP)
    inc hl
    ld (STEP), hl
    ld a, (BACKI)
    add a, a
    ld e, a
    ld d, 0
    ex de, hl
    ld bc, STEPB
    add hl, bc
    ld (hl), e
    inc hl
    ld (hl), d
    ld a, (BACKI)
    ld (READY), a
    ret
{CH['MUSIC_SRC']}
"""


def c_array(name, typ, data, per=24):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};'


def tile(rows):
    out = []
    for r in rows:
        v = 0
        for ch in r:
            v = (v << 2) | int(ch)
        out.append(v)
    return out


BULLET = ['00000000', '00122100', '01233210', '02333320', '02333320', '01233210', '00122100', '00000000']
PLAYER = ['00011000', '00011000', '00122100', '01222210', '12233221', '12233221', '11211211', '10000001']


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= TABLE_A, len(code)
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    for a, (vx, vy) in enumerate(TAB):
        image[TABLE_A + 4 * a:TABLE_A + 4 * a + 4] = vx.to_bytes(2, 'little') + vy.to_bytes(2, 'little')
    for k in range(NB):
        image[STATE_A + 8 * k + 3] = 0xFF
        for b in BUFS:
            image[b + 4 * k:b + 4 * k + 4] = bytes([T_BULLET, ATTR, 0, 0xC0])
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    # the player's path: a Lissajous curve, 256 frames
    pxs = [round(80 + 62 * math.sin(2 * math.pi * f / 256 * 3)) for f in range(256)]
    pys = [round(76 + 56 * math.sin(2 * math.pi * f / 256 * 2 + 0.7)) for f in range(256)]
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define NB {NB}', f'#define SPEED {SPEED}', f'#define ANGSTEP {ANGSTEP}', f'#define SPAWN {SPAWN}',
           '#define FONT_BASE 128', f'#define T_BULLET {T_BULLET}', f'#define T_PLAYER {T_PLAYER}', f'#define ATTR {ATTR:#04x}',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}']
    out.append(c_array('TILES', 'u16', tile(BULLET) + tile(PLAYER)))
    out.append(c_array('TABVX', 'u16', [v[0] for v in TAB]))
    out.append(c_array('TABVY', 'u16', [v[1] for v in TAB]))
    out.append(c_array('PXT', 'u8', pxs))
    out.append(c_array('PYT', 'u8', pys))
    out.append(c_array('Z80_IMAGE', 'u8', list(image)))
    out.append(c_array('SONG', 'u8', list(song)))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    (HERE / 'build/generated.json').write_text(json.dumps(
        {'z80_code_bytes': len(code), 'bufs': BUFS,
         'intro_frames': stream['intro_frames'], 'loop_frames': stream['loop_frames'],
         'song_sha': hashlib.sha256(song).hexdigest()}, indent=1), encoding='ascii')
    print(f'Z80 code {len(code)} bytes; song {len(song)} bytes')


if __name__ == '__main__':
    main()
