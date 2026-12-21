# SPECTRE

*Ghost.* A haunted library with a really translucent ghost.

![SPECTRE](screenshot.png)

Collect the will-o'-the-wisps of six rooms while a giant ghost hunts you. The lantern freezes it; touch it while it is frozen and it is banished for a while.

- **ROM:** [roms/games/spectre.ngc](../../roms/games/spectre.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py spectre` from the root

| Button | Action |
|---|---|
| D-pad | walk |
| A | lantern; start |
| OPTION | switch between the two blending methods |

## Techniques

| Lab | What it does in this game |
|---|---|
| [temporal-blend](../../labs/2-colours/temporal-blend/) | The hardware cannot mix two planes. The ghost is shown one frame out of two and the slow screen averages it with the scenery: true translucency for no computation. The fades use the same trick on colours, 31 levels instead of 16. |
| [dac-stream](../../labs/6-audio/dac-stream/) | The moan, the laugh and the chime are synthesised samples streamed by micro-DMA without a CPU instruction per sample. The moan comes from the side where the ghost is. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- OPTION compares two ways of alternating: whole frames, or every other line, swapped by a per-line DMA table.
- Trap found here: colour 0 of a plane is transparent even when the plane is in front. The room uses opaque colours only, otherwise the ghost never hides.
- The screenshots show the average of two frames, as the eye sees it. Expect a slight flicker on a real screen.
- 152 lines of 199 at worst, no missed frame.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `pcm_spectre.py` | makes the samples |
| `son_spectre.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `concepts/` | source pictures |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`); the ghost starts from one of the pictures from an image generator, converted by `convert.py` (`concepts/`).

The comments in the sources and the texts on screen are in French.
