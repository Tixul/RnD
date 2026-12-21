# ROUTE

*Road.* A pseudo-3D race against the clock.

![ROUTE](screenshot.png)

Reach four checkpoints before time runs out, on a road full of slower cars.

- **ROM:** [roms/games/route.ngc](../../roms/games/route.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py route` from the root

| Button | Action |
|---|---|
| Left / Right | steer |
| A | accelerate; start |
| B | brake |

## Techniques

| Lab | What it does in this game |
|---|---|
| [z80-scroll-tables](../../labs/5-z80/z80-scroll-tables/) | The road is one flat tilemap. The Z80 computes a horizontal and a vertical scroll for each line, in its own RAM, and the micro-DMA of the main CPU pours that table into the scroll registers. The main CPU only sends 9 bytes per frame. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- The map holds the road twice, with light and dark palettes: switching between the two copies by the vertical scroll makes the stripes run towards you. 107 tiles for the road and the sky.
- The mountains have their own scroll, so they slide in the bends.
- Cars and trees are redrawn from a geometric model at each size, not enlarged: 4 sizes of car, 3 of tree and sign.
- Full race: 6,959 frames, none missed, Z80 never late.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_route.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `z80.asm` | the Z80 program |
| `tools/` | build helpers and generators |

Cars and trees are drawn by `convert.py`.

The comments in the sources and the texts on screen are in French.
