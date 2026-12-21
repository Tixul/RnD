# Five-voice stereo mixer

Five sampled voices mixed by the main CPU in 20 ms blocks and played by DMA.

![Five-voice stereo mixer](screenshot.png)

- **Status:** console, inside a mix (through full-mix-racer)
- **Controls:** A: laser. B: explosion. OPTION: next mode.
- **ROM:** [roms/pcm-mixer.ngc](../../../roms/pcm-mixer.ngc)
- **How it works:** [Sampled Audio Mixer](../../../docs/Sampled-Audio-Mixer.md#1-architecture)
- **In a game:** [ÉCLAT](../../../games/eclat/), [PLEIN GAZ](../../../games/plein-gaz/)
- **Build:** run `build.ps1` here, or `python build_all.py pcm-mixer` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
