# Road with scaled opponents

The Z80 also tells where each depth lands on screen: two rival karts are zoomed and hidden behind crests.

![Road with scaled opponents](screenshot.png)

- **Status:** console, inside a mix (through full-mix-racer)
- **Controls:** One lap, looping. A: next segment.
- **ROM:** [roms/z80-road-rivals.ngc](../../../roms/z80-road-rivals.ngc)
- **How it works:** [Z80 Coprocessor](../../../docs/Z80-Coprocessor.md#7-an-arcade-road)
- **In a game:** [PLEIN GAZ](../../../games/plein-gaz/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-road-rivals` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
