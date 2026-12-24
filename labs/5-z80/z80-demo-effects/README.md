# Demo effects on the Z80

Plasma, a winding tunnel, colour bars and a wavy scroller, all computed by the Z80 while it plays the music; the main CPU is left free.

![Demo effects on the Z80](screenshot.png)

- **Status:** emulator only
- **Controls:** Scenes loop (`ARRET` = the Z80 stops computing: reference of its idle time; `PLASMA`, `TUNNEL`, `BARRES` = bars). A: next scene.
- **ROM:** [roms/z80-demo-effects.ngc](../../../roms/z80-demo-effects.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#13-demo-effects-computed-by-the-z80)
- **Build:** run `build.ps1` here, or `python build_all.py z80-demo-effects` from the root

## How it is built

The pictures never change in video memory: colour and per-line scrolling make all the motion. Every frame the Z80 computes, double-buffered:

- a 152-line table (plane 2 horizontal and vertical scroll) for micro-DMA channel 0;
- 48 colours, copied to the palettes in VBlank (colour cycling);
- 152 backdrop colours for the bars (channel 1).

Tricks: the plasma has 18 levels and a tile's palette holds levels p..p+2; a tunnel pixel is (ring + sector) mod 3 and its palette is the distance band, so rotating the 3 colours moves forward; the map is one flipped quarter; lines are written by 8 unrolled `PUSH` with constants patched into the code (100 cycles a line).

| Scene | Z80 busy |
|---|---|
| plasma, tunnel | ~48 % |
| bars | ~57 % |
| worst image | 67.9 % |

Checked over 2 200 images: buffers equal to the Python model, palettes and pixels exact, music unchanged, no late frame.

## Files

| File | Role |
|---|---|
| `fx_art.py` | plasma, tunnel and text art |
| `generate.py` | the Z80 program (effects, music) and its Python model; writes `src/assets.h` |
| `src/main.c` | scenes, VBlank work |
| `src/dma2.asm` | the two per-line micro-DMA channels |
| `tools/` | build helpers and the font generator |
