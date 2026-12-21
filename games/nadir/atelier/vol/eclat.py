"""ECLAT : la tuile 8x8 commune au rayon des Miroirs (palette PAL_ACTIF), au tir et a la flamme du Martinet (palette froide).   py -3.11 -B eclat.py -> eclat.h, eclat_x6.png"""
from pathlib import Path
from PIL import Image
I = Path(__file__).resolve().parent
T = "...11... ..1221.. .122221. 12233221 12233221 .122221. ..1221.. ...11...".split()
CHAUD, FROID = (0x630, 0xFB3, 0xFFF), (0x025, 0x2BD, 0xDFF)
rgb = lambda c: tuple(17 * ((c >> s) & 15) for s in (8, 4, 0))
(I / 'eclat.h').write_text('/* Genere par nadir/atelier/vol/eclat.py. Remplace la tuile SHOT_BASE. Rayon : palette sprite de PAL_ACTIF ; tir et flamme : palette de la balise (froide). */\nstatic const unsigned short __far ECLAT_TUILE[8] = {' + ','.join(f'0x{sum((0 if c == "." else int(c)) << 14 - 2 * x for x, c in enumerate(l)):04X}' for l in T) + '};\n', encoding='ascii')
im = Image.new('RGB', (160, 56))
for x in range(160): [im.putpixel((x, y), rgb((0x227, 0xFC5, 0xD63, 0x97B)[x // 40])) for y in range(56)]
def pose(x, y, p):
    for j, l in enumerate(T):
        for i, c in enumerate(l):
            if c != '.' and 0 <= x + i < 160: im.putpixel((x + i, y + j), rgb(p[int(c) - 1]))
for f in range(4):
    for k in range(4): pose(f * 40 + 2 + 8 * k, 4, CHAUD); pose(f * 40 + 2 + 6 * k, 18 + 8 * k, CHAUD) if k < 4 else None
    pose(f * 40 + 28, 20, FROID); pose(f * 40 + 28, 36, FROID)
im.resize((960, 336), 0).save(I / 'eclat_x6.png')
