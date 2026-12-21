"""VOXEL_MIX - what the other labs bring to the voxel engine. Writes src/mix.h and build/pcm.bin.
1. The Z80 (../../5-z80/z80-bullets): besides the music it moves 30 PARTICLES (8 specks of dust, 22 bits of
   explosions) in 8.8 fixed point, 60 times a second, and writes their sprite entries itself.
2. The DAC (../../6-audio/dac-stream, ../../6-audio/pcm-mixer): sampled STEREO effects at 8 kHz, read in the cartridge by
   micro-DMA channel 2 on Timer2: no instruction per sample. One word = both converters
   (low byte 0xA2, high byte 0xA3 ; official doc: 0xA3 = LEFT).
Z80 RAM (the TLCS-900 sees it at 0x7000 +): 0x000 program, 0x700 table (64 cos, sin, 1 px = 256),
0x400 state (30 x 16: x, y, vx, vy, life), 0x600 / 0x680 sprite buffers, 0x800 / 0x840 the land in front of the explosion (40 screen lines,
one per 4 px, written by the TLCS-900): sparks below it are not shown, 0xE00 music ring, 0xF00.."""
import math, random, runpy, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'common'))
NP, SPECKS, GRAV, YMAX, BIG = 30, 8, 20, 118, 22
FRONT = 0x18
TAB = [(round(256 * math.cos(2 * math.pi * a / 64)), round(256 * math.sin(2 * math.pi * a / 64))) for a in range(64)]
s16 = lambda v: (v + 32768 & 65535) - 32768


def rnd(r):
    return (r >> 1) ^ (0xB400 if r & 1 else 0)


def step(st, r, par, last, dot, shot, land=None):
    """Twin of the Z80: st = 30 lists (x, y, vx, vy, life), par = latched (pan, fast, hide, cx, cy, ck, cmd)."""
    pan, fast, hide, cx, cy, ck, cmd = par[:7]; pan = ((pan + 128 & 255) - 128) * 8; st = [list(p) for p in st]
    if cmd != last and ck:
        for p in st[SPECKS:]:
            if p[4]: continue
            r = rnd(r); c, s = TAB[r & 63]; f = (lambda t: t + (t >> 1)) if r & 64 else (lambda t: t >> 1)
            p[:] = [cx << 8, cy << 8, f(c) & 65535, f(s) - 64 & 65535, 12 + (r >> 8 & 15)]; ck -= 1
            if not ck: break
    for _ in range(2 if fast else 1):
        for p in st[:SPECKS]:
            if p[4] == 0:
                r = rnd(r); c, s = TAB[r & 63]
                p[:] = [(80 << 8) + c * 8 & 65535, (66 << 8) + s * 8 & 65535, c >> 1 & 65535, s >> 1 & 65535, 64 + (r >> 8 & 63)]
            p[4] -= 1; p[0] = p[0] + s16(p[2]) + pan & 65535; p[1] = p[1] + s16(p[3]) & 65535
            for k in (2, 3): p[k] = p[k] + (s16(p[k]) >> 5) & 65535
            if p[0] >> 8 >= 160 or p[1] >> 8 >= YMAX: p[4] = 0
    for p in st[SPECKS:]:
        if p[4] == 0: continue
        p[4] -= 1; p[0] = p[0] + s16(p[2]) + pan & 65535; p[1] = p[1] + s16(p[3]) & 65535; p[3] = p[3] + GRAV & 65535
        if p[0] >> 8 >= 160 or p[1] >> 8 >= YMAX: p[4] = 0
    oam = b''
    for i, p in enumerate(st):
        on = p[4] and not hide and (i >= SPECKS or fast or not i & 1)
        if on and i >= SPECKS and land and p[1] >> 8 >= land[p[0] >> 10]: on = False
        t = (shot if i >= SPECKS and p[4] >= BIG else dot) if on else 0
        oam += bytes((t, FRONT if on else 0, p[0] >> 8, p[1] >> 8))
    return st, r, oam


