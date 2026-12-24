"""z80-synth. The Z80 GETS A DAC: a 4-voice wavetable synthesizer computed by the
Z80 alone, heard on the 8-bit stereo converters (follows echantillons_z80 / echantillons_2voix).

The Z80 cannot reach the converters (0xA2 / 0xA3 are TLCS-900 ports). But it can (1) write a
stereo sample in its own RAM at 0x0F80 (right) / 0x0F81 (left), which the TLCS-900 sees at 0x7F80,
then (2) write 0xC000, which raises INT5. Micro-DMA channel 0, armed on vector 0x0C in mode 0x11
(WORD, source AND destination FIXED), copies the word 0x7F80 -> 0xA2 (= both converters) at each
request: no TLCS-900 instruction per sample. The TLCS-900 only refreshes the channel's count in
its VBlank (65536 transfers max, ~9.6 s).

Z80 (interrupts off), one sample = a loop counted to the cycle (449 Z80 cycles, 6 842 Hz):
  4 voices, each: phase += inc (16 bits, self-modified immediates), wave index = low nibble of
  the phase's high byte (16-step waves), | volume << 4 -> a 256-byte page = 16 volumes x 16 steps
  of signed values (|v| <= 40). Pages: TRI (bass), PULSE (lead + its echo), SQUARE (arpeggio).
  right = 0x80 + bass + arp + echo ; left = 0x80 + bass + arp + lead (stereo for free).
Every NTICK samples (~60 Hz, counter in C' of the alternate set) a tick: envelopes (volume - 1
every DRATE ticks), the lead's echo (the lead's pitch and volume 12 ticks ago, half volume, right
side), PSG noise drums, and every STEP ticks the next step of the song. The tick is SPREAD: one short
job after each of the next 7 (or 11) samples, chosen by a self-modified "nxt: jp job" -> a sample
is never late by more than one job (instead of ~5 samples held at once, a 60 Hz buzz).

Z80 memory: 0x0000 code, 0x0400 / 0x0500 / 0x0600 wave pages, 0x0700 FREQ (64 x 2), 0x0780 DRUMT,
0x0800 song, 0x0E00 echo ring (lo / hi / vol x 16), stack below 0x0E00, 0x0F00 variables,
0x0F80 the sample (word). The Z80 waits for GO (0x0F12), set by the TLCS-900 once its interrupts
are on: the emulator serves a micro-DMA request only then (samples made before would be lost).
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'common'))
from z80asm import assemble  # noqa: E402

HERE = Path(__file__).resolve().parent
Z80_HZ = 3072000
P = 450                                   # Z80 cycles per sample (counted below, measured by the bench)
FS = Z80_HZ / P
NTICK = 114                               # samples per tick (~60 Hz)
STEP = 7                                  # ticks per step (~117 ms: 16ths at ~128 bpm)
ECHO = 12                                 # ticks of echo delay
AMP = 40
WAVE_A = {'TRI': 0x04, 'PULSE': 0x05, 'SQUARE': 0x06}
FREQ_A, DRUMT_A, SONG_A, RING_A = 0x0700, 0x0780, 0x0800, 0x0E00
V = dict(CNT=0x0F00, TCNTS=0x0F01, SPTR=0x0F02, STEPS=0x0F04, TCK=0x0F06,
         VOL0=0x0F08, VOL1=0x0F09, VOL2=0x0F0A, DCNT0=0x0F0C, DCNT1=0x0F0D, DCNT2=0x0F0E,
         DVOL=0x0F10, DSTEP=0x0F11, GO=0x0F12, MASK=0x0F13, OUT=0x0F80)
# voice: wave page, start volume, ticks per volume step
VOICES = {0: ('TRI', 15, 7), 1: ('PULSE', 15, 4), 2: ('SQUARE', 9, 1)}
ECHO_PAGE = 'PULSE'
DRUMS = {1: (0xE6, 0, 3), 2: (0xE5, 1, 2), 3: (0xE4, 5, 4)}   # KICK, SNARE, HAT: noise ctrl, attenuation, + per tick


def vblock(v, tail):
    return f"""
