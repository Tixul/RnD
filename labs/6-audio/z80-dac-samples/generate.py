"""z80-dac-samples. A SAMPLER whose clock is the Z80.

Every Z80 write to 0xC000 raises INT5 on the TLCS-900 (vector 0x0C). A micro-DMA channel whose start
vector is 0x0C takes that request instead of the CPU: ONE word of sample goes from the cartridge to
the DAC (0xA2: both converters), no CPU instruction. So the Z80 chooses the sample RATE, i.e. the
PITCH: drums, toms and "orchestra hits" played at any pitch, from one recording each.
INT5 stays at level 0 (0x71 = 0x0C): with no channel armed, the CPU never takes the request.

Z80 (interrupts off), a loop counted to the cycle:
    sloop: ld (0xC000),a          13   one sample
           ld a,(TICK) / cp e     17   new frame? (jp nz,frame: 10)
           ld a,(COARSE) / ld b,a 17
     sd:   djnz sd                13 (b - 1) + 8
           ld hl,(FINEJ) / jp (hl) 20  into a sled of 0..3 nops (4 cycles each)
           jp sloop               10
    period P = 95 + 13 (b - 1) + 4 n Z80 cycles (3.072 MHz): 384 -> 8 000 samples/s.
At a frame (TICK changed): the step sequencer (8 frames a step): a new sample = post its id to
the TLCS-900 (NOTEID, NOTESEQ + 1), which arms the DMA channel in its next VBlank (source,
length); new pitch = COARSE / FINEJ; PSG bytes of the step (bass + lead, both ports).
The frame work lengthens one sample period a little (a few hundred cycles, 60 times a second).

Z80 memory: 0x0000 code, 0x0400 song (steps), 0x0F00 variables:
  0x0F00 TICK 0x0F01 COARSE 0x0F02 FINEJ (2) 0x0F04 CNT 0x0F05 SPTR (2) 0x0F08 NOTEID 0x0F09 NOTESEQ
  0x0F0A STEPS (2, steps played) ; stack 0x0E00.
"""
import math
from pathlib import Path

import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
RATE = 8000
Z80_HZ = 3072000
SONG_A = 0x0400
STEP_FRAMES = 8
AMP = 110

Z80_SRC = """
TICK equ 0x0f00
COARSE equ 0x0f01
FINEJ equ 0x0f02
CNT equ 0x0f04
SPTR equ 0x0f05
NOTEID equ 0x0f08
NOTESEQ equ 0x0f09
STEPS equ 0x0f0a
    org 0
    di
    ld sp, 0x0e00
    ld a, (TICK)
    ld e, a
sloop:
    ld (0xc000), a
    ld a, (TICK)
    cp e
    jp nz, frame
    ld a, (COARSE)
    ld b, a
sd:
    djnz sd
    ld hl, (FINEJ)
    jp (hl)
sled:
    nop
    nop
    nop
sledend:
    jp sloop

frame:
    ld e, a
    ld a, (CNT)
    dec a
    ld (CNT), a
    jp nz, sloop
    ld a, {STEP}
    ld (CNT), a
    ld hl, (STEPS)
    inc hl
    ld (STEPS), hl
    ld hl, (SPTR)
    ld a, (hl)
    inc hl
    or a
    jr z, nonote
    ld (NOTEID), a
    ld a, (NOTESEQ)
    inc a
    ld (NOTESEQ), a
    ld a, (hl)
    ld (COARSE), a
    inc hl
    ld a, (hl)
    ld (FINEJ), a
    inc hl
    ld a, (hl)
    ld (FINEJ+1), a
    inc hl
nonote:
    ld b, (hl)
    inc hl
    ld a, b
    or a
    jr z, nopsg
psgl:
    ld a, (hl)
    inc hl
    ld (0x4001), a
    ld (0x4000), a
    djnz psgl
nopsg:
    ld a, (hl)
    cp 0xff
    jr nz, nend
    ld hl, {LOOP}
nend:
    ld (SPTR), hl
    jp sloop
"""


