"""MIXEUR_PCM - R&D 20/12/2026. Sound effects MIXED by the TLCS-900 (5 PCM voices, stereo by
voice) and played by micro-DMA on the DAC at 8 kHz, while the Z80 plays the music (
ultralight player of ../../5-z80/z80-scroll-tables). Brick of the "complete" driver (stereo + DAC).

Stream: 8-bit words to 0xA2 (low byte -> 0xA2, high byte -> 0xA3: both converters in one
transfer, ../../6-audio/dac-stream), 0x80 = silence. Built in BLOCKS of 160 samples (20 ms), 4 buffers;
block k = samples 160k .. 160k + 159. Voices add SIGNED samples (|s| <= 25, 5 voices <= 125)
byte by byte onto 0x8080: modular byte arithmetic, the result never overflows.
Voices 0..3: a fixed 4-second pattern (32000 samples, loops), each event placed to the SAMPLE
(start offset inside its block), voice chosen here offline (no overlap on a voice).
Voice 4: buttons (A laser, B explosion) - not in the model.
Pan: bit 0 = 0xA2 side, bit 1 = 0xA3 side (official doc: 0xA3 = LEFT; our emulator: 0xA2 left).
Writes src/image.h, build/generated.json (model of the stream), build/effects.wav.
"""
import json
import math
import random
import runpy
import struct
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'common'))
from z80asm import assemble  # noqa: E402

RATE, TREG, BLOCK, LOOP = 8000, 6, 160, 32000
AMP = 25
LZ = runpy.run_path(str(HERE.parents[1] / '5-z80/z80-light-mask/generate.py'))     # its Z80 program (music)


def sfx():
    rnd = random.Random(3)
    out = {}
    n = int(0.22 * RATE); ph = 0.0; v = []
    for i in range(n):                                   # LASER: square, 2200 -> 300 Hz
        f = 2200 * (300 / 2200) ** (i / n); ph += f / RATE
        v.append((1 if (ph % 1) < 0.5 else -1) * (1 - i / n) ** 0.5)
    out['LASER'] = v
    n = int(0.6 * RATE); lp = 0.0; v = []
    for i in range(n):                                   # EXPLOSION: low-passed noise, decay
        lp += 0.25 * (rnd.uniform(-1, 1) - lp)
        v.append(max(-1, min(1, 2.2 * lp)) * math.exp(-4.5 * i / n))
    out['EXPLOSION'] = v
    v = []
    for i in range(int(0.32 * RATE)):                    # PIECE: 988 Hz then 1319 Hz
        f = 988 if i < 0.07 * RATE else 1319
        v.append((1 if (i * f / RATE) % 1 < 0.5 else -1) * (1 - i / (0.32 * RATE)))
    out['PIECE'] = v
    n = int(0.2 * RATE); ph = 0.0; v = []
    for i in range(n):                                   # SAUT: sine 300 -> 900 Hz
        ph += (300 + 600 * i / n) / RATE
        v.append(math.sin(2 * math.pi * ph) * (1 - i / n))
    out['SAUT'] = v
    n = int(0.3 * RATE); ph = 0.0; v = []
    for i in range(n):                                   # TAMBOUR: sine 130 -> 40 Hz, decay
        ph += (40 + 90 * math.exp(-12 * i / n)) / RATE
        v.append(math.sin(2 * math.pi * ph) * math.exp(-5 * i / n))
    out['TAMBOUR'] = v
    return {k: [max(-AMP, min(AMP, round(AMP * x))) for x in s] for k, s in out.items()}


NAMES = ['LASER', 'EXPLOSION', 'PIECE', 'SAUT', 'TAMBOUR']


