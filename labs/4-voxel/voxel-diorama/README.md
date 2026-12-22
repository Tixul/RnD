# A prerendered diorama to walk in

The relief is rendered once on the PC in a 3/4 view; an adventurer walks, climbs and jumps in it, hidden to the pixel by whatever stands in front of him.

![A prerendered diorama to walk in](screenshot.png)

- **Status:** emulator only
- **Controls:** D-pad: walk in 8 directions. A: jump (one cliff terrace at a time). Goal: the 12 crystals; the orange arrow points to the nearest one when none is on screen. Untouched for 6 s: demo.
- **ROM:** [roms/voxel-diorama.ngc](../../../roms/voxel-diorama.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#81-the-diorama-a-prerendered-world-to-live-in)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-diorama` from the root. `monde.py` also needs `numba`; it runs only when `build/tuiles.bin` is missing, or with `build.ps1 monde`.

On screen: terraced relief with sun, cast shadows and outlines, villages with smoking chimneys, a cloud on the second plane that drifts with the wind and drops its shadow on the ground, water whose ripples and foam breathe through the palettes.

## Files

| File | Role |
|---|---|
| `monde.py` | renders the world once: tiles, map, palettes, height map, occlusion table, paths of the demo |
| `d1_vues.py` | used by `monde.py`: terrain, trees, 3/4 projection, NGPC palette fitting |
| `perso.py` | the actor (layers + silhouette), crystal, shadow, arrow |
| `p02_aventurier.py` | the adventurer, drawn by hand pixel by pixel |
| `sprite_ngpc.py` | used by `p02_aventurier.py`: layered sprite helper |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators (`nuages.py` writes `src/nuages.h`, the cloud and the smoke; it is not run by the build) |
