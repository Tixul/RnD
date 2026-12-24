# Proportional font

A typewriter story in French with letters 1 to 7 pixels wide, accents, a shadow and kerning, drawn to the pixel into a canvas of tiles: 118 characters fit in the box where a fixed 8-pixel font holds 55.

![Proportional font](screenshot.png)

- **Status:** emulator only
- **Controls:** the text types itself page after page. A (held): fast mode.
- **ROM:** [roms/proportional-font.ngc](../../../roms/proportional-font.ngc)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#4-a-proportional-font-with-kerning)
- **Build:** run `build.ps1` here, or `python build_all.py proportional-font` from the root.

## How it is built

- Glyphs: 12 rows (capital accents 0-1, capitals 2-8, lowercase 4-8, descenders 9-10, shadow 11). Ink = colour 3, shadow (1 right, 1 down) = colour 1.
- The canvas gives one tile to each cell of the box (18 x 6 = 108 tiles). Drawing is an OR over {0, 1, 3}, which is a max: the order of drawing does not matter, nothing has to be erased.
- Accented letters are composed (base + accent). French typography: a no-break space before `! ? : ;` and the closing guillemet, a typographic apostrophe.
- Kerning: for each pair, `generate.py` measures the gap between the right outline of the first letter and the left outline of the second (dilated by one row) and tightens it by 0 to 2 pixels. The 107 x 107 table (11 KB) is read in constant time.
- The console lays the text out itself: at the start of a word it measures the word (kerning included) and breaks the line or the page. Any text works, names and numbers too.
- Glyphs are **pre-shifted** (8 shifts x 12 rows x 2 words, shadow included, 41 KB of ROM); the assembler loop `ld / or (xhl) / ld / or (xhl+16)` runs only over the rows that are not empty.

| Work | Cost |
|---|---|
| one letter, plain C | 16 lines |
| one letter, pre-shifted + assembler | ~5 lines (15 at the start of a word) |
| clearing a page, C / assembler | 79 lines (more than the VBlank) / 14 lines |
| fast mode | letters while under 20 lines: ~80 letters a second |

Everything that touches the canvas runs in the VBlank: no tearing. The loop costs ~100 cycles a row whether it writes video RAM or not; copying it to internal RAM gains only one line: the number of instructions is what counts.

Checked over 7 280 images, pixel by pixel against `generate.Layout`, which replays the console's layout state machine: no difference.

## Files

| File | Role |
|---|---|
| `generate.py` | the font, accents, kerning, the texts and the exact layout model |
| `src/glyph.asm` | the glyph drawing loop and the page clear |
| `src/main.c` | layout, typewriter, VBlank work |
| `tools/` | build helpers and the font generator |