def source(dot, shot):
    music = runpy.run_path(str(HERE.parents[1] / '5-z80/z80-pathfinding/generate.py'))['MUSIC_SRC']
    add = lambda d, v, extra='': f"""
    ld l, (ix+{d})
    ld h, (ix+{d + 1})
    ld e, (ix+{v})
    ld d, (ix+{v + 1})
    add hl, de{extra}
    ld (ix+{d}), l
    ld (ix+{d + 1}), h"""
    move = add(0, 4, '\n    ld de, (PANW)\n    add hl, de') + """
    ld a, h
    cp 160
    jr c, NAME1
    ld (ix+8), 0
NAME1:""" + add(2, 6) + f"""
    ld a, h
    cp {YMAX}
    jr c, NAME2
    ld (ix+8), 0
NAME2:"""
    grow = lambda v: f"""
    ld l, (ix+{v})
    ld h, (ix+{v + 1})
    ld e, l
    ld d, h""" + '\n    sra d\n    rr e' * 5 + f"""
    add hl, de
    ld (ix+{v}), l
    ld (ix+{v + 1}), h"""
    return f"""
SKIP equ 0x0f0f
UND equ 0x0f03
IDLE equ 0x0f04
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
LASTT equ 0x0f0d
LATE equ 0x0f0c
PARAM equ 0x0f20
READY equ 0x0f28
STEP equ 0x0f2a
RND equ 0x0f2c
LASTC equ 0x0f2e
LATCH equ 0x0f30
PANW equ 0x0f38
PREVC equ 0x0f3a
CNT equ 0x0f3b
    org 0
    di
    ld sp, 0x0e00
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
    ld hl, PARAM
    ld de, LATCH
    ld bc, 8
    ldir
    ld a, (LATCH)
    ld l, a
    add a, a
    sbc a, a
    ld h, a
    add hl, hl
    add hl, hl
    add hl, hl
    ld (PANW), hl
    ld a, (LASTC)
    ld (PREVC), a
    ld b, a
    ld a, (LATCH + 6)
    cp b
    jr z, nob
    ld (LASTC), a
    ld a, (LATCH + 5)
    or a
    call nz, burst
nob:
    call specks
    ld a, (LATCH + 1)
    or a
    call nz, specks
    call bits
    call sprites
    jr loop

random:
    ld hl, (RND)
    srl h
    rr l
    jr nc, rnd1
    ld a, h
    xor 0xb4
    ld h, a
rnd1:
    ld (RND), hl
    ret

angle:
    ld a, l
    and 63
    add a, a
    add a, a
    ld e, a
    ld d, 7
    ret

burst:
    ld (CNT), a
    ld ix, {0x400 + 16 * SPECKS:#06x}
    ld b, {NP - SPECKS}
bu1:
    ld a, (ix+8)
    or a
    jr nz, bun
    call random
    ld a, h
    and 15
    add a, 12
    ld (ix+8), a
    ld (ix+0), 0
    ld (ix+2), 0
    ld a, (LATCH + 3)
    ld (ix+1), a
    ld a, (LATCH + 4)
    ld (ix+3), a
    ld c, l
    call angle
    call speed
    ld (ix+4), l
    ld (ix+5), h
    call speed
    push bc
    ld bc, 0xffc0
    add hl, bc
    pop bc
    ld (ix+6), l
    ld (ix+7), h
    ld a, (CNT)
    dec a
    ld (CNT), a
    ret z
bun:
    ld de, 16
    add ix, de
    djnz bu1
    ret
speed:
    ld a, (de)
    ld l, a
    inc de
    ld a, (de)
    ld h, a
    inc de
    push de
    ld e, l
    ld d, h
    sra h
    rr l
    bit 6, c
    jr z, spe1
    add hl, de
spe1:
    pop de
    ret

specks:
    ld ix, 0x0400
    ld b, {SPECKS}
sk1:
    ld a, (ix+8)
    or a
    jr nz, sk2
    call random
    ld a, h
    and 63
    add a, 64
    ld (ix+8), a
    call angle
    ld a, 80
    call origin
    ld (ix+0), l
    ld (ix+1), h
    ld (ix+4), c
    ld (ix+5), a
    ld a, 66
    call origin
    ld (ix+2), l
    ld (ix+3), h
    ld (ix+6), c
    ld (ix+7), a
sk2:
    dec (ix+8){move.replace('NAME', 'ska')}{grow(4)}{grow(6)}
    ld de, 16
    add ix, de
    dec b
    jp nz, sk1
    ret
; A = centre, DE -> cosine: HL = centre + 8 cosines, A:C = half the cosine
origin:
    ld c, a
    ld a, (de)
    ld l, a
    inc de
    ld a, (de)
    ld h, a
    inc de
    push de
    ld e, l
    ld d, h
    add hl, hl
    add hl, hl
    add hl, hl
    ld a, h
    add a, c
    ld h, a
    sra d
    rr e
    ld c, e
    ld a, d
    pop de
    ret

bits:
    ld ix, {0x400 + 16 * SPECKS:#06x}
    ld b, {NP - SPECKS}
bi1:
    ld a, (ix+8)
    or a
    jp z, bin
    dec (ix+8){move.replace('NAME', 'bia')}
    ld l, (ix+6)
    ld h, (ix+7)
    ld de, {GRAV}
    add hl, de
    ld (ix+6), l
    ld (ix+7), h
bin:
    ld de, 16
    add ix, de
    dec b
    jp nz, bi1
    ret

sprites:
    ld a, (READY)
    xor 1
    ld c, a
    ld hl, 0x0600
    jr z, sp0
    ld l, 0x80
sp0:
    ld ix, 0x0400
    ld b, 0
sp1:
    ld a, (ix+8)
    or a
    jr z, spoff
    ld a, (LATCH + 2)
    or a
    jr nz, spoff
    ld a, b
    cp {SPECKS}
    jr c, spk
    ld a, (LATCH + 7)
    or a
    jr z, spv
    dec a
    rrca
    rrca
    ld e, a
    ld a, (ix+1)
    srl a
    srl a
    add a, e
    ld e, a
    ld d, 8
    ld a, (de)
    ld e, a
    ld a, (ix+3)
    cp e
    jr nc, spoff
spv:
    ld a, (ix+8)
    cp {BIG}
    ld a, {dot}
    jr c, spon
    ld a, {shot}
    jr spon
spk:
    rrca
    jr nc, spd
    ld a, (LATCH + 1)
    or a
    jr z, spoff
spd:
    ld a, {dot}
spon:
    ld (hl), a
    inc hl
    ld (hl), {FRONT}
    jr spxy
spoff:
    ld (hl), 0
    inc hl
    ld (hl), 0
spxy:
    inc hl
    ld a, (ix+1)
    ld (hl), a
    inc hl
    ld a, (ix+3)
    ld (hl), a
    inc hl
    ld de, 16
    add ix, de
    inc b
    ld a, b
    cp {NP}
    jr nz, sp1
    ld a, c
    ld (READY), a
    ld hl, (STEP)
    inc hl
    ld (STEP), hl
    ret
{music}
"""


