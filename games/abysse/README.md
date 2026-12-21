# ABYSSE

*Abyss.* A submarine, a headlight, and three jobs on one Z80.

![ABYSSE](screenshot.png)

A small yellow submarine collects pearls in sunken ruins, in complete darkness. Its headlight draws a cone in the direction you face. An anglerfish caught in the beam hunts you; switch the light off and it loses you, but so do you.

- **ROM:** [roms/games/abysse.ngc](../../roms/games/abysse.ngc)
- **Status:** **console**
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py abysse` from the root

| Button | Action |
|---|---|
| D-pad | swim; the last direction aims the light |
| A (hold) | swim without turning the light; start; retry |
| B | light on / off |

## Techniques

| Lab | What it does in this game |
|---|---|
| [z80-light-mask](../../labs/5-z80/z80-light-mask/) | The Z80 fills the per-line window table. The lab draws a disc; here it is any convex shape, with a left and a right edge per line: a halo plus a cone, in four directions and two lengths. The main CPU sends 12 bytes per frame. |
| [z80-pathfinding](../../labs/5-z80/z80-pathfinding/) | The same Z80 computes the paths of the anglerfish with the time that remains, 100 to 120 maps per second. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Light, paths and music share the Z80's 4 KB: its memory map was redone for this game.
- Light and sprites appear on the same frame because the sprites wait one frame for the light.
- The game asks the displayed window table whether a fish is lit: what you see is exactly what wakes it.
- 2,465 frames compared to the intended shape: all exact.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_abysse.py` | music and sound effects |
| `z80_abysse.py` | the Z80 program |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`); submarine and anglerfish were redrawn by hand after pictures from an image generator.

The comments in the sources and the texts on screen are in French.
