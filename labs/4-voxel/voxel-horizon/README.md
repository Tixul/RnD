# A lower horizon to walk in

The textured voxel engine with the camera brought down to walking height: the horizon drops to line 62 and the adventurer, seen from behind, looks for crystals on the ground.

![A lower horizon to walk in](screenshot.png)

- **Status:** emulator only
- **Controls:** Title: D-pad switches the island (morning / evening), A or B start. Walking: UP walk, DOWN step back, LEFT / RIGHT turn, A jump (a step of 5; steps of 2 are climbed by walking; water stops you). Goal: the 6 crystals, then the target (the arrow at the top shows where). Untouched for 7 s on the title: demo.
- **ROM:** [roms/voxel-horizon.ngc](../../../roms/voxel-horizon.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#72-a-lower-horizon-to-walk-in)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-horizon` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | tables and an exact Python twin of the engine |
| `outils_relief.py` | used by `generate.py`: noise and relief helpers |
| `epreuves.py` | the islands: runway, target, crystals reachable on foot |
| `peinture.py` | the fine 512 x 512 texture and the distant map of each island |
| `decor.py` | trees, houses and boats standing on the islands |
| `p02_aventurier.py` | the adventurer, drawn by hand pixel by pixel (seen from behind here) |
| `sprite_ngpc.py` | used by `p02_aventurier.py`: layered sprite helper |
| `son_lisible.py` | the music and sound effects, played by the Z80 |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators (`make_data.py` data, `gen_vox.py` the kernel `src/vox.asm`, `make_font.py` the font, not run by the build) |
