# Floor + fog + music

The floor with distance fog (two DMA channels) and music on the Z80.

![Floor + fog + music](screenshot.png)

- **Status:** console, inside a mix (through the 60 fps engine)
- **Controls:** The modes follow each other automatically. A: next mode.
- **ROM:** [roms/mode7-fog.ngc](../../../roms/mode7-fog.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#4-a-rotating-perspective-floor-mode-7)
- **Build:** run `build.ps1` here, or `python build_all.py mode7-fog` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
