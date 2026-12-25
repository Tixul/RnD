# Mid-line register probe

Diagnostic: when, within a line, does the video chip read the backdrop colour, a palette, the scroll, the plane priority and the window?

![Mid-line register probe](screenshot.png)

- **Status:** console (2026-12-25)
- **Controls:** Runs alone. A: measure the loop count of one line again.
- **ROM:** [roms/mid-line-probe.ngc](../../../roms/mid-line-probe.ngc)
- **How it works:** [Per Line DMA](../../../docs/Per-Line-DMA.md#10-probing-when-the-video-chip-reads-a-register)
- **Build:** run `build.ps1` here, or `python build_all.py mid-line-probe` from the root

## What to look for

Five bands of 24 lines (labels on screen, in French): `FOND` backdrop colour, `PALETTE` one plane colour, `DEFIL` horizontal scroll, `PRIO` plane priority, `FEN` window width. On every line the probe writes value A at the line change, waits, then writes value B; the wait grows down the band from 0 to 95 % of a line (`K` = loops in one line, measured at boot, code copied to RAM).

- A **diagonal** edge inside a band: the register is read pixel by pixel.
- A **step**: it is read once per line, and the height of the step tells when.

## Result on a console

`K` = 32.

- `FOND` and `PALETTE`: a diagonal. A colour written in the middle of a line cuts that line on screen, at 2 clocks per pixel.
- `DEFIL`, `PRIO` and `FEN`: no cut. The chip takes one value per line.
- The left end of the diagonal shakes fast, over about 15 pixels. This is normal: the probe does not see the change of line at the same clock every time.

An emulator that draws a whole line at once only shows steps. The NgpCraft emulator shows the console's picture since its core of 2026-12-25.

## Files

| File | Role |
|---|---|
| `src/main.c` | the five bands, the measurement of `K`, the screen text |
| `src/probe.asm` | the probe itself (copied to RAM: no cartridge wait states) |
| `tools/` | build helpers and the font generator |
