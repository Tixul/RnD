# An infinite world by the Z80

A top-down world of 65 536 × 65 536 tiles with four biomes, nothing stored: the Z80 computes each new column or row of tiles while it plays the music, fast enough for a camera at 6 pixels per frame.

![An infinite world by the Z80](screenshot.png)

- **Status:** emulator only (an earlier version, twice as slow, without the 6-pixel modes: **console**)
- **Controls:** The 6 modes follow each other every 10 s. D-pad: steer the balloon (autopilot otherwise). A: next mode.
- **ROM:** [roms/z80-infinite-world.ngc](../../../roms/z80-infinite-world.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#11-an-infinite-world)
- **Build:** run `build.ps1` here, or `python build_all.py z80-infinite-world` from the root

## Modes

| Mode | Who computes the strips | Speed | Strips per second | Camera stalls in 9 s | Main CPU taken |
|---|---|---|---|---|---|
| Z80 X2 | Z80 | ~2 px/frame | 21.6 | 0 | ~0 |
| TLCS X2 | main CPU, in C | ~2 px/frame | 19.7 | 0 | 43 % |
| Z80 X3 | Z80 | ~3 px/frame | 25.0 | 0 | ~0 |
| TLCS X3 | main CPU, in C | ~3 px/frame | 29.2 | 0 | 64 % |
| Z80 X6 | Z80 | ~6 px/frame | 54.9 | 0-1 | ~0 |
| TLCS X6 | main CPU, in C | ~6 px/frame | 45.6 | ~130 | 100 %, cannot keep up |

One strip costs the Z80 0.74-0.80 frame (sampled program counter, music excluded), so it can deliver about 75-80 strips per second; in X6 it is busy about 70 % of the time. The C version of the same computation takes about 1.2 frames of the main CPU per strip. With this repository's song (busier than the one first used) the Z80 X6 mode may stall once in 9 s.

Bottom lines (in French): `X` / `Y` = tile of the world, mode, `BANDES/S` = strips received during the last second, `CPU` = free main CPU over 32 frames (higher is better), `ARRETS` = frames where the camera waited for the window.

## Files

| File | Role |
|---|---|
| `world.py` | the world function, the exact Python twin of the Z80 and C versions; run it to check the step-by-step version against the direct formula |
| `tiles.py` | palettes (one per pair of neighbouring levels), marching-squares tiles, decorations of each biome |
| `generate.py` | the Z80 program (music player + strip generator, self-modifying), tables and graphics -> `src/image.h` |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers |
