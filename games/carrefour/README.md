# CARREFOUR

*Crossroads.* Cross four lanes of traffic.

![CARREFOUR](screenshot.png)

Hop a mushroom across four lanes of cars. Traffic speeds up at each level.

- **ROM:** [roms/games/carrefour.ngc](../../roms/games/carrefour.ngc)
- **Status:** emulator only
- **Frame rate:** 60 fps
- **Build:** run `build.ps1` here, or `python build_all.py carrefour` from the root

| Button | Action |
|---|---|
| Up / Down | hop one row |
| Left / Right | walk; hold B to walk faster |
| A | start, retry |

## Techniques

| Lab | What it does in this game |
|---|---|
| [sprite-layer-shift](../../labs/1-per-line/sprite-layer-shift/) | Two strips of cars are parked in the sprite layer, below the visible screen. On every line the global sprite offset fetches one strip and slides it at the speed of its lane: two lanes share the same sprites, and each lane is endless because the offset wraps at 256. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | The Z80 replays the original tune on its own; the main CPU adds the sound effects to the same stream. |

## Notes

- The hero cannot be a sprite, since the offset would move it too: it is drawn in a scroll plane and moved by that plane's scroll.
- Collision needs no list of cars: it is one modulo-256 calculation from the lane offset.
- 101 lines of 199 at worst, no missed frame.

## Files

| File | Role |
|---|---|
| `convert.py` | converts the pictures, computes the tables |
| `son_carrefour.py` | music and sound effects |
| `src/` | the game, in C and assembly |
| `tools/` | build helpers and generators |

Characters and scenery come from a tile bank drawn for Tixul's projects (`common/art/bank`).

The comments in the sources and the texts on screen are in French.
