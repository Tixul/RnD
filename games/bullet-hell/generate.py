"""BULLET HELL niveau 1 - generateur de src/assets.h, src/kernels.asm et atlas.json.

A lancer avant chaque compilation (build.ps1 le fait). Documentation : README.md.

Ce que ce script fabrique
  1. L'ATLAS des tirs : un tir 4x4 pose a n'importe quel pixel d'une case 8x8
     deborde sur 1, 2 ou 4 cases. Pour les 64 decalages possibles (dx, dy de
     0 a 7) on calcule les morceaux qui tombent dans chacune des 4 cases ; les
     morceaux identiques sont partages. Resultat : 113 tuiles differentes.
     LUT  : decalage (dy*8+dx) -> 4 numeros de tuile (case, droite, dessous,
            diagonale ; 0 = rien a poser).
     FRAG : pour chaque tuile, sa premiere ligne non vide et ses 4 lignes : la
            fusion de deux tirs n'a que 4 lignes a combiner, pas 8.
  2. Les tables de jeu : DIRS (64 directions x 4 vitesses en 8.8), ATAN_TAB
     (visee), SIN64 (mouvement en sinus).
  3. Les graphismes repris de StarGunner (decor, sprites, palettes) et la
     numerotation des tuiles en RAM video.
  4. Les 3 NOYAUX assembleur (TLCS-900H) copies en RAM par main.c :
     K_MERGE  fusionne un morceau de tir dans une case deja occupee ;
     K_FRAME  deplace tous les tirs et redessine la carte RAM du plan ;
     K_UPLOAD (VBlank seulement) envoie sprites, fusions et carte en RAM video.
     Ils sont ecrits ici (et non a la main dans un .asm) parce que leur code
     depend des constantes (NB, adresses, lignes) : changer une constante
     regenere un code coherent.

Graphismes lus dans StarGunner (GraphX), jamais modifies.
"""
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SG = HERE.parents[1] / 'common/art/stargunner'

# ---- Constantes du plan de tirs -------------------------------------------------
NB = 128                 # emplacements de tirs ennemis (plafond reel fixe par main.c : cap)
MAX_COMPOSITES = 96      # tuiles fusionnees par pas au plus (RAM : 96 x 16 octets).
                         # Au-dela, les morceaux sont perdus et comptes dans "drops" (L).
K_MERGE, K_FRAME, K_UPLOAD = 0x6000, 0x6200, 0x6700   # adresses RAM des noyaux
YMIN, YMAX, XMAX = 8, 140, 156   # coin haut-gauche d'un tir 4x4 : zone permise.
                                 # Ligne 0 du plan = bandeau du haut, ligne 18 = bandeau du bas.
ROWS = 17                        # lignes 1..17 du plan portent les tirs

# Le tir 4x4, 2 bits par pixel : 1 = bord, 2 = coeur. Deux tirs qui se
# chevauchent sont combines par OU : 1|2 = 3, affiche comme le coeur.
SHAPE = ['.11.',
         '1221',
         '1221',
         '.11.']
SIZE = 4


def arrays(name):
    """Lit les tableaux C 'const u8/u16 nom[] = {...}' d'un fichier StarGunner."""
    text = (SG / name).read_text(encoding='utf-8', errors='replace')
    out = {}
    for m in re.finditer(r'const u(?:8|16) (\w+)\[\] = \{([^}]*)\}', text):
        out[m.group(1)] = [int(v, 0) for v in re.findall(r'0x[0-9A-Fa-f]+|\d+', m.group(2))]
    return out


# ---- 1. Atlas des tirs pre-decales ---------------------------------------------
# Pour chaque decalage (dx, dy) et chaque case touchee (cx, cy) : la tuile 8x8
# qui contient le morceau du tir. Format d'une ligne de tuile NGPC : 16 bits,
# 2 bits par pixel, pixel de gauche dans les bits de poids fort.
atlas = []; index = {}; lut = []
for dy in range(8):
    for dx in range(8):
        for cy in range(2):
            for cx in range(2):
                words = [0] * 8
                for y in range(SIZE):
                    for x in range(SIZE):
                        v = SHAPE[y][x]
                        if v == '.':
                            continue
                        xx = x + dx; yy = y + dy
                        if xx // 8 == cx and yy // 8 == cy:
                            words[yy % 8] |= int(v) << (2 * (7 - xx % 8))
                key = tuple(words)
                if not any(words):
                    lut.append(0); continue
                if key not in index:                     # morceau deja vu : partage
                    index[key] = len(atlas) + 1; atlas.append(key)
                lut.append(index[key])
assert len(lut) == 256

