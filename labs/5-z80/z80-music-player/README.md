# Ultralight music player

109 bytes of Z80: the music is baked into its PSG writes and replayed from a small ring.

![Ultralight music player](screenshot.png)

- **Status:** console
- **Controls:** A: feed every frame / every 8th frame. B: stop / restart.
- **ROM:** [roms/z80-music-player.ngc](../../../roms/z80-music-player.ngc)
- **How it works:** [Audio](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/04_Audio/Audio.md)
- **In a game:** [CAP COUCHANT](../../../games/cap-couchant/), [ABYSSE](../../../games/abysse/), [COLOSSE](../../../games/colosse/), [ÉCLAT](../../../games/eclat/), [CRÉPUSCULE](../../../games/crepuscule/), [SPECTRE](../../../games/spectre/), [LES 5 ERREURS](../../../games/cinq-erreurs/), [LANTERNE](../../../games/lanterne/), [TRAQUE](../../../games/traque/), [CARREFOUR](../../../games/carrefour/), [ROUTE](../../../games/route/), [VIRAGE](../../../games/virage/), [PLEIN GAZ](../../../games/plein-gaz/), [NADIR](../../../games/nadir/)
- **Build:** run `build.ps1` here, or `python build_all.py z80-music-player` from the root

## Files

| File | Role |
|---|---|
| `generate.py` | computes the tables, graphics and generated code |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
