"""tile-video - the source video, made here by program (no third-party footage): 160 x 152,
15 images/s, RGB 0..1. Three parts, each a different case for a tile codec:
  TORE      a lit torus turning over a still starry gradient: most tiles repeat;
  FRACTALE  a zoom into the Mandelbrot set: every tile changes every image (worst case);
  VOYAGE    a sideways travelling over a wide night town: the picture slides by pixels
            (not by 8), so tiles change though the picture does not."""
import math
import numpy as np

W, H = 160, 152
N_PART = 120          # images per part (8 s at 15 images/s)


def background():
    y = np.linspace(0, 1, H)[:, None, None]
    top, bot = np.array([0.02, 0.02, 0.12]), np.array([0.25, 0.08, 0.30])
    img = np.broadcast_to(top + (bot - top) * y, (H, W, 3)).copy()
    rnd = np.random.default_rng(3)
    for _ in range(30):
        x, yy = rnd.integers(0, W), rnd.integers(0, H)
        img[yy, x] = 0.6 + 0.4 * rnd.random()
    return img


def torus(k):
    bg = background()
    a, b = 2 * math.pi * k / N_PART, 2 * math.pi * k / N_PART * 0.6
    u, v = np.meshgrid(np.linspace(0, 2 * math.pi, 1100, endpoint=False),
                       np.linspace(0, 2 * math.pi, 520, endpoint=False))
    R, r = 1.0, 0.42
    p = np.stack([(R + r * np.cos(v)) * np.cos(u), (R + r * np.cos(v)) * np.sin(u), r * np.sin(v)], -1)
    n = np.stack([np.cos(v) * np.cos(u), np.cos(v) * np.sin(u), np.sin(v)], -1)
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    rx = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
    ry = np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
    m = ry @ rx
    p, n = p @ m.T, n @ m.T
    z = p[..., 2] + 4.0
    sx = (W / 2 + 62 * p[..., 0] / z * 2.6).astype(int)
    sy = (H / 2 + 62 * p[..., 1] / z * 2.6).astype(int)
    light = np.array([-0.5, -0.6, -0.62]); light /= np.linalg.norm(light)
    diff = np.clip(n @ light, 0, 1)
    spec = np.clip(n @ light, 0, 1) ** 24
    stripe = (np.floor(u * 12 / (2 * math.pi)) % 2)[..., None]
    base = np.where(stripe, np.array([0.95, 0.62, 0.12]), np.array([0.10, 0.70, 0.75]))
    col = base * (0.18 + 0.82 * diff[..., None]) + spec[..., None] * 0.9
    ok = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < H)
    order = np.argsort(-z[ok])                      # far first, near last wins
    xs, ys, cs = sx[ok][order], sy[ok][order], col[ok][order]
    img = bg
    img[ys, xs] = np.clip(cs, 0, 1)
    return img


def fractal(k):
    cx, cy = -0.743643887037151, 0.131825904205330
    scale = 3.0 * (0.93 ** k)
    xs = cx + (np.arange(W) - W / 2) * scale / W
    ys = cy + (np.arange(H) - H / 2) * scale / W
    c = xs[None, :] + 1j * ys[:, None]
    zz = np.zeros_like(c); it = np.zeros(c.shape); alive = np.ones(c.shape, bool)
    for i in range(320):
        zz[alive] = zz[alive] ** 2 + c[alive]
        esc = alive & (np.abs(zz) > 4)
        it[esc] = i + 1 - np.log2(np.log2(np.abs(zz[esc])))
        alive &= ~esc
    t = it / 40.0
    img = np.stack([0.5 + 0.5 * np.cos(2 * math.pi * (t + 0.0)), 0.5 + 0.5 * np.cos(2 * math.pi * (t + 0.33)),
                    0.5 + 0.5 * np.cos(2 * math.pi * (t + 0.6))], -1)
    img[alive] = 0
    return img


def town():
    """A night town 160 * 4 = 640 px wide (wraps)."""
    TW = 640
    rnd = np.random.default_rng(11)
    y = np.linspace(0, 1, H)[:, None, None]
    img = np.broadcast_to(np.array([0.03, 0.03, 0.15]) + np.array([0.35, 0.12, 0.25]) * y ** 2, (H, TW, 3)).copy()
    mx = 120
    img[30:52, mx:mx + 22] = np.where(((np.arange(30, 52)[:, None] - 41) ** 2 + (np.arange(mx, mx + 22)[None, :] - mx - 11) ** 2 < 100)[..., None], 0.95, img[30:52, mx:mx + 22])
    for layer, (hmin, hmax, shade, wprob) in enumerate(((40, 90, 0.10, 0.10), (60, 120, 0.05, 0.25))):
        x = 0
        while x < TW:
            w = int(rnd.integers(14, 34)); h = int(rnd.integers(hmin, hmax))
            top = H - h
            col = np.array([shade, shade, shade * 2.2]) * (1 + 0.3 * rnd.random())
            img[top:, x:min(TW, x + w)] = col
            for wy in range(top + 4, H - 6, 6):
                for wx in range(x + 3, min(TW, x + w) - 3, 5):
                    if rnd.random() < wprob:
                        img[wy:wy + 3, wx:wx + 2] = (1.0, 0.85, 0.35) if rnd.random() < 0.8 else (0.5, 0.9, 1.0)
            x += w + int(rnd.integers(0, 4))
    return img


def voyage(k, big=[None]):
    if big[0] is None:
        big[0] = town()
    off = int(round(k * 2.5))                       # 2.5 px per image
    return np.take(big[0], (np.arange(W) + off) % big[0].shape[1], axis=1)


PARTS = [('TORE', torus), ('FRACTALE', fractal), ('VOYAGE', voyage)]


def frames():
    out = []
    for _name, f in PARTS:
        for k in range(N_PART):
            out.append(np.clip(f(k), 0, 1))
    return np.array(out)


if __name__ == '__main__':
    from pathlib import Path
    from PIL import Image
    fr = frames()
    np.save(Path(__file__).parent / 'build/source.npy', (fr * 255).astype(np.uint8))
    sheet = Image.new('RGB', (W * 6, H * 3))
    for p in range(3):
        for j, k in enumerate((0, 20, 45, 70, 95, 119)):
            sheet.paste(Image.fromarray((fr[p * N_PART + k] * 255).astype(np.uint8)), (j * W, p * H))
    sheet.save(Path(__file__).parent / 'build/source_sheet.png')
    print(fr.shape)
