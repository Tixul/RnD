# VIRAGE

*Bend.* Kart race on a mode 7 track.

![VIRAGE](screenshot.png)

Three laps against three rivals on a circuit that turns under your wheels. Grass slows you down, and so does running into a rival.

- **ROM:** [roms/games/virage.ngc](../../roms/games/virage.ngc)
- **Status:** emulator only
- **Frame rate:** 30 fps, locked
- **Build:** run `build.ps1` here, or `python build_all.py virage` from the root

| Button | Action |
|---|---|
| Left / Right | steer |
| A (hold) | accelerate; start |
| B | brake |

## Techniques

| Lab | What it does in this game |
|---|---|
| [mode7-floor](../../labs/3-rendering/mode7-floor/) | The console has no mode 7: the main CPU redraws 160 tiles for each image, from tables prepared for 256 headings. The inner loop only adds. |
| [mode7-lod](../../labs/3-rendering/mode7-lod/) | The far half of the floor is sampled more coarsely, which makes 30 fps possible. |
| [two-dma-colours](../../labs/1-per-line/two-dma-colours/) | Two DMA channels change the grass and background colours on each line: haze in the distance and a sky gradient, for free. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Sprites are prepared together with the floor buffer they belong to and shown in the same vertical blank, so the cars never slide on the road.
- 337 of the 398 lines of a two-frame step at worst, no missed step in a full race.
- [CAP COUCHANT](../cap-couchant/) is the same idea at 60 fps.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_virage.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Track, karts and mountains are drawn by the scripts.

The comments in the sources and the texts on screen are in French.
