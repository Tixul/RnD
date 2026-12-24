# The Z80 gets a DAC: a wavetable synth

The sound CPU computes a 4-voice wavetable synthesizer and sends each stereo sample to the digital-to-analogue converters through a micro-DMA channel; the main CPU does nothing per sample.

![The Z80 gets a DAC](screenshot.png)

- **Status:** emulator only (to confirm on a console: the Z80 interrupt line starting a micro-DMA, and a DMA that reads the Z80 RAM)
- **Controls:** Plays alone. On screen: transfers per frame (`DMA/IMAGE`, about 112), the song step (`PAS`), a volume bar per voice (`BASSE` bass, `CHANT` lead, `ARPEGE`, `ECHO D` echo on the right, `BRUIT` noise).
- **ROM:** [roms/z80-synth.ngc](../../../roms/z80-synth.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#14-the-z80-gets-a-dac-a-wavetable-synth)
- **Build:** run `build.ps1` here, or `python build_all.py z80-synth` from the root

## How it is built

- The Z80 writes a stereo sample (a word at 0x0F80 of its RAM), then writes 0xC000, which raises INT5 on the main CPU side; micro-DMA channel 0 is armed on that vector in mode 0x11 (word, source **and** destination fixed) and copies 0x7F80 to 0xA2 / 0xA3.
- The main CPU arms the channel once and reloads its count in each VBlank.
- 4 voices from wave tables: 16-bit phase in self-modified immediates, pages of 256 bytes = 16 volumes x 16 steps. Right = bass + arpeggio + echo, left = bass + arpeggio + lead.
- 450 Z80 cycles per sample = 6 827 Hz.
- The per-frame work (3 envelopes, the echo ring, noise, song step) is **spread** over 11 small tasks, one after each sample (a self-modified `jp`): the worst sample is 70 % longer instead of about 5 samples missing 60 times a second (an audible buzz).

Checked: 121 554 samples equal to the Python model.

## Files

| File | Role |
|---|---|
| `generate.py` | the Z80 synth (design in its docstring), its Python model, the song |
| `src/dac.asm` | arming of the micro-DMA channel |
| `src/main.c` | the screen, the per-frame count |
| `tools/` | build helpers and the font generator |
