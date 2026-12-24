# A ray-cast maze

A maze in the style of the early-1990s first-person shooters: textured walls over the whole width of the screen, no tearing, a locked 30 fps. 40 rays of 4 pixels, each ray one byte per tile row; the two planes are a double buffer; ceiling and floor are the backdrop colour changed on every line by micro-DMA.

![A ray-cast maze](screenshot.png)

- **Status:** emulator only (every image checked against a Python twin)
- **Controls:** The demonstration runs at start. D-pad up / down: walk forward / back, left / right: turn; B held + left / right: strafe; A held: run. 6 s untouched: the demonstration again. Top left: scanlines used by the last image (a frame is 199); top right: images per second.
- **ROM:** [roms/raycaster.ngc](../../../roms/raycaster.ngc)
- **How it works:** [Real-Time Rendering](../../../docs/Realtime-Rendering.md#11-a-ray-cast-maze)
- **Build:** run `build.ps1` here, or `python build_all.py raycaster` from the root

## Numbers

| Version | Scanlines per image |
|---|---|
| first draft in C | 640 |
| assembly in RAM | median 334 (demo), 357 against the walls, peak 398 |

Over 7 200 frames the demonstration shows 3 570 images at 30 fps and 13 at 20.

## Files

| File | Role |
|---|---|
| `gen.py` | the maze, the 4 wall textures (16 x 16, 3 colours), the 16 palettes, the per-distance tables, the backdrop gradient -> `src/gen.h` |
| `src/ray.asm` | rays (grid stepping), preparation of the columns, drawing into the hidden plane; runs from RAM |
| `src/dma1.asm` | the per-line backdrop colour by micro-DMA |
| `src/main.c` | set-up, demonstration, pad, swap of the two planes |
| `tools/` | build helpers |

On-screen texts are in French.
