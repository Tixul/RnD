# Water reflection

A sunset landscape mirrored in a lake that ripples line by line; the Z80 computes the ripples (and plays the music), the main CPU is left free.

![Water reflection](screenshot.png)

- **Status:** emulator only
- **Controls:** Phases loop (`ARRET` = the Z80 stops computing: reference of its idle time). A: next phase. Left / right: move the view.
- **ROM:** [roms/water-reflection.ngc](../../../roms/water-reflection.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#11-a-rippling-reflection-computed-by-the-z80)
- **Build:** run `build.ps1` here, or `python build_all.py water-reflection` from the root

## How it is built

- Plane 2 = the panorama (256 x 80, drawn by program: sun, clouds, mountains, pines, a castle; 152 tiles, 9 palettes).
- Plane 1 = the same tiles with darker, bluer palettes, stored **already upside down** in its map (rows 10..19, vertical flip bit): a ripple is just a vertical scroll of `-dv`, no mirror line to compute.
- Micro-DMA channel 0 (H-blank) writes plane 1's scroll from the Z80's 152-line table; channel 1 (Timer1 in cascade) writes the backdrop colour from a ROM table (sky, tinted sky).
- The Z80 writes 72 unrolled lines with `PUSH` (105 cycles a line); one 16-bit accumulator per axis whose high byte *is* the table index.

| | Z80 busy (worst) | Main CPU |
|---|---|---|
| first version (mirror line computed per line) | 77 % | free |
| this version | 21.7 % (about 10 % on average) | free |

Checked over 1 800 images: tables equal to the Python model, pixels exact, music unchanged, no late Z80 frame. Price: the mirrored backdrop does not ripple (fixed ROM table), only the landscape pixels do.

## Files

| File | Role |
|---|---|
| `scene.py` | the landscape, drawn by program |
| `generate.py` | the Z80 program (ripples, music), tiles, maps, palettes; writes `src/assets.h` |
| `src/main.c` | phases, VBlank work, the screen |
| `src/dma2.asm` | the two per-line micro-DMA channels |
| `tools/` | build helpers and the font generator |
