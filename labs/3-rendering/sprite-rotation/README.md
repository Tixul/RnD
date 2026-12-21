# Sprite rotation and scaling

A 32x32 sprite rotated and zoomed at 60 fps by the main CPU.

![Sprite rotation and scaling](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: other mode.
- **ROM:** [roms/sprite-rotation.ngc](../../../roms/sprite-rotation.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#2-rotating-and-scaling-a-sprite)
- **In a game:** [COLOSSE](../../../games/colosse/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py sprite-rotation` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