def pattern(snd):
    """(start sample, sfx, pan) over 4 s; voices allocated offline (first free)."""
    ev = []
    for b in range(8):                                   # drum every 0.5 s, both sides
        ev.append((b * 4000, 'TAMBOUR', 3))
    for k, t in enumerate((1000, 5000, 9000, 13000, 21000, 25000)):
        ev.append((t + 37, 'LASER', 1 if k % 2 == 0 else 2))
    ev += [(16123, 'EXPLOSION', 3), (7001, 'PIECE', 2), (11999, 'SAUT', 1), (29500, 'PIECE', 1),
           (30333, 'SAUT', 2), (17111, 'LASER', 1), (18222, 'LASER', 2), (19333, 'PIECE', 3)]
    ev.sort()
    busy = [-1] * 4
    out = []
    for t, name, pan in ev:
        free = [v for v in range(4) if busy[v] <= t]
        assert free, ('more than 4 voices at', t)
        v = free[0]
        busy[v] = t + len(snd[name])
        assert busy[v] <= LOOP or name, 'wraps'
        out.append((t, NAMES.index(name), pan, v))
    assert max(busy) <= LOOP + 8000
    return out


def model(snd, events, nsamples):
    """The stream the ROM must produce (scheduled voices only): list of (A2, A3) bytes."""
    a2 = [0] * nsamples; a3 = [0] * nsamples
    for rep in range(nsamples // LOOP + 1):
        for t, s, pan, _v in events:
            start = rep * LOOP + t
            for i, x in enumerate(snd[NAMES[s]]):
                j = start + i
                if j >= nsamples:
                    break
                if pan & 1:
                    a2[j] += x
                if pan & 2:
                    a3[j] += x
    return [((x + 128) & 255, (y + 128) & 255) for x, y in zip(a2, a3)]


def c_array(name, typ, data, per=24):
    rows = [','.join(str(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const {typ} __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows) + '\n};'


def main():
    snd = sfx()
    events = pattern(snd)
    code, _sym = assemble(LZ['Z80_SRC'])               # music + (unused) lantern: EFFECT stays 0
    stream = json.loads((HERE.parents[2] / 'common/song_stream.json').read_text())
    intro, loop = bytes.fromhex(stream['intro']), bytes.fromhex(stream['loop'])
    song = intro + loop
    data, ofs = [], []
    for n in NAMES:
        ofs.append(len(data)); data += [x & 255 for x in snd[n]]
    out = ['/* Generated by generate.py - do not edit. */', '#define FONT_BASE 128',
           f'#define PCM_TREG {TREG}', f'#define BLOCK {BLOCK}', f'#define LOOP {LOOP}',
           f'#define NSFX {len(NAMES)}', f'#define NEVENTS {len(events)}',
           f'#define Z80_CODE_LEN {len(code)}', f'#define SONG_LEN {len(song)}', f'#define SONG_LOOP {len(intro)}']
    out.append(c_array('SFX_DATA', 'u8', data))
    out.append(c_array('SFX_OFS', 'u16', ofs))
    out.append(c_array('SFX_LEN', 'u16', [len(snd[n]) for n in NAMES]))
    out.append(c_array('EV_T', 'u16', [e[0] for e in events]))
    out.append(c_array('EV_S', 'u8', [e[1] for e in events]))
    out.append(c_array('EV_PAN', 'u8', [e[2] for e in events]))
    out.append(c_array('EV_V', 'u8', [e[3] for e in events]))
    out.append(c_array('Z80_CODE', 'u8', list(code)))
    out.append(c_array('SONG', 'u8', list(song)))
    tmp = HERE / 'src/image.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/image.h')
    ref = model(snd, events, 2 * LOOP)
    with wave.open(str(HERE / 'build/effects.wav'), 'wb') as w:   # 2 loops, 8 s
        w.setnchannels(2); w.setsampwidth(1); w.setframerate(RATE)
        w.writeframes(b''.join(struct.pack('BB', a3, a2) for a2, a3 in ref))    # L = 0xA3 (doc)
    (HERE / 'build/generated.json').write_text(json.dumps(dict(
        sfx={n: len(snd[n]) for n in NAMES}, events=events, block=BLOCK, loop=LOOP,
        intro_frames=stream['intro_frames'], loop_frames=stream['loop_frames'],
        model_first_loop=[a2 | (a3 << 8) for a2, a3 in ref[:LOOP]])), encoding='ascii')
    print(f'{len(events)} events, sfx bytes {len(data)}, Z80 code {len(code)}, song {len(song)}')


if __name__ == '__main__':
    main()
