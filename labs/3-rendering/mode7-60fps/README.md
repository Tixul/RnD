# Mode 7 at a locked 60 fps

Unrolled kernel, drawn straight into the hidden tile set, three levels of detail.

![Mode 7 at a locked 60 fps](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** The modes follow each other automatically. A: next mode.
- **ROM:** [roms/mode7-60fps.ngc](../../../roms/mode7-60fps.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#43-getting-to-a-locked-60-fps)
- **In a game:** [CAP COUCHANT](../../../games/cap-couchant/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py mode7-60fps` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