bg = arrays('shmup_bg.c')
bg_tiles = bg['shmup_bg_tiles']; bg_count = len(bg_tiles) // 8
assert len(bg['shmup_bg_map_tiles']) == 32 * 19

# ---- Numerotation des tuiles en RAM video (512 tuiles au plus) -----------------
#   0              vide
#   1..113         atlas des tirs
#   114..209       fusions (reecrites a chaque pas)
#   210..273       police (64 caracteres, ASCII 32..95)
#   274..319       decor StarGunner
#   320..366       sprites StarGunner + point d'impact
comp_base = len(atlas) + 1
font_base = comp_base + MAX_COMPOSITES
bg_base = font_base + 64
spr_base = bg_base + bg_count
# Sprites repris de StarGunner (GraphX/shmup_<fichier>_mspr.c) :
# (nom du #define T_<nom>, fichier, nombre de tuiles)
SPRITES = [('SHIP', 'player_a', 12), ('BOSS', 'boss1', 12), ('EN1', 'enemy1', 1), ('EN2', 'enemy2', 1),
           ('EN3', 'enemy3', 1), ('EXPL', 'explosion', 3), ('SHOT', 'bullet', 1), ('OPT', 'option_a', 1),
           ('AST1', 'ast1', 4), ('AST3', 'ast3', 2), ('AST4', 'ast4', 2), ('AST5', 'ast5', 1),
           ('TRAIL', 'trail2', 2), ('MED1', 'drop1', 1), ('MED2', 'drop2', 1), ('MED3', 'drop3', 1)]
spr_tiles = []; spr_defs = []; spr_pals = {}
t = spr_base
for key, stem, n in SPRITES:
    arr = arrays(f'shmup_{stem}_mspr.c')
    words = arr[f'shmup_{stem}_tiles']
    assert len(words) == n * 8, (stem, len(words))
    spr_tiles += words; spr_defs.append(f'#define T_{key} {t}u'); t += n
    spr_pals[key] = arr[f'shmup_{stem}_palettes'][:4]
# Point d'impact du mode precis : pastille 2x2 blanche bordee, au centre d'une tuile.
hit = [0] * 8
hit[3] = hit[4] = (3 << (2 * (7 - 3))) | (3 << (2 * (7 - 4)))
hit[2] = hit[5] = (1 << (2 * (7 - 3))) | (1 << (2 * (7 - 4)))
spr_tiles += hit; spr_defs.append(f'#define T_HIT {t}u'); t += 1
assert t <= 512, t
SPR_TILES = t - spr_base
# Carte du decor : numero de tuile + palette (bits 9..12).
bg_map = [bg_base + t_ + (p << 9) for t_, p in zip(bg['shmup_bg_map_tiles'], bg['shmup_bg_map_pals'])]
# Palettes de sprites 0..13 (ordre utilise par main.c) ; None = blanc (flash
# de touche en 2, point d'impact en 9).
pal_order = ['SHIP', 'BOSS', None, 'EN1', 'EN2', 'EN3', 'AST1', 'EXPL', 'SHOT', None,
             'TRAIL', 'MED1', 'MED2', 'MED3']
spal = []
for k in pal_order:
    spal += spr_pals[k] if k else [0, 0xFFF, 0xFFF, 0xFFF]

# ---- 2. Tables de jeu ----------------------------------------------------------
# Visee : direction 0..63 pour un ecart (dx>>3, dy>>3) de -20..20 (table 41x41).
atan_tab = []
for iy in range(-20, 21):
    for ix in range(-20, 21):
        a = math.atan2(iy, ix) if (ix or iy) else math.pi
        atan_tab.append(int(round(a * 64 / (2 * math.pi))) & 63)
# Sinus sur 64 pas, amplitude 127.
sin_tab = [int(round(math.sin(2 * math.pi * i / 64) * 127)) & 0xFFFF for i in range(64)]

# FRAG : 1re ligne utile (en octets) + 4 lignes de chaque tuile d'atlas.
frag = []
for t in atlas:
    rows = [i for i, w in enumerate(t) if w]
    r0 = min(rows[0], 4)
    assert rows[-1] <= r0 + 3, t
    frag += [r0 * 2] + list(t[r0:r0 + 4])

# Vitesses des tirs ennemis : 4 vitesses x 64 directions, (vx, vy) en 8.8.
# Le jeu tourne a 30 pas/s : ces vitesses sont le DOUBLE de celles d'un jeu a
# 60 images/s (2 px/pas = 1 px/image). Indice de vitesse : 0, 1, 2, 3.
dirs = []
for speed in (2.0, 1.25, 3.0, 1.625):   # px per game step (30 steps/s)
    for d in range(64):
        a = 2 * math.pi * d / 64
        dirs += [int(round(math.cos(a) * 256 * speed)) & 0xFFFF, int(round(math.sin(a) * 256 * speed)) & 0xFFFF]

