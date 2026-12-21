"""Write a precomputed data blob into a padded ROM at a fixed offset (FENETRE_LIGNE).

    python tools/bake.py <rom.ngc> <blob.bin> <offset>

The region must be erased (0xFF) and end before the BIOS-owned last 64 KB.
"""
import os
import sys

rom, blob, off = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
img = bytearray(open(rom, "rb").read())
data = open(blob, "rb").read()
if off + len(data) > len(img) - 0x10000:
    sys.exit(f"blob {len(data):#x} at {off:#x} reaches the BIOS-owned last 64 KB")
if any(b != 0xFF for b in img[off:off + len(data)]):
    sys.exit(f"region {off:#x}..{off + len(data):#x} is not empty (code too big?)")
img[off:off + len(data)] = data
tmp = rom + ".tmp"
with open(tmp, "wb") as f:
    f.write(img)
os.replace(tmp, rom)
print(f"[bake] {rom}: {len(data):#x} bytes at {off:#x} (address {0x200000 + off:#x})")