# ------------------------------------------------------------------ samples (8 kHz, unsigned around 0x80)
def env(n, attack=0.002, decay=0.1):
    t = np.arange(n) / RATE
    return np.minimum(1, t / attack) * np.exp(-t / decay)


def s_kick():
    n = 1800
    t = np.arange(n) / RATE
    f = 45 + 110 * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / RATE
    return np.sin(ph) * env(n, 0.001, 0.09)


def s_snare():
    rng = np.random.default_rng(1)
    n = 1600
    t = np.arange(n) / RATE
    return (0.55 * rng.uniform(-1, 1, n) * env(n, 0.001, 0.06)
            + 0.5 * np.sin(2 * np.pi * 185 * t) * env(n, 0.001, 0.04))


def s_hat():
    rng = np.random.default_rng(2)
    n = 480
    x = rng.uniform(-1, 1, n)
    x = x - np.concatenate([[0], x[:-1]])            # crude high-pass
    return 0.5 * x * env(n, 0.0005, 0.018)


def s_tom():
    n = 2400
    t = np.arange(n) / RATE
    f = 120 + 50 * np.exp(-t / 0.05)
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * env(n, 0.001, 0.14)


def s_hit():
    """Synthetic 'orchestra hit': A minor stack of saws, a short bright attack."""
    n = 3000
    t = np.arange(n) / RATE
    x = np.zeros(n)
    for f, a in ((220, 1.0), (261.6, 0.7), (329.6, 0.7), (440, 0.6), (659.3, 0.35)):
        ph = (t * f * (1 + 0.003 * np.sin(7 * t))) % 1.0
        x += a * (2 * ph - 1)
    x /= 3.0
    bright = np.exp(-t / 0.05)
    return np.tanh(1.6 * x) * (0.55 + 0.45 * bright) * env(n, 0.002, 0.16)


SAMPLES = [('KICK', s_kick()), ('SNARE', s_snare()), ('HAT', s_hat()), ('TOM', s_tom()), ('HIT', s_hit())]


def to_u8(x):
    x = x / max(1e-9, np.max(np.abs(x)))
    v = np.round(0x80 + AMP * x).astype(int)
    v[-48:] = 0x80                                   # ends on silence: the converter holds it
    return [int(min(255, max(0, a))) for a in v]


def words(s):
    return [(b << 8) | b for b in s]                 # same value left (0xA3) and right (0xA2)


# ------------------------------------------------------------------ pitch
def period_of(ratio):
    """Best (b, n, P) for a sample rate of 8000 x ratio."""
    want = Z80_HZ / (RATE * ratio)
    best = None
    for b in range(1, 256):
        for n in range(4):
            p = 95 + 13 * (b - 1) + 4 * n
            if best is None or abs(p - want) < abs(best[2] - want):
                best = (b, n, p)
    return best


# ------------------------------------------------------------------ song
NOTE = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}


def hz(name, octave):
    return 440.0 * 2 ** ((NOTE[name] - 9) / 12 + (octave - 4))


def tone(ch, f):
    n = max(1, min(1023, int(round(96000 / f))))
    return [0x80 | (ch << 5) | (n & 15), (n >> 4) & 63]


def vol(ch, v):
    return [0x90 | (ch << 5) | v]


CHORDS = [('A', ['A', 'C', 'E']), ('F', ['F', 'A', 'C']), ('C', ['C', 'E', 'G']), ('G', ['G', 'B', 'D'])]
HIT_RATIO = {'A': 1.0, 'F': 2 ** (-4 / 12), 'C': 2 ** (3 / 12), 'G': 2 ** (-2 / 12)}
GROOVE = {0: 0, 4: 1, 8: 0, 10: 0, 12: 1, 2: 2, 6: 2, 14: 2}          # step -> sample (KICK, SNARE, HAT)
TOMS = [1.6, 1.45, 1.3, 1.18, 1.06, 0.95, 0.85, 0.75]


