# Choosing the origin of the tile grid

Shifting the grid by up to 7 pixels, and scrolling it back, lowers the number of tiles to compose, with a proven bound.

![Choosing the origin of the tile grid](screenshot.png)

- **Status:** emulator only
- **Controls:** A: shape. B: fixed grid / best origin / good-enough origin. LEFT / RIGHT: objects. UP / DOWN: layout. OPTION: freeze.
- **ROM:** [roms/grid-origin.ngc](../../../roms/grid-origin.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#5-software-sprites-in-a-tile-plane)
- **Build:** run `build.ps1` here, or `python build_all.py grid-origin` from the root

Uses the pattern atlas of [software-sprites](../software-sprites/).

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
