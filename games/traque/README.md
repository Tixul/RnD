# TRAQUE

*Hunted.* The lantern again, but the mushrooms now chase you.

![TRAQUE](screenshot.png)

Same crypt, rooms with loops, and monsters that take the shortest way to you as soon as they see your light. Lower the wick and they lose you.

- **ROM:** [roms/games/traque.ngc](../../roms/games/traque.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py traque` from the root

| Button | Action |
|---|---|
| D-pad | walk |
| A | sword; start; retry |
| B (hold) | lower the wick |

## Techniques

| Lab | What it does in this game |
|---|---|
| [window-mask](../../labs/1-per-line/window-mask/) | The lantern, as in [LANTERNE](../lanterne/). Its radius also sets how far you are seen. |
| [z80-pathfinding](../../labs/5-z80/z80-pathfinding/) | The Z80 runs a breadth-first search from your cell all the time and writes, for each of the 120 cells, the direction to take. A monster reads one byte to know its way. About 215 fresh maps per second. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Three programs' worth of work on two CPUs: light on the main CPU, paths and music on the Z80. [ABYSSE](../abysse/) moves the light to the Z80 as well.
- Checked: 889 maps identical to a reference search. Six frames are missed in a whole game, all while loading a room.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_traque.py` | music and sound effects |
| `z80_traque.py` | the Z80 program |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`).

The comments in the sources and the texts on screen are in French.
