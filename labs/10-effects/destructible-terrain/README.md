# Terrain destroyed to the pixel

A 1024 x 152 landscape that bombs carve to the pixel, scrolled at 60 fps on a tile machine. Every screen cell owns a fixed tile slot; a damaged cell gets its own copy of the tile in a pool in RAM (copy on write), carved by row masks with a burnt rim; holes show the parallax mountains of the other plane.

![Terrain destroyed to the pixel](screenshot.png)

- **Status:** emulator only (every explosion replayed by a Python twin)
- **Controls:** D-pad left / right: the aiming mark (the camera follows). A: bomb, B: big bomb, OPTION: new terrain. 6 s untouched: the demonstration. Bottom right: tiles used in the RAM pool, out of 254.
- **ROM:** [roms/destructible-terrain.ngc](../../../roms/destructible-terrain.ngc)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#7-terrain-destroyed-to-the-pixel)
- **Build:** run `build.ps1` here, or `python build_all.py destructible-terrain` from the root

## Numbers

Median loop 31 scanlines, 96 during an explosion (carving is spread over the next frames, behind the blast); 1 lost frame in 2 983.

## Files

| File | Role |
|---|---|
| `terrain.py` | the landscape (grass, earth, rock, caves), shared tiles, palettes, the background -> `src/terrain.h` |
| `src/main.c` | scrolling, cell slots, tile pool, explosion queue, bombs and marbles that roll on the pixels |
| `src/blit.asm` | column copies and carving masks; runs from RAM |
| `tools/` | build helpers |

On-screen texts are in French.
