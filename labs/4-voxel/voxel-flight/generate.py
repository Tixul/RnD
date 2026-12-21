"""VOXEL_VOL - tables + exact Python twin of the voxel terrain renderer (src/vox.asm).

World: 256 x 256 torus. HEIGHT 0..127, shade = one byte of 4 pixels (2 bpp) ready to be stored.
View: 40 columns of 4 px, H = 96 lines. Per column a ray walks away from the camera (steps of 1,
then 2, then 4 texels); PROJ[(h - cam + 128) << 8 | step] = line reached, counted from the bottom.
A step that rises above the lines already drawn fills the gap with its shade. No multiplication.
"""
import math, struct
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
H, COLS = 96, 40
HOR = 66                     # horizon, lines from the bottom of the view
TOPL = 32                    # screen line of the first line of the view
FOCAL, HSCALE = 128, 4       # px ; height units per texel
Z0 = 8
SEGS = [(14, 2), (5, 4), (5, 4), (4, 8), (4, 8)]  # (samples, texels per sample)
FARZ = 58                                   # from this distance on: the hazy shades, and
RISE = (3, 3)                               # smallest rise drawn, in lines: near, far
NZ = sum(n for n, _ in SEGS)
Zs = []
_z = Z0
for _n, _s in SEGS:
    for _ in range(_n):
        _z += _s; Zs.append(_z)
WATER = 22
KER, ROWS, ENT, OUT = 0x5A80, 0x4200, 62, 48       # RAM: kernel ; 97 rows of 64 bytes ; entry address in a row


def terrain(seed=7):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:256, 0:256]
    def noise(p):                            # periodic value noise, p cells across the torus
        g = rng.random((p, p)); fx = x * p / 256; fy = y * p / 256
        x0 = fx.astype(int); y0 = fy.astype(int); tx = fx - x0; ty = fy - y0
        tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty)
        a = g[y0 % p, x0 % p]; b = g[y0 % p, (x0 + 1) % p]; c = g[(y0 + 1) % p, x0 % p]; d = g[(y0 + 1) % p, (x0 + 1) % p]
        return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty
    base = noise(4) * .55 + noise(8) * .45
    ridge = (1 - abs(2 * noise(8) - 1)) * .6 + (1 - abs(2 * noise(16) - 1)) * .3 + noise(32) * .1
    h = base * .45 + ridge * base * 1.0 + noise(64) * .03
    h = (h - h.min()) / (h.max() - h.min())
    h = np.clip((h ** 1.45) * 135 - 4, 0, 127)
    return np.where(h < WATER, WATER, h).astype(np.uint8)


def pat(a, b):                               # 4 pixels a b a b
    return (a << 6) | (b << 4) | (a << 2) | b


def shades(hm):
    h = hm.astype(float)
    gx = np.roll(h, -1, 1) - np.roll(h, 1, 1); gy = np.roll(h, -1, 0) - np.roll(h, 1, 0)
    n = np.sqrt(gx ** 2 + gy ** 2 + 144)
    lit = (-gx * .75 - gy * .35 + 12 * .56) / n          # light from the west, a little north
    # level: 0 dark, 1 dark/light, 2 light, 3 light/snow, 4 snow
    lv = np.digitize(lit, [.18, .42, .80])
    lv = np.where((h > 84) & (lit > .30), np.maximum(lv + 1, 3), lv)
    lv = np.where((h > 98) & (lit > .30), 4, lv)
    lv = np.where((h > 84) & (lit <= .30), 1, lv)
    near = np.array([pat(1, 1), pat(1, 2), pat(2, 2), pat(2, 3), pat(3, 3)], np.uint8)[lv]
    far = np.array([pat(1, 3), pat(1, 3), pat(2, 3), pat(2, 3), pat(3, 3)], np.uint8)[lv]
    w = hm <= WATER
    shore = w & ((np.roll(h, 1, 0) > WATER) | (np.roll(h, -1, 0) > WATER) | (np.roll(h, 1, 1) > WATER) | (np.roll(h, -1, 1) > WATER))
    for s in (near, far):
        s[w] = pat(0, 0)
    near[shore] = pat(0, 3)
    return near, far


def tables():
    hm = terrain(); near, far = shades(hm)
    proj = np.zeros((256, 256), np.uint8)
    for i in range(256):
        for k, z in enumerate(Zs):
            v = HOR + math.floor((i - 128) * FOCAL / HSCALE / z + .5)
            proj[i, k] = min(max(v, 0), H)
    rays = np.zeros((256, COLS), np.uint32)
    for a in range(256):
        t = a * 2 * math.pi / 256; fx, fy = math.sin(t), -math.cos(t); rx, ry = math.cos(t), math.sin(t)
        for c in range(COLS):
            k = (c - 19.5) * 4 / FOCAL
            du = round(256 * (fx + rx * k)); dv = round(256 * (fy + ry * k))
            rays[a, c] = ((dv << 16) + du) & 0xFFFFFFFF
    # one ROM page: NZ words = RAM address of the row of the projected line, then the rays (at 96)
    page = np.zeros((256, 256), np.uint8); adr = ROWS + 64 * proj[:, :NZ].astype(np.uint16)
    page[:, 0:2 * NZ:2] = adr & 255; page[:, 1:2 * NZ:2] = adr >> 8
    # rows[t][k] = highest h - cam + 128 whose line is <= t at sample k (proj grows with h)
    rows = np.zeros((H + 1, 64), np.uint8)
    for t in range(H + 1):
        for k in range(NZ):
            t2 = t + RISE[Zs[k] >= FARZ] - 1; n = int((proj[:, k] <= t2).sum()); assert (proj[:n, k] <= t2).all(); rows[t, k] = max(n - 1, 0)   # value 0 never occurs (cam <= 149, h >= 22)
    # rows[t][OUT + s] = lowest threshold left when segment s starts: nothing on the map above it?
    k0 = 0
    for s, (n, _) in enumerate(SEGS):
        rows[:, OUT + s] = rows[:, k0:NZ].min(1); k0 += n
    page[:, 96:256] = np.frombuffer(rays.astype('<u4').tobytes(), np.uint8).reshape(256, 160)
    return dict(hm=hm, near=near, far=far, proj=proj, rays=rays, page=page, rows=rows)


