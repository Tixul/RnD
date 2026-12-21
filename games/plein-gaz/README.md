# PLEIN GAZ

*Flat Out.* Everything at once: road, hills, zoomed rivals, sampled engine.

![PLEIN GAZ](screenshot.png)

Three laps of a circuit with bends, bumps and dips against two rivals, one of which blocks you.

- **ROM:** [roms/games/plein-gaz.ngc](../../roms/games/plein-gaz.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py plein-gaz` from the root

| Button | Action |
|---|---|
| Left / Right | steer |
| A | accelerate; start |
| B | brake |

## Techniques

| Lab | What it does in this game |
|---|---|
| [full-mix-racer](../../labs/6-audio/full-mix-racer/) | The game is built on this lab: three DMA channels, the Z80 and the main CPU share the work. |
| [z80-road](../../labs/5-z80/z80-road/) | The Z80 computes bends and hills from three bytes per frame. A crest hides what is behind it. |
| [z80-road-rivals](../../labs/5-z80/z80-road-rivals/) | The two rivals are zoomed in real time from one texture and placed on the road through the Z80's depth table. |
| [pcm-mixer](../../labs/6-audio/pcm-mixer/) | Engine note that follows the speed and the slope, tyres on the outer side of the bend, a whoosh when a rival passes on its side: samples in stereo, on DMA channel 2. |
| [chained-roots](../../labs/7-sprites/chained-roots/) | The player's kart is 12 chained sprites, moved by a single write. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Order matters: in the vertical blank, what has a deadline goes first (Z80 parameters, DMA). With the game logic first, two lines of road were sometimes lost.

## Files

| File | Role |
|---|---|
| `generate.py` | writes the data, tables and generated code |
| `son_pleingaz.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `concepts/` | source pictures |
| `tools/` | build helpers and generators |

The kart starts from one of the pictures from an image generator, converted by `generate.py` (`concepts/`).

The comments in the sources and the texts on screen are in French.
