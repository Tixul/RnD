# NADIR

A complete science-fiction game that puts most of the techniques of this repository to work together.

![NADIR](screenshot.png)

A star is swelling and **daylight kills**. Nour, a night courier, flies from shadow to shadow to bring back the cold cells that will lift the last ark. One rule everywhere: what is hot and bright burns, what is cold and dark protects.

- **ROM:** [roms/games/nadir.ngc](../../roms/games/nadir.ngc), 2 MB, saves to flash
- **Status:** emulator only. Played from start to end by scripted players in the three difficulty levels; neither the game nor its save has been tried on a console, and the sound was measured, never judged by ear.
- **Language:** French
- **Build:** `python fabriquer.py` here, or `python build_all.py nadir` from the root

## Techniques

| Lab | Mission | What it does |
|---|---|---|
| [voxel-mix](../../labs/4-voxel/voxel-mix/) | LES DENTS, VESPER | Voxel landscape with enemies cut out by the relief, sky and haze by line, particles handled by the Z80. New here: once per image, a ray goes from the glider to the sun over the height map; the same table painted the shadows on the ground, so what looks dark is really safe. |
| [dac-stream](../../labs/6-audio/dac-stream/) | LES DENTS, VESPER | Sampled sound effects played by micro-DMA. |
| [window-mask](../../labs/1-per-line/window-mask/) | STATION VESTA | The torch is the hardware window, rewritten on every line: a halo and a cone that turns through 64 angles. |
| [z80-pathfinding](../../labs/5-z80/z80-pathfinding/) | STATION VESTA | The Z80 computes the paths of the guards. |
| [mode7-60fps](../../labs/3-rendering/mode7-60fps/) | LA MER DE VERRE | Perspective floor. The shadows are painted in the floor map, and one bit per texel tells the game where you are sheltered. |
| [two-dma-colours](../../labs/1-per-line/two-dma-colours/) | LA MER DE VERRE | Colours changed on every line for the sky and the distance. |
| [sprite-rotation](../../labs/3-rendering/sprite-rotation/) | L'HÉLIOSTAT | The core of the boss is redrawn every frame, rotated and zoomed. |
| [z80-bullets](../../labs/5-z80/z80-bullets/) | L'HÉLIOSTAT | The Z80 moves the bullets and writes them in the format of the sprite table. |
| [code-in-ram](../../labs/8-cpu-memory/code-in-ram/) | Glass sea, station, boss | Hot C code and assembly kernels are copied to RAM; each mission is a separate program with all the RAM to itself. |
| [z80-music-player](../../labs/5-z80/z80-music-player/) | Everywhere | Music on the Z80. |

Each mission is a separate program at a fixed address in the cartridge. It takes all the RAM, then hands back to the base program (menus, maps, endings, save). The address plan is in `socle/outils/plan.py`, the contract between the programs in `socle/commun/nadir.h`.

## Controls

The gauge at the top is your exposure: it rises in the light and falls in the shade. When full, it costs one hull point. OPTION pauses; B during the pause leaves the mission.

| Mission | D-pad | A | B |
|---|---|---|---|
| LES DENTS, VESPER | fly | fire | boost |
| STATION VESTA | walk | act, or step back without turning the torch | torch |
| LA MER DE VERRE | steer | accelerate | brake |
| L'HÉLIOSTAT | move | fire | move slowly |

In the menu, OPTION on the MISSION line opens the five missions without touching the save. Three hidden letters lead to another ending.

## Files

| Folder | Content |
|---|---|
| `socle/` | base program: start-up, menus, maps, endings, flash save (`src/sauve/`), cartridge plan and assembly tools |
| `seq_vol/` | LES DENTS and VESPER |
| `seq_station/`, `seq_verre/`, `seq_heliostat/` | the other missions |
| `atelier/` | pictures, music and sounds: the `.h`, `.bin` and `.png` files come from the Python scripts next to them |
| `doc/TEXTES_BRIEFING.md` | texts of the briefings, endings and credits, read by the build |
| `outils/` | Z80 assembler |

```
python fabriquer.py                 # the whole cartridge
python fabriquer.py verre           # one mission
python fabriquer.py --dessins       # first redraw all pictures and music from their scripts
```

Files whose header says "Genere" are generated. The comments in the sources are in French.

## Origin and credits

Pictures, music, texts and code were made for this game; the pictures are drawn by the scripts. Many of them (portrait, title, ship, guards, scenery, maps, endings) follow models made with an image generator, which are not included. The NgpCraft intro (`socle/src/intro/`) comes from another game by Tixul and is shipped as ready-made data.

The ideas come from the people named in [CREDITS.md](../../CREDITS.md): NovaLogic's *Comanche* for the relief, SNK's *Samurai Shodown! 2* for the window, Thor for the colours, the sampled sound and the mode 7, /Mic for sound by DMA. The game names them too. No code of theirs is used.

`socle/lib/ngpcraft.lib` (free NgpCraft library) and `outils/z80asm.py` are under the MIT licence.
