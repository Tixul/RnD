"""COLOSSE - assets -> src/assets.h, build/tex.bin (texture du rotor, 64 Kio), build/apercu_*.png.

  - BOSS (plan 1) : crabe mecanique 11 de tilesets_ngpc/livraison/persos (corps 48x40 + 2 pinces
    24x24, la droite en miroir), assemble comme son _apercu_boss.png dans une image 80x56
    (10 x 7 cases), 3 images (pinces ouverte / mi / fermee). Le coeur d'origine est remplace par
    une ALVEOLE sombre : le ROTOR (sprite tourne/zoome) s'y pose. Chaque case 8x8 est reduite a
    3 couleurs + transparent, 14 palettes du plan 1 au plus (la 15e = la police).
  - ROTOR : concept ComfyUI concepts/coeur_g1.png (helice a 6 pales, oeil rouge), reduit a 30x30,
    3 couleurs ; place au CENTRE d'une texture 256 x 256 (un octet par pixel, 0 = transparent)
    rangee en ROM a 0x230000 (alignee sur 64 Kio) : rz.asm lit (0x23 : v>>8 : u>>8) sans aucun
    test, et comme v couvre aussi 0..255, le zoom peut descendre tres bas (apparition, mort).
  - ETOILES (plan 2) : carte 32 x 32 tiree au hasard (graine fixe), 6 tuiles d'etoiles.
  - SPRITES : vaisseau 04 (24x24, 3 calques), tirs 06 (laser 8x16), impact 06 (16x16),
    explosion 06 (32x32), balle ronde 8x8 ; police 5x7 (HUD, fond opaque).
"""
import json
import math
import random
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
LIV = HERE.parents[1] / 'common/art/bank' / 'persos'
FONT_BASE = 448
ROTOR_BASE = 432                    # 16 tuiles du rotor (432..447), juste sous la police
BW, BH = 10, 7                      # boss : 10 x 7 cases
NPAL_BOSS = 14


def hx(s):
    return int(s, 16)


def bgr(c):
    return ((c & 15) << 8) | (c & 0xF0) | (c >> 8)


def c12(p):
    return ((p[0] >> 4) << 8) | ((p[1] >> 4) << 4) | (p[2] >> 4)


def rgb(c):
    return (((c >> 8) & 15) * 17, ((c >> 4) & 15) * 17, (c & 15) * 17)


def dist(a, b):
    return sum((((a >> s) & 15) - ((b >> s) & 15)) ** 2 for s in (0, 4, 8))


def tile_words(t):
    return [sum(t[y][x] << (14 - 2 * x) for x in range(8)) for y in range(8)]


# ---------------------------------------------------------------- boss
def boss_frames():
    corps = Image.open(LIV / '11_boss_crabe_shmup/corps/boss_corps_feuille.png').convert('RGBA')
    pince = Image.open(LIV / '11_boss_crabe_shmup/pince/boss_pince_feuille.png').convert('RGBA')
    body = corps.crop((0, 120, 48, 160))
    frames = []
    for i in range(3):
        p = pince.crop((24 * i, 72, 24 * i + 24, 96))
        im = Image.new('RGBA', (BW * 8, BH * 8), (0, 0, 0, 0))
        ox = 16
        im.alpha_composite(body, (ox, 0))
        im.alpha_composite(p, (ox - 14, 26))
        im.alpha_composite(p.transpose(Image.FLIP_LEFT_RIGHT), (ox + 39, 26))
        # alveole du rotor a la place du coeur : disque sombre, liseré d'acier
        cx, cy = ox + 24, 19
        for y in range(BH * 8):
            for x in range(BW * 8):
                r = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                if r < 8.5:
                    im.putpixel((x, y), rgb(0x111) + (255,))
                elif r < 10.2:
                    im.putpixel((x, y), rgb(0x667 if (y < cy) else 0x334) + (255,))
        frames.append(im)
    return frames, (cx, cy)


