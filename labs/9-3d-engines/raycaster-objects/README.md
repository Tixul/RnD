# Objects in the ray-cast maze

The maze of [raycaster](../raycaster/) with 16 scaled objects hidden by the walls ray by ray: four flying eyes that wander, six barrels and six braziers at the end of the dead ends. No hardware sprite: the objects are drawn into the wall tile columns, the wall distance of each ray serving as a depth buffer.

![Objects in the ray-cast maze](screenshot.png)

- **Status:** emulator only (every image checked against a Python twin, walls and objects)
- **Controls:** The demonstration runs at start. D-pad up / down: walk forward / back, left / right: turn; B held + left / right: strafe; A held: run. 6 s untouched: the demonstration again. Top left: scanlines used by the last image (a frame is 199); top right: images per second.
- **ROM:** [roms/raycaster-objects.ngc](../../../roms/raycaster-objects.ngc)
- **How it works:** [Real-Time Rendering](../../../docs/Realtime-Rendering.md#12-objects-in-the-maze)
- **Build:** run `build.ps1` here, or `python build_all.py raycaster-objects` from the root

## Numbers

| Scene | Scanlines per image |
|---|---|
| no object in view | ~400 |
| an object at 0.75 cell | 500-560 (20 fps) |
| an eye against the camera | ~690 |

Known defect: one palette per 8 x 8 tile, so the wall pixels of a tile touched by an object take its colours.

## Files

| File | Role |
|---|---|
| `gen.py` | the maze, wall and object textures, palettes, tables, placement of the objects -> `src/gen.h` |
| `src/ray.asm` | rays, object projection and sorting, columns with walls and objects; runs from RAM |
| `src/dma1.asm` | the per-line backdrop colour by micro-DMA |
| `src/main.c` | set-up, demonstration, the wandering eyes, pad, swap of the planes |
| `tools/` | build helpers |

On-screen texts are in French.
