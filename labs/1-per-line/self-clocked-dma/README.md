# Sparse DMA that sets its own next line

Each transfer also reprograms the timer, so that only the useful lines cost something.

![Sparse DMA that sets its own next line](screenshot.png)

- **Status:** console (basic operation; looks right, not instrumented)
- **Controls:** A: CPU sparse / dense DMA / self-clocked DMA. UP: next scene. OPTION: freeze. B: extra memory reads.
- **ROM:** [roms/self-clocked-dma.ngc](../../../roms/self-clocked-dma.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#8-when-a-dense-table-is-not-the-answer)
- **Build:** run `build.ps1` here, or `python build_all.py self-clocked-dma` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
