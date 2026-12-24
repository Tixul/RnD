# A world eight times larger

The seaplane game of [voxel-seaplane](../voxel-seaplane/) on a world of 4096 x 2048 pixels instead of 1024 x 1024, in a 4 MB ROM. The tiles do not compress; the occlusion table does (2.06 MB to 789 KB, decoded in fast RAM). Eight times is the ceiling of a 4 MB ROM.

![A world eight times larger](screenshot.png)

- **Status:** emulator only
- **Controls:** Menu: up / down, A to take off. In flight: D-pad gives the direction, A climbs, B dives, OPTION: high or low clouds. 6 s untouched in the menu: demonstration of the three events.
- **ROM:** [roms/voxel-giant-diorama.ngc](../../../roms/voxel-giant-diorama.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#84-a-world-eight-times-larger)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-giant-diorama` from the root

## Numbers

Every frame, the 21 x 20 cells under the camera are compared with the generated world; in a "tour" mode the plane covers the whole surface: 12 959 frames, every cell seen, none wrong. Drawing median 66 scanlines, worst 114.

## Files

| File | Role |
|---|---|
| `monde.py` | the world rendered offline, with a size factor (MONDE_FX x MONDE_FY, default 4 x 2 = the delivered ROM); placement in the two ROM chips |
| `d1_vues.py` | the rendering toolbox used by `monde.py` |
| `avion.py` | the seaplane, redrawn from a 3D mock-up |
| `perso.py` | crystals, shadow, interface tiles |
| `src/` | the game; `masque.asm` hides the plane behind the scenery, `blit.asm` streams the tiles |
| `tools/` | build helpers, font, flying events, clouds |

On-screen texts are in French.
