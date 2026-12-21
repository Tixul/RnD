# The window as a free-form mask

The hardware window is rewritten on every line: lantern, iris wipe, wavy edges, coloured fog outside.

![The window as a free-form mask](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: next mode. B: text on / off.
- **ROM:** [roms/window-mask.ngc](../../../roms/window-mask.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#6-the-window-as-a-free-form-mask)
- **In a game:** [LANTERNE](../../../games/lanterne/), [TRAQUE](../../../games/traque/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py window-mask` from the root

Uses the picture prepared by [palette-bands-scrolling](../../2-colours/palette-bands-scrolling/).

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
