# NGPC R&D

Experiments that push the **Neo Geo Pocket Color** beyond what its documentation suggests: more colours than the palettes allow, per-line effects without CPU, mode 7, polygons, voxel landscapes, a second processor put to work, sampled sound.

75 labs with their sources, 72 of them with a ready-to-run ROM, and [19 games](#games) that put the techniques to work. By Tixul.

| [![A seaplane over a prerendered world](labs/4-voxel/voxel-seaplane/screenshot.png)](labs/4-voxel/voxel-seaplane/) | [![A world to walk in, 3/4 view](labs/4-voxel/voxel-diorama/screenshot.png)](labs/4-voxel/voxel-diorama/) | [![Oblique relief, 60 fps](labs/4-voxel/voxel-oblique/screenshot.png)](labs/4-voxel/voxel-oblique/) |
|:---:|:---:|:---:|
| **[A seaplane over a prerendered world](labs/4-voxel/voxel-seaplane/)** | **[A world to walk in, 3/4 view](labs/4-voxel/voxel-diorama/)** | **[Oblique relief, 60 fps](labs/4-voxel/voxel-oblique/)** |

| ![Textured voxel relief](labs/4-voxel/voxel-textured/screenshot.png) | ![Mode 7 at 60 fps](labs/3-rendering/mode7-60fps/screenshot.png) | ![Voxel canyon](labs/4-voxel/voxel-worlds/screenshot.png) | ![More colours, scrolling](labs/2-colours/palette-bands-scrolling/screenshot.png) |
|:---:|:---:|:---:|:---:|
| [Textured voxel relief](labs/4-voxel/voxel-textured/) | [Mode 7 at 60 fps](labs/3-rendering/mode7-60fps/) | [Voxel canyon](labs/4-voxel/voxel-worlds/) | [More colours, scrolling](labs/2-colours/palette-bands-scrolling/) |
| ![Polygons, no pixel drawn](labs/3-rendering/raster-polygons/screenshot.png) | ![Window as a light](labs/1-per-line/window-mask/screenshot.png) | ![Road by the Z80, all at once](labs/6-audio/full-mix-racer/screenshot.png) | ![Walking in the voxel relief](labs/4-voxel/voxel-horizon/screenshot.png) |
| [Polygons, no pixel drawn](labs/3-rendering/raster-polygons/) | [Window as a light](labs/1-per-line/window-mask/) | [Road by the Z80, all at once](labs/6-audio/full-mix-racer/) | [Walking in the voxel relief](labs/4-voxel/voxel-horizon/) |
| ![567 colours on screen](labs/1-per-line/two-dma-colours/screenshot.png) | ![Bullets by the Z80](labs/5-z80/z80-bullets/screenshot.png) | ![Path finding by the Z80](labs/5-z80/z80-pathfinding/screenshot.png) | ![Dogfight on the moon](labs/4-voxel/voxel-mix/screenshot.png) |
| [567 colours on screen](labs/1-per-line/two-dma-colours/) | [Bullets by the Z80](labs/5-z80/z80-bullets/) | [Path finding by the Z80](labs/5-z80/z80-pathfinding/) | [Dogfight on the moon](labs/4-voxel/voxel-mix/) |
| ![Sprite mirror per line](labs/1-per-line/sprite-layer-shift/screenshot.png) | ![304 moving sprites](labs/7-sprites/chained-roots/screenshot.png) | ![Bands, vertical scrolling](labs/2-colours/palette-bands-vertical/screenshot.png) | ![Wireframe vector lines](labs/3-rendering/vector-lines/screenshot.png) |
| [Sprite mirror per line](labs/1-per-line/sprite-layer-shift/) | [304 moving sprites](labs/7-sprites/chained-roots/) | [Bands, vertical scrolling](labs/2-colours/palette-bands-vertical/) | [Wireframe vector lines](labs/3-rendering/vector-lines/) |

Screenshots come from an emulator, enlarged twice and otherwise untouched. Many techniques have nothing to show: they save time or memory, or are heard.

## Try it

1. Take a ROM from [`roms/`](roms/).
2. Run it on a console with a flash cartridge, or in an NGPC emulator that is accurate about timers, micro-DMA and the Z80. A less accurate one may show some demos wrongly.
3. Most demos change mode by themselves; the page of each lab gives the controls.

On-screen texts are in French: `ARRET` stopped, `VIRAGE` bend, `CPU LIBRE` free CPU, `MUSIQUE` music, `SANS` without, `PLEIN` full, `LIGNE` line, `BANDES` bands, `PLANS` planes, `CIBLES` targets, `VIES` lives.

## All the techniques

| Status | Meaning |
|---|---|
| **console** | seen working on a real console |
| **console, inside a mix** | seen on a real console as part of a larger test program |
| **console, with a reservation** | works, with a visible defect |
| emulator only | checked in an emulator whose timing was calibrated on a console; not yet tried on hardware |

Console feedback is visual ("works, looks right"), except for `code-in-ram`, which was measured there. The music demos were tried with another tune than the one shipped here.

### Something new on every line

Micro-DMA rewrites video registers during the H-blank, at almost no CPU cost.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [two-dma-colours](labs/1-per-line/two-dma-colours/) | Two DMA channels rewrite 4 palette colours per scanline: 567 colours on one screen. | **console, inside a mix** | [Per Line DMA](docs/Per-Line-DMA.md#5-four-palette-colours-per-line--567-colours-on-screen) |
| [one-dma-colours](labs/1-per-line/one-dma-colours/) | The first step: one DMA channel recycles palette entries per line, by words or double words. | emulator only (the two-channel version is the one seen on a console) | [Per Line DMA](docs/Per-Line-DMA.md#5-four-palette-colours-per-line--567-colours-on-screen) |
| [window-mask](labs/1-per-line/window-mask/) | The hardware window is rewritten on every line: lantern, iris wipe, wavy edges, coloured fog outside. | **console, inside a mix** | [Per Line DMA](docs/Per-Line-DMA.md#6-the-window-as-a-free-form-mask) |
| [self-clocked-dma](labs/1-per-line/self-clocked-dma/) | Each transfer also reprograms the timer, so that only the useful lines cost something. | **console** (basic operation; looks right, not instrumented) | [Per Line DMA](docs/Per-Line-DMA.md#8-when-a-dense-table-is-not-the-answer) |
| [sprite-layer-shift](labs/1-per-line/sprite-layer-shift/) | The global sprite offset is rewritten per line: mirrors, waves, and 128 visible sprites without touching OAM. | **console** | [Sprites and OAM](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/03_Graphics/Sprites-and-OAM.md) |
| [timer-probe](labs/1-per-line/timer-probe/) | Diagnostic: when does a line interrupt really start, from C or assembly, ROM or RAM? | emulator only (made for a console; no result reported yet) | [Per Line DMA](docs/Per-Line-DMA.md#1-the-two-per-line-triggers) |
| [mid-line-probe](labs/1-per-line/mid-line-probe/) | Diagnostic: does the video chip read the back colour, a palette, the scroll, the priority and the window once per line or pixel by pixel? Answer: colours pixel by pixel, the rest once per line. | **console** | [Per Line DMA](docs/Per-Line-DMA.md#10-probing-when-the-video-chip-reads-a-register) |

### More colours

Pictures beyond the 16 palettes of a plane, and tools to pack them.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [palette-bands](labs/2-colours/palette-bands/) | Eight fresh palettes for every row of tiles: about three times more colours, and the game keeps most of its CPU. | emulator only (the scrolling version is the one seen on a console) | [More Colours](docs/More-Colours.md#3-palette-bands-eight-palettes-per-tile-row) |
| [palette-bands-scrolling](labs/2-colours/palette-bands-scrolling/) | A 256-pixel wide stage in four versions: 16 palettes, bands, bands + second plane, two planes alone. | **console, with a reservation** (the two-plane mode is perfect; a line is visible between bands) | [More Colours](docs/More-Colours.md#3-palette-bands-eight-palettes-per-tile-row) |
| [palette-bands-vertical](labs/2-colours/palette-bands-vertical/) | The band interrupts follow the tile rows pixel by pixel while the picture scrolls vertically. | **console** | [More Colours](docs/More-Colours.md#4-bands-with-fine-vertical-scrolling) |
| [palette-bands-diagnostic](labs/2-colours/palette-bands-diagnostic/) | Four variants of the same picture, made to isolate the defect seen on a console. | **console** (runs; which variants show the line is not reported yet) | [More Colours](docs/More-Colours.md#33-the-visible-line-between-bands) |
| [temporal-blend](labs/2-colours/temporal-blend/) | Test cards: which colour gaps does the LCD blend, and which ones flicker? | **console, with a reservation** (slight flicker) | [More Colours](docs/More-Colours.md#7-the-time-axis-two-images-alternating-at-60-hz) |
| [palette-packing](labs/2-colours/palette-packing/) | A compiler that splits sprites and packs their colours so that more combinations fit in 16 palettes. | emulator only | [More Colours](docs/More-Colours.md#8-fitting-more-colour-combinations-into-16-palettes) |

### Real-time rendering

Rotation, scaling, perspective floors, filled polygons and vector lines, computed on the console.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [sprite-rotation](labs/3-rendering/sprite-rotation/) | A 32x32 sprite rotated and zoomed at 60 fps by the main CPU. | **console, inside a mix** | [Realtime Rendering](docs/Realtime-Rendering.md#2-rotating-and-scaling-a-sprite) |
| [mode7-floor](labs/3-rendering/mode7-floor/) | The basic "mode 7" floor: 160 tiles redrawn from a 256x256 texture. | **console, inside a mix** (through the 60 fps engine) | [Realtime Rendering](docs/Realtime-Rendering.md#4-a-rotating-perspective-floor-mode-7) |
| [mode7-fog](labs/3-rendering/mode7-fog/) | The floor with distance fog (two DMA channels) and music on the Z80. | **console, inside a mix** (through the 60 fps engine) | [Realtime Rendering](docs/Realtime-Rendering.md#4-a-rotating-perspective-floor-mode-7) |
| [mode7-lod](labs/3-rendering/mode7-lod/) | Far rows are drawn in wider blocks: less work where nobody can see it. | **console, inside a mix** (through the 60 fps engine) | [Realtime Rendering](docs/Realtime-Rendering.md#42-level-of-detail) |
| [mode7-60fps](labs/3-rendering/mode7-60fps/) | Unrolled kernel, drawn straight into the hidden tile set, three levels of detail. | **console, inside a mix** | [Realtime Rendering](docs/Realtime-Rendering.md#43-getting-to-a-locked-60-fps) |
| [raster-polygons](labs/3-rendering/raster-polygons/) | The edges are made by per-line scroll and window: solid shaded faces at 60 fps. | **console** | [Realtime Rendering](docs/Realtime-Rendering.md#5-filled-polygons-without-drawing-a-pixel) |
| [vector-lines](labs/3-rendering/vector-lines/) | Wireframe 3D drawn line by line into tiles taken on demand: 2 objects at 60 fps, 4 at a steady 30. | **console** | [Realtime Rendering](docs/Realtime-Rendering.md#10-vector-lines-into-tiles-taken-on-demand) |

### Voxel landscapes

Flying over a height map, from the first engine to textured mountains.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [voxel-flight](labs/4-voxel/voxel-flight/) | The base engine: 40 columns, thresholds instead of projections, 30 fps. | **console, inside a mix** (through an earlier version of voxel-mix) | [Voxel Terrain](docs/Voxel-Terrain.md#1-world-and-screen) |
| [voxel-combat](labs/4-voxel/voxel-combat/) | Enemies are cut out pixel by pixel by the mountains in front of them; scaled sprites, radar, sound. | **console, inside a mix** (through an earlier version of voxel-mix) | [Voxel Terrain](docs/Voxel-Terrain.md#4-objects-in-the-relief) |
| [voxel-worlds](labs/4-voxel/voxel-worlds/) | Canyon, moon, volcano and night city: one material per world. | **console, inside a mix** (through an earlier version of voxel-mix) | [Voxel Terrain](docs/Voxel-Terrain.md#5-making-it-readable) |
| [voxel-mix](labs/4-voxel/voxel-mix/) | Four worlds, bosses, capsules, sounds, adaptive cost control at 30 fps. | **console, with a reservation** (an earlier version works on a console but its scenery is hard to read; this version, reworked for that, has not been tried yet) | [Voxel Terrain](docs/Voxel-Terrain.md#3-holding-the-frame-rate) |
| [voxel-readable](labs/4-voxel/voxel-readable/) | Four flying events over islands: high camera, few materials, one palette per tile chosen by material and distance. | emulator only | [Voxel Terrain](docs/Voxel-Terrain.md#6-a-material-engine-for-calm-flight) |
| [voxel-textured](labs/4-voxel/voxel-textured/) | Every screen line reads its own texel along the ray: fields, hedges, rock strata, sunlit mountains with sloped crests. | emulator only | [Voxel Terrain](docs/Voxel-Terrain.md#7-textured-relief) |
| [voxel-horizon](labs/4-voxel/voxel-horizon/) | The textured engine brought down to walking height: horizon at line 62, an adventurer seen from behind looks for crystals. | emulator only | [Voxel Terrain](docs/Voxel-Terrain.md#72-a-lower-horizon-to-walk-in) |
| [voxel-oblique](labs/4-voxel/voxel-oblique/) | The height map is projected once on the PC; the console scrolls the result at 60 fps and keeps the heights for the flight. | **console** | [Voxel Terrain](docs/Voxel-Terrain.md#8-the-other-answer-precomputed-oblique-view) |
| [voxel-diorama](labs/4-voxel/voxel-diorama/) | A terraced world rendered once in 3/4 view; an adventurer walks and jumps in it, hidden to the pixel by the scenery in front of him. | emulator only | [Voxel Terrain](docs/Voxel-Terrain.md#81-the-diorama-a-prerendered-world-to-live-in) |
| [voxel-seaplane](labs/4-voxel/voxel-seaplane/) | A seaplane over the diorama: real altitude, shadow on the relief, three events with clock, scores and medals. | **console** | [Voxel Terrain](docs/Voxel-Terrain.md#82-a-plane-over-the-diorama) |
| [voxel-giant-diorama](labs/4-voxel/voxel-giant-diorama/) | The seaplane world eight times larger (4096 × 2048) in a 4 MB ROM: tiles in the second chip, the occlusion table compressed from 2 MB to 789 KB. | emulator only | [Voxel Terrain](docs/Voxel-Terrain.md#84-a-world-eight-times-larger) |
| [voxel-turning-diorama](labs/4-voxel/voxel-turning-diorama/) | The same ground rendered four times: OPTION turns the world by a quarter, the plane keeps its place and heading. | emulator only | [Voxel Terrain](docs/Voxel-Terrain.md#85-a-diorama-that-turns-by-quarters) |

### The Z80 as a coprocessor

The sound CPU computes tables, masks, paths, bullets or a road, and still plays the music.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [z80-music-player](labs/5-z80/z80-music-player/) | 109 bytes of Z80: the music is baked into its PSG writes and replayed from a small ring. | **console** | [Audio](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/04_Audio/Audio.md) |
| [z80-scroll-tables](labs/5-z80/z80-scroll-tables/) | Wave, road and lens effects: the Z80 fills a 152-line table that the DMA reads in its RAM. | **console** | [Audio](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/04_Audio/Audio.md) |
| [z80-light-mask](labs/5-z80/z80-light-mask/) | The light mask of window-mask, computed by the sound CPU instead of the main one. | **console, inside a mix** | [Z80 Coprocessor](docs/Z80-Coprocessor.md#4-a-mask-computed-by-the-z80) |
| [z80-pathfinding](labs/5-z80/z80-pathfinding/) | A breadth-first map of a maze, always fresh: 32 enemies follow shortest paths for one byte read per cell. | **console, inside a mix** | [Z80 Coprocessor](docs/Z80-Coprocessor.md#5-path-finding) |
| [z80-bullets](labs/5-z80/z80-bullets/) | 63 bullets moved, tested and written as sprite entries by the Z80; the main CPU copies 252 bytes. | **console, inside a mix** | [Z80 Coprocessor](docs/Z80-Coprocessor.md#6-bullet-engine) |
| [z80-road](labs/5-z80/z80-road/) | Bends, hills and dips computed line by line by the Z80, music included. | **console, inside a mix** (through full-mix-racer) | [Z80 Coprocessor](docs/Z80-Coprocessor.md#7-an-arcade-road) |
| [z80-road-rivals](labs/5-z80/z80-road-rivals/) | The Z80 also tells where each depth lands on screen: two rival karts are zoomed and hidden behind crests. | **console, inside a mix** (through full-mix-racer) | [Z80 Coprocessor](docs/Z80-Coprocessor.md#7-an-arcade-road) |
| [z80-infinite-world](labs/5-z80/z80-infinite-world/) | A world of 65 536 × 65 536 tiles in four biomes, nothing stored: the Z80 computes each new strip while playing the music, fast enough for 6 pixels per frame. | emulator only (slower version: **console**) | [Z80 Coprocessor](docs/Z80-Coprocessor.md#11-an-infinite-world) |
| [z80-sand](labs/5-z80/z80-sand/) | 2 560 grains of falling sand simulated by the Z80 in its 4 KB while it plays the music, 1.6 times faster than the same simulation in C on the main CPU. | emulator only | [Z80 Coprocessor](docs/Z80-Coprocessor.md#12-falling-sand-simulated-by-the-z80) |
| [z80-demo-effects](labs/5-z80/z80-demo-effects/) | Plasma, tunnel and colour bars: the Z80 computes the per-line scroll and the colours of every frame, the drawings never change. | emulator only | [Z80 Coprocessor](docs/Z80-Coprocessor.md#13-demo-effects-computed-by-the-z80) |
| [z80-synth](labs/5-z80/z80-synth/) | The Z80 reaches the DAC through an interrupt and a micro-DMA: a 4-voice wavetable synth with echo, at 6.8 kHz. | emulator only | [Z80 Coprocessor](docs/Z80-Coprocessor.md#14-the-z80-gets-a-dac-a-wavetable-synth) |

### Sampled sound

PCM played by micro-DMA, mixed in software, on top of PSG music.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [dac-stream](labs/6-audio/dac-stream/) | 8 kHz stereo PCM without any CPU work per sample, with the Z80 playing music. | **console** | [Audio](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/04_Audio/Audio.md) |
| [pcm-mixer](labs/6-audio/pcm-mixer/) | Five sampled voices mixed by the main CPU in 20 ms blocks and played by DMA. | **console, inside a mix** (through full-mix-racer) | [Sampled Audio Mixer](docs/Sampled-Audio-Mixer.md#1-architecture) |
| [full-mix-racer](labs/6-audio/full-mix-racer/) | Z80 road and music, two per-line DMA flows, two scaled rivals and the mixer: engine, tyres, passing cars. | **console** | [Sampled Audio Mixer](docs/Sampled-Audio-Mixer.md#6-cost-and-priorities) |
| [z80-sound-effects](labs/6-audio/z80-sound-effects/) | Sound effects that borrow a PSG voice from the Z80 music and give it back, through shadow registers. | emulator only | [Sampled Audio Mixer](docs/Sampled-Audio-Mixer.md#9-sound-effects-over-the-z80-music) |
| [z80-dac-samples](labs/6-audio/z80-dac-samples/) | The Z80 is the sample clock: each of its writes sends one sample by micro-DMA, the pitch is the length of its loop. | emulator only | [Sampled Audio Mixer](docs/Sampled-Audio-Mixer.md#10-a-sampler-clocked-by-the-z80) |
| [two-voice-samples](labs/6-audio/two-voice-samples/) | A pitched melody clocked by the Z80 on one converter, drums clocked by a timer on the other. | emulator only | [Sampled Audio Mixer](docs/Sampled-Audio-Mixer.md#11-two-sampled-voices-one-per-converter) |

### Beyond 64 sprites

Recycling, chaining and factoring sprites, or drawing them into a plane.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [oam-slot-reuse](labs/7-sprites/oam-slot-reuse/) | Diagnostic: from which line can an OAM entry be moved and seen a second time? | emulator only (the technique is seen on a console through sprite-recycling) | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#2-recycling-oam-entries-during-the-frame) |
| [sprite-recycling](labs/7-sprites/sprite-recycling/) | A planner computes off line which entry can be reused on which line, palettes included. | **console** | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#2-recycling-oam-entries-during-the-frame) |
| [chained-roots](labs/7-sprites/chained-roots/) | Chained groups are moved by their first sprite only, several times per frame. | **console** | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#3-moving-chained-groups-by-their-root) |
| [axis-chaining](labs/7-sprites/axis-chaining/) | Objects that share an X or a Y are chained along that axis. | **console, inside a mix** | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#4-chaining-to-publish-fewer-coordinates) |
| [software-sprites](labs/7-sprites/software-sprites/) | Up to hundreds of small objects composed into tiles with precomputed shifts. | emulator only | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#5-software-sprites-in-a-tile-plane) |
| [grid-origin](labs/7-sprites/grid-origin/) | Shifting the grid by up to 7 pixels, and scrolling it back, lowers the number of tiles to compose, with a proven bound. | emulator only | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#5-software-sprites-in-a-tile-plane) |
| [shared-motion](labs/7-sprites/shared-motion/) | A formation of up to 512 patterns moves with the scroll registers; only individual movements cost. | emulator only | [Sprites Beyond 64](docs/Sprites-Beyond-64.md#6-factoring-a-common-movement) |
| [bullet-plane](labs/7-sprites/bullet-plane/) | Up to 128 bullets composed into plane tiles; the sprites stay free for the game. | **console** (seen in a complete level at 30 fps) | [Tilemaps and Scrolling](https://github.com/Tixul/NgpCraft_dev_ref/blob/main/docs/03_Graphics/Tilemaps-and-Scrolling.md) |

### CPU and memory

Faster code, fewer collision tests, smaller tiles.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [code-in-ram](labs/8-cpu-memory/code-in-ram/) | Measures the same routines from the cartridge and from RAM: 1.6 to 1.8 times faster. | **console** (measured there) | [CPU and Memory Techniques](docs/CPU-and-Memory-Techniques.md#1-hot-code-in-ram) |
| [code-overlays](labs/8-cpu-memory/code-overlays/) | Several routines share one RAM window, loaded by the CPU or by DMA ahead of time. | **console** | [CPU and Memory Techniques](docs/CPU-and-Memory-Techniques.md#2-swapping-code-in-and-out-overlays) |
| [collision-scheduler](labs/8-cpu-memory/collision-scheduler/) | Each object gets the date of its earliest possible contact; before that, no test. | emulator only | [CPU and Memory Techniques](docs/CPU-and-Memory-Techniques.md#4-scheduling-collision-tests) |
| [tile-audit](labs/8-cpu-memory/tile-audit/) | Counts exact, mirrored and colour-permuted duplicates in tile banks. | PC tool | [CPU and Memory Techniques](docs/CPU-and-Memory-Techniques.md#5-compressing-tiles) |
| [tile-dictionary](labs/8-cpu-memory/tile-dictionary/) | A small row dictionary with fast TLCS-900 decoders. | emulator only (sources only, no demo) | [CPU and Memory Techniques](docs/CPU-and-Memory-Techniques.md#5-compressing-tiles) |
| [pose-cache](labs/8-cpu-memory/pose-cache/) | Keeps decoded frames in RAM. Published as a warning: least-recently-used was slower than always decoding. | emulator only (sources only, no demo) | [CPU and Memory Techniques](docs/CPU-and-Memory-Techniques.md#6-caching-decoded-poses) |

### 3D engines

Ray casting, sectors and textured polygons, drawn by the main CPU into the tiles of the hidden plane.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [raycaster](labs/9-3d-engines/raycaster/) | A first-person maze with textured walls at a locked 30 fps: 40 rays, one byte per tile row, the two planes as a double buffer, ceiling and floor by per-line DMA. | emulator only | [Realtime Rendering](docs/Realtime-Rendering.md#11-a-ray-cast-maze) |
| [raycaster-objects](labs/9-3d-engines/raycaster-objects/) | 16 scaled objects drawn into the wall columns, hidden ray by ray by the walls. | emulator only | [Realtime Rendering](docs/Realtime-Rendering.md#12-objects-in-the-maze) |
| [raycaster-doors](labs/9-3d-engines/raycaster-doors/) | Doors that slide into the wall, the corridor seen through the opening. | emulator only | [Realtime Rendering](docs/Realtime-Rendering.md#13-sliding-doors) |
| [textured-cube](labs/9-3d-engines/textured-cube/) | A die with textured faces turning on three axes, edges without division, one span per column. | emulator only | [Realtime Rendering](docs/Realtime-Rendering.md#14-textured-polygons) |
| [SECTEURS](games/secteurs/) (game) | A sector engine in the style of Doom: portals, heights, textured walls and floors, doors, lifts, lights; a complete game in five levels. | emulator only | [Realtime Rendering](docs/Realtime-Rendering.md#15-a-sector-engine-and-a-game-on-it) |

### Visual effects

Effects that a tile machine is not supposed to do.

| Lab | What it does | Status | Doc |
|---|---|---|---|
| [destructible-terrain](labs/10-effects/destructible-terrain/) | A landscape carved to the pixel by bombs, scrolling at 60 fps: fixed tile slots, copy on write into a RAM pool, carving by row masks. | emulator only | [Visual Effects](docs/Visual-Effects.md#7-terrain-destroyed-to-the-pixel) |
| [cloud-shadows](labs/10-effects/cloud-shadows/) | Cloud shadows that follow the relief of a prerendered world, as a dither or as a veil that alternates on every frame. | emulator only | [Visual Effects](docs/Visual-Effects.md#6-cloud-shadows-that-follow-the-relief) |
| [water-reflection](labs/10-effects/water-reflection/) | A sunset reflected in a rippling lake: the same tiles in dark palettes, scrolled line by line from a table the Z80 computes. | emulator only | [Per Line DMA](docs/Per-Line-DMA.md#11-a-rippling-reflection-computed-by-the-z80) |
| [tile-video](labs/10-effects/tile-video/) | Full-screen video at 15 images a second from a tile codec: new tiles, map words and palettes per image, the two planes as a double buffer. | emulator only | [Visual Effects](docs/Visual-Effects.md#1-full-screen-video-from-a-tile-codec) |
| [palette-lighting](labs/10-effects/palette-lighting/) | A lantern lights a wall and a door: tiles hold the slope of the relief, the 16 palettes are 16 light zones. | emulator only | [Visual Effects](docs/Visual-Effects.md#2-dynamic-lighting-by-palette) |
| [true-transparency](labs/10-effects/true-transparency/) | See-through shapes that tint the scrolling scenery to the pixel, at 60 fps, with no colour blending in the hardware. | emulator only | [Visual Effects](docs/Visual-Effects.md#3-true-transparency-to-the-pixel) |
| [proportional-font](labs/10-effects/proportional-font/) | A proportional font with French accents, a shadow and kerning, drawn into tiles: twice as much text in the box. | emulator only | [Visual Effects](docs/Visual-Effects.md#4-a-proportional-font-with-kerning) |
| [cast-shadows](labs/10-effects/cast-shadows/) | A torch whose light is stopped by the walls, with braziers and a fog of war, at 60 fps. | emulator only | [Visual Effects](docs/Visual-Effects.md#5-cast-shadows-and-fog-of-war) |

### Documented, without a lab of their own

- [Plane priority changed per line](docs/Per-Line-DMA.md#7-plane-priority-per-line), shown in `temporal-blend`.
- [Even road stripes](docs/Z80-Coprocessor.md#71-even-stripes), tested inside a game that is not part of this repository.
- [Reloading tiles for each row](docs/More-Colours.md#6-reloading-tiles-per-row-studied-not-worth-it): studied, not worth it.
- [Ideas that failed](docs/Overview.md#7-ideas-that-failed), so that nobody pays for them twice.

## Games

Small games made to try the techniques in real conditions: with input, collisions, sound and a frame budget. Each page says which techniques the game uses, what they do in it and what the mix cost. ROMs are in [roms/games/](roms/games/); the texts on screen are in French.

| [![NADIR](games/nadir/screenshot.png)](games/nadir/) |
|---|
| **NADIR**: the biggest of them, with nearly everything inside |

| | |
|---|---|
| [![CAP COUCHANT](games/cap-couchant/screenshot.png)](games/cap-couchant/) | [![CRÉPUSCULE](games/crepuscule/screenshot.png)](games/crepuscule/) |
| **CAP COUCHANT**: mode 7 at 60 fps | **CRÉPUSCULE**: 81 colours, bullets drawn as tiles |
| [![ÉCLAT](games/eclat/screenshot.png)](games/eclat/) | [![COLOSSE](games/colosse/screenshot.png)](games/colosse/) |
| **ÉCLAT**: 239 scrolling colours, sampled sound | **COLOSSE**: bullets by the Z80, rotating core |
| [![SPECTRE](games/spectre/screenshot.png)](games/spectre/) | [![ABYSSE](games/abysse/screenshot.png)](games/abysse/) |
| **SPECTRE**: a translucent ghost | **ABYSSE**: light, paths and music on one Z80 |
| [![BULLET HELL](games/bullet-hell/screenshot.png)](games/bullet-hell/) | [![PLEIN GAZ](games/plein-gaz/screenshot.png)](games/plein-gaz/) |
| **BULLET HELL**: up to 112 enemy bullets, 30 fps held | **PLEIN GAZ**: road, hills, zoomed rivals, sampled engine |
| [![VIRAGE](games/virage/screenshot.png)](games/virage/) | [![ROUTE](games/route/screenshot.png)](games/route/) |
| **VIRAGE**: kart race on a mode 7 track | **ROUTE**: pseudo-3D road prepared by the Z80 |
| [![LANTERNE](games/lanterne/screenshot.png)](games/lanterne/) | [![TRAQUE](games/traque/screenshot.png)](games/traque/) |
| **LANTERNE**: a lantern made of the window | **TRAQUE**: mushrooms that find their way by the Z80 |
| [![CARREFOUR](games/carrefour/screenshot.png)](games/carrefour/) | [![LES 5 ERREURS](games/cinq-erreurs/screenshot.png)](games/cinq-erreurs/) |
| **CARREFOUR**: sprites shifted line by line | **LES 5 ERREURS**: two rich pictures on one screen |
| [![BRAISE SOUS ZÉRO](games/braise-sous-zero/screenshot.png)](games/braise-sous-zero/) | [![GALERIE](games/galerie/screenshot.png)](games/galerie/) |
| **BRAISE SOUS ZÉRO**: curtains of frost sharing their motion | **GALERIE**: a 3D mine ride with polygon rocks and gems |
| [![SILLAGE](games/sillage/screenshot.png)](games/sillage/) | [![SECTEURS](games/secteurs/screenshot.png)](games/secteurs/) |
| **SILLAGE**: a 3D rail shooter in a canyon | **SECTEURS**: a sector engine, five levels to fight through |

| Game | What it is | Status | Techniques |
|---|---|---|---|
| [NADIR](games/nadir/) | A complete game in five missions where daylight kills: voxel flight, torch-lit station, glass sea, final boss. | emulator only | [voxel-mix](labs/4-voxel/voxel-mix/), [dac-stream](labs/6-audio/dac-stream/), [window-mask](labs/1-per-line/window-mask/), [z80-pathfinding](labs/5-z80/z80-pathfinding/), [mode7-60fps](labs/3-rendering/mode7-60fps/), [two-dma-colours](labs/1-per-line/two-dma-colours/), [sprite-rotation](labs/3-rendering/sprite-rotation/), [z80-bullets](labs/5-z80/z80-bullets/), [code-in-ram](labs/8-cpu-memory/code-in-ram/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [CAP COUCHANT](games/cap-couchant/) | Mode 7 at 60 fps, at sunset. | **console** | [mode7-60fps](labs/3-rendering/mode7-60fps/), [two-dma-colours](labs/1-per-line/two-dma-colours/), [code-in-ram](labs/8-cpu-memory/code-in-ram/), [chained-roots](labs/7-sprites/chained-roots/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [ABYSSE](games/abysse/) | A submarine, a headlight, and three jobs on one Z80. | **console** | [z80-light-mask](labs/5-z80/z80-light-mask/), [z80-pathfinding](labs/5-z80/z80-pathfinding/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [COLOSSE](games/colosse/) | One boss, both processors working at full load. | **console** | [z80-bullets](labs/5-z80/z80-bullets/), [sprite-rotation](labs/3-rendering/sprite-rotation/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [BULLET HELL](games/bullet-hell/) | A complete shooter level with up to 112 enemy bullets. | **console** (30 fps held) | [bullet-plane](labs/7-sprites/bullet-plane/), [code-in-ram](labs/8-cpu-memory/code-in-ram/) |
| [ÉCLAT](games/eclat/) | A vertical shooter over a 239-colour forest. | emulator only | [palette-bands-vertical](labs/2-colours/palette-bands-vertical/), [pcm-mixer](labs/6-audio/pcm-mixer/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [CRÉPUSCULE](games/crepuscule/) | A witch, a sunset and a storm of bullets. | emulator only | [palette-bands-scrolling](labs/2-colours/palette-bands-scrolling/), [bullet-plane](labs/7-sprites/bullet-plane/), [chained-roots](labs/7-sprites/chained-roots/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [SPECTRE](games/spectre/) | A haunted library with a really translucent ghost. | emulator only | [temporal-blend](labs/2-colours/temporal-blend/), [dac-stream](labs/6-audio/dac-stream/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [LES 5 ERREURS](games/cinq-erreurs/) | Two rich pictures on one screen. | emulator only | [palette-bands](labs/2-colours/palette-bands/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [LANTERNE](games/lanterne/) | Explore a crypt with a lantern that runs out of oil. | emulator only | [window-mask](labs/1-per-line/window-mask/), [code-in-ram](labs/8-cpu-memory/code-in-ram/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [TRAQUE](games/traque/) | The lantern again, but the mushrooms now chase you. | emulator only | [window-mask](labs/1-per-line/window-mask/), [z80-pathfinding](labs/5-z80/z80-pathfinding/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [CARREFOUR](games/carrefour/) | Cross four lanes of traffic. | emulator only | [sprite-layer-shift](labs/1-per-line/sprite-layer-shift/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [ROUTE](games/route/) | A pseudo-3D race against the clock. | emulator only | [z80-scroll-tables](labs/5-z80/z80-scroll-tables/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [VIRAGE](games/virage/) | Kart race on a mode 7 track. | emulator only | [mode7-floor](labs/3-rendering/mode7-floor/), [mode7-lod](labs/3-rendering/mode7-lod/), [two-dma-colours](labs/1-per-line/two-dma-colours/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [PLEIN GAZ](games/plein-gaz/) | Everything at once: road, hills, zoomed rivals, sampled engine. | emulator only | [full-mix-racer](labs/6-audio/full-mix-racer/), [z80-road](labs/5-z80/z80-road/), [z80-road-rivals](labs/5-z80/z80-road-rivals/), [pcm-mixer](labs/6-audio/pcm-mixer/), [chained-roots](labs/7-sprites/chained-roots/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [BRAISE SOUS ZÉRO](games/braise-sous-zero/) | A small flame between moving curtains of frost. | emulator only | [shared-motion](labs/7-sprites/shared-motion/), [tile-audit](labs/8-cpu-memory/tile-audit/) |
| [GALERIE](games/galerie/) | Down a mine shaft in 3D: no pixel drawn for the walls, rocks and gems as real polygon models. | emulator only | [raster-polygons](labs/3-rendering/raster-polygons/), [z80-scroll-tables](labs/5-z80/z80-scroll-tables/), [code-in-ram](labs/8-cpu-memory/code-in-ram/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [SILLAGE](games/sillage/) | A 3D rail shooter in a desert canyon, on the engine of GALERIE. | emulator only | [raster-polygons](labs/3-rendering/raster-polygons/), [z80-scroll-tables](labs/5-z80/z80-scroll-tables/), [code-in-ram](labs/8-cpu-memory/code-in-ram/), [z80-music-player](labs/5-z80/z80-music-player/) |
| [SECTEURS](games/secteurs/) | A first-person shooter in five levels on an original sector engine: heights, portals, doors, lifts, textured floors. | emulator only | [Realtime Rendering §15](docs/Realtime-Rendering.md#15-a-sector-engine-and-a-game-on-it), [code-in-ram](labs/8-cpu-memory/code-in-ram/), [z80-music-player](labs/5-z80/z80-music-player/) |

## Documentation

| Page | Content |
|---|---|
| [Overview](docs/Overview.md) | status, cost and resources of each technique, how to combine them, failures |
| [Per-Line DMA](docs/Per-Line-DMA.md) | two flows per line, gradients, window masks |
| [More Colours](docs/More-Colours.md) | second plane, palette bands, alternating images |
| [Real-Time Rendering](docs/Realtime-Rendering.md) | rotation, mode 7, polygons, vector lines, ray casting, textured polygons, a sector engine |
| [Voxel Terrain](docs/Voxel-Terrain.md) | engines, frame rate, readability, texture, a prerendered world to live in, screen changes without a lost frame, larger and turning worlds |
| [Z80 Coprocessor](docs/Z80-Coprocessor.md) | masks, paths, bullets, roads, an infinite world, falling sand, demo effects, a synth |
| [Sampled Audio Mixer](docs/Sampled-Audio-Mixer.md) | stereo mixing by DMA, sound effects over the music, samples clocked by the Z80 |
| [Visual Effects](docs/Visual-Effects.md) | video, lighting by palette, transparency, a proportional font, cast shadows, cloud shadows, destructible terrain |
| [Sprites Beyond 64](docs/Sprites-Beyond-64.md) | recycling, chaining, software sprites |
| [CPU and Memory](docs/CPU-and-Memory-Techniques.md) | code in RAM, overlays, scheduling, compression |

The basics (registers, tiles, sound, tool chain) are in the [NGPC dev reference](https://tixul.github.io/NgpCraft_dev_ref/).

## Build

You need Windows, Python 3.11 or later with `numpy`, `pillow` and `scipy` (plus `numba` for the voxel dioramas, voxel-seaplane and cloud-shadows, `scikit-learn` for palette-lighting), and the official Toshiba TLCS-900 tool chain, which is **not** included. Set `THOME` to its folder (default `C:\t900`).

```
pip install numpy pillow scipy numba scikit-learn
python build_all.py                 # everything, about a minute (tile-video encodes its clips once: ~4 more minutes)
python build_all.py window-mask     # one lab or one game
```

```
labs/<category>/<lab>/   sources, generator, notes, screenshot
games/<game>/            the same for each game
roms/                    ready-to-run ROMs (games in roms/games/), rewritten by build_all.py
common/                  shared by labs and games: Z80 assembler, sound module, tune, pictures
docs/                    how and why it works
build_all.py             builds one lab or game, several or all
```

## Credits and licence

[CREDITS.md](CREDITS.md) names the people and programs whose ideas we build on. Code and assets are under the [MIT licence](LICENSE).

Neo Geo Pocket Color is a trademark of its owner. This is an independent project, not affiliated with SNK.
