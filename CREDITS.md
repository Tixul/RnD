# Credits

Code, demos and measurements: Tixul.

Techniques here were written and measured independently unless noted; no third-party code is included. Ideas we build on, or that others found first:

- **Thor / Shadow Of Dawn** (`ngpcdev`, MIT licence): palettes renewed every 8 lines with double buffering by row parity ("HiColor"), which our palette bands adapt to an interrupt. Also earlier work on sampled sound by
  micro-DMA, a software mode 7, 128 sprites by rewriting OAM mid-screen, and filled 3D.
- **/Mic**, *udmadac* (2012): DAC playback by micro-DMA.
- **SNK**, *Samurai Shodown! 2*: window size changed from a line interrupt, the hardware evidence that the window is taken per line.
- **NovaLogic**, *Comanche* (1992): the voxel-space principle.

## Assets

The pictures, sprites and tiles in `common/art` and in the generators come from Tixul's own projects. Some of them, and part of the pictures of the games, started from images made with an image generator; the page of each game says which. The tune of the music demos (`common/make_song.py`) was written for this repository.

## Tools

Built with the Toshiba TLCS-900 tool chain (not included), Python, NumPy and Pillow.
