# Filled 3D polygons without drawing a pixel

The edges are made by per-line scroll and window: solid shaded faces at 60 fps.

![Filled 3D polygons without drawing a pixel](screenshot.png)

- **Status:** console
- **Controls:** The modes follow each other automatically. A: next mode (the last one shows the trick). B: text on / off.
- **ROM:** [roms/raster-polygons.ngc](../../../roms/raster-polygons.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#5-filled-polygons-without-drawing-a-pixel)
- **Build:** run `build.ps1` here, or `python build_all.py raster-polygons` from the root

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
