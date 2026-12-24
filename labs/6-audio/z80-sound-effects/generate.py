"""z80-sound-effects. Sound effects OVER the music, both on the Z80 (ultralight player
of z80_ultraleger, extended). The TLCS-900 only posts a request byte.

PSG (T6W28): two ports, 0x4001 = left, 0x4000 = right; bytes: latch 1 cc t dddd (register
r = cc * 2 + t: tone / noise control when t = 0, volume when t = 1), data 0 0 dddddd (high bits
of the last latched register's value).
Masking: the music stream is parsed byte by byte; per port the Z80 keeps the LAST byte the music
latched into each of the 8 registers (LATCH) and the data byte that followed (DATA): the music's
state is always known. A channel owned by a sound effect (bit c of OWN) is not written to the PSG
(only to the shadow). When the effect ends, the channel is handed back: its tone latch + data and
its volume latch are written again from the shadow, on both ports.
Two slots: slot 0 (tone channel 2), slot 1 (noise channel 3), so a jump and an explosion can play
together. Effects in Z80 RAM: [frames] then per frame segments (count | 0x40 = right port) and 0.
Requests: REQ0 / REQ1 = effect id + 1, written by the TLCS-900 BEFORE TICK in its VBlank.

Z80 memory: 0x0000 code, 0x0400.. effects, stack below 0x0E00, 0x0E00 music ring, 0x0F00 variables:
  0x0F00 WR 0x0F01 RD 0x0F02 TICK 0x0F03 UND 0x0F04 IDLE (2) 0x0F0A SKIP 0x0F0F LATE
  0x0F10 REQ0 0x0F11 REQ1 0x0F12 OWN 0x0F18 slot 0 (PTR 2, FRAMES, MASK, ID) 0x0F20 slot 1
  0x0F40 LATCH left (8) 0x0F48 DATA left (8) 0x0F50 LATCH right 0x0F58 DATA right
  0x0F60 LAST left 0x0F70 LAST right (last latched register) 0x0F68 BITS 1 2 4 8
"""
import json
import math
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
SFX_A = 0x0400
SFX_END = 0x0D00
LEFT, RIGHT = 0x4001, 0x4000
CLOCK = 96000.0                  # tone frequency = 96000 / N (3.072 MHz / 32)


# ------------------------------------------------------------------ effects
def tone(ch, hz):
    n = max(1, min(1023, int(round(CLOCK / hz))))
    return [0x80 | (ch << 5) | (n & 15), (n >> 4) & 63]


def vol(ch, v):
    return [0x90 | (ch << 5) | max(0, min(15, int(round(v))))]


def both(b):
    return [(LEFT, x) for x in b] + [(RIGHT, x) for x in b]


def fx_jump():
    out = []
    for k in range(12):
        hz = 300 * (3.0 ** (k / 11))
        out.append(both(tone(2, hz) + vol(2, 2 + k * 0.9)))
    return out


def fx_coin(pan=None):
    out = []
    for k in range(18):
        hz = 988 if k < 4 else 1319
        v = 2 if k < 4 else 2 + (k - 4) * 0.9
        f = [(LEFT, x) for x in tone(2, hz)] + [(RIGHT, x) for x in tone(2, hz)]
        f += [(LEFT, x) for x in vol(2, 15 if pan == 'D' else v)]
        f += [(RIGHT, x) for x in vol(2, 15 if pan == 'G' else v)]
        out.append(f)
    return out


def fx_laser():
    out = []
    for k in range(14):
        hz = 1800 * (250 / 1800) ** (k / 13)
        out.append(both(tone(2, hz) + vol(2, 1 + k * 0.8)))
    return out


def fx_boom():
    out = []
    for k in range(36):
        rate = 0 if k < 6 else (1 if k < 16 else 2)
        ctl = [0xE0 | 4 | rate] if k in (0, 6, 16) else []
        out.append(both(ctl + vol(3, k * 15 / 35)))
    return out


