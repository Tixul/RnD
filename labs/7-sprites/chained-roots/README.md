# 304 moving sprites

Chained groups are moved by their first sprite only, several times per frame.

![304 moving sprites](screenshot.png)

- **Status:** console
- **Controls:** A: CPU roots / DMA roots / absolute positions. OPTION: freeze. UP: fast / small routine. B: extra memory reads.
- **ROM:** [roms/chained-roots.ngc](../../../roms/chained-roots.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#3-moving-chained-groups-by-their-root)
- **In a game:** [CAP COUCHANT](../../../games/cap-couchant/), [CRÉPUSCULE](../../../games/crepuscule/), [PLEIN GAZ](../../../games/plein-gaz/)
- **Build:** run `build.ps1` here, or `python build_all.py chained-roots` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
