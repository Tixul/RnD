# A diorama that turns by quarters

The seaplane world seen from four angles: the same square ground rendered four times on the PC, OPTION turns by a quarter. The plane keeps its place on the ground and its true heading; the turn takes about five black frames while 420 tiles are reloaded.

![A diorama that turns by quarters](screenshot.png)

- **Status:** emulator only
- **Controls:** Menu: up / down, A to take off. In flight: D-pad gives the direction, A climbs, B dives, OPTION turns by a quarter. 6 s untouched in the menu: demonstration (it turns by itself).
- **ROM:** [roms/voxel-turning-diorama.ngc](../../../roms/voxel-turning-diorama.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#85-a-diorama-that-turns-by-quarters)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-turning-diorama` from the root

## Numbers

Scenery checked without a fault over 14 quarter turns in the demonstration and 20 with random input; plane masking 9 673 frames exact. Outside the turns, 9 lost frames in 7 500.

## Files

| File | Role |
|---|---|
| `monde.py` | the world rendered offline in its four views |
| `d1_vues.py` | the rendering toolbox used by `monde.py` |
| `avion.py` | the seaplane, redrawn from a 3D mock-up |
| `perso.py` | crystals, shadow, interface tiles |
| `src/` | the game; quarter turn in `main.c` |
| `tools/` | build helpers, font, flying events, clouds |

On-screen texts are in French.
