# A seaplane over the diorama

The prerendered world of voxel-diorama seen from a plane with a real altitude: its shadow follows the relief, it passes behind cliffs, crashes into them, lands on the lakes. Three events, a clock, scores and medals. The world here is rendered with a more tilted camera and a relief 1.4 times higher than in voxel-diorama, so that cliffs and massifs read at a glance; high clouds scroll in parallax on the second plane, and the turns are damped.

![A seaplane over the diorama](screenshot.png)

- **Status:** emulator only
- **Controls:** Menu: UP / DOWN choose ANNEAUX, CRISTAUX, AMERRISSAGE or LES TROIS (the three in a row), A take off. In flight: D-pad = the direction to head for (the plane turns towards it and never stops), A climb, B dive, OPTION = high clouds in parallax <-> the former low cloud with its shadow on the ground. Results: A continue. Untouched for 6 s on the menu: demo of the three events.
- **ROM:** [roms/voxel-seaplane.ngc](../../../roms/voxel-seaplane.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#82-a-plane-over-the-diorama)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-seaplane` from the root. `monde.py` also needs `numba`; it runs only when `build/tuiles.bin` is missing, or with `build.ps1 monde`.

## The three events

| Event | Goal | Score out of 100 |
|---|---|---|
| ANNEAUX (rings) | fly through 8 rings in order, at the right height | 100, minus 2 per second beyond 20 s |
| CRISTAUX (crystals) | pick up the 12 crystals, close to the ground between the reliefs | 100, minus 1 per second beyond 45 s |
| AMERRISSAGE (water landing) | land on the lake as close as possible to the orange buoy; release B near the water and the plane settles by itself | 100 minus the distance to the buoy, 40 more if landing while diving |

Minimum 10 per event. Medals: gold from 90, silver 70, bronze 40; for the three in a row (out of 300): 270, 210, 120. The altimeter on the right shows the plane (yellow), the ground under it (brown) and the next ring (orange). The texts on screen are in French.

The plane started from an image made with an image generator; it was redrawn pixel by pixel through a small 3D model (`avion.py`).

## The view

| Choice | Why |
|---|---|
| camera slope 0.34 (line = y * 0.34 - height), relief x1.4, higher ground drawn lighter | at 0.42 and the original height the terraces read as flat stripes; a lower sun barely helped (the cast shadows drown in 4 tones). The relief is raised after the materials are chosen, so meadows, rocks and snow stay where they were. Heights reach ~207 px: `haut.bin` uses all 8 bits |
| 4 high clouds on SCR1 at 1.25 x the ground scroll, the world's sprites between SCR2 and SCR1 | SCR1 was nearly empty. The clouds sit where SCR1 is not seen at scroll 0,0, so the menus never show them and they are written once. One scroll per plane: these clouds have no shadow |
| damped turns: the turn speed ramps up and slows down near the heading; the path follows the heading with inertia (1/8 of the gap per frame) | the plane turns first, then the land scrolls the new way. A lag on the camera's lead alone made the camera overshoot and come back |
| camera centred at half the plane's height, at most 50 px under it, whatever the relief | centring between the plane and the ground under it made the camera slide ~50 px at every cliff. The ceiling (ground + 120 px) keeps the shadow on the screen |

Compiler trap met here: `DXT[i] * 20` with `DXT` a signed byte table is computed on 8 bits by the compiler (24 * 20 overflows): cast to 16 bits first.

## Files

| File | Role |
|---|---|
| `monde.py` | renders the world once (the same as voxel-diorama): tiles, map, palettes, height map, occlusion table |
| `d1_vues.py` | used by `monde.py`: terrain, trees, 3/4 projection, NGPC palette fitting |
| `avion.py` | the seaplane: a 3D model rendered in 16 headings x 3 banks x 2 propeller frames |
| `perso.py` | runs `avion.py`, then the crystal, shadow, arrow, interface tiles and palettes |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators (`epreuves.py` writes `src/epreuves.h`, the rings and the buoy, and `nuages.py` the cloud and the smoke; neither is run by the build) |
