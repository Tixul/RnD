"""CREPUSCULE - decor, tirs, sprites, police -> src/assets.h + src/kernels.asm
(+ build/convert.json pour le banc, build/apercu_*.png).

MELANGE de deux labos :
  palette-bands-scrolling (labs/2-colours/palette-bands-scrolling, suite de palette-bands, idee de Thor
    « HiColor ») : le decor 256x152 = toute la largeur de la carte materielle, il defile et boucle
    seul ; chaque bande de 8 lignes a SES 8 palettes, valables sur ses 256 pixels. encode() du labo
    est appele tel quel (reduction de tuiles comprise), seul le budget de tuiles change.
  bullet-plane (labs/7-sprites/bullet-plane) : les tirs ennemis ne sont pas des sprites mais des
    tuiles pre-decalees ecrites dans la carte du plan 1 ; deux tirs dans une case -> tuile fusionnee
    en RAM. Atlas, tables et noyaux assembleur en RAM = ceux du labo (generate.py), recopies ici
    avec les adresses de tuiles de ce jeu.
Les sprites (sorciere, chauve-souris, citrouille) viennent des concepts ComfyUI choisis (g3, g1, g3)."""
import json
import math
import runpy
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
LABS = HERE.parents[1] / 'labs'
LAB = runpy.run_path(str(LABS / '2-colours/palette-bands-scrolling' / 'convert.py'), run_name='lab')
FENETRE = LABS / '1-per-line/window-mask'

# ---------------------------------------------------------------- carte des tuiles
NB = 64                  # emplacements de tirs
MAX_COMPOSITES = 64      # tuiles fusionnees par image (labo : 35 au plus a 64 tirs)
K_MERGE, K_FRAME, K_UPLOAD = 0x5800, 0x5A00, 0x5F00
YMIN, YMAX, XMAX = 8, 148, 156       # coin d'un tir 4x4 ; rangee 0 = bandeau
SHAPE = ['.11.', '1221', '1221', '.11.']
CHARSET = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ!:-'.#"
W, H = 256, 152


def word(c):
    return (int(c[2]) << 8) | (int(c[1]) << 4) | int(c[0])


def tile_words(ix):          # ix : 8x8 indices 0..3
    return [sum(int(ix[y][x]) << (14 - 2 * x) for x in range(8)) for y in range(8)]


def c_arr(name, vals, typ='u16', per=24):
    body = ',\n'.join(','.join(str(v) for v in vals[i:i + per]) for i in range(0, len(vals), per))
    return f'static const {typ} __far {name}[{len(vals)}] = {{\n{body}\n}};'


# ---------------------------------------------------------------- atlas des tirs (labo bullet-plane)
def atlas_tirs():
    atlas, index, lut = [], {}, []
    for dy in range(8):
        for dx in range(8):
            for cy in range(2):
                for cx in range(2):
                    words = [0] * 8
                    for y in range(4):
                        for x in range(4):
                            v = SHAPE[y][x]
                            if v == '.':
                                continue
                            xx, yy = x + dx, y + dy
                            if xx // 8 == cx and yy // 8 == cy:
                                words[yy % 8] |= int(v) << (2 * (7 - xx % 8))
                    key = tuple(words)
                    if not any(words):
                        lut.append(0); continue
                    if key not in index:
                        index[key] = len(atlas) + 1; atlas.append(key)
                    lut.append(index[key])
    frag = []
    for t in atlas:
        rows = [i for i, w in enumerate(t) if w]
        r0 = min(rows[0], 4)
        assert rows[-1] <= r0 + 3, t
        frag += [r0 * 2] + list(t[r0:r0 + 4])
    dirs = []
    for speed in (1.25, 0.875, 0.6):
        for d in range(64):
            a = 2 * math.pi * d / 64
            dirs += [int(round(math.cos(a) * 256 * speed)) & 0xFFFF, int(round(math.sin(a) * 256 * speed)) & 0xFFFF]
    return atlas, lut, frag, dirs


