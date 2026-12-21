# Tile compression (PC tool + decoders)

A small row dictionary with fast TLCS-900 decoders.

- **Status:** emulator only (sources only, no demo)
- **How it works:** [CPU and Memory Techniques](../../../docs/CPU-and-Memory-Techniques.md#5-compressing-tiles)

`pack.py` compresses the tile banks found in `common/art` (it reuses [tile-audit](../tile-audit/)); `src/` holds the decoders, to link into your own project.

```
python pack.py --help
```
