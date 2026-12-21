"""Write common/song_stream.json: the tune the labs play on the Z80, composed for this repository.

The stream is the baked PSG log described in labs/5-z80/z80-music-player: for each frame, runs of
bytes for port 0x4001 (left) and 0x4000 (right), 0x00 at the end, 0x80 | k = k + 1 silent frames.
Three voices (lead, bass, arpeggio) and a light noise beat, 160 BPM, 16 bars, looped.
"""
import json
from pathlib import Path

import son as S

T = 11                                           # frames per eighth note
LEAD = [3, 2, 3, 3, 4, 4, 5, 6]
BASS = [4, 4, 5, 6, 8]
ARP = [8, 9, 10, 12]

A = ('D5:3 F5:1 E5:2 D5:2  C5:2 A4:2 C5:4  A#4:3 D5:1 F5:2 E5:2  E5:2 C#5:2 A4:4 '
     'D5:3 F5:1 A5:2 G5:2  F5:2 E5:2 C5:4  A#4:2 C5:2 D5:2 F5:2  E5:6 -:2 ')
B = ('F5:2 A5:2 G5:1 F5:1 E5:2  E5:2 G5:2 E5:1 D5:1 C5:2  D5:2 F5:2 D5:1 C5:1 A#4:2  C5:3 D5:1 E5:4 '
     'F5:2 A5:2 A#5:2 A5:2  G5:3 E5:1 C5:4  D5:2 E5:2 F5:2 G5:2  A5:4 E5:2 C#5:2')
ROOTS = ['D', 'A', 'A#', 'E', 'D', 'A', 'A#', 'E', 'D', 'C', 'A#', 'C', 'D', 'C', 'A#', 'E']
LOW = {'D': 'D3', 'A': 'A2', 'A#': 'A#2', 'E': 'E3', 'C': 'C3'}
CHORD = {'D': 'D4 F4 A4 F4', 'A': 'C4 E4 A4 E4', 'A#': 'D4 F4 A#4 F4', 'E': 'C#4 E4 G4 E4', 'C': 'C4 E4 G4 E4'}


def bass():
    return ' '.join(f'{LOW[r]}:2 {LOW[r]}:1 {LOW[r]}:1 {LOW[r]}:2 {LOW[r]}:2' for r in ROOTS)


def arpeggio():
    return ' '.join(f'{n}:1' for r in ROOTS for n in (CHORD[r] + ' ' + CHORD[r]).split())


def beat():
    out = []
    for e in range(len(ROOTS) * 8):
        env = [6, 9, 12, 15] if e % 4 == 2 else [11, 15]
        for i in range(T):
            out.append(([0xE4] if i == 0 else []) + (S.vol(3, env[i]) if i < len(env) else []))
    return out


def bake(frames):
    out = bytearray(); i = 0
    while i < len(frames):
        if not frames[i]:
            k = 0
            while i + 1 + k < len(frames) and not frames[i + 1 + k] and k < 127:
                k += 1
            out.append(0x80 | k); i += 1 + k
            continue
        f = frames[i]
        out += bytes([len(f)] + f + [0x40 | len(f)] + f + [0]); i += 1
    return bytes(out)


def main():
    song = S.mixe(S.voix(A + B, 0, LEAD, T), S.voix(bass(), 1, BASS, T), S.voix(arpeggio(), 2, ARP, T), beat())
    start = [[0x9F, 0xBF, 0xDF, 0xFF]] + [[]] * 15             # a short silence before the loop
    a, b = bake(start), bake(song)
    Path(__file__).with_name('song_stream.json').write_text(json.dumps(
        {'intro_frames': len(start), 'loop_frames': len(song), 'intro': a.hex(), 'loop': b.hex()}), encoding='ascii')
    print(len(song), 'frames,', len(a) + len(b), 'bytes, at most', max(2 * len(f) + 3 for f in song), 'in one frame')


if __name__ == '__main__':
    main()
