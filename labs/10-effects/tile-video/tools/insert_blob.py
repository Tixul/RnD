"""Put a data blob into a padded ROM at a file offset (tile-video: the video stream).

    python tools/insert_blob.py <rom.ngc> <blob.bin> <offset>
Refuses if the blob would overlap the code or reach the last 64 KB (BIOS-owned save area)."""
import os
import sys

rom, blob, off = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
img = bytearray(open(rom, 'rb').read())
data = open(blob, 'rb').read()
code_end = len(img.rstrip(b'\xFF'))
if code_end > off:
    sys.exit(f'code ends at {code_end:#x}, past the blob offset {off:#x}')
if off + len(data) > len(img) - 0x10000:
    sys.exit(f'blob ends at {off + len(data):#x}, reaches the last 64 KB of a {len(img):#x} ROM')
img[off:off + len(data)] = data
tmp = rom + '.tmp'
open(tmp, 'wb').write(img)
os.replace(tmp, rom)
print(f'[blob] {len(data)} bytes at {off:#x} (ends {off + len(data):#x}), code ends {code_end:#x}')
