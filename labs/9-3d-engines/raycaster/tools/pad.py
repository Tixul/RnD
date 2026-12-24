"""Pad a ROM with 0xFF (erased flash) to a cartridge size.

    python tools/pad.py <in.ngc> <size_mbit 4|8|16> <out.ngc>
"""
import os
import sys

src, mbit, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3]
if mbit not in (4, 8, 16, 32):
    sys.exit("size must be 4, 8, 16 or 32 (Mbit)")
size = mbit * 1024 * 1024 // 8

code = open(src, "rb").read()
if len(code) > size - 0x10000:
    sys.exit(f"code is {len(code):#x} bytes, reaches the BIOS-owned last 64 KB")

img = bytearray(b"\xFF" * size)
img[: len(code)] = code

tmp = dst + ".tmp"
with open(tmp, "wb") as f:
    f.write(img)
os.replace(tmp, dst)
print(f"[pad] {dst}: {mbit} Mbit, code {len(code):#x} bytes")
