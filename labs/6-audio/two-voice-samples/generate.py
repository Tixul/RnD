"""two-voice-samples. TWO sample voices at once, one per converter (follows
z80-dac-samples).

  - MELODY (left converter 0xA3): micro-DMA channel 0 on INT5. Every Z80 write to 0xC000 sends ONE
    byte: the Z80 chooses the rate = the PITCH. Two melodic instruments from one recording each
    (PLUCK, a plucked string; VOIX, a sung "aah"), played at the notes of the score.
  - DRUMS (right converter 0xA2): micro-DMA channel 1 on INTT2, Timer2 at a fixed 8 kHz
    (dac_dma, console-proven): KICK, SNARE, HAT, TOM.
Both channels run together with NO CPU instruction per sample; the TLCS-900 only arms a channel
when the Z80 posts a new note on it (VBlank).

Z80 (interrupts off), the loop counted to the cycle of echantillons_z80:
    period P = 95 + 13 (b - 1) + 4 n Z80 cycles (3.072 MHz): 384 -> 8 000 samples/s.
At a frame (TICK changed): the step sequencer (8 frames a step). Step record:
    [melody id + 1, b, fine address lo, hi] or [0] ; [drum id + 1] or [0] ; [n, n PSG bytes].
New melody note: MELID, MELSEQ + 1 and the new pitch; new drum: DRMID, DRMSEQ + 1. PSG: the bass.

Z80 memory: 0x0000 code, 0x0400 song (steps), 0x0F00 variables:
  0x0F00 TICK 0x0F01 COARSE 0x0F02 FINEJ (2) 0x0F04 CNT 0x0F05 SPTR (2) 0x0F08 MELID 0x0F09 MELSEQ
  0x0F0A STEPS (2, steps played) 0x0F0C DRMID 0x0F0D DRMSEQ ; stack 0x0E00.
"""
import math
from pathlib import Path

import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
RATE = 8000
MEL_RATE = 8325          # the melodic samples' own rate: the score's notes land within 7 cents (scan of 6..10 kHz)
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
MELID equ 0x0f08
MELSEQ equ 0x0f09
STEPS equ 0x0f0a
DRMID equ 0x0f0c
DRMSEQ equ 0x0f0d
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
    ld (MELID), a
    ld a, (MELSEQ)
    inc a
    ld (MELSEQ), a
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
    ld a, (hl)
    inc hl
    or a
    jr z, nodrum
    ld (DRMID), a
    ld a, (DRMSEQ)
    inc a
    ld (DRMSEQ), a
nodrum:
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


def s_pluck():
    """Plucked string at A3 (220 Hz played at 8 kHz): bright harmonics that die out faster."""
    n = int(0.5 * MEL_RATE)
    t = np.arange(n) / MEL_RATE
    x = np.zeros(n)
    for k in range(1, 12):
        if 220 * k > 3600:
            break
        x += (1.0 / k) * np.sin(2 * np.pi * 220 * k * t + 0.3 * k) * np.exp(-t * (3 + 2.2 * k))
    return x * np.minimum(1, t / 0.001)


def s_voix():
    """A sung 'aah' at A3: a glottal pulse train (220 Hz) through two formants (~750 / 1200 Hz)."""
    n = int(0.6 * MEL_RATE)
    t = np.arange(n) / MEL_RATE
    x = np.zeros(n)
    for k in range(1, 18):
        f = 220 * k
        if f > 3800:
            break
        g = (np.exp(-((f - 750) / 260) ** 2) + 0.6 * np.exp(-((f - 1200) / 300) ** 2)
             + 0.25 * np.exp(-((f - 2600) / 400) ** 2) + 0.15 / k)
        x += g * np.sin(2 * np.pi * f * t * (1 + 0.004 * np.sin(2 * np.pi * 5.5 * t)))
    a = np.minimum(1, t / 0.05)
    return x * a * np.where(t < 0.45, 1.0, np.exp(-(t - 0.45) / 0.06))


SAMPLES = [('PLUCK', s_pluck()), ('VOIX', s_voix()), ('KICK', s_kick()), ('SNARE', s_snare()), ('HAT', s_hat()),
           ('TOM', s_tom())]
MELODIC = (0, 1)                                     # channel 0 (Z80 clock) ; the others: channel 1 (Timer2)


def to_u8(x):
    x = x / max(1e-9, np.max(np.abs(x)))
    v = np.round(0x80 + AMP * x).astype(int)
    v[-48:] = 0x80                                   # ends on silence: the converter holds it
    return [int(min(255, max(0, a))) for a in v]


