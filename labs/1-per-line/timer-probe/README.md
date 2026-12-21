# Timer and interrupt latency probe

Diagnostic: when does a line interrupt really start, from C or assembly, ROM or RAM?

![Timer and interrupt latency probe](screenshot.png)

- **Status:** emulator only (made for a console; no result reported yet)
- **Controls:** Runs alone until "DONE". A: start again.
- **ROM:** [roms/timer-probe.ngc](../../../roms/timer-probe.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#1-the-two-per-line-triggers)
- **Build:** run `build.ps1` here, or `python build_all.py timer-probe` from the root

## Files

| File | Role |
|---|---|
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
