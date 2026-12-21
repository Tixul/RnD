# Rewriting a sprite during the frame

Diagnostic: from which line can an OAM entry be moved and seen a second time?

![Rewriting a sprite during the frame](screenshot.png)

- **Status:** emulator only (the technique is seen on a console through sprite-recycling)
- **Controls:** A: next mode. B: extra memory reads. LEFT / RIGHT: trigger line -1 / +1. UP / DOWN: +8 / -8. OPTION: sweep.
- **ROM:** [roms/oam-slot-reuse.ngc](../../../roms/oam-slot-reuse.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#2-recycling-oam-entries-during-the-frame)
- **Build:** run `build.ps1` here, or `python build_all.py oam-slot-reuse` from the root

## Files

| File | Role |
|---|---|
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