# ---- 3. src/assets.h -----------------------------------------------------------
header = ['/* Generated by generate.py - do not edit. Art: StarGunner (GraphX). */',
          f'#define NB {NB}u', f'#define ATLAS_COUNT {len(atlas)}u', f'#define COMP_BASE {comp_base}u',
          f'#define MAX_COMPOSITES {MAX_COMPOSITES}u', f'#define FONT_BASE {font_base}u',
          f'#define BG_BASE {bg_base}u', f'#define BG_TILES {bg_count}u',
          f'#define SPR_BASE {spr_base}u', f'#define SPR_TILES {SPR_TILES}u',
          f'#define K_MERGE 0x{K_MERGE:04X}u', f'#define K_FRAME 0x{K_FRAME:04X}u',
          f'#define K_UPLOAD 0x{K_UPLOAD:04X}u',
          f'#define YMIN {YMIN}u', f'#define YMAX {YMAX}u', f'#define XMAX {XMAX}u'] + spr_defs
for name, values in [('ATLAS', [w for t in atlas for w in t]), ('FRAG_ROM', frag), ('LUT_ROM', lut), ('DIRS', dirs),
                     ('BG_TILE_DATA', bg_tiles), ('BG_MAP', bg_map), ('BG_PAL', bg['shmup_bg_palettes']),
                     ('SPR_TILE_DATA', spr_tiles), ('SPR_PAL', spal), ('SIN64', sin_tab)]:
    header.append(f'const unsigned short __far {name}[] = {{')
    header += [','.join(str(v) for v in values[i:i + 12]) + ',' for i in range(0, len(values), 12)]
    header.append('};')
for name, values in [('ATAN_TAB', atan_tab)]:
    header.append(f'const unsigned char __far {name}[] = {{')
    header += [','.join(str(v) for v in values[i:i + 12]) + ',' for i in range(0, len(values), 12)]
    header.append('};')
(HERE / 'src/assets.h').write_text('\n'.join(header) + '\n', encoding='ascii')

# ---- 4. Noyaux en RAM (src/kernels.asm) ----------------------------------------
# Code independant de sa position : sauts relatifs (jr/jrl), donnees a adresse
# absolue. Il est assemble dans la ROM puis copie en 6000..67FF par main.c ;
# les appels entre noyaux (call K_MERGE) visent donc l'adresse RAM.
# Registres TLCS-900H : xwa/xbc/xde/xhl/xix/xiy/xiz = 32 bits ; wa, bc... = 16 ;
# w/a, b/c... = 8. Les commentaires ';' ci-dessous n'ajoutent aucun octet.
def frag_ptr(reg):
    """wa = numero de tuile d'atlas (1..) -> reg = adresse de ses 5 mots dans frag
    (adresse = _frag + (wa-1)*10, calculee par decalages : *2 puis *8)."""
    return ['        sub wa,1', '        extz xwa', '        sll 1,xwa', f'        ld {reg},xwa',
            '        sll 2,xwa', f'        add {reg},xwa', f'        add {reg},_frag']


a = ['; ============================================================================',
     '; kernels.asm - GENERE par generate.py, ne pas modifier a la main.',
     '; Trois noyaux copies en RAM au demarrage (voir README.md) :',
     f';   _k_merge  -> 0x{K_MERGE:04X}  fusion d un morceau de tir dans une case occupee',
     f';   _k_frame  -> 0x{K_FRAME:04X}  deplacement des tirs + carte RAM du plan',
     f';   _k_upload -> 0x{K_UPLOAD:04X}  envoi au VBlank : sprites, fusions, carte',
     '; ============================================================================',
     '        $MAXIMUM', '        module bp_kernels',
     '        public _k_merge, _k_merge_end, _k_frame, _k_frame_end, _k_upload, _k_upload_end',
     '        extern large _cellmap, _patterns, _bul, _lut, _frag',
     '        extern large _comp_count, _drops, _loopn, _paused',
     '        extern large _free_list, _freep, _oam, _oampal',
     'f_code section code large align=1,1',
     '; ---------------------------------------------------------------------------',
     '; K_MERGE  entree : xhl = adresse d une case DEJA occupee de _cellmap,',
     ';                   bc  = tuile d atlas a ajouter.',
     '; Si la case contient une tuile d atlas, on cree une fusion : nouvelle tuile',
     '; dans _patterns, effacee, recoit la tuile d origine ; la case pointe dessus.',
     '; Si la case contient deja une fusion, on la reprend. Puis on y ajoute (OU)',
     '; les 4 lignes utiles du nouveau morceau. Plus de place : _drops + 1.',
     '; ---------------------------------------------------------------------------',
     '_k_merge:', '        push xix',
     '        ld wa,(xhl)', f'        cp wa,{comp_base}', '        jrl nc,mg_exist',
     '        ld de,(_comp_count)', f'        cp de,{MAX_COMPOSITES}', '        jrl nc,mg_over',
     '        incw 1,(_comp_count)']
