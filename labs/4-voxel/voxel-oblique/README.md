# Precomputed oblique view

The height map is projected once on the PC; the console scrolls the result at 60 fps and keeps the heights for the flight.

![Precomputed oblique view](screenshot.png)

- **Status:** emulator only
- **Controls:** D-pad: fly in 8 directions. A: missile. B: climb. Untouched for 5 s: demo.
- **ROM:** [roms/voxel-oblique.ngc](../../../roms/voxel-oblique.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#8-the-other-answer-precomputed-oblique-view)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-oblique` from the root

## Files

| File | Role |
|---|---|
| `monde.py` | used by the generator |
| `son_oblique.py` | used by the generator |
| `sprites.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
