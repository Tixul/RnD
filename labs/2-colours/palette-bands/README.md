# Palette bands

Eight fresh palettes for every row of tiles: about three times more colours, and the game keeps most of its CPU.

![Palette bands](screenshot.png)

- **Status:** emulator only (the scrolling version is the one seen on a console)
- **Controls:** The modes follow each other automatically. A: other mode. B: text on / off.
- **ROM:** [roms/palette-bands.ngc](../../../roms/palette-bands.ngc)
- **How it works:** [More Colours](../../../docs/More-Colours.md#3-palette-bands-eight-palettes-per-tile-row)
- **In a game:** [LES 5 ERREURS](../../../games/cinq-erreurs/)
- **Build:** run `build.ps1` here, or `python build_all.py palette-bands` from the root

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
