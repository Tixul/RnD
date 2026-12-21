# CRÉPUSCULE

*Dusk.* A witch, a sunset and a storm of bullets.

![CRÉPUSCULE](screenshot.png)

Fourteen waves of bats over the sea, then the giant pumpkin and its three phases. Only the 2 x 2 dot in the middle of the witch can be hit.

- **ROM:** [roms/games/crepuscule.ngc](../../roms/games/crepuscule.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps, a dozen missed frames in 90 s
- **Build:** run `build.ps1` here, or `python build_all.py crepuscule` from the root

| Button | Action |
|---|---|
| D-pad | fly |
| A (hold) | stars |
| B (hold) | slow flight, shows the hit point |
| OPTION | pause |

## Techniques

| Lab | What it does in this game |
|---|---|
| [palette-bands-scrolling](../../labs/2-colours/palette-bands-scrolling/) | The sunset has its own 8 palettes on every row of 8 lines and scrolls sideways: 81 colours on screen. |
| [bullet-plane](../../labs/7-sprites/bullet-plane/) | All enemy bullets are tiles composed into the front plane, up to 44 here. None uses a sprite, and collision reads the pixels of the tile under the hit point. |
| [chained-roots](../../labs/7-sprites/chained-roots/) | Witch, bats and pumpkin are chains of sprites: one position to write per object. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Mixing has a price: with the interrupts of the bands a bullet costs about 1.8 lines, twice the lab alone, hence the limit of 44.
- The picture did not loop: 40 columns are blended so that its right edge meets its left edge.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_crepuscule.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `concepts/` | source pictures |
| `tools/` | build helpers and generators |

Scenery and characters start from pictures from an image generator, converted by `convert.py` (`concepts/`).

The comments in the sources and the texts on screen are in French.
