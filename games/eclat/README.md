# ÉCLAT

*Shard.* A vertical shooter over a 239-colour forest.

![ÉCLAT](screenshot.png)

Waves of drones over an autumn forest, with sampled explosions.

- **ROM:** [roms/games/eclat.ngc](../../roms/games/eclat.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py eclat` from the root

| Button | Action |
|---|---|
| D-pad | fly |
| A (hold) | automatic fire; start; retry |
| B (hold) | fine movement |

## Techniques

| Lab | What it does in this game |
|---|---|
| [palette-bands-vertical](../../labs/2-colours/palette-bands-vertical/) | Each row of 8 lines has its own 8 palettes, reloaded by an interrupt that follows the scrolling pixel by pixel: 239 colours in the scenery instead of 48. The picture loops every 256 lines. |
| [pcm-mixer](../../labs/6-audio/pcm-mixer/) | Explosions, hits and the wave jingle are 8 kHz samples, mixed by the main CPU and played by micro-DMA. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Three sound sources at once: samples, PSG shots, Z80 music. The continuous shot stays on the PSG, as a sample it filled the CPU.
- The bands use an interrupt, which leaves DMA channel 0 to the sound.
- One minute of play: no missed frame (45 before tuning), 186 lines of 199 at worst.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `convert_decor.py` | converts the scenery |
| `pcm.py` | makes the samples |
| `son_eclat.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `concepts/` | source pictures |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`); the forest is one of the pictures from an image generator, converted by `convert_decor.py` (`concepts/`).

The comments in the sources and the texts on screen are in French.
