"""Vues de VESPER par le jumeau exact du moteur. usage : ville_voir.py <ville.json> <sortie.png> [d texels de cote]"""
import sys, json, math, runpy
from pathlib import Path
H = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(H), str(H / 'outils')]
import numpy as np
from PIL import Image
import vesper as VE, ville_cherche as C
G = runpy.run_path(str(H / 'generate.py'), run_name='gen')
W = VE.monde(json.load(open(sys.argv[1]))['hq']); g = G['picture'].__globals__; g['LIGHTS'] = [W]; g['use'](0)
lat = float(sys.argv[3]) if len(sys.argv) > 3 else 0
def vue(u, v, a, cam=None):
    x, y = int(u * 256) & 65535, int(v * 256) & 65535; s, c = math.sin(a * math.pi / 128), -math.cos(a * math.pi / 128)
    if cam is None: cam = max(int(W['hm'][int(v + c * 6 * k) & 255, int(u + s * 6 * k) & 255]) for k in range(4)) + 20
    t, tops = G['render'](x, y, a, cam); return G['picture'](t, a - 202)          # comme le defilement du jeu
im = []; part = []
for d, o, n in ((1, C.DEP1, 8), (2, C.C, 12)):
    U = VE.U1 if d == 1 else VE.U2; w = np.array([-U[1], U[0]]); a = round(math.atan2(U[0], -U[1]) * 128 / math.pi) & 255
    for k in range(n):
        p = np.array(o) + U * (k * 90 + 20) + w * lat; q = vue(*p, a); im.append(q); z = q[32:120].astype(int); part.append(round(float(((z[..., 0] > 200) & (z[..., 1] > 180) & (z[..., 2] < 160)).mean()), 2))
print('part de plein soleil par vue', part)
Image.fromarray(np.vstack([np.hstack(im[i:i + 5]) for i in range(0, 20, 5)])).resize((1600, 1216), 0).save(sys.argv[2])