def boss_tiles(frames):
    """Cases 8x8 des 3 images -> (palettes, tuiles, cartes)."""
    cells = []                       # (image, cx, cy, pixels 12 bits ou None)
    for f, im in enumerate(frames):
        for cy in range(BH):
            for cx in range(BW):
                px = [[im.getpixel((cx * 8 + x, cy * 8 + y)) for x in range(8)] for y in range(8)]
                px = [[None if p[3] < 128 else c12(p) for p in r] for r in px]
                cells.append((f, cx, cy, px))
    # 3 couleurs par case : les plus frequentes
    sets = []
    for f, cx, cy, px in cells:
        h = {}
        for r in px:
            for c in r:
                if c is not None:
                    h[c] = h.get(c, 0) + 1
        top = tuple(sorted(sorted(h, key=lambda c: -h[c])[:3]))
        sets.append((top, h))
    # palettes : ensembles distincts, puis fusion gloutonne des plus proches jusqu'a NPAL_BOSS
    pals = []
    for top, h in sets:
        if top and not any(set(top) <= set(p) for p in pals):
            pals = [p for p in pals if not set(p) < set(top)] + [top]

    def cost(pal, h):
        return sum(n * min(dist(c, q) for q in pal) for c, n in h.items())
    while len(pals) > NPAL_BOSS:
        best = None
        for i in range(len(pals)):
            for j in range(i + 1, len(pals)):
                u = set(pals[i]) | set(pals[j])
                if len(u) <= 3:
                    cand = tuple(sorted(u)); d = 0
                else:
                    # garder les 3 couleurs les plus utilisees par les cases de ces 2 palettes
                    w = {}
                    for top, h in sets:
                        if top in (pals[i], pals[j]) or set(top) <= set(pals[i]) or set(top) <= set(pals[j]):
                            for c, n in h.items():
                                if c in u:
                                    w[c] = w.get(c, 0) + n
                    cand = tuple(sorted(sorted(u, key=lambda c: -w.get(c, 0))[:3]))
                    d = sum(cost(cand, h) - min(cost(pals[i], h), cost(pals[j], h))
                            for top, h in sets if set(top) <= u)
                if best is None or d < best[0]:
                    best = (d, i, j, cand)
        d, i, j, cand = best
        pals = [p for k, p in enumerate(pals) if k not in (i, j)] + [cand]
    pals = [list(p) + [0x000] * (3 - len(p)) for p in pals]
    tiles, index, maps = [], {}, [[0] * (BW * BH) for _ in frames]
    err = 0
    for (f, cx, cy, px), (top, h) in zip(cells, sets):
        if not top:
            continue
        k = min(range(len(pals)), key=lambda k: cost(pals[k], h))
        err += cost(pals[k], h)
        t = tuple(tuple(0 if c is None else 1 + min(range(3), key=lambda q: dist(c, pals[k][q])) for c in r) for r in px)
        ent = None
        for flip, v in ((0, t), (1, tuple(r[::-1] for r in t))):
            if v in index:
                ent = (index[v], flip); break
        if ent is None:
            index[t] = len(tiles); tiles.append(t); ent = (index[t], 0)
        maps[f][cy * BW + cx] = (1 + ent[0]) | (ent[1] << 15) | (k << 9)
    return pals, tiles, maps, err


