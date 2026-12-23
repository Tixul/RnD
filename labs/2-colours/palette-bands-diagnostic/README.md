# Where does the line between bands come from?

Four variants of the same picture, made to isolate the defect seen on a console.

![Where does the line between bands come from?](screenshot.png)

- **Status:** console (runs; which variants show the line is not reported yet)
- **Controls:** The modes follow each other automatically. A: next variant. B: text on / off.
- **ROM:** [roms/palette-bands-diagnostic.ngc](../../../roms/palette-bands-diagnostic.ngc)
- **How it works:** [More Colours](../../../docs/More-Colours.md#33-the-visible-line-between-bands)
- **Build:** run `build.ps1` here, or `python build_all.py palette-bands-diagnostic` from the root

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `etude_deux_plans.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
