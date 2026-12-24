# A textured cube

A die turning on three axes, its six faces textured (lit and shaded versions), drawn by the main CPU in 80 columns of 2 pixels into the tiles of the hidden plane. Edges are walked with quotient and remainder (no division per column), then one affine span per column.

![A textured cube](screenshot.png)

- **Status:** emulator only (every image checked against a Python twin)
- **Controls:** D-pad: turn the die (stops the demonstration). A / B: nearer / farther. 6 s untouched: the demonstration. Top left: scanlines used by the last image (a frame is 199); top right: images per second.
- **ROM:** [roms/textured-cube.ngc](../../../roms/textured-cube.ngc)
- **How it works:** [Real-Time Rendering](../../../docs/Realtime-Rendering.md#14-textured-polygons)
- **Build:** run `build.ps1` here, or `python build_all.py textured-cube` from the root

## Numbers

From 530 scanlines per image (15-20 fps) to a median of 354: 72 % of the images at 30 fps, the rest at 20.

## Files

| File | Role |
|---|---|
| `gen.py` | the 12 face textures, palettes, sine table, backdrop gradient -> `src/gen.h` |
| `src/cube.asm` | rotation, projection, edges, spans, clearing; runs from RAM |
| `src/dma1.asm` | the per-line backdrop colour by micro-DMA |
| `src/main.c` | set-up, demonstration, pad, swap of the planes |
| `tools/` | build helpers |

On-screen texts are in French.
