# Four colours changed on every line

Two DMA channels rewrite 4 palette colours per scanline: 567 colours on one screen.

![Four colours changed on every line](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: next mode (fixed palettes / one channel / two channels). B: freeze.
- **ROM:** [roms/two-dma-colours.ngc](../../../roms/two-dma-colours.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#5-four-palette-colours-per-line--567-colours-on-screen)
- **In a game:** [CAP COUCHANT](../../../games/cap-couchant/), [VIRAGE](../../../games/virage/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py two-dma-colours` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
