# Sliding doors in the ray-cast maze

Twelve metal doors in the maze of [raycaster-objects](../raycaster-objects/): a thin wall in the middle of its cell that slides into the side wall when you come near, the corridor seen through the opening, framed walls on both sides. The grid stepping is unchanged: a door cell is tested at the hit, and the ray goes on through the opening.

![Sliding doors in the ray-cast maze](screenshot.png)

- **Status:** emulator only (every image checked against a Python twin, doors included)
- **Controls:** The demonstration runs at start. D-pad up / down: walk forward / back, left / right: turn; B held + left / right: strafe; A held: run. 6 s untouched: the demonstration again. Top left: scanlines used by the last image (a frame is 199); top right: images per second.
- **ROM:** [roms/raycaster-doors.ngc](../../../roms/raycaster-doors.ngc)
- **How it works:** [Real-Time Rendering](../../../docs/Realtime-Rendering.md#13-sliding-doors)
- **Build:** run `build.ps1` here, or `python build_all.py raycaster-doors` from the root

## Numbers

Over 7 200 frames: 1 786 images at 30 fps and 1 186 at 20 (demonstration); two gains found here (inline shift, far objects skipped) also apply to the two previous labs.

## Files

| File | Role |
|---|---|
| `gen.py` | the maze with its doors, textures (door and frame included), palettes, tables -> `src/gen.h` |
| `src/ray.asm` | rays with door cells, objects, columns; runs from RAM |
| `src/dma1.asm` | the per-line backdrop colour by micro-DMA |
| `src/main.c` | set-up, demonstration (waits at the doors), opening and closing, collisions |
| `tools/` | build helpers |

On-screen texts are in French.
