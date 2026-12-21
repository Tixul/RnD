# COLOSSE

*Colossus.* One boss, both processors working at full load.

![COLOSSE](screenshot.png)

A duel against a giant mechanical crab, in three phases.

- **ROM:** [roms/games/colosse.ngc](../../roms/games/colosse.ngc)
- **Status:** **console**
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py colosse` from the root

| Button | Action |
|---|---|
| D-pad | fly |
| A (hold) | fire; start |
| B (hold) | fine movement |

## Techniques

| Lab | What it does in this game |
|---|---|
| [z80-bullets](../../labs/5-z80/z80-bullets/) | The Z80 moves the boss's 26 bullets in fixed point, tests them against your ship and writes them in the format of the sprite table. The main CPU only chooses the pattern (spiral, fan, ring, aimed shot) and copies 104 bytes. |
| [sprite-rotation](../../labs/3-rendering/sprite-rotation/) | The rotor in the middle of the boss is redrawn every frame, rotated and zoomed: about half of the main CPU, which the Z80 has set free. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- With a 256 x 256 texture the zoom has no lower limit: the rotor grows from a dot when the boss arrives and shrinks away when it dies.
- The body and claws of the crab are in a scroll plane; as sprites they would have needed 80. A line interrupt keeps the status bar still.
- 133 lines of 199 at worst, no missed frame.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_colosse.py` | music and sound effects |
| `z80_colosse.py` | the Z80 program |
| `src/` | the game, in C and assembly |
| `concepts/` | source pictures |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`); the rotor starts from one of the pictures from an image generator, converted by `convert.py` (`concepts/`).

The comments in the sources and the texts on screen are in French.