a += frag_ptr('xix')
a += ['; nouvelle fusion numero de : la case pointe sur COMP_BASE+de, tuile a zero',
      '        ld wa,de', f'        add wa,{comp_base}', '        ld (xhl),wa',
      '        ld wa,de', '        extz xwa', '        sll 4,xwa', '        ld xhl,_patterns', '        add xhl,xwa',
      '        ld wa,0']
a += [f'        ld (xhl+{2 * i}),wa' for i in range(8)]
a += ['; recopie les 4 lignes de la tuile d atlas qui etait dans la case',
      '        ld wa,(xix)', '        extz xwa', '        ld xde,xhl', '        add xde,xwa']
for i in range(4):
    a += [f'        ld wa,(xix+{2 + 2 * i})', f'        ld (xde+{2 * i}),wa']
a += ['        jrl mg_add', 'mg_exist:',
      '; la case contient deja une fusion : xhl = sa tuile dans _patterns',
      f'        sub wa,{comp_base}', '        extz xwa', '        sll 4,xwa', '        ld xhl,_patterns',
      '        add xhl,xwa',
      'mg_add:',
      '; OU des 4 lignes utiles du nouveau morceau (bc) dans la fusion',
      '        ld wa,bc']
a += frag_ptr('xix')
a += ['        ld wa,(xix)', '        extz xwa', '        add xhl,xwa']
for i in range(4):
    a += [f'        ld wa,(xix+{2 + 2 * i})', f'        or (xhl+{2 * i}),wa']
a += ['        jrl mg_done', 'mg_over:', '        incw 1,(_drops)',
      'mg_done:', '        pop xix', '        ret', '_k_merge_end:']


# Boucle sur les NB tirs. p = prefixe des etiquettes ; move = deplacer ou non
# (mode fige du banc). Registres : xix = tir courant (dans le tableau x),
# xiy = case de la carte, xhl = entree de la LUT, iz = tirs restants.
# Un tir sorti de la zone est tue ; chaque emplacement libre est empile dans
# _free_list : faire naitre un tir ne demande jamais de recherche.
def bullet_loop(p, move):
    c = [f'; --- boucle des tirs ({"deplacement + dessin" if move else "dessin seul (fige)"}) ---',
         f'{p}_loop:', f'        ld wa,(xix+{2 * NB})', '        cp w,0', f'        jrl z,{p}_dead']
    if move:
        c += ['; y += vy, x += vx (8.8) ; hors zone -> tue',
              f'        add wa,(xix+{6 * NB})', f'        cp w,{YMIN}', f'        jrl c,{p}_kill',
              f'        cp w,{YMAX + 1}', f'        jrl nc,{p}_kill',
              '        ld bc,(xix)', f'        add bc,(xix+{4 * NB})', f'        cp b,{XMAX + 1}',
              f'        jrl nc,{p}_kill',
              f'        ld (xix+{2 * NB}),wa', '        ld (xix),bc']
    else:
        c += ['        ld bc,(xix)']
    c += ['; w = Y, b = X en pixels. xiy = case (Y/8)*32+(X/8) ; xhl = LUT[(Y&7)*8+(X&7)]',
        '        ld e,w', '        and e,0xf8', '        ld d,0', '        sll 3,de',
        '        ld a,b', '        and a,0xf8', '        srl 2,a', '        or e,a',
        '        extz xde', '        ld xiy,_cellmap', '        add xiy,xde',
        '        ld l,w', '        and l,7', '        sll 3,l', '        ld a,b', '        and a,7', '        or l,a',
        '        ld h,0', '        extz xhl', '        sll 3,xhl', '        ld xde,_lut', '        add xhl,xde',
        '; bit 15 du 1er mot : le tir touche plusieurs cases -> chemin "multi"',
        '        ld bc,(xhl)', '        bit 7,b', f'        jrl nz,{p}_multi',
        '; une seule case : case vide -> on pose la tuile, sinon fusion',
        '        ld wa,(xiy)', '        cp wa,0', f'        jrl nz,{p}_one',
        '        ld (xiy),bc', f'        jrl {p}_next',
        f'{p}_one:', '        ld xhl,xiy', f'        call {K_MERGE}', f'        jrl {p}_next',
        f'{p}_multi:', '        res 7,b',
        '; 4 cases : (0) la case, (+2) a droite, (+64) dessous, (+66) en diagonale']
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
    c += ['; emplacement libre : son adresse va dans _free_list',
          f'{p}_dead:', '        ld xhl,(_freep)', '        ld (xhl),ix', '        add xhl,2', '        ld (_freep),xhl',
          f'{p}_next:', '        add xix,2', '        sub iz,1', f'        jrl nz,{p}_loop']
    return c


