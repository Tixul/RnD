# The sprite layer shifted per line

The global sprite offset is rewritten per line: mirrors, waves, and 128 visible sprites without touching OAM.

![The sprite layer shifted per line](screenshot.png)

- **Status:** console
- **Controls:** The modes follow each other automatically. A: next scene. B: freeze.
- **ROM:** [roms/sprite-layer-shift.ngc](../../../roms/sprite-layer-shift.ngc)
- **How it works:** [Sprites and OAM](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/03_Graphics/Sprites-and-OAM.md)
- **In a game:** [CARREFOUR](../../../games/carrefour/)
- **Build:** run `build.ps1` here, or `python build_all.py sprite-layer-shift` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
