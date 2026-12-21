# Raster tables computed by the Z80

Wave, road and lens effects: the Z80 fills a 152-line table that the DMA reads in its RAM.

![Raster tables computed by the Z80](screenshot.png)

- **Status:** console
- **Controls:** The modes follow each other automatically. A: next phase. B: pause. D-pad: drive the effect.
- **ROM:** [roms/z80-scroll-tables.ngc](../../../roms/z80-scroll-tables.ngc)
- **How it works:** [Audio](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/04_Audio/Audio.md)
- **In a game:** [ROUTE](../../../games/route/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-scroll-tables` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
