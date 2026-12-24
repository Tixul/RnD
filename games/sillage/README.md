# SILLAGE

*Wake*, as the trail behind a ship. A 3D rail shooter in a desert canyon, made on the engine of GALERIE.

![SILLAGE](screenshot.png)

You fly a white fighter with an orange engine down a winding canyon open to the sky: cliffs, a blue sky that fades towards the horizon, striped sand, haze in the distance. Waves come at you head-on:

- violet crescent **fighters** (V formations, crossings, zigzags) that fire red balls at where you are;
- green **mines** with dark spikes;
- **rocks** (rockfalls, barriers) that take three shots to break;
- blue **gems**: +2 shield, or +200 points when the shield is full.

The shield holds 8: an enemy shot costs 1, hitting a fighter or a rock 2, a mine 3. Every 6,000 of distance a new sector starts, with tighter waves and tougher, more nervous fighters. The record is kept until power-off. The title screen shows the ship in 3D, turning; a demo starts after 10 seconds.

Original game in the 3D rail-shooter genre: name, ships, enemies, scenery, music and levels are our own.

- **ROM:** [roms/games/sillage.ngc](../../roms/games/sillage.ngc) (1 MB)
- **Status:** emulator only
- **Frame rate:** 30 fps, fixed
- **Build:** run `build.ps1` here, or `python build_all.py sillage` from the root (needs `scipy` too)

| Button | Action |
|---|---|
| D-pad | move the ship (it banks, dives and climbs) |
| A | fire (hold for auto-fire); take off on the title; play from the demo |
| B (hold) | afterburner; back to the title from the demo |

## Techniques

| Lab | What it does in this game |
|---|---|
| [raster-polygons](../../labs/3-rendering/raster-polygons/) | The gallery of [GALERIE](../galerie/) turned into a canyon: its ceiling becomes the sky (a gradient, with pale haze at the horizon instead of black), the floor is striped sand, the walls are cliffs. Still no pixel drawn for the scenery: two planes of solid colour slid by the DMA on each line, plus the middle colour changed on each line. |
| [z80-scroll-tables](../../labs/5-z80/z80-scroll-tables/) | The Z80 writes the per-line table into its own RAM and the DMA reads it there, as in GALERIE. |
| [code-in-ram](../../labs/8-cpu-memory/code-in-ram/) | The 3D kernels run from RAM. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The same Z80 plays the music. |

Documentation: [Realtime Rendering §6-9](../../docs/Realtime-Rendering.md#6-an-inside-view-corridor-and-canyon), [Z80 Coprocessor §10](../../docs/Z80-Coprocessor.md#10-scroll-table-of-a-3d-corridor).

## Notes

- **The ship.** 21 poses (7 rolls by 3 pitches) computed in advance in 3D (painter's order, 6 materials), 4 by 3 sprites, copied from the ROM every frame.
- **3D actors made of convex pieces.** The fighter (a crescent) and the mine (spikes) are not convex: they are built from convex pieces drawn from the farthest to the nearest. A "dark" piece (metal) keeps the darkest shade. Far away: images computed in advance; close up: real time, one redraw per frame at most.
- **Title screen.** 96 images of the ship (96 by 72 pixels, depth buffer, low light) computed in advance and copied each frame into one of three tile sets. Plane 1 shows them through its scroll alone; plane 2 carries the sky in 17 bands. No DMA there.
- **Emulator bench.** 2,394 canyon tables exact (364 with the camera forced); 87 screens identical to the pixel; 3D actors 8,087 exact (715 in real time), 0 wrong; no missed frame over a 3,767-frame run until the shield is empty, the demo and the title. The Z80 never missed a frame start and the music ring never ran empty.

## Files

| File | Role |
|---|---|
| `convert.py` | tables, canyon colours, tiles, palettes, Python twins |
| `acteurs.py` | the 3D models (pieces), twin of the renderer, images computed in advance, poses of the ship |
| `son_sillage.py` | music and sound effects (original) |
| `z80_sillage.py` | the Z80 program, taken from GALERIE: music plus the per-line table |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers; `check_ram.py` checks the RAM map after linking |

The comments in the sources and the texts on screen are in French.
