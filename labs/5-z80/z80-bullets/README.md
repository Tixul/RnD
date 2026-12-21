# Bullet physics on the Z80

63 bullets moved, tested and written as sprite entries by the Z80; the main CPU copies 252 bytes.

![Bullet physics on the Z80](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: other mode (Z80 / main CPU).
- **ROM:** [roms/z80-bullets.ngc](../../../roms/z80-bullets.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#6-bullet-engine)
- **In a game:** [COLOSSE](../../../games/colosse/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-bullets` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