def program(dot, shot):
    from z80asm import assemble
    code, _ = assemble(source(dot, shot)); assert len(code) <= 0x400, len(code)
    img = bytearray(0x800); img[:len(code)] = bytes(code)
    for k, (c, n) in enumerate(TAB): img[0x700 + 4 * k:0x704 + 4 * k] = struct.pack('<hh', c, n)
    return bytes(img), len(code)


# --- the sampled effects ---------------------------------------------------------------------------
RATE, AMP = 8000, 104


def effects():
    R = random.Random(5); out = []; T = lambda s: int(s * RATE)
    def add(name, v, l=1, r=1):
        n = len(v); f = [min(1, (n - i) / 200) for i in range(n)]
        q = [(max(-AMP, min(AMP, round(AMP * x * l * g))), max(-AMP, min(AMP, round(AMP * x * r * g)))) for x, g in zip(v, f)]
        out.append((name, [(b + 128) | (a + 128) << 8 for a, b in q] + [0x8080]))
    n = T(.17); ph = 0; v = []
    for i in range(n): ph += 2400 * (260 / 2400) ** (i / n) / RATE; v.append(.62 * (1 if ph % 1 < .4 else -1) * (1 - i / n) ** .7)
    add('TIR', v)
    n = T(.95); lp = l2 = ph = 0; v = []
    for i in range(n):                                   # a crack, a rumble that darkens, a deep thump
        t = i / RATE; x = R.uniform(-1, 1); k = .55 * math.exp(-4 * t) + .06; lp += k * (x - lp); l2 += .5 * (lp - l2); ph += (38 + 95 * math.exp(-9 * t)) / RATE
        v.append(math.tanh(2.6 * l2 / (.35 + k) * math.exp(-3.1 * t) + 1.1 * math.sin(2 * math.pi * ph) * math.exp(-4.5 * t) + .5 * x * math.exp(-45 * t)))
    add('BOUM_C', v); add('BOUM_G', v, 1, .28); add('BOUM_D', v, .28, 1)
    n = T(.45); lp = 0; v = []
    for i in range(n):                                   # hull hit: noise + inharmonic metal
        t = i / RATE; lp += .4 * (R.uniform(-1, 1) - lp)
        v.append(math.tanh(1.6 * lp * math.exp(-9 * t) + .5 * sum(math.sin(2 * math.pi * f * t) for f in (211, 337, 523, 811)) * math.exp(-7 * t)))
    add('TOUCHE', v)
    v = []
    for i in range(T(.5)):                               # capsule: three rising bells
        t = i / RATE; v.append(.42 * sum(math.sin(2 * math.pi * f * (t - a)) * math.exp(-8 * (t - a)) for f, a in ((784, 0), (1047, .09), (1568, .18)) if t >= a))
    add('CAPSULE', v)
    v = []; ph = 0
    for i in range(T(1.1)):                              # the boss is coming: a siren, three calls
        t = i / RATE; q = t % .36; ph += (520 + 900 * q) / RATE; v.append(.6 * (1 if ph % 1 < .5 else -1) * (1 if q < .29 else 0) * (1 - .4 * q))
    add('ALERTE', v)
    v = []
    for i in range(T(.22)):                              # a hit on its armour
        t = i / RATE; v.append(math.tanh(.9 * sum(math.sin(2 * math.pi * f * t) for f in (430, 689, 1130)) * math.exp(-16 * t) + .6 * R.uniform(-1, 1) * math.exp(-40 * t)))
    add('COUP', v)
    n = T(1.2); ph = lp = 0; v = []
    for i in range(n):                                   # lost: the engine dies
        t = i / n; ph += 420 * (45 / 420) ** t * (1 + .06 * math.sin(i / 90)) / RATE; lp += .2 * (R.uniform(-1, 1) - lp)
        v.append(math.tanh((.8 * (2 * (ph % 1) - 1) + 1.2 * lp) * (1 - t) ** .6))
    add('PERDU', v)
    n = T(.8); lp = 0; v = []
    for i in range(n):                                   # another world: a breath that opens and closes
        t = i / n; k = .04 + .4 * math.sin(math.pi * t) ** 2; lp += k * (R.uniform(-1, 1) - lp); v.append(1.5 * lp * math.sin(math.pi * t))
    add('MONDE', v)
    return out


