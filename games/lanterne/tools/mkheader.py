"""Write the 64-byte NGPC cartridge header into a ROM built by the OFFICIAL chain.

s242ngp does not synthesise it: in the SDK the header is an `f_header` section that
a startup module supplies, and this ROM has no startup -- main() IS the entry. So
we write the 64 bytes ourselves, in the layout a retail cartridge uses:

    0x00..0x1B  " LICENSED BY SNK CORPORATION"
    0x1C..0x1F  entry point, little-endian
    0x20..0x21  game id      0x22 version      0x23 mode (0x00 = mono-compatible, 0x10 = colour only)
    0x24..0x2F  title, 12 bytes, space-padded
"""
import sys

rom_path, entry_hex, title = sys.argv[1], sys.argv[2], sys.argv[3]
data = bytearray(open(rom_path, "rb").read())
if len(data) < 0x40:
    sys.exit(f"{rom_path}: too small to hold a header")

hdr = bytearray(0x40)
hdr[0x00:0x1C] = b" LICENSED BY SNK CORPORATION"
hdr[0x1C:0x20] = int(entry_hex, 16).to_bytes(4, "little")
hdr[0x20:0x22] = (0).to_bytes(2, "little")   # game id
hdr[0x22] = 0x00                             # version
hdr[0x23] = 0x10                             # NGPC colour only: palette experiment
hdr[0x24:0x30] = title.encode("ascii")[:12].ljust(12, b" ")
data[0:0x40] = hdr

open(rom_path, "wb").write(bytes(data))
print(f"[mkheader] {rom_path}: entry 0x{int(entry_hex, 16):06X}, title {title!r}, colour-only")
