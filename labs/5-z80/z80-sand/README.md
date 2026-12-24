# Falling sand on the Z80

Falling sand (64 x 40 grains of 2 x 2 pixels) simulated by the sound CPU in its own 4 KB while it plays the music; the main CPU only copies the changed pieces to the screen.

![Falling sand on the Z80](screenshot.png)

- **Status:** emulator only
- **Controls:** A scripted scene plays alone (spouts, digs, two flips of the box), first on the Z80, then the same scene in C on the main CPU. Cross: cursor, A: pour sand, B: dig, OPTION: flip the box (the script waits while you play).
- **ROM:** [roms/z80-sand.ngc](../../../roms/z80-sand.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#12-falling-sand-simulated-by-the-z80)
- **Build:** run `build.ps1` here, or `python build_all.py z80-sand` from the root

## Results (emulator)

| Mode | 1 500 passes of the scene | Passes per second | Main CPU |
|---|---|---|---|
| Z80 (assembly) | 36.7 s | 41 (31 during a flip, 47-55 when calm) | free |
| main CPU (C) | 57.9 s | ~23 | all of it |

The Z80 is busy 67 % of the time. Every image was compared with the Python twin (2 560 cells): no difference, music unchanged.

Screen text (in French): `SABLE Z80` / `TLCS` mode, `PASSE` pass number, `GRAINS` grains, `MOUV` grains that moved, `PASSES/S`, `CPU` main CPU cycles spent.

## Files

| File | Role |
|---|---|
| `generate.py` | the Z80 program (sand, music) and its memory map; writes `src/image.h` |
| `sand.py` | the Python twin of the simulation (same bytes as the Z80 and the C) |
| `src/main.c` | the main CPU side: copy of the changed pieces in VBlank, the C version, the screen |
| `src/render.asm` | the copy routine (run from RAM) |
| `tools/` | build helpers and the font generator |
