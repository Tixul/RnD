# Cloud shadows on the relief

The shadows of clouds drift over the prerendered world of [voxel-turning-diorama](../../4-voxel/voxel-turning-diorama/) and follow its relief: they climb slopes and break on cliffs instead of cutting them flat. The second plane carries a dither, chosen per cell from the ground line seen at the middle of the cell. The menu also offers a "veil" where the dither changes phase on every frame, which the eye and the slow screen blend into an even shade.

![Cloud shadows on the relief](screenshot.png)

- **Status:** emulator only (every visible cell checked against a Python twin)
- **Controls:** Menu: up / down, A to take off. In flight: D-pad gives the direction, A climbs, B dives, OPTION turns the world by a quarter. Menu row "OMBRE": left / right switches TRAME (dither) / VOILE (veil). 6 s untouched in the menu: demonstration.
- **ROM:** [roms/cloud-shadows.ngc](../../../roms/cloud-shadows.ngc)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#6-cloud-shadows-that-follow-the-relief)
- **Build:** run `build.ps1` here, or `python build_all.py cloud-shadows` from the root

## Numbers

Shadows cost a median of 8 scanlines (95th percentile 10). Lost frames in flight: 30 instead of 19 without shadows, over 7 500 frames. About 35 % of the screen is in shadow.

## Files

| File | Role |
|---|---|
| `monde.py` | the world rendered offline, its four views, and the per-view tables of the shadows (ground line per cell, cloud field) |
| `d1_vues.py` | the rendering toolbox used by `monde.py` |
| `avion.py` | the seaplane, redrawn from a 3D mock-up |
| `perso.py` | crystals, shadow, interface tiles |
| `src/ombres.asm` | one shadow cell in 9 instructions |
| `src/main.c` | the game, scrolling, quarter turns, shadow updates (one new row or column plus one refreshed row per frame) |
| `tools/` | build helpers, font, flying events |

On-screen texts are in French.
