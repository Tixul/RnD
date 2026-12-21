# Four worlds

Canyon, moon, volcano and night city: one material per world.

![Four worlds](screenshot.png)

- **Status:** console, inside a mix (through an earlier version of voxel-mix)
- **Controls:** D-pad: fly. A: fire. B: faster. OPTION: next world. Untouched for 5 s: demo.
- **ROM:** [roms/voxel-worlds.ngc](../../../roms/voxel-worlds.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#5-making-it-readable)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-worlds` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `mondes.py` | used by the generator |
| `son_chasse.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
