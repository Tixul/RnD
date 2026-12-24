# Two sampled voices, one per converter

A sampled melody at any pitch on one converter and sampled drums on the other, at the same time, by two micro-DMA channels.

![Two sampled voices](screenshot.png)

- **Status:** emulator only (also tells on a console which speaker 0xA3 really is: the emulator plays it on the right, the official sound documentation says left)
- **Controls:** A: both voices / melody only / drums only.
- **ROM:** [roms/two-voice-samples.ngc](../../../roms/two-voice-samples.ngc)
- **How it works:** [Sampled Audio Mixer](../../../docs/Sampled-Audio-Mixer.md#11-two-sampled-voices-one-per-converter)
- **Build:** run `build.ps1` here, or `python build_all.py two-voice-samples` from the root

## How it is built

- Melody: channel 0 on INT5 (the Z80 writes 0xC000 at the pitch rate) to 0xA3; two instruments (`PLUCK`, `VOIX` = voice).
- Drums: channel 1 on Timer2 (fixed 8 kHz) to 0xA2.
- Both in **byte** mode (mode 8, source + 1).
- Arming one voice must not disturb the other: each arming clears only **its own** pending request (INT5 or Timer2).
- Tuning: the Z80 period moves in steps of 4 cycles; the instruments are recorded at 8 325 Hz, which keeps the error under 7 hundredths of a semitone (18 at 8 000 Hz).

Checked: melody 68 notes, drums 89, every note the one of the score, bytes exact, a muted voice writes nothing.

## Files

| File | Role |
|---|---|
| `generate.py` | the instruments (made by program), the Z80 player and score (design in its docstring) |
| `src/dac.asm` | arming of the two micro-DMA channels |
| `src/main.c` | voices on / off, VBlank work, the screen |
| `tools/` | build helpers and the font generator |
