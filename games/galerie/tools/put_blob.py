"""put_blob.py SRC ROM OFFSET - write the bytes of SRC into ROM at file OFFSET (the ROM must be
large enough and the zone must be free: 0xFF padding or zeros)."""
import sys
from pathlib import Path

src, rom, ofs = Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]), int(sys.argv[3], 0)
data = bytearray(rom.read_bytes())
assert ofs + len(src) <= len(data), 'ROM too small'
assert all(b in (0x00, 0xFF) for b in data[ofs:ofs + len(src)]), 'zone not free'
data[ofs:ofs + len(src)] = src
tmp = rom.with_suffix('.tmp')
tmp.write_bytes(data); tmp.replace(rom)
print(f'[put_blob] {len(src)} bytes at {ofs:#x} of {rom.name}')
