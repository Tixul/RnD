# Floor with levels of detail

Far rows are drawn in wider blocks: less work where nobody can see it.

![Floor with levels of detail](screenshot.png)

- **Status:** console, inside a mix (through the 60 fps engine)
- **Controls:** The modes follow each other automatically. A: next mode.
- **ROM:** [roms/mode7-lod.ngc](../../../roms/mode7-lod.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#42-level-of-detail)
- **In a game:** [VIRAGE](../../../games/virage/)
- **Build:** run `build.ps1` here, or `python build_all.py mode7-lod` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
