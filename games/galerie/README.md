# GALERIE

*Gallery*, as in a mine gallery. A 3D ride down a mine shaft, with rocks and gems drawn as real polygon models.

![GALERIE](screenshot.png)

You fly a mine cart down a gallery, seen from inside in true perspective: walls, a ceiling with beams, a striped floor and a black end that comes closer. The gallery turns: the vanishing point slides left, right, up and down. It also speeds up with distance. Avoid the rocks (three hits and the run ends) and fly through the blue gems (+100). Rubbing the walls slows you down. The score is the distance; the record is kept until power-off. The title screen shows the spinning solid cube of the lab, and a demo starts after 10 seconds.

- **ROM:** [roms/games/galerie.ngc](../../roms/games/galerie.ngc)
- **Status:** emulator only
- **Frame rate:** 30 fps, fixed
- **Build:** run `build.ps1` here, or `python build_all.py galerie` from the root (needs `scipy` too)

| Button | Action |
|---|---|
| D-pad | steer, with inertia |
| A (hold) | speed up; start on the title; play from the demo |
| B (hold) | brake; back to the title from the demo |

## Techniques

| Lab | What it does in this game |
|---|---|
| [raster-polygons](../../labs/3-rendering/raster-polygons/) | The lab draws a solid object with per-line scroll and the window. Seen from inside, a gallery has only two edges per line (left wall, middle, right wall), so the two planes are enough and the window stays wide open. That frees the sprites everywhere and the second DMA channel, which now changes the colour of the middle on each line: beams, black end, floor stripes, darker with distance. |
| [z80-scroll-tables](../../labs/5-z80/z80-scroll-tables/) | The Z80 computes the per-line table of the gallery (two scroll values per line) in its own RAM, and the DMA reads it there. The main CPU only splits the gallery into intervals, 10 bytes each for the Z80. |
| [code-in-ram](../../labs/8-cpu-memory/code-in-ram/) | The 3D kernels (actors, triangles, sprite blocks) run from RAM, with their slopes patched into the instructions. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The same Z80 plays the music while it builds the tables. |

Documentation: [Realtime Rendering §6-9](../../docs/Realtime-Rendering.md#6-an-inside-view-corridor-and-canyon), [Z80 Coprocessor §10](../../docs/Z80-Coprocessor.md#10-scroll-table-of-a-3d-corridor).

## Notes

- **3D actors.** Rocks and gems are polygon models (9 to 11 vertices, 8 to 18 faces), drawn into a square of sprite tiles: rotation, projection, back faces removed, lighting from the top left (3 shades per face), filled triangles in assembly. Far away (8 and 16 pixels) they use images computed in advance by the same engine and stored in ROM, 16 headings by 8 tilts. Close up (24 and 32 pixels) they are drawn in real time. One actor is redrawn per buffer, a second one when time allows; the others keep their previous image. Their movement stays at 30 fps.
- **Discovery.** The window also clips sprites: with a "windowed" object, no sprite shows outside its outline. A single-object screen (the title) can live with that, an action game cannot. The game switches from one mode to the other behind a black screen.
- **Emulator bench.** 1,579 gallery tables compared with a Python twin where the DMA reads them, all exact, 397 of them with the camera forced to 265 positions. The 3D actors are compared with an exact Python twin of the console renderer: 7,475 exact, 0 wrong. No missed frame over a whole run, the demo and three 6,000-frame stress runs. The Z80 is busy about 34 % of the time in play; it saves the main CPU about 54 lines of time per buffer.
- An older version (v2) computed the gallery on the main CPU; v1 used flat sprites at 60 fps.

## Files

| File | Role |
|---|---|
| `convert.py` | geometry, edge tables, colour block, sprites, Python twins |
| `acteurs.py` | the 3D models and an exact twin of the console renderer; images computed in advance |
| `son_galerie.py` | music and sound effects (original) |
| `z80_galerie.py` | the Z80 program: music plus the per-line table |
| `src/` | the game, in C and assembly (`poly.asm`: RAM kernels; `dma.asm`: micro-DMA) |
| `tools/` | build helpers; `check_ram.py` checks the RAM map after linking |

The comments in the sources and the texts on screen are in French.
