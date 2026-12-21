# Cache of decoded animation frames

Keeps decoded frames in RAM. Published as a warning: least-recently-used was slower than always decoding.

- **Status:** emulator only (sources only, no demo)
- **How it works:** [CPU and Memory Techniques](../../../docs/CPU-and-Memory-Techniques.md#6-caching-decoded-poses)

`src/cache.c` and `src/decode.asm` are meant to be read, or linked into your own project.
