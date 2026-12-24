# True transparency

Four see-through shapes glide over a scrolling scenery, each one tinting the pixels behind it: the console cannot blend colours, so the plane in front shows the scenery's own pixels with a tinted palette.

![True transparency](screenshot.png)

- **Status:** emulator only
- **Controls:** none: the scenery scrolls and the four shapes (a light, a stained glass, a bubble, a shadow) move on their own.
- **ROM:** [roms/true-transparency.ngc](../../../roms/true-transparency.ngc)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#3-true-transparency-to-the-pixel)
- **Build:** run `build.ps1` here, or `python build_all.py true-transparency` from the root.

## How it is built

- Plane 2 = the scenery, 4 palettes. Plane 1 palette `4 t + k` = scenery palette `k` seen through tint `t` (4 tints x 4 palettes = 16).
- A cell fully inside a shape = the scenery tile itself with a tinted palette. An edge cell = a composed tile: the scenery rows AND the shape's coverage, colour 0 outside the shape (transparent).
- One cell has one palette, so two shapes never share a cell: each shape keeps its own horizontal band.
- The coverage depends only on `((x0 + sx) & 7, y0 & 7)`: `generate.py` lists, for every shape and every offset, its cells (offset, ready mask or FULL) with the **map address** already computed.
- `ovl.asm` composes an edge tile with 8 x (`ld` / `and` / `ld`) into the pool not shown (double buffer of 2 x 182 tiles); the map is written in the VBlank in 3-4 instructions per cell.

| Version | Frames per second |
|---|---|
| C only | 12 |
| C with per-offset tables | 30 |
| assembler composition loop | 47 |
| + map in the VBlank in assembler, ready addresses | 60, no frame lost |

Checked over 680 images, pixel by pixel against the composition of `generate.py` (256 positions): no difference. The margin is tight (12 wait loops at worst): on the console, watch for lost frames.

## Files

| File | Role |
|---|---|
| `generate.py` | scenery, tints, shapes and their motion, the per-offset cell lists, the exact expected picture |
| `src/ovl.asm` | edge-tile composition and the map writer |
| `src/main.c` | frame loop, double buffer, VBlank work |
| `tools/` | build helpers and the font generator |