if __name__ == '__main__':
    import re
    h = (HERE / 'src/data.h').read_text(); g = lambda n: int(re.search(rf'{n}_BASE (\d+)', h).group(1))
    img, used = program(g('DOT'), g('SHOT')); snd = effects()
    arr = lambda t, n, v: f'static const {t} __far {n}[] = {{\n' + ',\n'.join(','.join(map(str, v[i:i + 24])) for i in range(0, len(v), 24)) + '\n};\n'
    s = '/* GENERATED by mix.py */\n' + arr('u8', 'Z80_MIX', list(img)); at = 0; pos = []; lens = []; blob = b''
    for i, (n, w) in enumerate(snd): s += f'#define PCM_{n} {i}\n'; pos.append(at); lens.append(len(w)); at += len(w); blob += struct.pack(f'<{len(w)}H', *w)
    assert at < 65536
    s += '#define PCM 0x300000UL\n' + arr('u16', 'PCM_AT', pos) + arr('u16', 'PCM_LEN', lens)
    (HERE / 'src/mix.h').write_text(s); (HERE / 'build/pcm.bin').write_bytes(blob); print('z80', used, 'bytes ; pcm', len(blob), 'bytes')
    import wave
    with wave.open(str(HERE / 'build/bruitages.wav'), 'wb') as f:
        f.setnchannels(2); f.setsampwidth(1); f.setframerate(RATE); f.writeframes(b''.join(bytes((x >> 8, x & 255)) for _, w in snd for x in w + [0x8080] * 1600))
