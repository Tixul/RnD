# Stereo samples by micro-DMA

8 kHz stereo PCM without any CPU work per sample, with the Z80 playing music.

![Stereo samples by micro-DMA](screenshot.png)

- **Status:** console
- **Controls:** The modes follow each other automatically. A: change the sample clock. B: restart the phase.
- **ROM:** [roms/dac-stream.ngc](../../../roms/dac-stream.ngc)
- **How it works:** [Audio](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/04_Audio/Audio.md)
- **In a game:** [SPECTRE](../../../games/spectre/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py dac-stream` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