def song():
    """-> list of steps: (sample or None, ratio, psg bytes), and the loop step."""
    steps = []
    for bar in range(8):
        root, arp = CHORDS[bar % 4]
        for s in range(16):
            smp, ratio = None, 1.0
            if bar < 5 or (bar == 5 and s < 8):
                if s in GROOVE:
                    smp = GROOVE[s]
            elif bar == 5:
                smp, ratio = 3, TOMS[s - 8]
            else:
                if s in (0, 3, 6, 10, 12):
                    smp, ratio = 4, HIT_RATIO[root] * (1.0 if s != 12 else 2 ** (7 / 12))
                elif s in (8, 14):
                    smp = 0
            psg = []
            if s % 4 == 0:
                psg += tone(0, hz(root, 2)) + vol(0, 3 if s % 8 == 0 else 5)
            if s % 2 == 0:
                psg += tone(1, hz(arp[(s // 2) % 3], 5)) + vol(1, 7)
            else:
                psg += vol(1, 10)
            steps.append((smp, ratio, psg))
    return steps, 0


def build():
    code0, sym0 = assemble(Z80_SRC.replace('{STEP}', str(STEP_FRAMES)).replace('{LOOP}', str(SONG_A)))
    sledend = {k.lower(): v for k, v in sym0.items()}['sledend']
    steps, loop = song()
    data = bytearray()
    starts = []
    for smp, ratio, psg in steps:
        starts.append(SONG_A + len(data))
        if smp is None:
            data.append(0)
        else:
            b, n, _p = period_of(ratio)
            fa = sledend - n
            data += bytes([smp + 1, b, fa & 255, fa >> 8])
        data.append(len(psg))
        data += bytes(psg)
    data.append(0xFF)
    src = Z80_SRC.replace('{STEP}', str(STEP_FRAMES)).replace('{LOOP}', str(starts[loop]))
    code, sym = assemble(src)
    assert code == code0 or len(code) == len(code0)
    assert len(code) <= SONG_A and SONG_A + len(data) <= 0x0E00 - 64, (len(code), len(data))
    image = bytearray(0x0F10)
    image[:len(code)] = code
    image[SONG_A:SONG_A + len(data)] = data
    b, n, _p = period_of(1.0)
    image[0x0F01] = b
    fa = sledend - n
    image[0x0F02] = fa & 255; image[0x0F03] = fa >> 8
    image[0x0F04] = 1
    image[0x0F05] = SONG_A & 255; image[0x0F06] = SONG_A >> 8
    return dict(code=code, image=image, steps=steps, sledend=sledend)


def c_array(name, typ, data, per=16):
    fmt = (lambda v: str(v)) if typ == 'u8' else (lambda v: f'0x{v:04X}')
    rows_ = [','.join(fmt(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    bld = build()
    out = ['/* Generated by generate.py - do not edit. */', f'#define Z80_IMAGE_LEN {len(bld["image"])}',
           f'#define NSAMPLE {len(SAMPLES)}', c_array('Z80_IMAGE', 'u8', list(bld['image']), 24)]
    lens = []
    for name, x in SAMPLES:
        w = words(to_u8(x))
        lens.append(len(w))
        out.append(c_array('PCM_' + name, 'u16', w))
    out.append('static const u16 __far *const PCM[%d] = {%s};' % (len(SAMPLES), ','.join('PCM_' + n for n, _x in SAMPLES)))
    out.append(c_array('PCM_LEN', 'u16', lens))
    out.append('static const char __far *const PCM_NAME[%d] = {%s};' % (len(SAMPLES), ','.join(f'"{(n + "     ")[:5]}"' for n, _x in SAMPLES)))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    ps = sorted({period_of(r)[2] for _s, r, _p in bld['steps'] if _s is not None})
    print(f'Z80 code {len(bld["code"])} bytes, song {len(bld["steps"])} steps, samples {sum(lens)} words, periods {ps}')


if __name__ == '__main__':
    main()
