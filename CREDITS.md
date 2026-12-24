# Credits

Code, demos and measurements: Tixul.

Techniques here were written and measured independently unless noted; no third-party code is included. Ideas we build on, or that others found first:

- **Thor / Shadow Of Dawn** (`ngpcdev`, MIT licence): palettes renewed every 8 lines with double buffering by row parity ("HiColor"), which our palette bands adapt to an interrupt. Also earlier work on sampled sound by
  micro-DMA, a software mode 7, 128 sprites by rewriting OAM mid-screen, and filled 3D.
- **/Mic**, *udmadac* (2012): DAC playback by micro-DMA.
- **SNK**, *Samurai Shodown! 2*: window size changed from a line interrupt, the hardware evidence that the window is taken per line.
- **NovaLogic**, *Comanche* (1992): the voxel-space principle.
- **Vicarious Visions**, *Tony Hawk's Pro Skater 2* on the Game Boy Advance (2001): a prerendered world paired with a height map, the idea behind voxel-diorama and voxel-seaplane. Also read for these, ideas only: the GBA voxel demo by juanmv94, Sik's voxel work on the Mega Drive, Tonc by Jasper Vijn (GBA mode 7), and 1-bit landscape experiments on the Playdate.
- **Nintendo**, *Pilotwings* (1990): the idea of scored flying events (voxel-readable, voxel-horizon, voxel-seaplane). No graphics, sound, text or level taken.
- **W. E. Lorensen and H. E. Cline**, marching cubes (SIGGRAPH 1987): z80-infinite-world chooses each tile from its 4 corners, the 2D form of it (marching squares).
- **J. E. Bresenham**, line drawing algorithm (IBM Systems Journal, 1965), used by vector-lines; the look of the vector arcade machines in general (genre only, no game in particular).
- **Argonaut / Nintendo**, *Star Fox* (1993): the genre of SILLAGE, a 3D rail shooter seen from behind the ship. Genre only: no graphics, sound, text, ship or level taken.
- **id Software**, *Wolfenstein 3D* (1992) and *Doom* (1993): ray casting on a grid, sliding doors, and for SECTEURS the sectors, visplanes and drawn segments. Ideas only: no code, graphics, sound or level taken.
- **Ken Silverman**, the Build engine (1995): sectors joined by portals.
- **Lode Vandevenne**, "Raycasting" tutorial (lodev.org): the camera-plane method (no trigonometry, no fish-eye correction) and its sprite part.
- **Chris Hecker**, articles on perspective texture mapping (1995-96): affine spans and exact 1/z, u/z interpolation (textured-cube).
- **DMA Design**, *Lemmings* (1991), and **Team17**, *Worms* (1995): the genre of destructible-terrain (genre only).
- **Falling Sand Game** (2005) and **Dan-Ball**, *Powder Game*: the genre of falling-sand toys behind z80-sand (genre only, no code taken).
- Classic techniques with no single author, rewritten here: per-line water reflections, the demoscene plasma, tunnel and colour bars, tile-based video codecs, wavetable synthesis, sound effects that borrow a music voice, the roguelike field of view and fog of war, pair kerning of proportional fonts.

## Assets

The pictures, sprites and tiles in `common/art` and in the generators come from Tixul's own projects. Some of them, and part of the pictures of the games, started from images made with an image generator; the page of each game says which. The tune of the music demos (`common/make_song.py`) was written for this repository.

## Tools

Built with the Toshiba TLCS-900 tool chain (not included), Python, NumPy, Pillow, SciPy, Numba and scikit-learn.
