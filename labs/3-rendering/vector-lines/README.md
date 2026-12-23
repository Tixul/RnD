# Vector lines

Wireframe 3D objects drawn line by line by the main CPU into tiles taken on demand: 2 objects at 60 fps, 4 at a steady 30.

![Vector lines](screenshot.png)

- **Status:** console
- **Controls:** The 7 modes follow each other every 10 s. A: next mode.
- **ROM:** [roms/vector-lines.ngc](../../../roms/vector-lines.ngc)
- **How it works:** [Realtime Rendering](../../../docs/Realtime-Rendering.md#10-vector-lines-into-tiles-taken-on-demand)
- **Build:** run `build.ps1` here, or `python build_all.py vector-lines` from the root

## Modes

| Mode | Objects | Kernel | Edges | Cost of one image (lines of 199) | Images per second |
|---|---|---|---|---|---|
| M1 | 1 cube | assembly | 12 | 73 | 60 |
| M2 | cube + octahedron | assembly | 24 | 157 | 60 |
| M3 | 3 | assembly | 35 | 229 | 30 |
| M4 | 4 | assembly | 65 | 347 | 30 |
| M5 | one large icosahedron | assembly | 30 | 231 | 30 |
| M6 | AUTO: one more object after each clean second, one less after a missed frame | assembly | settles at 2 objects | ~144 | 60 |
| M7 | 2 | C | 24 | 1016 | 10 |

Bottom lines: kernel (`ASM`, `C`, `AUT`), objects, `SEG` records drawn, mode; `CPU` = cost of one image in % of one frame (above 100 an image takes more than one frame), `I/S` = new images per second, `T` = tiles taken. No sound: the Z80 is stopped.

## Files

| File | Role |
|---|---|
| `generate.py` | sine and perspective tables, 3D models, vector font; also the Python twin of the line drawer |
| `tools/gen_vec.py` | writes the unrolled line kernel `src/vec.asm` |
| `tools/vec_tail.asm` | 3D transform, map reset and pool swap, appended to the kernel |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers |
