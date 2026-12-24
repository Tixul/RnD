# Full-screen video from a tile codec

Full-screen video (160 x 152, 15 images per second, 24 s in a loop) without any bitmap mode: a tile codec decoded by the main CPU into the hidden plane.

![Full-screen video from a tile codec](screenshot.png)

- **Status:** emulator only
- **Controls:** Plays in a loop. B: hide the counters.
- **ROM:** [roms/tile-video.ngc](../../../roms/tile-video.ngc) (2 MB)
- **How it works:** [Visual Effects](../../../docs/Visual-Effects.md#1-full-screen-video-from-a-tile-codec)
- **Build:** run `build.ps1` here, or `python build_all.py tile-video` from the root. The first build makes the video and encodes it (about 4 minutes).

## The three parts

The video is made by program (no third-party footage), one hard case per part:

| Part | What it tests | PSNR | New tiles per image |
|---|---|---|---|
| `TORE` | a lit torus over a still starry sky: most tiles repeat | 28.9 dB | 98 |
| `FRACTALE` | a zoom into the Mandelbrot set: every tile changes every image | 19.8 dB | 170 |
| `VOYAGE` | sideways travel over a night town, by pixels (not by 8) | 36.5 dB | 5 |

Decoding costs 93 lines per video image on average, 180 at worst (22.6 % of the main CPU). The stream is 974 036 bytes for 360 images. Counters (sprites): part, image number, `CPU` = free main CPU, `RET` = images not ready in time.

## Files

| File | Role |
|---|---|
| `video_src.py` | the source video, made by program |
| `encoder.py` | the tile codec (palettes by k-means, tiles in 4 orientations, 448 places shared by both planes) |
| `generate.py` | music, packing of the stream; writes `src/assets.h` |
| `src/decode.asm` | the decoder (copies only) |
| `tools/insert_blob.py` | puts the stream into the ROM |
| `tools/` | other build helpers and the font generator |
