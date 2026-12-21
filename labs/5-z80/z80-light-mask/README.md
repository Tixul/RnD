# Lantern computed by the Z80

The light mask of window-mask, computed by the sound CPU instead of the main one.

![Lantern computed by the Z80](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: next mode.
- **ROM:** [roms/z80-light-mask.ngc](../../../roms/z80-light-mask.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#4-a-mask-computed-by-the-z80)
- **In a game:** [ABYSSE](../../../games/abysse/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-light-mask` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
