# SECTEURS

*Sectors.* A first-person shooter in five levels, on an original sector engine in the style of Doom and Build: rooms at any height joined by portals, stairs, windows, pits, doors and lifts, textured walls and floors, animated lights.

![SECTEURS](screenshot.png)

Find the keys, open the coloured doors, ride the lifts and reach the exit of each level: the Fort, the Cisterns, the Tower, the Mine and the Temple. Guards, dogs, floating masks that shoot and ghosts defend them. A pistol in hand, a shotgun to find in the Tower; health, ammunition and shells lie on the ground. A demonstration walks through the levels after a few seconds on the title screen.

- **ROM:** [roms/games/secteurs.ngc](../../roms/games/secteurs.ngc) (512 KB)
- **Status:** emulator only (every image of the engine checked against a Python twin)
- **Frame rate:** 15-20 fps (walking median ~550 scanlines per image, demonstration ~780)
- **Build:** run `build.ps1` here (`build.ps1 gen` also reruns the level generator), or `python build_all.py secteurs` from the root

| Button | Action |
|---|---|
| D-pad | up / down: walk, left / right: turn |
| A (hold) | run; start on the title |
| B | fire |
| OPTION | switch weapon (once the shotgun is found) |

## Techniques

All described in [Real-Time Rendering §15](../../docs/Realtime-Rendering.md#15-a-sector-engine-and-a-game-on-it).

| Part | What it does in this game |
|---|---|
| Sector engine | A queue of sectors, each with a window of screen columns; portals pass their true projection to the next sector. Per column, exact perspective by quotient and remainder, the four heights by one multiplication each, a window of lines that portals narrow. 40 columns of 4 pixels into the tiles of the hidden plane. |
| Textures from ROM pages | One 256-byte page per texture column: 8 cycles per texel instead of 17.7, and the texture wraps by itself. Four light levels are four texture sets, chosen with the page: no cost in the line loop. |
| Floors | Visplanes and spans, as in Doom; the tiles' colour 0 lets the per-line DMA gradient give the stone its colour and its fog. |
| Moving sectors | Doors are sectors whose ceiling is in RAM, lifts sectors whose floor is in RAM; animated lights (beacon, pulse, flicker) recompute only the sectors that have one. |
| Early swap | The two planes are swapped as soon as the beam leaves the view lines, not at the VBlank; the game logic runs while waiting. |
| Objects | Enemies and pickups are sprites hidden by a per-column table of events (depth, top, bottom) written by the walls. |
| Game logic in RAM | Point-in-sector and move queries in assembly, with a 16-entry cache; the object loop in assembly: from 528 scanlines of logic per image to ~240. |
| Sound | Music and effects on the Z80. |

## Enemies, combat, sound

| Enemy | Hit points | What it does |
|---|---|---|
| Guard | 4 | walks towards you, keeps its distance and throws fireballs when it sees you (8 damage) |
| Prowler, a skull on bone legs | 3 | runs twice as fast as the guard and bites up close (6) |
| Mask | 5 | floats in place and fires when it sees you (8) |
| Ghost | 3 | drifts slowly towards you and strikes up close (10) |

- Enemies sleep until their sector comes into view. A hit freezes one for an instant and flashes it; a dead one sinks into the floor.
- **Two poses per enemy, no RAM spent**: the guard lifts a leg, the prowler crouches, the ghost waves its fringe, the mask lights its eyes just after firing. `dessine()` picks the image from the step counter (each enemy on its own beat) or from the firing delay; the second pose is a second offset into the same ROM table.
- **Weapons**: the pistol, one shot every 12 frames, up to 50 rounds. The shotgun, lying in the Tower: one shot every 30 frames hits **every** enemy seen in the centre of the view, 2 points each (1 far away), up to 30 shells. OPTION switches weapon; each one keeps its ammunition.
- Pickups: health +25, rounds +12, shells +6, the three coloured keys.
- **Sound**: an original theme in A minor on two PSG voices, and 10 effects that borrow the third voice and the noise channel, all played by the ultralight Z80 player ([common/son.py](../../common/son.py)).
- **Art**: enemies and pickups are drawn by hand in `pixel_art.py`, after concepts made with an image generator; no generated image is in the game.

## Notes

- **Compiler trap found here.** The Toshiba compiler turns `(s32)dx * v / d` with `v` and `d` unsigned 16-bit into a signed multiply followed by an **unsigned** division: wrong whenever `dx` is negative. Enemies could only move right and down, and each one retried three refused moves per step. Compute on the absolute value and put the sign back.
- **Proofs.** The engine is checked against a Python twin on every image (all 240 tiles of the view), the event table too; the object loop in assembly was run beside the original C loop on 11 400 steps and the move cache beside the uncached query on 111 000 calls, without a single difference. The object drawing is checked against its own twin.
- **Levels** are written as data in `gen.py` (sectors, doors and their keys, lifts, objects, lights, exit, start, demonstration path, colours); the generator checks them (clockwise polygons, enemies away from walls, at most 32 sectors).
- The engine and the levels were written by one Claude session, the enemies, weapons, sound and screens by another, both for Tixul.
- `obj_gen.py` and `son_secteurs.py` are not run by the build: run them after changing a drawing or a sound, then build.

## Files

| File | Role |
|---|---|
| `gen.py` | the five levels, wall and floor textures, palettes, light levels, wall records -> `src/gen.h`, texture pages |
| `hud_gen.py` | weapons, status bar and flash of the shot per level -> `src/hud.h` |
| `obj_gen.py`, `pixel_art.py` | enemies and pickups: the hand-drawn images and their second poses, sizes, colours, hit points -> `src/obj.h` (`obj_gen.py preview` draws them) |
| `son_secteurs.py` | the music and the sound effects -> `src/son.h`, `src/son_ids.h` |
| `src/render.asm`, `src/mur.asm` | sector queue, walls, columns |
| `src/sol.asm` | visplanes and floor spans |
| `src/geo.asm` | point in sector, move queries and their cache, object loop (RAM) |
| `src/main.c` | levels, camera, collisions, doors, lifts, lights, demonstration |
| `src/obj.c`, `src/objc.asm` | enemies, pickups, combat; sprite scaling and clipping |
| `src/hud.c`, `src/hudv.asm` | weapons, status bar |
| `src/ecran.c` | title, death and end screens |
| `tools/` | build helpers |

On-screen texts are in French: `APPUIE SUR A` press A, `TU ES MORT` you are dead.
