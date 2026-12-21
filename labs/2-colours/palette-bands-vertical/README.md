# Bands with fine vertical scrolling

The band interrupts follow the tile rows pixel by pixel while the picture scrolls vertically.

![Bands with fine vertical scrolling](screenshot.png)

- **Status:** console
- **Controls:** The modes follow each other automatically. A: other mode. B: text on / off.
- **ROM:** [roms/palette-bands-vertical.ngc](../../../roms/palette-bands-vertical.ngc)
- **How it works:** [More Colours](../../../docs/More-Colours.md#4-bands-with-fine-vertical-scrolling)
- **In a game:** [ÉCLAT](../../../games/eclat/)
- **Build:** run `build.ps1` here, or `python build_all.py palette-bands-vertical` from the root

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
