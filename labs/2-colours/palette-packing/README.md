# More colour combinations in 16 palettes

A compiler that splits sprites and packs their colours so that more combinations fit in 16 palettes.

![More colour combinations in 16 palettes](screenshot.png)

- **Status:** emulator only
- **Controls:** A: next scene. B: freeze. LEFT / RIGHT: page. UP: automatic pages on / off.
- **ROM:** [roms/palette-packing.ngc](../../../roms/palette-packing.ngc)
- **How it works:** [More Colours](../../../docs/More-Colours.md#8-fitting-more-colour-combinations-into-16-palettes)
- **Build:** run `build.ps1` here, or `python build_all.py palette-packing` from the root

## Files

| File | Role |
|---|---|
| `compile.py` | the palette compiler |
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
