"""ECLAT - le decor du shoot vertical en BANDES DE PALETTES (labo labs/2-colours/palette-bands-vertical,
convertisseur de palette-bands-scrolling reutilise tel quel ; idee des bandes : Thor, voir
CREDITS.md).
Source : concept ComfyUI concepts/decor_g2.png (512x1024) ramene a 160x320, puis rendu BOUCLABLE
sur 256 lignes (= hauteur de la carte materielle, qui boucle seule) : les 64 lignes 256..319
sont fondues dans les lignes 0..63, la ligne 255 enchaine donc sur la ligne 0.
8 palettes par rangee de tuiles (32 rangees), un fond unique. Budget de tuiles : ce que les
sprites laissent (build/sprites.json).
Ecrit src/decor.h et build/decor_*.png. Long (quelques minutes) : saute si src/decor.h est plus
recent que la source et ce script (forcer : supprimer src/decor.h).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
SRC = HERE / 'concepts' / 'decor_g2.png'
OUT = HERE / 'src' / 'decor.h'
BLEND = 24


def bouclable():
    """Fenetre [y0, y0 + S) de la source (largeur 160) dont les deux bords se ressemblent le plus
    (rivere au meme endroit), etiree a 256 lignes ; les BLEND lignes qui suivent la fenetre sont
    fondues dans le haut : la ligne 255 enchaine sur la ligne 0."""
    a = np.asarray(Image.open(SRC).convert('RGB').resize((160, 320), Image.LANCZOS)).astype(np.float64)
    best = None
    for y0 in range(0, 80):
        for S in range(220, 320 - y0 - BLEND):
            d = np.abs(a[y0:y0 + 24] - a[y0 + S:y0 + S + 24]).mean()
            if best is None or d < best[0]:
                best = (d, y0, S)
    d, y0, S = best
    k = 256 / S
    h = int(round((S + BLEND) * k))
    w = Image.fromarray(a[y0:y0 + S + BLEND].astype(np.uint8)).resize((160, h), Image.LANCZOS)
    b = np.asarray(w).astype(np.float64)
    img = b[:256].copy()
    nb = h - 256
    for y in range(nb):
        t = y / nb
        img[y] = (1 - t) * b[256 + y] + t * b[y]
    print(f'boucle : source lignes {y0}..{y0 + S} (sur 320), ecart des bords {d:.1f}, fondu {nb} lignes')
    return img


def main():
    sj = json.loads((HERE / 'build' / 'sprites.json').read_text(encoding='ascii'))
    max_tiles = sj['base'] - 1
    if OUT.exists() and OUT.stat().st_mtime > max(SRC.stat().st_mtime, Path(__file__).stat().st_mtime):
        head = OUT.read_text(encoding='ascii').split('\n', 6)
        if f'#define DECOR_MAXT {max_tiles}' in head:
            print('decor.h a jour')
            return
    os.environ['MAX_TILES'] = str(max_tiles)
    sys.path.insert(0, str(LABS / '2-colours/palette-bands-scrolling'))
    import convert as cv  # noqa: E402
    cv.W, cv.H = 160, 256
    cv.COLS, cv.ROWS = 20, 32
    cv.MAX_TILES = max_tiles
    img = bouclable()
    img = np.clip(np.rint(img * 15 / 255), 0, 15)
    bg = cv.qround(cv.most_common(img))
    cv.most_common = lambda px: bg
    bnd = cv.encode(img, 'bnd')
    assert len(bnd['map']) == 640
    pal = [w for p in bnd['pals'] for w in p]
    assert len(pal) == 32 * 32, len(pal)

    def c_array(name, data, per=16):
        return cv.c_array(name, data, per)
    out = ['/* Genere par convert_decor.py - ne pas editer. */', f'#define DECOR_MAXT {max_tiles}',
           f"#define DECOR_NT {bnd['ntiles']}", f"#define DECOR_BG 0x{bnd['bgs'][0]:04X}"]
    out.append(c_array('DECOR_TILES', bnd['tiles'])); out.append(c_array('DECOR_MAP', bnd['map']))
    out.append(c_array('DECOR_PAL', pal))
    tmp = OUT.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(OUT)
    Image.fromarray((np.rint(img) * 17).astype(np.uint8)).save(HERE / 'build/decor_source_160x256.png')
    e = np.array(bnd['expect'])
    rgb = np.stack([e & 15, (e >> 4) & 15, (e >> 8) & 15], -1) * 17
    Image.fromarray(rgb.astype(np.uint8)).save(HERE / 'build/decor_bandes_160x256.png')
    (HERE / 'build/decor.json').write_text(json.dumps({'psnr': bnd['psnr'], 'couleurs': bnd['colours'],
                                                       'tuiles': bnd['ntiles'], 'expect': bnd['expect']}), encoding='ascii')
    print(f"decor : {bnd['ntiles']} tuiles, {bnd['colours']} couleurs, {bnd['psnr']:.2f} dB")


if __name__ == '__main__':
    main()
