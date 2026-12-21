# LES 5 ERREURS

*Spot the 5 differences.* Two rich pictures on one screen.

![LES 5 ERREURS](screenshot.png)

The original is at the top, the copy with five mistakes at the bottom: a colour changed, an object removed, darkened or flipped. Six pictures, 90 seconds each.

- **ROM:** [roms/games/cinq-erreurs.ngc](../../roms/games/cinq-erreurs.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py cinq-erreurs` from the root

| Button | Action |
|---|---|
| D-pad | move the cursor (hold B: 1 pixel at a time) |
| A | "here"; a mistake costs 5 seconds |
| OPTION | hint, 3 per game |

## Techniques

| Lab | What it does in this game |
|---|---|
| [palette-bands](../../labs/2-colours/palette-bands/) | A game about details needs colours, and 16 palettes of 3 colours are not enough for two pictures. Here every row of 8 lines gets its own 8 palettes during display: 88 to 125 colours per half instead of 48 for the whole screen. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- The converter computes each row's palettes on the original and the copy together, and both halves use the same ones: outside the mistakes they are identical to the pixel.
- The converter also places the mistakes by itself, then checks that each one survived the colour reduction.
- Trap: `cc900` evaluates `u8 - 3` on 8 bits. A mistake against the left edge could not be found until the value was cast first.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_erreurs.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `concepts/` | source pictures |
| `tools/` | build helpers and generators |

The six pictures are pictures from an image generator, converted by `convert.py` (`concepts/`).

The comments in the sources and the texts on screen are in French.
