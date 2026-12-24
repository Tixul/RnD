# A sampler clocked by the Z80

Sampled drums, toms and orchestra hits at any pitch: every write of the sound CPU to one address sends one sample to the converter through a micro-DMA channel, so the Z80 chooses the rate, that is the pitch.

![A sampler clocked by the Z80](screenshot.png)

- **Status:** emulator only (to confirm on a console: the Z80 interrupt line starting a micro-DMA)
- **Controls:** A: clock = Z80 (INT5, any pitch) / Timer2 at a fixed 8 kHz (the fallback, proven on a console by [dac-stream](../dac-stream)). On screen: the clock (`HORLOGE`), the last sample (`ECHANTILLON`), DMA words left (`DMA RESTE`), the song step (`PAS`).
- **ROM:** [roms/z80-dac-samples.ngc](../../../roms/z80-dac-samples.ngc)
- **How it works:** [Sampled Audio Mixer](../../../docs/Sampled-Audio-Mixer.md#10-a-sampler-clocked-by-the-z80)
- **Build:** run `build.ps1` here, or `python build_all.py z80-dac-samples` from the root

## How it is built

- Micro-DMA channel 0 (mode 9: word, source + 1, to 0xA2 = both converters) is started by vector 0x0C = INT5: each Z80 write to 0xC000 sends one sample. `INTE45` keeps the VBlank level and gives INT5 level 0, so the main CPU never takes that interrupt itself.
- Counted Z80 loop (`ld (0xC000),a`, tick test, `djnz`, `jp (hl)` into a slide of `nop`): period = 95 + 13(b - 1) + 4n Z80 cycles, 6.0 to 14.2 kHz in steps of 4 cycles.
- The Z80 reads the score (drums and pitched samples, PSG bass and lead) and posts the next sample; the main CPU arms the channel in VBlank when it changes.

Checked: 95 notes (132 823 converter writes), every note is its sample in order from the first byte, speed within 0.93 %.

## Files

| File | Role |
|---|---|
| `generate.py` | the samples (made by program), the Z80 player and score (design in its docstring) |
| `src/dac.asm` | arming of the micro-DMA channel |
| `src/main.c` | VBlank work, the screen |
| `tools/` | build helpers and the font generator |
