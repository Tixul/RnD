# Dogfight over the relief

Enemies are cut out pixel by pixel by the mountains in front of them; scaled sprites, radar, sound.

![Dogfight over the relief](screenshot.png)

- **Status:** console, inside a mix (through an earlier version of voxel-mix)
- **Controls:** LEFT / RIGHT: turn. UP / DOWN: climb, dive. A: fire. B: faster. Untouched for 5 s: demo.
- **ROM:** [roms/voxel-combat.ngc](../../../roms/voxel-combat.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#4-objects-in-the-relief)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-combat` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `son_chasse.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