# ---------------------------------------------------------------- rotor
def rotor():
    im = Image.open(HERE / 'concepts/coeur_g1.png').convert('RGB')
    w, h = im.size
    red = [(x, y) for y in range(0, h, 2) for x in range(0, w, 2)
           if (lambda p: p[0] > 170 and p[1] < 70 and p[2] < 70)(im.getpixel((x, y)))]
    # centre = barycentre des pixels rouges proches du centre de l'image (oeil + pales)
    mx = sum(p[0] for p in red) / len(red); my = sum(p[1] for p in red) / len(red)
    R = 0.235 * w                                     # rayon des pales (sous l'anneau d'acier)
    crop = im.crop((int(mx - R), int(my - R), int(mx + R), int(my + R))).resize((30, 30), Image.LANCZOS)
    pal = [0x611, 0xD32, 0xFB6]
    pix = [[0] * 32 for _ in range(32)]
    for y in range(30):
        for x in range(30):
            r = math.hypot(x - 14.5, y - 14.5)
            if r > 14.6:
                continue
            p = crop.getpixel((x, y))
            lum = 0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]
            if lum < 34 and r > 4:
                continue                                  # vide entre les pales : transparent
            c = c12(p)
            if r < 4.6:                                   # oeil
                pix[y + 1][x + 1] = 3 if lum > 150 else (2 if r < 3.2 else 1)
                continue
            pix[y + 1][x + 1] = 1 + min(range(3), key=lambda k: dist(c, pal[k]))
    for y in range(32):                                   # liseré sombre en bord de pale
        for x in range(32):
            if pix[y][x] == 0 and any(0 <= y + dy < 32 and 0 <= x + dx < 32 and pix[y + dy][x + dx] > 1
                                      for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0))) and math.hypot(x - 15.5, y - 15.5) < 15.5:
                pix[y][x] = 1
    return pix, pal


def texture(pix):
    t = bytearray(256 * 256)
    for y in range(32):
        for x in range(32):
            t[(112 + y) * 256 + 112 + x] = pix[y][x]
    return bytes(t)


