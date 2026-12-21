# Path finding by the Z80

A breadth-first map of a maze, always fresh: 32 enemies follow shortest paths for one byte read per cell.

![Path finding by the Z80](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: other mode (Z80 / main CPU).
- **ROM:** [roms/z80-pathfinding.ngc](../../../roms/z80-pathfinding.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#5-path-finding)
- **In a game:** [ABYSSE](../../../games/abysse/), [TRAQUE](../../../games/traque/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-pathfinding` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
