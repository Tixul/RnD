# Bands and two planes, horizontal scrolling

A 256-pixel wide stage in four versions: 16 palettes, bands, bands + second plane, two planes alone.

![Bands and two planes, horizontal scrolling](screenshot.png)

- **Status:** console, with a reservation (the two-plane mode is perfect; a line is visible between bands)
- **Controls:** The modes follow each other automatically. A: next mode. B: text on / off.
- **ROM:** [roms/palette-bands-scrolling.ngc](../../../roms/palette-bands-scrolling.ngc)
- **How it works:** [More Colours](../../../docs/More-Colours.md#3-palette-bands-eight-palettes-per-tile-row)
- **In a game:** [CRÉPUSCULE](../../../games/crepuscule/)
- **Build:** run `build.ps1` here, or `python build_all.py palette-bands-scrolling` from the root

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `etude_deux_plans.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
