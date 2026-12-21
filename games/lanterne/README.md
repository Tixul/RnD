# LANTERNE

*Lantern.* Explore a crypt with a lantern that runs out of oil.

![LANTERNE](screenshot.png)

You explore five rooms of a crypt in total darkness. The lantern lights a disc around you and its radius is the oil that remains: find the key, then the exit, before the flame dies. Lowering the wick saves oil and hides you from the mushrooms, but you hardly see anything.

- **ROM:** [roms/games/lanterne.ngc](../../roms/games/lanterne.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py lanterne` from the root

| Button | Action |
|---|---|
| D-pad | walk |
| A | sword; start; retry the room |
| B (hold) | lower the wick |

## Techniques

| Lab | What it does in this game |
|---|---|
| [window-mask](../../labs/1-per-line/window-mask/) | The lantern is not drawn. It is the hardware window, resized on every line by micro-DMA into a disc; everything outside, scenery and sprites, becomes a flat colour. Monsters in the dark therefore need no visibility test, and the iris that closes on death is the same disc with a changing radius. |
| [code-in-ram](../../labs/8-cpu-memory/code-in-ram/) | The routine that fills the 152-line table runs from RAM and only touches the lines that change: 77 % of a frame in plain C, about 13 % in the end. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- The status bar stays visible because its lines get a full-width window.
- In play: 121 lines of 199 on average, 181 at worst, no missed frame.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_lanterne.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`).

The comments in the sources and the texts on screen are in French.
