# Palette recycling, one channel

The first step: one DMA channel recycles palette entries per line, by words or double words.

![Palette recycling, one channel](screenshot.png)

- **Status:** emulator only (the two-channel version is the one seen on a console)
- **Controls:** A: static / word DMA / double-word DMA. B: extra memory reads, to load the bus.
- **ROM:** [roms/one-dma-colours.ngc](../../../roms/one-dma-colours.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#5-four-palette-colours-per-line--567-colours-on-screen)
- **Build:** run `build.ps1` here, or `python build_all.py one-dma-colours` from the root

## Files

| File | Role |
|---|---|
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
