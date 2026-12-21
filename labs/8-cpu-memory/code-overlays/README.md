# Swapping code in and out

Several routines share one RAM window, loaded by the CPU or by DMA ahead of time.

![Swapping code in and out](screenshot.png)

- **Status:** console
- **Controls:** A: overlay by CPU / DMA early / DMA late / from ROM. UP: calls per frame. OPTION: predictable / unpredictable sequence.
- **ROM:** [roms/code-overlays.ngc](../../../roms/code-overlays.ngc)
- **How it works:** [CPU and Memory Techniques](../../../docs/CPU-and-Memory-Techniques.md#2-swapping-code-in-and-out-overlays)
- **Build:** run `build.ps1` here, or `python build_all.py code-overlays` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