v{v}p: ld hl, 0
v{v}i: ld de, 0
    add hl, de
    ld (v{v}p+1), hl
    ld a, h
    and 0x0f
v{v}v: or 0
    ld l, a
v{v}w: ld h, 0
    ld a, (hl)
{tail}"""


def z80_source():
    s = ''.join(f'{k} equ 0x{a:04x}\n' for k, a in V.items())
    s += f"""FREQ equ 0x{FREQ_A:04x}
DRUMT equ 0x{DRUMT_A:04x}
    org 0
    di
    ld sp, 0x0e00
    exx
    ld c, {NTICK}
    exx
gowait:
    ld a, (GO)
    or a
    jr z, gowait
sloop:"""
    s += vblock(0, '    add a, 0x80\n    ld c, a')
    s += vblock(2, '    add a, c\n    ld c, a\n    ld b, c')
    s += vblock(1, '    add a, c\n    ld c, a')
    s += vblock(3, '    add a, b\n    ld b, a')
    s += f"""
    ld a, c
    ld (OUT+1), a
    ld a, b
    ld (OUT), a
    ld (0xc000), a
    exx
    dec c
    exx
    jp z, tick0
nxt:
    jp sloop

; ---- the tick, spread over the next samples: one short job after each sample (nxt = the job)
tick0:
    exx
    ld c, {NTICK}
    exx
    ld hl, j1
    ld (nxt+1), hl
    jp sloop
"""
    for v in range(3):
        _w, _vs, dr = VOICES[v]
        s += f"""j{v + 1}:
    ld hl, j{v + 2}
    ld (nxt+1), hl
    ld a, (VOL{v})
    or a
    jp z, sloop
    ld hl, DCNT{v}
    dec (hl)
    jp nz, sloop
    ld (hl), {dr}
    dec a
    ld (VOL{v}), a
    add a, a
    add a, a
    add a, a
    add a, a
    ld (v{v}v+1), a
    jp sloop
"""
    s += f"""j4:
    ld hl, j5
    ld (nxt+1), hl
    ld a, (TCK)
    inc a
    ld (TCK), a
    and 15
    ld l, a
    ld h, 0x{RING_A >> 8:02x}
    ld a, (v1i+1)
    ld (hl), a
    ld a, l
    add a, 16
    ld l, a
    ld a, (v1i+2)
    ld (hl), a
    ld a, l
    add a, 16
    ld l, a
    ld a, (VOL1)
    ld (hl), a
    jp sloop
j5:
    ld hl, j6
    ld (nxt+1), hl
    ld a, (TCK)
    sub {ECHO}
    and 15
    ld l, a
    ld h, 0x{RING_A >> 8:02x}
    ld a, (hl)
    ld (v3i+1), a
    ld a, l
    add a, 16
    ld l, a
    ld a, (hl)
    ld (v3i+2), a
    ld a, l
    add a, 16
    ld l, a
    ld a, (hl)
    and 0x0e
    add a, a
    add a, a
    add a, a
    ld (v3v+1), a
    jp sloop
j6:
    ld hl, j7
    ld (nxt+1), hl
    ld a, (DVOL)
    cp 15
    jp nc, sloop
    or 0xf0
    ld (0x4001), a
    ld (0x4000), a
    and 0x0f
    ld b, a
    ld a, (DSTEP)
    add a, b
    cp 15
    jr c, dkeep
    ld a, 15
dkeep:
    ld (DVOL), a
    jp sloop
j7:
    ld hl, sloop
    ld (nxt+1), hl
    ld hl, TCNTS
    dec (hl)
    jp nz, sloop
    ld (hl), {STEP}
    ld hl, (STEPS)
    inc hl
    ld (STEPS), hl
    ld hl, (SPTR)
    ld a, (hl)
    cp 0xff
    jr nz, nloop
    ld hl, {{LOOP}}
    ld a, (hl)
nloop:
    inc hl
    ld (SPTR), hl
    ld (MASK), a
    ld hl, j8
    ld (nxt+1), hl
    jp sloop
