"""The islands and the events: runway and target flattened and painted into the map, rings, balloons, thermals.
ile(n) -> world + dict(piste, cible, AVION, DELTA, JET, PARA) (runway, target, then the four events)."""
import math
import numpy as np
import generate as G
N = 256; W = lambda a: (a + 128) % N - 128
def patch(w, cu, cv, inside, reach, paint):
    """flattens around (cu, cv) (blended over 7 texels), then paints"""
    y, x = np.mgrid[0:N, 0:N]; dx, dy = W(x - cu), W(y - cv); d = inside(dx, dy); hm = w['hm'].astype(float); z = d <= 0; h0 = max(4, round(float(np.median(hm[z]))))
    t = np.clip(d / reach, 0, 1); land = hm > 0; w['hm'] = np.where(d < reach, np.where(land | z, h0 + (hm - h0) * t, hm), hm).round().clip(0, 127).astype(np.uint8)
    for k in ('near', 'far'):
        p = paint(dx, dy); w[k] = np.where(p >= 0, p, np.where((d < reach * .5) & (w[k] != 0), 2, np.where((w[k] == 0) & (w['hm'] > 0), 7, w[k]))).astype(np.uint8)
    return h0
def smoothness(hm, ru, rv):
    H = hm.astype(float); best = []
    for cv in range(0, N, 5):
        for cu in range(0, N, 5):
            q = H[np.ix_([(cv + j) % N for j in range(-rv, rv + 1, 3)], [(cu + i) % N for i in range(-ru, ru + 1, 3)])]; best.append((q.std() + 40 * (q == 0).mean() + max(0, q.mean() - 10) * 1.5, cu, cv))
    return sorted(best)
target = lambda dx, dy: (lambda r: np.where(r < 2.6, 7, np.where(r < 5.4, 5, np.where(r < 8, 7, -1))))(np.hypot(dx, dy))
def runway(dx, dy): a = np.abs(dx); b = np.abs(dy); return np.where((a <= 4) & (b <= 24), np.where((a == 4) | (b >= 23), 7, np.where((a == 0) & (dy % 6 < 3), 7, 5)), -1)
top = lambda w, u, v, r=5: int(w['hm'][np.ix_([(int(v) + j) % N for j in range(-r, r + 1)], [(int(u) + i) % N for i in range(-r, r + 1)])].max())
def familles(w, e):
    """A tile has one palette: country = forest, grass, SAND; mountain = rock, light rock, WHITE (snow, runway, target).
    The most frequent border, grass and sand, thus fits in a single palette. Light grass disappears, so do lone rocks down low."""
    y, x = np.mgrid[0:N, 0:N]; pu, pv, _ = e['piste']; tu, tv, _ = e['cible']; hm = w['hm'].astype(int); peint = ((np.abs(W(x - pu)) < 6) & (np.abs(W(y - pv)) < 27)) | (np.hypot(W(x - tu), W(y - tv)) < 9)
    b = G.M.blur(hm.astype(float), 2); raide = np.hypot(np.roll(b, 1, 1) - np.roll(b, -1, 1), np.roll(b, 1, 0) - np.roll(b, -1, 0)) * .5 > 1.3
    for k in ('near', 'far'):
        c = w[k].astype(int); d = np.where(c == 3, 2, np.where((c == 7) & (hm < 44), 3, c)); d = np.where((d > 4) & (hm < 14) & ~raide, np.where(hm < 5, 3, 2), d); w[k] = np.where(peint, c, d).astype(np.uint8)
def ile(n):
    w = G.world((5, 12)[n]); rng = np.random.default_rng(40 + n); E = {}
    _, pu, pv = smoothness(w['hm'], 6, 26)[0]; ph = patch(w, pu, pv, lambda dx, dy: np.maximum(np.abs(dx) - 6, np.abs(dy) - 27), 9, runway); E['piste'] = (pu, pv, ph)
    tu, tv = next((u, v) for _, u, v in smoothness(w['hm'], 11, 11) if math.hypot(W(u - pu), W(v - pv)) > 60); th = patch(w, tu, tv, lambda dx, dy: np.hypot(dx, dy) - 9, 8, target); E['cible'] = (tu, tv, th)
    ways = []                                    # PLANE: the course is built backwards from the approach (heading north, 0; north-south runway)
    for t in range(400):
        a = 0.; u, v = pu, pv + 78; pts = [(u, v)]; q = [0]
        for i in range(4 + n): a += float(rng.uniform(-.75, .75)); u -= 46 * math.sin(a); v += 46 * math.cos(a); pts.append((u, v)); q.append(a)
        g = [top(w, *p) for p in pts]; ways.append((max(g) + 6 * sum(abs(b - c) for b, c in zip(q, q[1:])) * (1 if n == 0 else -.3) + (60 if any(math.hypot(W(b[0] - c[0]), W(b[1] - c[1])) < 34 for i, b in enumerate(pts) for c in pts[:i]) else 0), pts, q, g))
    _, pts, q, g = min(ways, key=lambda t: t[0]); obj = [(round(p[0]) % N, round(p[1]) % N, min(92, max(28, h + 17)) if i else 27) for i, (p, h) in enumerate(zip(pts, g))][::-1]; a = q[-1]
    su, sv = pts[-1][0] - 42 * math.sin(a), pts[-1][1] + 42 * math.cos(a); E['AVION'] = dict(depart=(round(su) % N, round(sv) % N, min(96, max(obj[0][2], top(w, su, sv) + 16)), round(a * 128 / math.pi) % 256), obj=obj)
    around = lambda r0, r1, k, gap, c: [p for p in spots(w, rng, r0, r1, k, gap, c)]
    d0 = (tu, (tv + 20) % N); acc = a_pied(w['hm'], d0)            # VOXEL_HORIZON: the WALK, crystals on the ground, reachable on foot
    E['JET'] = dict(depart=(*d0, int(w['hm'][d0[1], d0[0]]), 0), obj=[(u, v, int(w['hm'][v, u]) + 2) for u, v in spots(w, rng, 22, 70, 6, 24, (tu, tv), lambda u, v: acc[v, u] and int(w['hm'][v, u]) > 1)])
    # free flight: from up there, the way to the target is clear
    voie = lambda u, v: max(int(w['hm'][int(v + W(tv - v) * t / 24) % N, int(u + W(tu - u) * t / 24) % N]) for t in range(25)) 
    libre = lambda u, v: all(voie(u + i, v + j) < 46 for i in (-24, 0, 24) for j in (-24, 0, 24))
    th3 = spots(w, rng, 34, 82, 3, 34, (tu, tv), libre); route = lambda p, q: max(top(w, p[0] + W(q[0] - p[0]) * t / 24, p[1] + W(q[1] - p[1]) * t / 24, 3) for t in range(25))
    def cher(p): q = min(th3, key=lambda o: math.hypot(W(o[0] - p[0]), W(o[1] - p[1]))); return max(route(p, q), route(p, (tu, tv))) * 2 + top(w, *p, 8)
    far = min(((tu + r * math.sin(b), tv + r * math.cos(b)) for r in (80, 95) for b in np.arange(0, 6.28, .2)), key=cher); a = math.atan2(W(tu - far[0]), -W(tv - far[1]))
    E['DELTA'] = dict(depart=(round(far[0]) % N, round(far[1]) % N, top(w, *far) + 42, round(a * 128 / math.pi) % 256), obj=[(u, v, top(w, u, v) + 20) for u, v in th3])
    b = min(np.arange(-1., 1.01, .1), key=lambda b: route((tu + 43 * math.sin(b), tv + 43 * math.cos(b)), (tu, tv)) + 4 * abs(b)); u, v = tu + 43 * math.sin(b), tv + 43 * math.cos(b); ob = []
    for i in range(5): ob.append((round(u) % N, round(v) % N, 76 - 10 * i)); u += W(tu - u) / (6 - i) + rng.uniform(-5, 5) * (1 + n * .5); v += W(tv - v) / (6 - i) + rng.uniform(-5, 5) * (1 + n * .5)
    E['PARA'] = dict(depart=(ob[0][0], (ob[0][1] + 6) % N, 88, 0), obj=ob); familles(w, E); import peinture; return peinture.peint(w, E), E
def a_pied(hm, d0, marche=2, saut=5):
    """cells reachable on foot from d0: no sea, a step of 2 walking, 5 jumping (main.c, fly)"""
    from collections import deque
    vu = np.zeros((N, N), bool); vu[d0[1], d0[0]] = True; q = deque([d0])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            u, v = (x + dx) % N, (y + dy) % N
            if not vu[v, u] and hm[v, u] > 0 and int(hm[v, u]) - int(hm[y, x]) <= saut: vu[v, u] = True; q.append((u, v))
    return vu
def spots(w, rng, r0, r1, k, gap, c, ok=lambda u, v: True):
    out = []
    for _ in range(9000):
        a, r = rng.uniform(0, 6.283), rng.uniform(r0, r1); u, v = round(c[0] + r * math.sin(a)) % N, round(c[1] + r * math.cos(a)) % N
        if 1 < top(w, u, v) < 48 and ok(u, v) and all(math.hypot(W(u - a), W(v - b)) > gap for a, b in out): out.append((u, v))
        if len(out) == k: break
    return out
if __name__ == '__main__':
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (1030, 512)); lut = np.array([(2, 7, 12), *G.VEG, (2, 7, 12), *G.MIN])
    for n in (0, 1):
        w, E = ile(n); a = Image.fromarray((lut[w['near']] * 17).astype(np.uint8)).resize((512, 512), 0); d = ImageDraw.Draw(a)
        for k, col in (('AVION', (255, 0, 0)), ('JET', (255, 0, 255)), ('DELTA', (255, 255, 255)), ('PARA', (0, 0, 0))):
            P = [E[k]['depart'][:2]] + [o[:2] for o in E[k]['obj']]
            for i, (u, v) in enumerate(P): d.ellipse((u * 2 - 5, v * 2 - 5, u * 2 + 5, v * 2 + 5), outline=col, width=2); d.text((u * 2 + 6, v * 2 - 6), 'D' if not i else str(i), fill=col)
        im.paste(a, (n * 516, 0)); print(E)
    im.save('build/iles.png')