T = tables()


def rot2(b):
    return ((b << 2) | (b >> 6)) & 255


def render(u, v, ang, cam, nseg=len(SEGS)):
    """nseg = segments walked (the view distance adapts to the load). Tile bytes of the 240 tiles, column-major (12 tiles per tile column) + sample statistics."""
    out = bytearray(COLS // 2 * 12 * 16)
    hm, proj = T['hm'], T['proj']
    fills = 0
    for c in range(COLS):
        d = int(T['rays'][ang & 255, c]); p = ((v << 16) + u + (d << 3)) & 0xFFFFFFFF
        base = (c >> 1) * 192 + (0 if c & 1 else 1)
        top = 0; k = 0
        for s, (n, st) in enumerate(SEGS[:nseg]):
            inc = (d * st) & 0xFFFFFFFF
            for _ in range(n):
                p = (p + inc) & 0xFFFFFFFF
                uu, vv = (p >> 8) & 255, p >> 24
                y = int(proj[int(hm[vv, uu]) - cam + 128, k]); sh = T['far'] if Zs[k] >= FARZ else T['near']; k += 1
                if y >= top + RISE[Zs[k - 1] >= FARZ]:
                    b = int(sh[vv, uu]); fills += 1
                    for line in range(H - y, H - top):          # line 0 = top of the view
                        out[base + 2 * line] = rot2(b) if line & 1 else b
                    top = y
    return bytes(out), fills


SKYLINES = 152


def backdrop():
    """Per screen line: sky gradient above the horizon, water below. 0xBGR 4 bits."""
    hz = TOPL + H - HOR; out = []
    def mix(a, b, t):
        return [a[i] + (b[i] - a[i]) * t for i in range(3)]
    for y in range(152):
        if y < hz: c = mix((3, 6, 13), (13, 13, 14), (y / hz) ** 1.3)
        else: c = mix((10, 12, 14), (1, 5, 10), min(1, ((y - hz) / 60) ** .7))
        r, g, b = [int(round(v)) for v in c]
        out.append(r | g << 4 | b << 8)
    return out


PAL = [0x342, 0x4A7, 0xEDD]                 # dark, light, haze/snow (0xBGR); the first two per line:


def pal_lines():
    """Colours 1 and 2 of every screen line: bluish at the horizon, warm and strong in front."""
    hz = TOPL + H - HOR; out = []
    for y in range(152):
        t = min(1, max(0, (y - hz + 12) / 56))
        c = lambda a, b: sum(int(round(a[i] + (b[i] - a[i]) * t)) << 4 * i for i in range(3))
        out.append((c((4, 7, 7), (2, 4, 1)), c((8, 11, 8), (8, 10, 2))))
    return out


def picture(tiles, scale=3):
    bd = backdrop(); img = np.zeros((152, 160, 3), np.uint8)
    pls = pal_lines()
    rgb = lambda w: [(w & 15) * 17, (w >> 4 & 15) * 17, (w >> 8 & 15) * 17]
    for y in range(152):
        img[y, :] = rgb(bd[y])
    for y in range(H):
        for tc in range(20):
            o = tc * 192 + 2 * y; w = tiles[o] | tiles[o + 1] << 8
            for x in range(8):
                p = w >> (14 - 2 * x) & 3
                if p: img[TOPL + y, tc * 8 + x] = rgb(PAL[2] if p == 3 else pls[TOPL + y][p - 1])
    return img


if __name__ == '__main__':
    from PIL import Image
    ims = []
    for u, v, a, cam in ((40, 40, 0, 80), (128, 200, 60, 95), (200, 90, 140, 70), (90, 150, 200, 110)):
        cam = max(cam, int(T['hm'][v, u]) + 12)
        t, f = render(u * 256, v * 256, a, cam); print(u, v, a, cam, 'fills/col', f / 40)
        ims.append(picture(t))
    hm = T['hm']; m = np.repeat((hm * 2)[:, :, None], 3, 2)
    sheet = np.concatenate([np.concatenate(ims[:2], 1), np.concatenate(ims[2:], 1)], 0)
    Image.fromarray(sheet).resize((960, 912), 0).save(HERE / 'build/proto.png')
    Image.fromarray(m.astype(np.uint8)).save(HERE / 'build/carte.png')
