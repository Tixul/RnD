"""place.py PLAN ROM - DIORAMA_GEANT v2: write every block of the world where monde.py placed it (build/rom_plan.txt:
'file offset' per line, offsets in the ROM file; monde.h has the same addresses for the program)."""
import sys
from pathlib import Path

plan, rom = Path(sys.argv[1]), Path(sys.argv[2])
data = bytearray(rom.read_bytes())
code = Path(rom.parent / 'main.ngc').stat().st_size
for ln in plan.read_text(encoding='ascii').split('\n'):
    if not ln.strip(): continue
    f, ofs = ln.split(); ofs = int(ofs, 0); src = Path(f).read_bytes()
    assert ofs >= code, 'the program reaches %s' % f
    assert ofs + len(src) <= len(data), 'ROM too small'
    assert all(b in (0x00, 0xFF) for b in data[ofs:ofs + len(src)]), 'zone not free: %s' % f
    data[ofs:ofs + len(src)] = src
    print(f'[place] {f}: {len(src)} bytes at {ofs:#x}')
for top in (0x1F0000, 0x3F0000):
    assert all(b == 0xFF for b in data[top:top + 0x10000]), 'the last 64 KB of a chip are used'
tmp = rom.with_suffix('.tmp')
tmp.write_bytes(data); tmp.replace(rom)