def noyaux(comp_base):
    """Noyaux en RAM du labo bullet-plane (generate.py), seules les constantes changent."""
    def frag_ptr(reg):
        return ['        sub wa,1', '        extz xwa', '        sll 1,xwa', f'        ld {reg},xwa',
                '        sll 2,xwa', f'        add {reg},xwa', f'        add {reg},_frag']
    a = ['; Genere par convert.py (noyaux du labo labs/7-sprites/bullet-plane) - ne pas editer.',
         '        $MAXIMUM', '        module bp_kernels',
         '        public _k_merge, _k_merge_end, _k_frame, _k_frame_end, _k_upload, _k_upload_end',
         '        extern large _cellmap, _patterns, _bul, _lut, _frag',
         '        extern large _comp_count, _drops, _loopn, _paused',
         '        extern large _free_list, _freep',
         'f_code section code large align=1,1',
         '_k_merge:', '        push xix',
         '        ld wa,(xhl)', f'        cp wa,{comp_base}', '        jrl nc,mg_exist',
         '        ld de,(_comp_count)', f'        cp de,{MAX_COMPOSITES}', '        jrl nc,mg_over',
         '        incw 1,(_comp_count)']
    a += frag_ptr('xix')
    a += ['        ld wa,de', f'        add wa,{comp_base}', '        ld (xhl),wa',
          '        ld wa,de', '        extz xwa', '        sll 4,xwa', '        ld xhl,_patterns', '        add xhl,xwa',
          '        ld wa,0']
    a += [f'        ld (xhl+{2 * i}),wa' for i in range(8)]
    a += ['        ld wa,(xix)', '        extz xwa', '        ld xde,xhl', '        add xde,xwa']
    for i in range(4):
        a += [f'        ld wa,(xix+{2 + 2 * i})', f'        ld (xde+{2 * i}),wa']
    a += ['        jrl mg_add', 'mg_exist:',
          f'        sub wa,{comp_base}', '        extz xwa', '        sll 4,xwa', '        ld xhl,_patterns',
          '        add xhl,xwa', 'mg_add:', '        ld wa,bc']
    a += frag_ptr('xix')
    a += ['        ld wa,(xix)', '        extz xwa', '        add xhl,xwa']
    for i in range(4):
        a += [f'        ld wa,(xix+{2 + 2 * i})', f'        or (xhl+{2 * i}),wa']
    a += ['        jrl mg_done', 'mg_over:', '        incw 1,(_drops)',
          'mg_done:', '        pop xix', '        ret', '_k_merge_end:']

    def bullet_loop(p, move):
        c = [f'{p}_loop:', f'        ld wa,(xix+{2 * NB})', '        cp w,0', f'        jrl z,{p}_dead']
        if move:
            c += [f'        add wa,(xix+{6 * NB})', f'        cp w,{YMIN}', f'        jrl c,{p}_kill',
                  f'        cp w,{YMAX + 1}', f'        jrl nc,{p}_kill',
                  '        ld bc,(xix)', f'        add bc,(xix+{4 * NB})', f'        cp b,{XMAX + 1}',
                  f'        jrl nc,{p}_kill',
                  f'        ld (xix+{2 * NB}),wa', '        ld (xix),bc']
        else:
            c += ['        ld bc,(xix)']
        c += ['        ld e,w', '        and e,0xf8', '        ld d,0', '        sll 3,de',
              '        ld a,b', '        and a,0xf8', '        srl 2,a', '        or e,a',
              '        extz xde', '        ld xiy,_cellmap', '        add xiy,xde',
              '        ld l,w', '        and l,7', '        sll 3,l', '        ld a,b', '        and a,7', '        or l,a',
              '        ld h,0', '        extz xhl', '        sll 3,xhl', '        ld xde,_lut', '        add xhl,xde',
              '        ld bc,(xhl)', '        bit 7,b', f'        jrl nz,{p}_multi',
              '        ld wa,(xiy)', '        cp wa,0', f'        jrl nz,{p}_one',
              '        ld (xiy),bc', f'        jrl {p}_next',
              f'{p}_one:', '        ld xhl,xiy', f'        call {K_MERGE}', f'        jrl {p}_next',
              f'{p}_multi:', '        res 7,b']
        for k, off in enumerate([0, 2, 64, 66]):
            if k:
                c += [f'        ld bc,(xhl+{2 * k})']
            c += ['        cp bc,0', f'        jrl z,{p}_c{k}',
                  f'        ld wa,(xiy+{off})', '        cp wa,0', f'        jrl nz,{p}_s{k}',
                  f'        ld (xiy+{off}),bc', f'        jrl {p}_c{k}',
                  f'{p}_s{k}:', '        push xhl', '        ld xhl,xiy']
            if off:
                c += [f'        add xhl,{off}']
            c += [f'        call {K_MERGE}', '        pop xhl', f'{p}_c{k}:']
        c += [f'        jrl {p}_next']
        if move:
            c += [f'{p}_kill:', '        ld wa,0', f'        ld (xix+{2 * NB}),wa']
        c += [f'{p}_dead:', '        ld xhl,(_freep)', '        ld (xhl),ix', '        add xhl,2', '        ld (_freep),xhl',
              f'{p}_next:', '        add xix,2', '        sub iz,1', f'        jrl nz,{p}_loop']
        return c

    a += ['_k_frame:', '        push xix', '        push xiy', '        push xiz',
          '        ld wa,1', '        ld (_loopn),wa',
          '        ld xde,_cellmap+64', '        ld b,18', '        ld wa,0', 'fr_clear:']
    a += [f'        ld (xde+{2 * c}),wa' for c in range(20)]
    a += ['        add xde,64', '        dec 1,b', '        jrl nz,fr_clear',
          '        ld wa,0', '        ld (_comp_count),wa',
          '        ld xhl,_free_list', '        ld (_freep),xhl',
          '        ld xix,_bul', f'        ld iz,{NB}',
          '        cpb (_paused),0', '        jrl nz,st_loop']
    a += bullet_loop('mv', True) + ['        jrl fr_end'] + bullet_loop('st', False)
    a += ['fr_end:', '        ld wa,0', '        ld (_loopn),wa',
          '        pop xiz', '        pop xiy', '        pop xix', '        ret', '_k_frame_end:']
    a += ['_k_upload:', '        push xix', '        push xiy', '        push xiz',
          '        ld bc,(_comp_count)', '        cp bc,0', '        jr z,up_map',
          '        sll 3,bc', '        ld xiy,_patterns', f'        ld xix,{0xA000 + comp_base * 16}',
          '        ldirw (xix+),(xiy+)',
          'up_map:', '        ld xiy,_cellmap+64', f'        ld xix,{0x9000 + 64}', '        ld iz,18',
          'up_row:', '        ld bc,20', '        ldirw (xix+),(xiy+)', '        add xix,24', '        add xiy,24',
          '        sub iz,1', '        jr nz,up_row',
          '        pop xiz', '        pop xiy', '        pop xix', '        ret', '_k_upload_end:', '        end']
    return a