"""
    for k, (bit, call) in enumerate(((0, 'non0'), (1, 'non1'), (2, 'non2'), (3, 'drum'))):
        nj = f'j{9 + k}' if k < 3 else 'sloop'
        s += f"""j{8 + k}:
    ld hl, {nj}
    ld (nxt+1), hl
    ld a, (MASK)
    bit {bit}, a
    jp z, sloop
    ld hl, (SPTR)
    ld a, (hl)
    inc hl
    ld (SPTR), hl
    call {call}
    jp sloop
"""
    s += """
drum:
    dec a
    ld e, a
    add a, a
    add a, e
    ld e, a
    ld d, 0
    ld hl, DRUMT
    add hl, de
    ld a, (hl)
    ld (0x4001), a
    ld (0x4000), a
    inc hl
    ld a, (hl)
    ld (DVOL), a
    inc hl
    ld a, (hl)
    ld (DSTEP), a
    ret
"""
    for v in range(3):
        _w, vs, dr = VOICES[v]
        s += f"""
non{v}:
    cp 0xff
    jr z, off{v}
    add a, a
    ld e, a
    ld d, 0
    ld hl, FREQ
    add hl, de
    ld a, (hl)
    ld (v{v}i+1), a
    inc hl
    ld a, (hl)
    ld (v{v}i+2), a
    ld a, {vs}
    ld (VOL{v}), a
    ld a, {dr}
    ld (DCNT{v}), a
    ld a, {vs * 16}
    ld (v{v}v+1), a
    ret
off{v}:
    xor a
    ld (VOL{v}), a
    ld (v{v}v+1), a
    ret
