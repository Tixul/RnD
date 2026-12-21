# Bullets in a tile plane

Up to 128 bullets composed into plane tiles; the sprites stay free for the game.

![Bullets in a tile plane](screenshot.png)

- **Status:** console (seen in a complete level at 30 fps)
- **Controls:** D-pad: ship. A: bullet cap. OPTION: pattern. B: freeze.
- **ROM:** [roms/bullet-plane.ngc](../../../roms/bullet-plane.ngc)
- **How it works:** [Tilemaps and Scrolling](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/03_Graphics/Tilemaps-and-Scrolling.md)
- **In a game:** [BULLET HELL](../../../games/bullet-hell/), [CRÉPUSCULE](../../../games/crepuscule/)
- **Build:** run `build.ps1` here, or `python build_all.py bullet-plane` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
