"""Only the letters in use: light on a solid background (index 2)."""
import re, runpy, sys
from pathlib import Path
H = Path(__file__).resolve().parents[1]
src = (H.parents[1] / '2-colours/palette-bands-diagnostic/tools/make_font.py').read_text(encoding='utf8').split('pixels = []')[0]; ns = {}; exec(src, ns); G = ns['GLYPHS']
O = ' 0123456789ABCDEFGHIJLMNOPRSTUVX/:'; o = []
for c in O:
    rows = ['0000000'] + ['0' + r + '0' for r in G.get(c, ['00000'] * 7)]
    for r in rows: w = sum((1 if b == '1' else 2) << (14 - 2 * x) for x, b in enumerate((r + '0')[:8])); o += [w & 255, w >> 8]
assert 466 + len(O) <= 512
(H / 'src/font.h').write_text('#define NFONT %d\nstatic const u8 __far ORDER[] = "%s";\nstatic const u8 __far FONT[%d] = {%s};\n' % (len(O), O, len(o), ','.join(map(str, o))), encoding='ascii')
