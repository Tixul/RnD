# BRAISE SOUS ZÉRO

*Ember Below Zero.* A small flame between moving curtains of frost.

![BRAISE SOUS ZÉRO](screenshot.png)

Collect six golden shards in each of three waves, through currents of frost that hold up to 128 projectiles.

- **ROM:** [roms/games/braise-sous-zero.ngc](../../roms/games/braise-sous-zero.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py braise-sous-zero` from the root

| Button | Action |
|---|---|
| D-pad | move |
| A | dash through danger; start |
| B | heat, when the gauge is full: freezes the frost |
| OPTION | pause |

## Techniques

| Lab | What it does in this game |
|---|---|
| [shared-motion](../../labs/7-sprites/shared-motion/) | All projectiles of a current move together, so they are drawn once in a scroll plane and moved by its scroll register: 72 to 128 of them for the price of one write. The player is tested in the moving frame against a mask prepared in advance, so the number of projectiles does not change the cost. |
| [tile-audit](../../labs/8-cpu-memory/tile-audit/) | The generator reads its art through this tool and shares tiles, flips included: scenery, characters and frost fit in 224 tiles. |

## Notes

- White flashes and glowing trails reuse the same tiles through palettes with repeated colours.
- Sound effects by a 78-byte Z80 driver; no music.
- Trick suited to currents: the projectiles keep their relative positions.

## Files

| File | Role |
|---|---|
| `generate.py` | writes the data, tables and generated code |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Art from another game by Tixul (`common/art/braise`).

The comments in the sources and the texts on screen are in French.
