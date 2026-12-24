# Sound effects over the Z80 music

Sound effects mixed into the music by the sound CPU itself: an effect takes a PSG channel for a moment, the music gets it back exactly where it should be.

![Sound effects over the Z80 music](screenshot.png)

- **Status:** emulator only
- **Controls:** A: jump, B: coin, up: laser, down: explosion, OPTION: shot, left / right: coin on the left / right speaker only. Untouched for 3 s: a demo sequence (two effects at once included).
- **ROM:** [roms/z80-sound-effects.ngc](../../../roms/z80-sound-effects.ngc)
- **How it works:** [Sampled Audio Mixer](../../../docs/Sampled-Audio-Mixer.md#9-sound-effects-over-the-z80-music)
- **Build:** run `build.ps1` here, or `python build_all.py z80-sound-effects` from the root

## How it is built

- The music player sends every music byte through one routine that keeps **shadow registers** per port: the last latch byte of each register, the data byte that followed it, the register latched last.
- If the channel is owned by an effect, the byte does not reach the PSG. When the effect ends, the channel gets its latch, note data and volume back, on both ports.
- Two slots (tone channel 3, noise). The main CPU only posts "effect k" in the Z80 RAM, before it writes the frame tick.
- Effects are PSG write streams in the same format as the music (7 effects = 1 058 bytes). Stereo = different volumes per port.

Checked: 8 840 PSG writes equal to a Python model of the driver (61 effects, 7 overlapping); with no effect the output equals the plain music player. Z80 busy 26 % at worst, never late.

## Files

| File | Role |
|---|---|
| `generate.py` | the Z80 driver (design in its docstring), the effects, its Python model |
| `src/main.c` | buttons, demo sequence, request log |
| `tools/` | build helpers and the font generator |
