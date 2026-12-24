# Dynamic lighting by palette

A wall and a door lit by a moving lantern without redrawing a single tile: the tiles hold the orientation of the relief, the 16 palettes of a plane are 16 light zones.

![Dynamic lighting by palette](screenshot.png)

- **Status:** emulator only
- **Controls:** Modes loop: `TORCHE` (flicker), `CRISTAL` (cold pulse), `ORAGE` (lightning through a window), `SOLEIL` (a sun crosses the sky), `ZONES` (each zone in its own hue). Cross: move the lantern (it walks alone after 2 s). A: next mode.
- **ROM:** [roms/palette-lighting.ngc](../../../roms/palette-lighting.ngc)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#2-dynamic-lighting-by-palette)
- **Build:** run `build.ps1` here, or `python build_all.py palette-lighting` from the root. Needs scikit-learn.

## How it is built

- Tile colour 0 = a transparent joint, 1 = slope towards the upper left, 2 = face, 3 = slope towards the lower right.
- The 16 zones are a k-means of the light triplets (upper-left slope, face, lower-right slope) over every cell-to-lantern offset; a 24 KB ROM table gives the zone of a cell for an offset.
- Each VBlank: 128 colours copied from ROM (`ldirw`), then only the **high byte** of the 380 wall cells and 53 door cells is rewritten (palette bits); no tile is ever flipped, a flipped relief would be lit backwards.
- The cell loop is unrolled (2 instructions per cell) and copied to RAM.

| Where the cell loop runs | Cost per image |
|---|---|
| ROM | 88 lines (overflows the VBlank) |
| RAM, high byte only | 30 lines (36 at worst) when the lantern moves, 10 when it does not |

Checked over 2 970 images pixel by pixel: no difference.

## Files

| File | Role |
|---|---|
| `scene.py` | the wall and door relief, the light zones (k-means) |
| `generate.py` | palettes per mode and level, the zone table, the unrolled cell loop `src/zones.asm` |
| `z80_music.asm` | the music player for the Z80 |
| `src/main.c` | modes, lantern, VBlank work |
| `tools/` | build helpers and the font generator |
