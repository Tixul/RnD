# Factoring a common movement

A formation of up to 512 patterns moves with the scroll registers; only individual movements cost.

![Factoring a common movement](screenshot.png)

- **Status:** emulator only
- **Controls:** A: 64 / 128 / 256 / 512 patterns. B: linear / curved path. LEFT: local movement. RIGHT: hardware sprites. UP: front plane. OPTION: freeze.
- **ROM:** [roms/shared-motion.ngc](../../../roms/shared-motion.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#6-factoring-a-common-movement)
- **In a game:** [BRAISE SOUS ZÉRO](../../../games/braise-sous-zero/)
- **Build:** run `build.ps1` here, or `python build_all.py shared-motion` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
