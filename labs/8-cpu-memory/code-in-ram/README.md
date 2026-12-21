# Hot code in RAM

Measures the same routines from the cartridge and from RAM: 1.6 to 1.8 times faster.

![Hot code in RAM](screenshot.png)

- **Status:** console (measured there)
- **Controls:** A: one pass. B: automatic / stop.
- **ROM:** [roms/code-in-ram.ngc](../../../roms/code-in-ram.ngc)
- **How it works:** [CPU and Memory Techniques](../../../docs/CPU-and-Memory-Techniques.md#1-hot-code-in-ram)
- **In a game:** [CAP COUCHANT](../../../games/cap-couchant/), [BULLET HELL](../../../games/bullet-hell/), [LANTERNE](../../../games/lanterne/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py code-in-ram` from the root

## Files

| File | Role |
|---|---|
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