# ------------------------------------------------------------------ pitch
def period_of(ratio, rate=MEL_RATE):
    """Best (b, n, P) for a sample rate of rate x ratio (the melodic samples' rate by default)."""
    want = Z80_HZ / (rate * ratio)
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


CHORDS = ['A', 'F', 'C', 'G']
GROOVE = {0: 'KICK', 8: 'KICK', 10: 'KICK', 4: 'SNARE', 12: 'SNARE', 2: 'HAT', 6: 'HAT', 14: 'HAT'}
FILL = {8: 'TOM', 9: 'TOM', 10: 'TOM', 11: 'TOM', 12: 'SNARE', 13: 'TOM', 14: 'SNARE', 15: 'SNARE'}
PLUCK_LINE = [['A3', 'C4', 'E4', 'A4', 'G4', 'E4', 'C4', 'E4'], ['F3', 'A3', 'C4', 'F4', 'E4', 'C4', 'A3', 'C4'],
              ['C4', 'E4', 'G4', 'C5', 'B4', 'G4', 'E4', 'G4'], ['G3', 'B3', 'D4', 'G4', 'A4', 'G4', 'D4', 'B3']]
VOIX_LINE = [['E4', 'D4', 'C4', 'E4'], ['F4', 'E4', 'C4', 'A3'], ['G4', 'E4', 'C4', 'E4'], ['B3', 'D4', 'G4', 'E4']]
SID = {n: i for i, (n, _x) in enumerate(SAMPLES)}


def note_hz(s):
    return hz(s[:-1], int(s[-1]))


def song():
    """-> list of steps: (melody sample or None, ratio, drum sample or None, psg bytes), and the loop step."""
    steps = []
    for bar in range(8):
        root = CHORDS[bar % 4]
        for s in range(16):
            mel, ratio = None, 1.0
            if bar < 4 and s % 2 == 0:
                mel, ratio = SID['PLUCK'], note_hz(PLUCK_LINE[bar % 4][s // 2]) / 220.0
            elif bar >= 4 and s % 4 == 0:
                mel, ratio = SID['VOIX'], note_hz(VOIX_LINE[bar % 4][s // 4]) / 220.0
            drum = (FILL if bar == 7 and s >= 8 else GROOVE).get(s)
            drum = SID[drum] if drum else None
            psg = []
            if s % 4 == 0:
                psg += tone(0, hz(root, 2)) + vol(0, 3 if s % 8 == 0 else 5)
            elif s % 4 == 2:
                psg += vol(0, 8)
            steps.append((mel, ratio, drum, psg))
    return steps, 0


def build():
    code0, sym0 = assemble(Z80_SRC.replace('{STEP}', str(STEP_FRAMES)).replace('{LOOP}', str(SONG_A)))
    sledend = {k.lower(): v for k, v in sym0.items()}['sledend']
    steps, loop = song()
    data = bytearray()
    starts = []
    for smp, ratio, drum, psg in steps:
        starts.append(SONG_A + len(data))
        if smp is None:
            data.append(0)
        else:
            b, n, _p = period_of(ratio)
            fa = sledend - n
            data += bytes([smp + 1, b, fa & 255, fa >> 8])
        data.append(0 if drum is None else drum + 1)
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
    b, n, _p = period_of(1.0, RATE)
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
           f'#define NSAMPLE {len(SAMPLES)}', f'#define NMELODIC {len(MELODIC)}', c_array('Z80_IMAGE', 'u8', list(bld['image']), 24)]
    lens = []
    for name, x in SAMPLES:
        w = to_u8(x)
        lens.append(len(w))
        out.append(c_array('PCM_' + name, 'u8', w, 24))
    out.append('static const u8 __far *const PCM[%d] = {%s};' % (len(SAMPLES), ','.join('PCM_' + n for n, _x in SAMPLES)))
    out.append(c_array('PCM_LEN', 'u16', lens))
    out.append('static const char __far *const PCM_NAME[%d] = {%s};' % (len(SAMPLES), ','.join(f'"{(n + "     ")[:5]}"' for n, _x in SAMPLES)))
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    ps = sorted({period_of(r)[2] for _s, r, _d, _p in bld['steps'] if _s is not None})
    print(f'Z80 code {len(bld["code"])} bytes, song {len(bld["steps"])} steps, samples {sum(lens)} bytes, periods {ps}')


if __name__ == '__main__':
    main()
