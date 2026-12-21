# Two images alternating at 60 Hz

Test cards: which colour gaps does the LCD blend, and which ones flicker?

![Two images alternating at 60 Hz](screenshot.png)

- **Status:** console, with a reservation (slight flicker)
- **Controls:** The modes follow each other automatically. A: next card. B: text on / off.
- **ROM:** [roms/temporal-blend.ngc](../../../roms/temporal-blend.ngc)
- **How it works:** [More Colours](../../../docs/More-Colours.md#7-the-time-axis-two-images-alternating-at-60-hz)
- **In a game:** [SPECTRE](../../../games/spectre/)
- **Build:** run `build.ps1` here, or `python build_all.py temporal-blend` from the root

## Files

| File | Role |
|---|---|
| `convert.py` | converts the picture, computes the tables |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
