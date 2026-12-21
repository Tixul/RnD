# Arcade road by the Z80

Bends, hills and dips computed line by line by the Z80, music included.

![Arcade road by the Z80](screenshot.png)

- **Status:** console, inside a mix (through full-mix-racer)
- **Controls:** One lap, looping. A: next segment.
- **ROM:** [roms/z80-road.ngc](../../../roms/z80-road.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#7-an-arcade-road)
- **In a game:** [PLEIN GAZ](../../../games/plein-gaz/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-road` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
