# Rotating perspective floor

The basic "mode 7" floor: 160 tiles redrawn from a 256x256 texture.

![Rotating perspective floor](screenshot.png)

- **Status:** console, inside a mix (through the 60 fps engine)
- **Controls:** The modes follow each other automatically. A: next mode.
- **ROM:** [roms/mode7-floor.ngc](../../../roms/mode7-floor.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#4-a-rotating-perspective-floor-mode-7)
- **In a game:** [VIRAGE](../../../games/virage/)
- **Build:** run `build.ps1` here, or `python build_all.py mode7-floor` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