def fx_shot():
    return [both(([0xE0 | 4 | 0] if k == 0 else []) + vol(3, 2 + k * 2)) for k in range(7)]


SFX = [('SAUT', 0, fx_jump()), ('PIECE', 0, fx_coin()), ('LASER', 0, fx_laser()),
       ('EXPLOSION', 1, fx_boom()), ('TIR', 1, fx_shot()),
       ('PIECE G', 0, fx_coin('G')), ('PIECE D', 0, fx_coin('D'))]
MASK = {0: 4, 1: 8}               # slot -> channel bit


def encode(frames):
    """[frames] + per frame: segments (count | 0x40 right) bytes..., 0."""
    out = [len(frames)]
    for f in frames:
        k = 0
        while k < len(f):
            port = f[k][0]
            j = k
            while j < len(f) and f[j][0] == port and j - k < 63:
                j += 1
            out.append((j - k) | (0x40 if port == RIGHT else 0))
            out += [b for _p, b in f[k:j]]
            k = j
        out.append(0)
    return out


# ------------------------------------------------------------------ Z80 program
Z80_SRC = """
STACK_TOP equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
SKIP equ 0x0f0a
LATE equ 0x0f0f
REQ0 equ 0x0f10
REQ1 equ 0x0f11
OWN equ 0x0f12
SLOT0 equ 0x0f18
SLOT1 equ 0x0f20
LATCH0 equ 0x0f40
LATCH1 equ 0x0f50
BITS equ 0x0f68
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
    call sfx
    pop de
    ld a, (TICK)
    cp e
    jr z, ontime
    ld hl, LATE
    inc (hl)
ontime:
    ld ix, 0
    jr wait

; ---- ultralight music, every byte through mput (shadow + mask) ----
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
    ld ix, LATCH0
    ld de, 0x4001
    call mput
    dec c
    jr nz, left
    jr seg
right:
    call getb
    ld ix, LATCH1
    ld de, 0x4000
    call mput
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

; mput: A = music byte, IX = LATCH table of the port (DATA = +8, LAST = +32), DE = port.
; Keeps the shadow, writes the PSG unless the channel is owned by an effect. Keeps HL, BC.
mput:
    push hl
    push bc
    ld b, a
    bit 7, a
    jr z, mpdata
    rrca
    rrca
    rrca
    rrca
    and 7
    ld (ix+32), a
    ld c, a
    push ix
    pop hl
    add a, l
    ld l, a
    ld (hl), b
    jr mpown
mpdata:
    ld c, (ix+32)
    push ix
    pop hl
    ld a, c
    add a, l
    add a, 8
    ld l, a
    ld (hl), b
mpown:
    ld a, c
    srl a
    add a, 0x68
    ld l, a
    ld h, 0x0f
    ld a, (OWN)
    and (hl)
    jr nz, mpskip
    ld a, b
    ld (de), a
mpskip:
    pop bc
    pop hl
    ret

; ---- sound effects ----
sfx:
    ld a, (REQ0)
    or a
    jr z, nreq0
    ld iy, SLOT0
    call start
    xor a
    ld (REQ0), a
nreq0:
    ld a, (REQ1)
    or a
    jr z, nreq1
    ld iy, SLOT1
    call start
    xor a
    ld (REQ1), a
nreq1:
    ld iy, SLOT0
    call play
    ld iy, SLOT1
    jp play

; start: A = id + 1, IY = slot. A slot still playing hands its channels back first.
start:
    push af
    ld a, (iy+2)
    or a
    jr z, stfree
    ld a, (iy+3)
    call release
stfree:
    pop af
    ld (iy+4), a
    dec a
    add a, a
    add a, a
    ld e, a
    ld d, 0
    ld hl, SFXTAB
    add hl, de
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld a, (hl)
    ld (iy+3), a
    ld b, a
    ld a, (de)
    ld (iy+2), a
    inc de
    ld (iy+0), e
    ld (iy+1), d
    ld a, (OWN)
    or b
    ld (OWN), a
    ret

; play: one frame of the slot's effect; at its end, hand the channels back.
play:
    ld a, (iy+2)
    or a
    ret z
    ld l, (iy+0)
    ld h, (iy+1)
pseg:
    ld a, (hl)
    inc hl
    or a
    jr z, pend
    ld b, a
    and 0x3f
    ld c, a
    ld de, 0x4001
    bit 6, b
    jr z, ploop
    ld de, 0x4000
ploop:
    ld a, (hl)
    inc hl
    ld (de), a
    dec c
    jr nz, ploop
    jr pseg
pend:
    ld (iy+0), l
    ld (iy+1), h
    dec (iy+2)
    ret nz
    ld (iy+4), 0
    ld a, (iy+3)
    jp release

; release: A = channel mask. OWN loses them; each channel gets the music's tone (latch + data,
; not for the noise channel) and volume again, on both ports.
release:
    ld b, a
    cpl
    ld c, a
    ld a, (OWN)
    and c
    ld (OWN), a
    ld c, 0
relch:
    srl b
    jr nc, relnext
    push bc
    ld ix, LATCH0
    ld de, 0x4001
    call restore
    ld ix, LATCH1
    ld de, 0x4000
    call restore
    pop bc
relnext:
    inc c
    ld a, c
    cp 4
    jr nz, relch
    ret
; restore: C = channel, IX = LATCH table, DE = port
restore:
    push ix
    pop hl
    ld a, c
    add a, a
    add a, l
    ld l, a
    ld a, (hl)
    or a
    jr z, rsvol
    ld (de), a
    ld a, c
    cp 3
    jr z, rsvol
    ld a, l
    add a, 8
    ld l, a
    ld a, (hl)
    ld (de), a
    ld a, l
    sub 8
    ld l, a
rsvol:
    inc l
    ld a, (hl)
    ld (de), a
    ret

SFXTAB:
{TAB}
"""