# ---------------------------------------------------------------- sprites
def sprites():
    motifs, index, spal, images = [], {}, [], []

    def ajoute(ix):
        t = tuple(tuple(r) for r in ix)
        if not any(any(r) for r in t):
            return None, 0
        for flip, v in ((0, t), (1, tuple(r[::-1] for r in t)), (2, t[::-1]), (3, tuple(r[::-1] for r in t[::-1]))):
            if v in index:
                return index[v], flip
        index[t] = len(motifs); motifs.append(t)
        return index[t], 0

    def palette(cols):
        if cols in spal:
            return spal.index(cols)
        spal.append(cols)
        return len(spal) - 1

    def feuille(png, fw, fh, n, calques, frames=None):
        im = Image.open(png).convert('RGBA')
        pals = [palette([hx(c) for c in cq]) for cq in calques]
        first = len(images)
        for i in (frames if frames is not None else range(n)):
            spr = []
            for row in reversed(range(len(calques))):     # calque du haut devant
                pal = spal[pals[row]]
                for ty in range(fh // 8):
                    for tx in range(fw // 8):
                        px = [[im.getpixel((i * fw + tx * 8 + x, row * fh + ty * 8 + y)) for x in range(8)] for y in range(8)]
                        ix = [[0 if p[3] == 0 else 1 + min(range(3), key=lambda k: dist(c12(p), pal[k])) for p in r] for r in px]
                        m, f = ajoute(ix)
                        if m is not None:
                            spr.append((tx * 8, ty * 8, f, m, pals[row]))
            images.append(spr)
        return first

    def js(p):
        return json.loads((LIV / p).read_text(encoding='utf-8'))
    vj = js('04_vaisseau_shmup/vaisseau.json')
    i_ship = feuille(LIV / '04_vaisseau_shmup/vaisseau_feuille.png', 24, 24, 9, [c['palette'] for c in vj['calques']])
    tj = js('06_effets_tirs_explosion/tirs/tirs.json')
    i_tir = feuille(LIV / '06_effets_tirs_explosion/tirs/tirs_feuille.png', 8, 16, 2, [c['palette'] for c in tj['calques']])
    ij = js('06_effets_tirs_explosion/impact_16/impact.json')
    i_imp = feuille(LIV / '06_effets_tirs_explosion/impact_16/impact_feuille.png', 16, 16, 5, [c['palette'] for c in ij['calques']])
    ej = js('06_effets_tirs_explosion/explosion_32/explosion.json')
    i_exp = feuille(LIV / '06_effets_tirs_explosion/explosion_32/explosion_feuille.png', 32, 32, 7, [c['palette'] for c in ej['calques']])
    orbe = ['00111100', '01222210', '12332221', '12332221', '12222221', '12222221', '01222210', '00111100']
    m, f = ajoute([[int(c) for c in r] for r in orbe])
    i_orb = len(images)
    orb_m = m
    p_orb = palette([0x812, 0xE44, 0xFDB])
    images.append([(0, 0, f, m, p_orb)])
    laser = ['00011000', '00133100', '00133100', '00233200', '00233200', '00133100', '00122100', '00011000']
    m, f = ajoute([[int(c) for c in r] for r in laser])
    i_shot = len(images)
    images.append([(0, 0, f, m, palette([0x24C, 0x6DF, 0xEFF]))])
    return motifs, spal, images, dict(I_SHIP=i_ship, I_TIR=i_tir, I_IMP=i_imp, I_EXP=i_exp, I_ORB=i_orb, I_SHOT=i_shot,
                                      P_ORB=p_orb, ORB_TILE=orb_m)


# ---------------------------------------------------------------- etoiles
STARS = [
    ['00000000'] * 3 + ['00010000'] + ['00000000'] * 4,
    ['00000000'] * 6 + ['00000200'] + ['00000000'],
    ['00000000', '00000000', '00000000', '00003000', '00032300', '00003000', '00000000', '00000000'],
    ['00000000', '01000000'] + ['00000000'] * 6,
    ['00000000'] * 4 + ['00000010', '00000000', '00000000', '00000000'],
    ['00000000', '00000000', '00200000'] + ['00000000'] * 5,
]


def font_words():
    lab = LABS / '1-per-line/window-mask/tools/make_font.py'
    g = {}
    exec(lab.read_text(encoding='utf-8').split('pixels = []')[0], g)
    G = g['GLYPHS']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G[':'] = ['00000', '00100', '00100', '00000', '00100', '00100', '00000']
    out = []
    for code in range(32, 96):
        rows = [r.ljust(8, '0') for r in G.get(chr(code), ['00000'] * 7)] + ['0' * 8]
        gg = [[0] + [1 if b == '1' else 0 for b in r][:7] for r in rows]
        for y in range(8):
            v = 0
            for x in range(8):
                c = 1 if gg[y][x] else (2 if y and x and gg[y - 1][x - 1] else 3)
                v |= c << (14 - 2 * x)
            out.append(v)
    # barre de vie du boss : '[' = 0x5B .. on garde ; tuiles 0x5C..0x5F remplacees : vide, 1/4..plein ?
    return out


def bar_tiles():
    """9 tuiles de jauge : k pixels remplis sur 8 (k = 0..8), cadre en couleur 2, plein en 1, fond 3."""
    out = []
    for k in range(9):
        rows = []
        for y in range(8):
            r = []
            for x in range(8):
                if y in (0, 7):
                    r.append(3)
                elif y in (1, 6):
                    r.append(2)
                else:
                    r.append(1 if x < k else 3)
            rows.append(r)
        out.append(tuple(tuple(r) for r in rows))
    return out


def arr(name, vals, typ='u16'):
    body = ',\n'.join(','.join(str(v) for v in vals[i:i + 24]) for i in range(0, len(vals), 24))
    return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'


def main():
    frames, (ccx, ccy) = boss_frames()
    bpal, btiles, bmaps, berr = boss_tiles(frames)
    pix, rpal = rotor()
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'build' / 'tex.bin').write_bytes(texture(pix))
    motifs, spal, images, ids = sprites()
    bars = bar_tiles()
    # tuiles : 0 vide ; 1.. boss ; puis etoiles ; puis jauges ; sprites sous le rotor
    t_star = 1 + len(btiles)
    t_bar = t_star + len(STARS)
    plane_n = t_bar + len(bars)
    spr_base = ROTOR_BASE - len(motifs)
    assert spr_base >= plane_n, (spr_base, plane_n)
    words = []
    for t in btiles:
        words += tile_words(t)
    for s in STARS:
        words += tile_words([[int(c) for c in r] for r in s])
    for t in bars:
        words += tile_words(t)
    swords = []
    for t in motifs:
        swords += tile_words(t)
    # carte d'etoiles 32x32
    rnd = random.Random(7)
    smap = []
    for i in range(1024):
        v = rnd.random()
        smap.append(0 if v < 0.80 else (t_star + rnd.randrange(len(STARS))) | ((1 if rnd.random() < 0.3 else 0) << 9))
    out = ['/* Genere par convert.py - ne pas editer. */',
           f'#define FONT_BASE {FONT_BASE}', f'#define ROTOR_BASE {ROTOR_BASE}', f'#define SPR_BASE {spr_base}',
           f'#define NSPRT {len(motifs)}', f'#define NPLT {plane_n - 1}', f'#define T_BAR {t_bar}',
           f'#define BW {BW}', f'#define BH {BH}', f'#define CORE_X {ccx}', f'#define CORE_Y {ccy}',
           f'#define NBPAL {len(bpal)}', f'#define NSPAL {len(spal)}']
    out += [f'#define {k} {v}' for k, v in ids.items()]
    d, st, n = [], [], []
    for spr in images:
        st.append(len(d) // 5); n.append(len(spr))
        for dx, dy, f, m, p in spr:
            t = spr_base + m
            d += [dx, dy, 0x18 | ((f & 1) << 7) | ((f >> 1) << 6) | (t >> 8), t & 255, p]
    out += [arr('PL_TILES', words), arr('SPR_TILES', swords), arr('FONT', font_words()),
            arr('BOSS_MAP', [v for m in bmaps for v in m]), arr('STAR_MAP', smap),
            arr('BOSS_PAL', [bgr(c) for p in bpal for c in [0] + p]),
            arr('SPR_D', d, 'u8'), arr('SPR_ST', st), arr('SPR_N', n, 'u8'),
            arr('SPAL', [bgr(c) for p in spal for c in [0] + p]),
            arr('SIN', [round(256 * math.sin(2 * math.pi * i / 256)) & 0xFFFF for i in range(256)]),
            arr('ROTOR_PAL', [bgr(c) for c in [0] + rpal])]
    p = HERE / 'src' / 'assets.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)
    # apercus
    ap = Image.new('RGB', (BW * 8 * 3 + 16 + 64, BH * 8), (16, 0, 0))
    for f in range(3):
        for cy in range(BH):
            for cx in range(BW):
                e = bmaps[f][cy * BW + cx]
                if not e & 511:
                    continue
                t = btiles[(e & 511) - 1]; pal = bpal[(e >> 9) & 15]
                for y in range(8):
                    for x in range(8):
                        c = t[y][7 - x if e >> 15 else x]
                        if c:
                            ap.putpixel((f * BW * 8 + cx * 8 + x, cy * 8 + y), rgb(pal[c - 1]))
    for y in range(32):
        for x in range(32):
            if pix[y][x]:
                ap.putpixel((BW * 24 + 16 + x, y), rgb(rpal[pix[y][x] - 1]))
    ap.resize((ap.width * 4, ap.height * 4), Image.NEAREST).save(HERE / 'build' / 'apercu_boss.png')
    print(f'boss : {len(btiles)} tuiles, {len(bpal)} palettes, erreur {berr} ; sprites : {len(motifs)} tuiles '
          f'({spr_base}..{ROTOR_BASE - 1}), {len(spal)} palettes ; vaisseau {max(n[ids["I_SHIP"]:ids["I_SHIP"] + 9])} '
          f'sprites, explosion {max(n[ids["I_EXP"]:ids["I_EXP"] + 7])} ; plans {plane_n - 1} tuiles')


if __name__ == '__main__':
    main()
