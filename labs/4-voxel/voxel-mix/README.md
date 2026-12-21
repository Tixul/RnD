# Dogfight, everything together

Four worlds, bosses, capsules, sounds, adaptive cost control at 30 fps.

![Dogfight, everything together](screenshot.png)

- **Status:** console, with a reservation (an earlier version works on a console but its scenery is hard to read; this version, reworked for that, has not been tried yet)
- **Controls:** D-pad: fly. A: fire. B: faster. OPTION: next world. Untouched for 5 s: demo.
- **ROM:** [roms/voxel-mix.ngc](../../../roms/voxel-mix.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#3-holding-the-frame-rate)
- **In a game:** [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-mix` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `mix.py` | used by the generator |
| `mondes.py` | used by the generator |
| `son_chasse.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
