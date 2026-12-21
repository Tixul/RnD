# Everything at once

Z80 road and music, two per-line DMA flows, two scaled rivals and the mixer: engine, tyres, passing cars.

![Everything at once](screenshot.png)

- **Status:** console
- **Controls:** One lap, looping. A: next segment. OPTION: sampled sounds on / off.
- **ROM:** [roms/full-mix-racer.ngc](../../../roms/full-mix-racer.ngc)
- **How it works:** [Sampled Audio Mixer](../../../docs/Sampled-Audio-Mixer.md#6-cost-and-priorities)
- **In a game:** [PLEIN GAZ](../../../games/plein-gaz/)
- **Build:** run `build.ps1` here, or `python build_all.py full-mix-racer` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