a += ['; ---------------------------------------------------------------------------',
      f'; K_FRAME : efface les lignes 1..{ROWS} de la carte RAM (20 cases visibles',
      '; par ligne), remet a zero les fusions et la liste libre, puis traite les',
      f'; {NB} tirs. _loopn = 1 pendant le travail (le banc attend qu il retombe).',
      '; ---------------------------------------------------------------------------',
      '_k_frame:', '        push xix', '        push xiy', '        push xiz',
      '        ld wa,1', '        ld (_loopn),wa',
      '        ld xde,_cellmap+64', f'        ld b,{ROWS}', '        ld wa,0', 'fr_clear:']
a += [f'        ld (xde+{2 * c}),wa' for c in range(20)]
a += ['        add xde,64', '        dec 1,b', '        jrl nz,fr_clear',
      '        ld wa,0', '        ld (_comp_count),wa',
      '        ld xhl,_free_list', '        ld (_freep),xhl',
      '        ld xix,_bul', f'        ld iz,{NB}',
      '        cpb (_paused),0', '        jrl nz,st_loop']
a += bullet_loop('mv', True) + ['        jrl fr_end'] + bullet_loop('st', False)
a += ['fr_end:', '        ld wa,0', '        ld (_loopn),wa',
      '        pop xiz', '        pop xiy', '        pop xix', '        ret', '_k_frame_end:']

# K_UPLOAD (pendant le VBlank uniquement) : 4 copies par blocs ldirw.
a += ['; ---------------------------------------------------------------------------',
      '; K_UPLOAD (VBLANK SEULEMENT) : copies par blocs (ldirw, ~14 cycles par mot)',
      ';   1. table des sprites _oam (128 mots) -> 0x8800',
      ';   2. palettes des sprites _oampal (32 mots = 64 octets) -> 0x8C00',
      ';   3. fusions du pas (comp_count x 8 mots) -> leurs tuiles en RAM video',
      f';   4. carte du plan, lignes 1..{ROWS} x 20 cases -> 0x9000 (SCR1)',
      '; ---------------------------------------------------------------------------',
      '_k_upload:', '        push xix', '        push xiy', '        push xiz',
      '        ld xiy,_oam', '        ld xix,0x8800', '        ld bc,128', '        ldirw (xix+),(xiy+)',
      '        ld xiy,_oampal', '        ld xix,0x8C00', '        ld bc,32', '        ldirw (xix+),(xiy+)',
      '        ld bc,(_comp_count)', '        cp bc,0', '        jr z,up_map',
      '        sll 3,bc', '        ld xiy,_patterns', f'        ld xix,{0xA000 + comp_base * 16}',
      '        ldirw (xix+),(xiy+)',
      'up_map:', '        ld xiy,_cellmap+64', f'        ld xix,{0x9000 + 64}', f'        ld iz,{ROWS}',
      'up_row:', '        ld bc,20', '        ldirw (xix+),(xiy+)', '        add xix,24', '        add xiy,24',
      '        sub iz,1', '        jr nz,up_row',
      '        pop xiz', '        pop xiy', '        pop xix', '        ret', '_k_upload_end:', '        end']
(HERE / 'src/kernels.asm').write_text('\n'.join(a) + '\n', encoding='ascii')

# atlas.json : description lisible par les outils de verification (banc).
manifest = dict(shape=SHAPE, atlas=atlas, lut=lut, comp_base=comp_base, max_composites=MAX_COMPOSITES,
                font_base=font_base, bg_base=bg_base, spr_base=spr_base, nb=NB,
                ymin=YMIN, ymax=YMAX, xmax=XMAX, kernels=dict(merge=K_MERGE, frame=K_FRAME, upload=K_UPLOAD))
(HERE / 'atlas.json').write_text(json.dumps(manifest), encoding='utf-8')
print('atlas', len(atlas), 'composites', MAX_COMPOSITES, 'tile ids used', spr_base + SPR_TILES)
