# First flight over a relief

The base engine: 40 columns, thresholds instead of projections, 30 fps.

![First flight over a relief](screenshot.png)

- **Status:** console, inside a mix (through an earlier version of voxel-mix)
- **Controls:** LEFT / RIGHT: turn. UP / DOWN: climb, dive. A: faster. B: slower. Untouched for 5 s: autopilot.
- **ROM:** [roms/voxel-flight.ngc](../../../roms/voxel-flight.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#1-world-and-screen)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-flight` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