def build():
    data = bytearray()
    tab = []
    for name, slot, frames in SFX:
        enc = encode(frames)
        tab.append((SFX_A + len(data), MASK[slot]))
        data += bytes(enc)
    assert SFX_A + len(data) <= SFX_END, len(data)
    src = Z80_SRC.replace('{TAB}', '\n'.join(f'    dw 0x{a:04x}\n    db {m}, 0' for a, m in tab))
    code, sym = assemble(src)
    assert len(code) <= SFX_A, len(code)
    image = bytearray(0x0F80)
    image[:len(code)] = code
    image[SFX_A:SFX_A + len(data)] = data
    for p in (0x0F40, 0x0F50):                  # volume shadows start silent
        for c in range(4):
            image[p + 2 * c + 1] = 0x90 | (c << 5) | 15
    image[0x0F68:0x0F6C] = bytes([1, 2, 4, 8])
    return dict(code=code, image=image, data=data, tab=tab)


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    b = build()
    ul = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(ul['intro']), bytes.fromhex(ul['loop'])
    song = intro + loop
    out = ['/* Generated by generate.py - do not edit. */',
           f'#define Z80_IMAGE_LEN {len(b["image"])}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}',
           f'#define NSFX {len(SFX)}',
           c_array('Z80_IMAGE', 'u8', list(b['image']), 24), c_array('SONG', 'u8', list(song), 24),
           c_array('SFX_SLOT', 'u8', [s[1] for s in SFX])]
    out.append('static const char __far *const SFX_NAME[%d] = {%s};' % (len(SFX), ','.join(f'"{(s[0] + "         ")[:9]}"' for s in SFX)))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    print(f'Z80 code {len(b["code"])} bytes, effects {len(b["data"])} bytes, image {len(b["image"])}')


if __name__ == '__main__':
    main()
