# Fewer coordinates to publish

Objects that share an X or a Y are chained along that axis.

![Fewer coordinates to publish](screenshot.png)

- **Status:** console, inside a mix
- **Controls:** A: absolute / X order / Y order / Euler path. OPTION: buffered / merged.
- **ROM:** [roms/axis-chaining.ngc](../../../roms/axis-chaining.ngc)
- **How it works:** [Sprites Beyond 64](../../../docs/Sprites-Beyond-64.md#4-chaining-to-publish-fewer-coordinates)
- **Build:** run `build.ps1` here, or `python build_all.py axis-chaining` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