"""
    return s


# ------------------------------------------------------------------ waves (16 steps, 16 volumes)
def shapes():
    tri = [(1 - abs(i - 8) / 4.0) if True else 0 for i in range(16)]       # -1..1
    tri = [1 - abs((i + 4) % 16 - 8) / 4.0 for i in range(16)]
    pulse = [1.0] * 4 + [-1.0 / 3] * 12
    square = [1.0] * 8 + [-1.0] * 8
    return {'TRI': tri, 'PULSE': pulse, 'SQUARE': square}


def page(shape):
    out = []
    for vol in range(16):
        for i in range(16):
            out.append(int(round(shape[i] * AMP * vol / 15)) & 255)
    return out


# ------------------------------------------------------------------ notes
NOTE = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}
LOWEST = 24                                # MIDI C1 -> index 0 ; 64 notes: C1..D#6


def midi(name):
    return NOTE[name[:-1]] + 12 * (int(name[-1]) + 1)


def freq_table():
    t = []
    for k in range(64):
        f = 440.0 * 2 ** ((LOWEST + k - 69) / 12)
        t.append(min(0xFFFF, int(round(f * 4096 / FS))))
    return t


def ni(name):
    return midi(name) - LOWEST


CHORDS = [('A', ['A3', 'C4', 'E4']), ('F', ['F3', 'A3', 'C4']), ('C', ['C4', 'E4', 'G4']), ('G', ['G3', 'B3', 'D4'])]
BASS = {0: 'A1', 1: 'F1', 2: 'C2', 3: 'G1'}
LEAD = [
    ['E4', None, 'A4', None, 'C5', None, 'B4', 'A4', None, None, 'E4', None, 'G4', None, 'A4', None],
    ['F4', None, 'A4', None, 'C5', None, 'A4', None, 'G4', None, 'F4', None, 'E4', None, None, None],
    ['G4', None, 'C5', None, 'E5', None, 'D5', 'C5', None, None, 'G4', None, 'A4', None, 'B4', None],
    ['D5', None, 'B4', None, 'G4', None, 'A4', 'B4', None, None, 'D5', None, 'B4', None, None, None],
]
LEAD2 = [
    ['A4', 'C5', 'E5', None, 'D5', 'C5', 'B4', None, 'C5', None, 'A4', None, 'E4', None, 'A4', None],
    ['C5', 'A4', 'F4', None, 'A4', 'C5', 'F5', None, 'E5', None, 'C5', None, 'A4', None, None, None],
    ['E5', 'D5', 'C5', None, 'G4', None, 'C5', 'D5', 'E5', None, 'G5', None, 'E5', None, 'D5', None],
    ['D5', None, 'B4', 'G4', None, None, 'D5', None, 'B4', None, 'G4', None, 'A4', None, 'B4', None],
]


def song():
    """-> list of steps: dict(bass, lead, arp: note index or 0xFF (off) or None, drum: 1..3 or None)."""
    steps = []
    for bar in range(8):
        root, arp = CHORDS[bar % 4]
        lead = (LEAD if bar < 4 else LEAD2)[bar % 4]
        for s in range(16):
            st = dict(bass=None, lead=None, arp=None, drum=None)
            b = BASS[bar % 4]
            if s in (0, 6, 10):
                st['bass'] = ni(b)
            elif s in (8, 14):
                st['bass'] = ni(b) + 12
            if bar >= 1:
                st['arp'] = ni(arp[s % 3]) + (12 if s % 6 >= 3 else 0)
            if bar >= 2 and lead[s] is not None:
                st['lead'] = ni(lead[s])
            if s in (0, 8, 10) or (bar == 7 and s in (13, 14)):
                st['drum'] = 1
            elif s in (4, 12) or (bar == 7 and s == 15):
                st['drum'] = 2
            elif s % 2 == 1:
                st['drum'] = 3
            steps.append(st)
    return steps, 0


def encode(steps):
    data = bytearray()
    starts = []
    for st in steps:
        starts.append(SONG_A + len(data))
        mask = 0
        body = []
        for bit, k in enumerate(('bass', 'lead', 'arp')):
            if st[k] is not None:
                mask |= 1 << bit; body.append(st[k])
        if st['drum'] is not None:
            mask |= 8; body.append(st['drum'])
        data.append(mask); data += bytes(body)
    data.append(0xFF)
    return data, starts


def build():
    steps, loop = song()
    data, starts = encode(steps)
    src = z80_source().replace('{LOOP}', str(starts[loop]))
    code, sym = assemble(src)
    sym = {k.lower(): v for k, v in sym.items()}
    assert len(code) <= 0x0400, len(code)
    assert SONG_A + len(data) <= 0x0D80, len(data)
    img = bytearray(0x0F84)
    img[:len(code)] = code
    pages = {n: page(sh) for n, sh in shapes().items()}
    for n, a in WAVE_A.items():
        img[a << 8:(a << 8) + 256] = bytes(pages[n])
    ft = freq_table()
    for k, f in enumerate(ft):
        img[FREQ_A + 2 * k] = f & 255; img[FREQ_A + 2 * k + 1] = f >> 8
    for d, (ctl, att, stp) in DRUMS.items():
        img[DRUMT_A + 3 * (d - 1):DRUMT_A + 3 * d] = bytes([ctl, att, stp])
    img[SONG_A:SONG_A + len(data)] = data
    # wave pages of each voice: the immediate of "ld h, n" (self-modified code, set once here)
    for v, (w, _vs, _dr) in list(VOICES.items()) + [(3, (ECHO_PAGE, 0, 0))]:
        img[sym[f'v{v}w'] + 1] = WAVE_A[w]
    img[V['TCNTS']] = 1
    img[V['SPTR']] = SONG_A & 255; img[V['SPTR'] + 1] = SONG_A >> 8
    img[V['DVOL']] = 15
    img[V['OUT']] = 0x80; img[V['OUT'] + 1] = 0x80
    return dict(code=code, sym=sym, image=img, steps=steps, data=data, pages=pages, freq=ft, starts=starts,
                loop=starts[loop])


# ------------------------------------------------------------------ exact model of the Z80 synth (bench)
def model(nsamples, bld=None):
    """The words the Z80 posts, sample by sample: [(right 0xA2, left 0xA3), ...]."""
    b = bld or build()
    img = b['image']
    ph = [0, 0, 0, 0]; inc = [0, 0, 0, 0]; vv = [0, 0, 0, 0]
    pg = [WAVE_A[VOICES[0][0]], WAVE_A[VOICES[1][0]], WAVE_A[VOICES[2][0]], WAVE_A[ECHO_PAGE]]
    vol = [0, 0, 0]; dcnt = [0, 0, 0]
    ring = [0] * 48
    cnt, tcnts, tck, dvol, dstep, mask = NTICK, 1, 0, 15, 0, 0
    sptr = SONG_A
    out = []

    def smp(v):
        ph[v] = (ph[v] + inc[v]) & 0xFFFF
        return img[(pg[v] << 8) + (((ph[v] >> 8) & 15) | vv[v])]
    job = 0
    for _k in range(nsamples):
        c = (smp(0) + 0x80) & 255
        c = (c + smp(2)) & 255
        bb = c
        c = (c + smp(1)) & 255
        bb = (bb + smp(3)) & 255
        out.append((bb, c))
        cnt = (cnt - 1) & 255
        if cnt == 0:                       # tick0: reload, the jobs start after the next sample
            cnt = NTICK; job = 1
            continue
        if not job:
            continue
        if job <= 3:                       # j1..j3: envelopes
            v = job - 1; job += 1
            if vol[v]:
                dcnt[v] = (dcnt[v] - 1) & 255
                if dcnt[v] == 0:
                    dcnt[v] = VOICES[v][2]
                    vol[v] -= 1
                    vv[v] = (vol[v] * 16) & 255
        elif job == 4:                     # echo ring: write the lead
            job = 5
            tck = (tck + 1) & 255
            i = tck & 15
            ring[i] = inc[1] & 255; ring[16 + i] = inc[1] >> 8; ring[32 + i] = vol[1]
        elif job == 5:                     # echo: read 12 ticks back
            job = 6
            j = (tck - ECHO) & 15
            inc[3] = ring[j] | (ring[16 + j] << 8)
            vv[3] = ((ring[32 + j] & 0x0E) * 8) & 255
        elif job == 6:                     # noise drum envelope
            job = 7
            if dvol < 15:
                dvol = min(15, dvol + dstep)
        elif job == 7:                     # song: next step?
            job = 0
            tcnts = (tcnts - 1) & 255
            if tcnts:
                continue
            tcnts = STEP
            a_ = img[sptr]
            if a_ == 0xFF:
                sptr = b['loop']; a_ = img[sptr]
            sptr += 1
            mask = a_
            job = 8
        elif job <= 10:                    # j8..j10: bass, lead, arp
            v = job - 8; job += 1
            if mask & (1 << v):
                n = img[sptr]; sptr += 1
                if n == 0xFF:
                    vol[v] = 0; vv[v] = 0
                else:
                    inc[v] = img[FREQ_A + 2 * n] | (img[FREQ_A + 2 * n + 1] << 8)
                    vol[v] = VOICES[v][1]; dcnt[v] = VOICES[v][2]; vv[v] = VOICES[v][1] * 16
        else:                              # j11: drum
            job = 0
            if mask & 8:
                d = img[sptr]; sptr += 1
                _ctl, dvol, dstep = DRUMS[d]
    return out


def c_array(name, data, per=24):
    rows_ = [','.join(str(v) for v in data[i:i + per]) for i in range(0, len(data), per)]
    return f'static const u8 __far {name}[{len(data)}] = {{\n' + ',\n'.join(rows_) + '\n};'


def main():
    bld = build()
    out = ['/* Generated by generate.py - do not edit. */', f'#define Z80_IMAGE_LEN {len(bld["image"])}',
           c_array('Z80_IMAGE', list(bld['image']))]
    tmp = HERE / 'src/assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src/assets.h')
    print(f'Z80 code {len(bld["code"])} bytes, song {len(bld["steps"])} steps / {len(bld["data"])} bytes, '
          f'Fs {FS:.1f} Hz, tick {FS / NTICK:.2f} Hz, step {STEP * NTICK / FS * 1000:.0f} ms')


if __name__ == '__main__':
    main()
