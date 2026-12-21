# Sprites drawn into a plane

Up to hundreds of small objects composed into tiles with precomputed shifts.

![Sprites drawn into a plane](screenshot.png)

- **Status:** emulator only
- **Controls:** A: shape. LEFT / RIGHT: -8 / +8 objects. UP / DOWN: layout. B: skip identical fragments. OPTION: freeze.
- **ROM:** [roms/software-sprites.ngc](../../../roms/software-sprites.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#5-software-sprites-in-a-tile-plane)
- **Build:** run `build.ps1` here, or `python build_all.py software-sprites` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
