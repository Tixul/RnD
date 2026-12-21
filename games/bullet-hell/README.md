# BULLET HELL

*Level 1 of StarGunner.* A complete shooter level with up to 112 enemy bullets.

![BULLET HELL](screenshot.png)

The first level and boss of StarGunner, one of Tixul's games, replayed as a bullet hell.

- **ROM:** [roms/games/bullet-hell.ngc](../../roms/games/bullet-hell.ngc)
- **Status:** **console** (30 fps held)
- **Frame rate:** 30 fps, locked
- **Build:** run `build.ps1` here, or `python build_all.py bullet-hell` from the root

| Button | Action |
|---|---|
| D-pad | fly |
| A (hold) | fire; restart |
| B (hold) | precise mode, shows the hit point |
| OPTION | bomb, 3 per life |

## Techniques

| Lab | What it does in this game |
|---|---|
| [bullet-plane](../../labs/7-sprites/bullet-plane/) | Enemy bullets are drawn into the front scroll plane with tiles shifted in advance (113 tiles cover every position). When two bullets share a cell, their tiles are merged in RAM. Up to 112 bullets, and 56 sprites remain for ships, shots and explosions. |
| [code-in-ram](../../labs/8-cpu-memory/code-in-ram/) | Three assembly kernels, written by `generate.py`, run from RAM: move and place, merge, send to video RAM. |

## Notes

- The bullets are not what costs most, the game logic in C is. Hence a rate locked at 30 fps with speeds doubled, rather than 60 fps with random slowdowns.
- All video writes happen in the vertical blank. If the program arrives late it waits for the next one.
- Bottom line of the screen: N bullets, S sprites, F frames per second, C merged tiles, L errors (must stay 0).
- Sound: none in this test.

## Files

| File | Role |
|---|---|
| `generate.py` | writes the data, tables and generated code |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Graphics from StarGunner (`common/art/stargunner`).

The comments in the sources and the texts on screen are in French.
