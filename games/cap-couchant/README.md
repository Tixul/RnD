# CAP COUCHANT

*Heading for Sunset.* Mode 7 at 60 fps, at sunset.

![CAP COUCHANT](screenshot.png)

Three laps against four cars, facing the setting sun.

- **ROM:** [roms/games/cap-couchant.ngc](../../roms/games/cap-couchant.ngc)
- **Status:** **console**
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py cap-couchant` from the root

| Button | Action |
|---|---|
| Left / Right | steer |
| A | accelerate; start |
| B | brake |

## Techniques

| Lab | What it does in this game |
|---|---|
| [mode7-60fps](../../labs/3-rendering/mode7-60fps/) | The floor is written straight into video RAM, in a hidden set of 160 tiles that is swapped in during the vertical blank. Three levels of detail by distance; texture coordinates packed in one 32-bit register. |
| [two-dma-colours](../../labs/1-per-line/two-dma-colours/) | Sky gradient and orange haze on every line, without the CPU. |
| [code-in-ram](../../labs/8-cpu-memory/code-in-ram/) | The floor renderer, the projection of the rivals and the hottest C functions run from RAM: 18 % off the game logic. |
| [chained-roots](../../labs/7-sprites/chained-roots/) | Cars are chains of sprites with one position each. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- Added here: four textures, each painted for its distance, which removes 35 % of the shimmer in the background.
- Added here: a second map at half scale for the distance. With a single 256 x 256 map the camera saw copies of the circuit on both sides.
- The floor is drawn first, while the vertical blank still gives fast access to video RAM; the game step comes after. Every frame then keeps the finest level, with none missed.
- The price is one frame of input delay (16 ms).

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_couchant.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

The cars were drawn for another racing game by Tixul (`common/art/cars`); panorama and track are drawn by `convert.py`.

The comments in the sources and the texts on screen are in French.
