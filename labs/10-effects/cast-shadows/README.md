# Cast shadows

A torch-lit dungeon seen from above: the walls stop the light, the cells already seen stay in a dim grey-blue, and braziers light their own rooms. Only the palette bits of the map change.

![Cast shadows](screenshot.png)

- **Status:** emulator only
- **Controls:** the hero walks a demo route; the cross takes over and walks (walls block).
- **ROM:** [roms/cast-shadows.ngc](../../../roms/cast-shadows.ngc)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#5-cast-shadows-and-fog-of-war)
- **Build:** run `build.ps1` here, or `python build_all.py cast-shadows` from the root.

## How it is built

- Plane 2 = the dungeon. Each cell takes the palette of its light level: 16 palettes = 0 black, 1 "already seen", 2..15 torch. Only the high byte of the 380 map words changes, in the VBlank.
- **Ray tree** (`generate.py`): each offset (dx, dy) within 8.75 cells gets 2 parents, the cell just before it on the segment from the torch, shifted by +/- 0.3 cell across. Sorted by distance, so the parents are always done first. Seen = seen(parent 1) or seen(parent 2), through a parent that is not opaque.
- Offsets are **signed 16-bit indexes** into bordered buffers (38 x 37, walls all around): the CPU's signed `(xix + wa)` addressing is exactly what is needed.
- Bit 0 of a cell = lets light through (fixed), bit 1 = seen this frame. An opaque cell never gets bit 1, so nothing has to be cleared.
- Light levels: 2 flickers x 64 torch positions inside its cell = 128 tables (31 KB of ROM). Braziers use the same tree, computed in advance; the fog of war BASE = braziers or 1.
- The pass is fused: it writes OUT = max(level, BASE) and marks the explored cells; OUT is a copy of BASE beforehand (`ldirw`, 10 words per row).

| Version | Cost | Frames per second |
|---|---|---|
| tree pass, then a pass over the 380 cells | 189 lines | 30 |
| fused pass, radius 8 | at most 104 lines | 60, no frame lost |

A single 1 406-byte `ldir` (clearing the fog) delays the VBlank interrupt by about 38 lines: short copies only.

Checked over 2 680 images, pixel by pixel against the exact model (1 264 states): no difference. Walking with the cross is tested against the walls.

## Files

| File | Role |
|---|---|
| `generate.py` | the dungeon, the ray tree, light tables, braziers, the demo walk, the exact model |
| `src/ombre.asm` | the fused ray-tree pass (`fov`) and the map writer (`mapw`) |
| `src/main.c` | torch, hero, frame loop, VBlank work |
| `tools/` | build helpers and the font generator |