# ---------------------------------------------------------------- sprites (concepts ComfyUI)
def decoupe(nom, w, h):
    a = np.asarray(Image.open(HERE / 'concepts' / f'{nom}.png').convert('RGB')).astype(int)
    lab, _ = ndimage.label(a.max(-1) < 40)
    bord = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1]); bord.discard(0)
    fond = np.isin(lab, list(bord))
    ys, xs = np.where(~fond)
    bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    im = np.asarray(Image.fromarray(a.astype(np.uint8)).crop(bb).resize((w, h), Image.BOX)).astype(float)
    m = np.asarray(Image.fromarray((~fond * 255).astype(np.uint8)).crop(bb).resize((w, h), Image.BOX)) >= 128
    return np.clip(np.rint(im * 15 / 255), 0, 15), m


def battement(img, m):
    """2e image de la chauve-souris : ailes abaissees de 3 pixels (le corps ne bouge pas)."""
    w = img.shape[1]
    i2, m2 = img.copy(), m.copy()
    for x in list(range(0, w * 3 // 10)) + list(range(w - w * 3 // 10, w)):
        i2[:, x] = np.roll(img[:, x], 3, axis=0); m2[:, x] = np.roll(m[:, x], 3, axis=0)
        m2[:3, x] = False
    return i2, m2


def palettes_sprite(images, P, seed=1):
    """P palettes de 3 couleurs pour les cases de ces images (fit() du labo, fond = sentinelle 0)."""
    cases = []
    for img, m in images:
        im = img.copy()
        noir = m & (im.sum(-1) == 0)
        im[noir] = (1, 0, 1)                      # un noir opaque ne doit pas valoir la sentinelle
        im[~m] = 0
        hh, ww = m.shape
        for r in range(hh // 8):
            for c in range(ww // 8):
                cases.append((im[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64, 3),
                              m[r * 8:r * 8 + 8, c * 8:c * 8 + 8].reshape(64)))
    pal = LAB['fit'](np.array([t for t, _ in cases]), P, np.zeros(3), seed=seed)
    return pal


def code_sprite(img, m, pal, p0):
    """-> (mots de tuiles, palette absolue par case, rendu attendu)"""
    hh, ww = m.shape
    mots, pals = [], []
    rendu = np.zeros((hh, ww, 3))
    for r in range(hh // 8):
        for c in range(ww // 8):
            t = img[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; mk = m[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
            best = None
            for p in range(len(pal)):
                d = (((t[:, :, None, :] - pal[p][None, None]) ** 2) * LAB['WEIGHT']).sum(-1)
                ix = d.argmin(-1)
                e = (d.min(-1) * mk).sum()
                if best is None or e < best[0]:
                    best = (e, p, ix)
            _, p, ix = best
            ix = np.where(mk, ix + 1, 0)
            mots += tile_words(ix); pals.append(p0 + p)
            rendu[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = np.where(mk[:, :, None], pal[p][np.clip(ix - 1, 0, 2)], -1)
    return mots, pals, rendu


def fx_tuiles():
    """Effets dessines ici : etoile du tir (8x8), explosion 16x16 en 3 images, point de touche."""
    def grille(n, f):
        return [[f(x, y) for x in range(n)] for y in range(n)]
    etoile = ["...1....", "...2....", "..121...", "1222221.", "..121...", "...2....", "...1....", "........"]
    etoile = [[0 if ch == '.' else (2 if ch == '1' else 1) for ch in r] for r in etoile]
    ex = []
    for k, (r0, r1) in enumerate([(0, 3.2), (3.5, 6.2), (5.5, 7.8)]):
        def f(x, y, r0=r0, r1=r1, k=k):
            d = math.hypot(x - 7.5, y - 7.5)
            if d > r1 or d < r0:
                return 0
            if k == 2:
                return 3 if (x * 7 + y * 3) % 5 < 2 else 0
            return 1 if d < (r0 + r1) / 2 - (0.5 if k else -0.8) else (2 if d < r1 - 1 else 3)
        ex.append(grille(16, f))
    point = ["........", "........", "...11...", "..1221..", "..1221..", "...11...", "........", "........"]
    point = [[0 if ch == '.' else int(ch) for ch in r] for r in point]
    mots = tile_words(etoile)
    for g in ex:                                   # 2x2 cases, ordre HG, HD, BG, BD
        for r in range(2):
            for c in range(2):
                mots += tile_words([row[c * 8:c * 8 + 8] for row in g[r * 8:r * 8 + 8]])
    mots += tile_words(point)
    return mots


def police():
    ns = {}
    exec((FENETRE / 'tools' / 'make_font.py').read_text(encoding='utf-8').split('pixels = []')[0], ns)
    G = ns['GLYPHS']
    G["'"] = ['00100', '00100', '01000', '00000', '00000', '00000', '00000']
    G['!'] = ['00100', '00100', '00100', '00100', '00100', '00000', '00100']
    G['.'] = ['00000', '00000', '00000', '00000', '00000', '00000', '00100']
    G['#'] = ['11111', '11111', '11111', '11111', '11111', '11111', '11111']
    mots, carte = [], [0] * 64
    for i, ch in enumerate(CHARSET):
        if ch != ' ':
            assert ch in G, ch
        rows = G.get(ch, ['00000'] * 7) + ['00000']
        for r in rows:
            mots.append(sum(((1 if b == '1' else 2) << (14 - 2 * x)) for x, b in enumerate(r.ljust(8, '0'))))
        carte[ord(ch) - 32] = i
    return mots, carte


# ---------------------------------------------------------------- decor (bandes du labo)
def decor():
    im = Image.open(HERE / 'concepts' / 'decor_g1.png').convert('RGB')
    w, h = im.size
    lw = int(round(w * H / h))
    big = np.asarray(im.resize((lw, H), Image.LANCZOS)).astype(float)
    B = 40
    x0 = (lw - W - B) // 2
    crop = big[:, x0:x0 + W + B]
    out = crop[:, :W].copy()
    for x in range(B):                             # raccord : la colonne 255 se poursuit en colonne 0
        t = (x + 0.5) / B
        out[:, x] = (1 - t) * crop[:, W + x] + t * crop[:, x]
    return np.clip(np.rint(out * 15 / 255), 0, 15)


def main():
    (HERE / 'build').mkdir(exist_ok=True)
    (HERE / 'src').mkdir(exist_ok=True)
    atlas, lut, frag, dirs = atlas_tirs()
    comp_base = len(atlas) + 1
    font_base = comp_base + MAX_COMPOSITES
    font, fontmap = police()
    spr_base = font_base + len(CHARSET)

    # sprites
    wi, wm = decoupe('sorciere_g3', 32, 24)
    bi, bm = decoupe('chauvesouris_g1', 24, 16)
    bi2, bm2 = battement(bi, bm)
    ci, cm = decoupe('boss_g3', 48, 32)
    pw = palettes_sprite([(wi, wm)], 3)
    pb = palettes_sprite([(bi, bm), (bi2, bm2)], 2)
    pc = palettes_sprite([(ci, cm)], 4)
    mw, aw, rw = code_sprite(wi, wm, pw, 0)
    mb, ab, rb = code_sprite(bi, bm, pb, 3)
    mb2, ab2, rb2 = code_sprite(bi2, bm2, pb, 3)
    mc, ac, rc = code_sprite(ci, cm, pc, 5)
    fx = fx_tuiles()
    spr = mw + mb + mb2 + mc + fx
    n_spr = len(spr) // 8
    sorc_t, bat_t = spr_base, spr_base + 12
    boss_t = bat_t + 12
    star_t = boss_t + 24
    expl_t = star_t + 1
    dot_t = expl_t + 12
    decor_base = spr_base + n_spr
    max_tiles = 512 - decor_base
    # palettes sprites : 0-2 sorciere, 3-4 chauve-souris, 5-8 citrouille, 9 effets, 10 point, 11 blanc,
    #                    12 citrouille « lueur » (copie de la palette des yeux, plus chaude)
    spal = [[0] + [word(c) for c in p] for p in list(pw) + list(pb) + list(pc)]
    spal.append([0, 0xFFF, 0x0FF, 0x08F])
    spal.append([0, 0xFFF, 0x00F, 0x000])
    spal.append([0, 0xFFF, 0xFFF, 0xFFF])
    # la palette de la citrouille qui contient le jaune le plus vif = les yeux et la bouche
    jaune = max(range(4), key=lambda p: max(c[0] + c[1] - c[2] for c in pc[p]))
    lueur = [0] + [word((15, min(15, c[1] + 3), min(15, c[2] + 6))) if c[0] + c[1] - c[2] > 18 else word(c)
                   for c in pc[jaune]]
    spal.append(lueur)
    while len(spal) < 16:
        spal.append([0, 0, 0, 0])

    # decor
    img = decor()
    LAB['encode'].__globals__['MAX_TILES'] = max_tiles   # run_path rend une COPIE des globales
    LAB['encode'].__globals__['TILE_BASE'] = decor_base
    enc = LAB['encode'](img, 'bnd')
    assert enc['ntiles'] <= max_tiles
    pals = [w for p in enc['pals'] for w in p] + [0] * 32      # 20e bande factice
    bg_line = [enc['bgs'][0]] + [enc['bgs'][(j - 1) >> 3] for j in range(1, 152)]

    out = ['/* Genere par convert.py - ne pas editer. */',
           f'#define NB {NB}u', f'#define ATLAS_COUNT {len(atlas)}u', f'#define COMP_BASE {comp_base}u',
           f'#define MAX_COMPOSITES {MAX_COMPOSITES}u', f'#define FONT_BASE {font_base}u',
           f'#define K_MERGE 0x{K_MERGE:04X}u', f'#define K_FRAME 0x{K_FRAME:04X}u', f'#define K_UPLOAD 0x{K_UPLOAD:04X}u',
           f'#define YMIN {YMIN}u', f'#define YMAX {YMAX}u', f'#define XMAX {XMAX}u',
           f'#define SPR_BASE {spr_base}u', f'#define SPR_N {n_spr}u',
           f'#define SORC_T {sorc_t}u', f'#define BAT_T {bat_t}u', f'#define BOSS_T {boss_t}u',
           f'#define STAR_T {star_t}u', f'#define EXPL_T {expl_t}u', f'#define DOT_T {dot_t}u',
           f'#define DECOR_BASE {decor_base}u', f'#define DECOR_NT {enc["ntiles"]}u',
           f'#define PAL_LUEUR_DE {5 + jaune}u']
    out.append(c_arr('ATLAS', [w for t in atlas for w in t]))
    out.append(c_arr('FRAG_ROM', frag)); out.append(c_arr('LUT_ROM', lut)); out.append(c_arr('DIRS', dirs))
    out.append(c_arr('FONT', font)); out.append(c_arr('FONTMAP', fontmap, 'u8'))
    out.append(c_arr('SPR_TILES', spr))
    out.append(c_arr('SPR_PAL', [w for p in spal for w in p]))
    out.append(c_arr('SORC_PAL', aw, 'u8')); out.append(c_arr('BAT_PAL', ab + ab2, 'u8')); out.append(c_arr('BOSS_PAL', ac, 'u8'))
    # visee : angle (en 64e de tour) de atan(r / 32), r = 0..32 ; sinus x 64 sur 64 pas
    out.append(c_arr('ATAN_T', [int(round(math.atan(r / 32) * 64 / (2 * math.pi))) for r in range(33)], 'u8'))
    out.append(c_arr('SIN64', [int(round(math.sin(2 * math.pi * i / 64) * 64)) for i in range(64)], 'short'))
    out.append(c_arr('DECOR_TILES', enc['tiles'])); out.append(c_arr('DECOR_MAP', enc['map']))
    out.append(c_arr('DECOR_PAL', pals)); out.append(c_arr('DECOR_BG', bg_line))
    tmp = HERE / 'src' / 'assets.h.tmp'
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii'); tmp.replace(HERE / 'src' / 'assets.h')
    tmp = HERE / 'src' / 'kernels.asm.tmp'
    tmp.write_text('\n'.join(noyaux(comp_base)) + '\n', encoding='ascii'); tmp.replace(HERE / 'src' / 'kernels.asm')

    rep = dict(decor=dict(ntiles=enc['ntiles'], max_tiles=max_tiles, psnr=enc['psnr'], couleurs=enc['colours'],
                          initial_unique=enc['initial_unique']),
               expect=enc['expect'], bg_line=bg_line, comp_base=comp_base, font_base=font_base,
               spr_base=spr_base, decor_base=decor_base, atlas=len(atlas), shape=SHAPE, nb=NB)
    (HERE / 'build' / 'convert.json').write_text(json.dumps(rep), encoding='ascii')
    ex = np.array(enc['expect'])
    arr = np.stack([(ex & 15) * 17, ((ex >> 4) & 15) * 17, ((ex >> 8) & 15) * 17], -1).astype(np.uint8)
    Image.fromarray(arr).resize((W * 3, H * 3), Image.NEAREST).save(HERE / 'build' / 'apercu_decor.png')
    planche = np.full((40, 160, 3), 40.0)
    for x0, r in ((2, rw), (40, rb), (70, rb2), (100, rc)):
        hh, ww = r.shape[:2]
        zone = planche[4:4 + hh, x0:x0 + ww]
        zone[:] = np.where(r >= 0, r * 17, zone)
    Image.fromarray(planche.astype(np.uint8)).resize((160 * 5, 40 * 5), Image.NEAREST).save(HERE / 'build' / 'apercu_sprites.png')
    print('atlas', len(atlas), 'comp', comp_base, 'police', font_base, 'sprites', spr_base, n_spr,
          'decor', decor_base, enc['ntiles'], '/', max_tiles, 'psnr', enc['psnr'], 'couleurs', enc['colours'],
          'motifs initiaux', enc['initial_unique'])


if __name__ == '__main__':
    main()
