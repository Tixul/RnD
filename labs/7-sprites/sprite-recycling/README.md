# 160 sprites from 64 entries

A planner computes off line which entry can be reused on which line, palettes included.

![160 sprites from 64 entries](screenshot.png)

- **Status:** console
- **Controls:** A: freeze. OPTION: recycling / static reference. UP, DOWN: compare the loading methods. B: extra memory reads.
- **ROM:** [roms/sprite-recycling.ngc](../../../roms/sprite-recycling.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#2-recycling-oam-entries-during-the-frame)
- **Build:** run `build.ps1` here, or `python build_all.py sprite-recycling` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
