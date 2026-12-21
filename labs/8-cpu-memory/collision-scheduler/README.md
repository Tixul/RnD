# Testing only what can collide

Each object gets the date of its earliest possible contact; before that, no test.

![Testing only what can collide](screenshot.png)

- **Status:** emulator only
- **Controls:** A: linear / deadlines / time wheel. UP: scene. DOWN: movement. OPTION: teleport the target.
- **ROM:** [roms/collision-scheduler.ngc](../../../roms/collision-scheduler.ngc)
- **How it works:** [CPU and Memory Techniques](../../../docs/CPU-and-Memory-Techniques.md#4-scheduling-collision-tests)
- **Build:** run `build.ps1` here, or `python build_all.py collision-scheduler` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
