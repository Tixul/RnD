"""ABYSSE - programme Z80 : MUSIQUE + PHARE + CHEMINS, les trois sur le MEME Z80.

Reprend trois labos :
  - z80-light-mask : le Z80 remplit dans SA RAM la table de fenetre (4 octets par ligne :
    WBA.H, 0, WSI.H, 152) que le micro-DMA canal 0 verse ligne par ligne dans 0x8002..0x8005.
    NOUVEAU ici : la forme n'est plus un disque symetrique (demi-largeur) mais une table
    (bord gauche, bord droit) par ligne -> n'importe quelle forme CONVEXE par ligne :
    halo autour du sous-marin + cone du phare, dans 4 directions (miroirs X/Y gratuits),
    2 longueurs (batterie pleine / faible) + halo seul (phare eteint).
  - z80-pathfinding (via games/traque) : parcours en largeur depuis la case du sous-marin,
    une direction par case, triple tampon READY/ACK.
  - z80-music-player : lecteur de flux PSG (format de ..\\son.py, anneau 0x0E00).
Ordre de travail du Z80 : a chaque TICK (VBlank) -> musique (une image du flux) puis phare
(table complete de l'image suivante) ; le temps qui reste va aux chemins (BFS interrompu au
TICK suivant, comme le labo).

Carte memoire du Z80 (refaite pour les trois ; vue du TLCS-900 en 0x7000 + adresse) :
  0x0000..0x039F  programme (+ BASES)       0x03A0..0x03B3  ROWOFS (10 mots)
  0x03C0..0x0437  MURS (120 octets, ecrits par le TLCS a chaque salle)
  0x0440 / 0x04C0 / 0x0540  cartes de directions (120 octets chacune)
  0x05C0..0x066F  file du parcours (2 octets par case + fin)
  0x0670..0x08FF  tables du phare (FORMES, voir SHAPES)
  0x0900..0x0B5F  TAMPON 0 de fenetre (152 x 4)   0x0B80..0x0DDF TAMPON 1
  0x0DE0..0x0DFF  pile      0x0E00 anneau musique (son.inc)     0x0F00.. variables
Ecrit src/z80img.h et build/z80.json (formes, pour le banc)."""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
from z80asm import assemble  # noqa: E402

MW, MH = 10, 8
W, H = MW + 2, MH + 2
NCELLS = W * H
ROWOFS_A, WALLS_A, QUEUE_A = 0x03A0, 0x03C0, 0x05C0
BUFS = (0x0440, 0x04C0, 0x0540)
SHAPE_A, SHAPE_END = 0x0670, 0x0900
BUF0, BUF1 = 0x0900, 0x0B80
HUD_LINE = 136                 # lignes 136..151 toujours ouvertes (bandeau)

# ------------------------------------------------------------------ formes du phare
GLOW = 13                      # halo autour du sous-marin (rayon)
GLOW_OFF = 9                   # phare eteint : petit halo
NOSE = 9                       # le cone part du nez (9 px devant le centre)
TAN = 0.42                     # demi-ouverture du cone (tan)
LONGS = (84, 58)               # longueur du faisceau : batterie pleine / faible


def disc(r, dy):
    return math.floor(math.sqrt(max(0.0, (r + 0.5) ** 2 - dy * dy))) if abs(dy) <= r else None


def shape_h(L, glow):
    """faisceau vers la DROITE, ligne |dy| = 0..L : (lo, hi) relatifs au centre"""
    rows = []
    for dy in range(L + 1):
        spans = []
        g = disc(glow, dy)
        if g is not None:
            spans.append((-g, g))
        c = disc(L, dy)                       # bout arrondi : cercle de rayon L
        if c is not None:
            a = NOSE + math.ceil(dy / TAN)    # bord du cone
            if a <= c:
                spans.append((max(NOSE, a), c))
        if not spans:
            rows.append(None)
            continue
        rows.append((min(s[0] for s in spans), max(s[1] for s in spans)))
    while rows and rows[-1] is None:
        rows.pop()
    return rows


def shape_v(L, glow):
    """faisceau vers le HAUT, dy = -L..+glow : (lo, hi) ; index = dy + L"""
    rows = []
    for dy in range(-L, glow + 1):
        spans = []
        g = disc(glow, dy)
        if g is not None:
            spans.append((-g, g))
        d = -dy - NOSE
        c = disc(L, dy)
        if d >= 0 and c is not None:
            hw = min(c, math.floor((d + 0.5) * TAN))
            spans.append((-hw, hw))
        rows.append((min(s[0] for s in spans), max(s[1] for s in spans)) if spans else None)
    return rows


def build_shapes():
    """-> dict nom -> {adr, n, off, kind, rows}, image des tables.
    Octets par ligne : (lo + 128, hi + 129) -> le Z80 fait x0 = CX + lo, x1 = CX + hi + 1 sur
    8 bits avec une retenue (pas de calcul 16 bits). Ligne vide : (255, 0) -> largeur <= 0.
    H* : lignes |dy| = 0..n-1 (le TLCS fait 2 troncons : haut a l'envers, bas a l'endroit) ;
    H*L = miroir X precalcule (faisceau vers la gauche) ; V* : dy = -L..+halo (bas = a l'envers)."""
    out, blob, a = {}, bytearray(), SHAPE_A
    h0, h1, off = shape_h(LONGS[0], GLOW), shape_h(LONGS[1], GLOW), shape_h(GLOW_OFF, GLOW_OFF)
    mir = lambda rows: [None if r is None else (-r[1], -r[0]) for r in rows]
    defs = [('H0', h0, 0, 'h'), ('H1', h1, 0, 'h'), ('H0L', mir(h0), 0, 'h'), ('H1L', mir(h1), 0, 'h'),
            ('V0', shape_v(LONGS[0], GLOW), LONGS[0], 'v'), ('V1', shape_v(LONGS[1], GLOW), LONGS[1], 'v'),
            ('OFF', off, 0, 'h')]
    for name, rows, o, kind in defs:
        b = bytearray()
        for r in rows:
            if r is None:
                b += bytes([255, 0])
            else:
                lo, hi = r
                assert -128 <= lo and hi + 129 <= 255 and lo + 128 <= 255
                b += bytes([lo + 128, hi + 129])
        out[name] = {'adr': a, 'n': len(rows), 'off': o, 'kind': kind, 'rows': rows}
        blob += b
        a += len(b)
    assert SHAPE_A + len(blob) <= SHAPE_END, hex(SHAPE_A + len(blob))
    return out, blob


def segments(shapes, name, cx, cy, flipy):
    """JUMEAU du decoupage fait par le TLCS (light() de main.c) : [(y0, cnt, idx0, sens)]"""
    s = shapes[name]
    n, o = s['n'], s['off']
    if cy >= 200:
        return []
    if s['kind'] == 'h':
        raw = [(cy - (n - 1), n - 1, n - 1, 1), (cy, n, 0, 0)]
    elif not flipy:
        raw = [(cy - o, n, 0, 0)]
    else:
        raw = [(cy - (n - 1 - o), n, n - 1, 1)]
    out = []
    for y0, cnt, idx, bwd in raw:
        if y0 < 0:
            k = -y0; y0 = 0; cnt -= k; idx = idx - k if bwd else idx + k
        if y0 + cnt > HUD_LINE:
            cnt = HUD_LINE - y0
        if cnt > 0:
            out.append((y0, cnt, idx, bwd))
    return out


def window_rows(shapes, name, cx, cy, flipx, flipy):
    """JUMEAU de la forme voulue : 152 entrees (x0, largeur) pour les lignes 0..151
    (calcul direct depuis la geometrie, independant des troncons et des octets du Z80)"""
    if flipx and name in ('H0', 'H1'):
        name = name + 'L'
    s = shapes[name]
    res = []
    for c in range(152):
        if c >= HUD_LINE:
            res.append((0, 160)); continue
        if cy >= 200:
            res.append((0, 0)); continue
        dy = c - cy
        if flipy:
            dy = -dy
        idx = abs(dy) if s['kind'] == 'h' else dy + s['off']
        if idx < 0 or idx >= s['n'] or s['rows'][idx] is None:
            res.append((0, 0)); continue
        lo, hi = s['rows'][idx]
        x0 = min(160, max(0, cx + lo))
        x1 = min(160, max(0, cx + hi + 1))
        res.append((x0, x1 - x0) if x1 > x0 else (0, 0))
    return res


def check(code, label):
    return f"""    ld a, (hl)
    or a
    jr nz, {label}
    ld (hl), {code}
    ld a, l
    ld (de), a
    inc de
    ld a, h
    ld (de), a
    inc de
    inc de
    xor a
    ld (de), a
    dec de
{label}:
"""


MUSIC_SRC = """
music:
    ld h, 0x0e
    ld a, (RD)
    ld l, a
    ld a, (SKIP)
    or a
    jr z, seg
    dec a
    ld (SKIP), a
    ret
seg:
    call getb
    or a
    jr z, mdone
    bit 7, a
    jr nz, mskip
    ld b, a
    and 0x3f
    ld c, a
    bit 6, b
    jr nz, right
left:
    call getb
    ld (0x4001), a
    dec c
    jr nz, left
    jr seg
right:
    call getb
    ld (0x4000), a
    dec c
    jr nz, right
    jr seg
mskip:
    and 0x7f
    ld (SKIP), a
mdone:
    ld a, l
    ld (RD), a
    ret
getb:
    ld a, (WR)
    cp l
    jr z, under
    ld a, (hl)
    inc l
    ret
under:
    ld a, 1
    ld (UND), a
    jr getb
"""

# Phare : une ligne c (0..135) ; parametres figes au debut (copie de 7 octets).
#   FLAGS bit0 = |dy| (formes H), bit1 = miroir X, bit2 = miroir Y.
#   idx = |dy| (H) ou dy + OFF (V) ; hors [0, N) -> ligne fermee.
#   x0 = CX + lo, x1 = CX + hi + 1, bornes 0..160, largeur = x1 - x0.
LIGHT_SRC = """
; ---- phare : parametres figes (12 octets), effacement des lignes de l'image d'avant de CE
; tampon, puis 1 ou 2 troncons (y0, nombre, table, sens) prepares par le TLCS ----
fx:
    ld a, (LEFFECT)
    or a
    ret z
    ld hl, LPAR
    ld de, UPAR
    ld bc, 12
    ldir
    ld a, (LREADY)
    xor 1
    ld (LBACK), a
    ld hl, BUF0
    ld ix, EXT0
    or a
    jr z, fbuf
    ld hl, BUF1
    ld ix, EXT1
fbuf:
    ld (UBUF), hl
    ld a, (ix+1)
    or a
    jr z, fnoclr
    ld b, a
    ld a, (ix+0)
    call laddr
    inc hl
    inc hl
    ld de, 4
    xor a
fclr:
    ld (hl), a
    add hl, de
    djnz fclr
fnoclr:
    ld (ix+1), 0
    ld a, (UCX)
    ld c, a
    ld a, (UNSEG)
    or a
    jr z, fdone
    ld a, (USEG)
    ld (ix+0), a
    ld a, (USEG+1)
    ld (ix+1), a
    ld iy, USEG
    call runseg
    ld a, (UNSEG)
    cp 2
    jr nz, fdone
    ld a, (USEG+6)
    add a, (ix+1)
    ld (ix+1), a
    ld iy, USEG+5
    call runseg
fdone:
    ld a, (LBACK)
    ld (LREADY), a
    ld hl, LDONE
    inc (hl)
    ret
laddr:
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    ld de, (UBUF)
    add hl, de
    ret
runseg:
    ld a, (iy+0)
    call laddr
    ld e, (iy+2)
    ld d, (iy+3)
    ld b, (iy+1)
    ld a, (iy+4)
    or a
    jp nz, rbwd
rfwd:
    ld a, (de)
    inc de
    add a, c
    jr c, rfwdah
    sub 128
    jr nc, rfwdak
    xor a
    jr rfwdak
rfwdah:
    add a, 128
    jr c, rfwdam
    cp 161
    jr c, rfwdak
rfwdam:
    ld a, 160
rfwdak:
    ld (hl), a
    ld a, (de)
    inc de
    add a, c
    jr c, rfwdbh
    sub 128
    jr nc, rfwdbk
    xor a
    jr rfwdbk
rfwdbh:
    add a, 128
    jr c, rfwdbm
    cp 161
    jr c, rfwdbk
rfwdbm:
    ld a, 160
rfwdbk:
    sub (hl)
    jr nc, rfwdw
    xor a
rfwdw:
    inc hl
    inc hl
    ld (hl), a
    inc hl
    inc hl
    djnz rfwd
    ret
rbwd:
    ld a, (de)
    inc de
    add a, c
    jr c, rbwdah
    sub 128
    jr nc, rbwdak
    xor a
    jr rbwdak
rbwdah:
    add a, 128
    jr c, rbwdam
    cp 161
    jr c, rbwdak
rbwdam:
    ld a, 160
rbwdak:
    ld (hl), a
    ld a, (de)
    inc de
    add a, c
    jr c, rbwdbh
    sub 128
    jr nc, rbwdbk
    xor a
    jr rbwdbk
rbwdbh:
    add a, 128
    jr c, rbwdbm
    cp 161
    jr c, rbwdbk
rbwdbm:
    ld a, 160
rbwdbk:
    dec de
    dec de
    dec de
    dec de
    sub (hl)
    jr nc, rbwdw
    xor a
rbwdw:
    inc hl
    inc hl
    ld (hl), a
    inc hl
    inc hl
    djnz rbwd
    ret
"""

Z80_SRC = f"""
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
ENABLE equ 0x0f06
PX equ 0x0f07
PY equ 0x0f08
READY equ 0x0f09
ACK equ 0x0f0a
MAPS equ 0x0f0b
LATE equ 0x0f0c
LASTT equ 0x0f0d
BACK equ 0x0f0e
SKIP equ 0x0f0f
SAVSP equ 0x0f10
QSP equ 0x0f12
BASE equ 0x0f14
GXT equ 0x0f16
GYT equ 0x0f17
GOALS equ 0x0f20
LEFFECT equ 0x0f30
LREADY equ 0x0f31
LBACK equ 0x0f32
LDONE equ 0x0f33
EXT0 equ 0x0f34
EXT1 equ 0x0f36
LPAR equ 0x0f38
UPAR equ 0x0f48
UCX equ 0x0f48
UNSEG equ 0x0f49
USEG equ 0x0f4a
UBUF equ 0x0f56
QUEUE equ {QUEUE_A:#06x}
BUF0 equ {BUF0 + 4:#06x}
BUF1 equ {BUF1 + 4:#06x}
HUDL equ {HUD_LINE}
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld (LASTT), a
main:
    ld a, (ENABLE)
    or a
    jr nz, bfs_start
    ld bc, 0
idlelp:
    inc bc
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr z, idlelp
    ld (IDLE), bc
    call frame_work
    jr main

frame_work:
    ld hl, LASTT
    ld b, a
    sub (hl)
    ld (hl), b
    cp 1
    jr z, fw_ok
    ld hl, LATE
    inc (hl)
fw_ok:
    call music
    jp fx
fw_keep:
    push de
    call frame_work
    pop de
    ret

bfs_start:
    ld a, (READY)
    ld b, a
    ld a, (ACK)
    ld c, a
    xor a
pick:
    cp b
    jr z, pnext
    cp c
    jr nz, picked
pnext:
    inc a
    jr pick
picked:
    ld (BACK), a
    add a, a
    ld l, a
    ld h, 0
    ld de, BASES
    add hl, de
    ld e, (hl)
    inc hl
    ld d, (hl)
    ld (BASE), de
    ld hl, {WALLS_A:#06x}
copy:
    ld bc, {W}
    ldir
    ld a, (TICK)
    push hl
    ld hl, LASTT
    cp (hl)
    call nz, fw_keep
    pop hl
    ld a, l
    cp {(WALLS_A + NCELLS) & 0xFF}
    jr nz, copy
    ld a, (PX)
    ld (GXT), a
    ld a, (PY)
    ld (GYT), a
    inc a
    add a, a
    add a, {ROWOFS_A & 0xFF}
    ld l, a
    ld h, {ROWOFS_A >> 8}
    ld e, (hl)
    inc l
    ld d, (hl)
    ld hl, (BASE)
    add hl, de
    ld a, (GXT)
    inc a
    ld e, a
    ld d, 0
    add hl, de
    ld (hl), 5
    ld de, QUEUE
    ld a, l
    ld (de), a
    inc de
    ld a, h
    ld (de), a
    inc de
    inc de
    xor a
    ld (de), a
    dec de
    ld (SAVSP), sp
    ld sp, QUEUE
bfs:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr nz, bfs_frame
bfs_go:
    pop hl
    ld a, h
    or a
    jr z, bfs_done
    dec hl
{check(2, 'n0')}    inc hl
    inc hl
{check(1, 'n1')}    ld bc, {(-(W + 1)) & 0xFFFF:#06x}
    add hl, bc
{check(4, 'n2')}    ld bc, {2 * W}
    add hl, bc
{check(3, 'n3')}    jp bfs
bfs_frame:
    ld (QSP), sp
    ld sp, (SAVSP)
    push de
    call frame_work
    pop de
    ld sp, (QSP)
    jp bfs_go
bfs_done:
    ld sp, (SAVSP)
    ld a, (BACK)
    add a, a
    ld l, a
    ld h, 0
    ld bc, GOALS
    add hl, bc
    ld a, (GXT)
    ld (hl), a
    inc hl
    ld a, (GYT)
    ld (hl), a
    ld a, (BACK)
    ld (READY), a
    ld hl, MAPS
    inc (hl)
    jp main
BASES:
    dw {BUFS[0]:#06x}, {BUFS[1]:#06x}, {BUFS[2]:#06x}
{MUSIC_SRC}
{LIGHT_SRC}
"""


def bfs(walls, gx, gy):
    """jumeau Python du parcours (meme ordre que le Z80) pour les bancs"""
    d = bytearray(walls)
    goal = (gy + 1) * W + gx + 1
    d[goal] = 5
    q, h = [goal], 0
    while h < len(q):
        c = q[h]; h += 1
        for n, code in ((c - 1, 2), (c + 1, 1), (c - W, 4), (c + W, 3)):
            if not d[n]:
                d[n] = code; q.append(n)
    return bytes(d)


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= ROWOFS_A, (len(code), hex(ROWOFS_A))
    assert all((WALLS_A + W * k) & 0xFF != (WALLS_A + NCELLS) & 0xFF for k in range(1, H))
    assert QUEUE_A + 2 * (MW * MH) + 4 <= SHAPE_A
    assert all(b + NCELLS <= nb for b, nb in zip(BUFS, BUFS[1:] + (QUEUE_A,)))
    shapes, blob = build_shapes()
    image = bytearray(BUF1 + 152 * 4)
    image[:len(code)] = code
    for y in range(H):
        image[ROWOFS_A + 2 * y:ROWOFS_A + 2 * y + 2] = (y * W).to_bytes(2, 'little')
    image[SHAPE_A:SHAPE_A + len(blob)] = blob
    for base in (BUF0, BUF1):                       # WBA.V = 0, WSI.V = 152 deja en place
        for k in range(152):                        # entree k = ligne k - 1 ; bandeau toujours ouvert
            image[base + 4 * k:base + 4 * k + 4] = bytes([0, 0, 160 if k - 1 >= HUD_LINE else 0, 152])
    body = ',\n'.join(','.join(str(v) for v in image[i:i + 24]) for i in range(0, len(image), 24))
    out = ['/* Genere par z80_abysse.py - ne pas editer. */',
           f'#define MAPW {W}', f'#define NCELLS {NCELLS}', f'#define Z80_IMAGE_LEN {len(image)}',
           f'#define Z_WALLS {0x7000 + WALLS_A:#06x}', f'#define Z_BUF0 {0x7000 + BUFS[0]:#06x}',
           f'#define Z_BUF1 {0x7000 + BUFS[1]:#06x}', f'#define Z_BUF2 {0x7000 + BUFS[2]:#06x}',
           '#define Z_ENABLE 0x7F06', '#define Z_PX 0x7F07', '#define Z_PY 0x7F08', '#define Z_READY 0x7F09',
           '#define Z_ACK 0x7F0A', '#define Z_MAPS 0x7F0B', '#define Z_LATE 0x7F0C', '#define Z_GOALS 0x7F20',
           '#define Z_UND 0x7F03', '#define Z_IDLE 0x7F04',
           '#define Z_LEFFECT 0x7F30', '#define Z_LREADY 0x7F31', '#define Z_LDONE 0x7F33', '#define Z_LPAR 0x7F38',
           '#define LP_N 12',
           f'#define Z_WIN0 {0x7000 + BUF0:#06x}UL', f'#define Z_WIN1 {0x7000 + BUF1:#06x}UL',
           f'#define HUD_LINE {HUD_LINE}']
    for k, (name, s) in enumerate(shapes.items()):
        out.append(f'#define SH_{name} {k}')
    vals = list(shapes.values())
    out.append('static const u16 __far SH_TAB[%d] = {%s};' % (len(vals), ','.join(str(s['adr']) for s in vals)))
    out.append('static const u8 __far SH_N[%d] = {%s};' % (len(vals), ','.join(str(s['n']) for s in vals)))
    out.append('static const u8 __far SH_OFS[%d] = {%s};' % (len(vals), ','.join(str(s['off']) for s in vals)))
    out.append('static const u8 __far SH_V[%d] = {%s};' % (len(vals), ','.join(str(int(s['kind'] == 'v')) for s in vals)))
    out.append(f'static const u8 __far Z80_IMAGE[{len(image)}] = {{\n{body}\n}};')
    p = HERE / 'src' / 'z80img.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)
    (HERE / 'build').mkdir(exist_ok=True)
    j = HERE / 'build' / 'z80.json'
    tmp = j.with_suffix('.tmp')
    tmp.write_text(json.dumps({'code': len(code), 'image': len(image), 'shapes': {
        k: {kk: vv for kk, vv in v.items()} for k, v in shapes.items()}}), encoding='ascii')
    tmp.replace(j)
    print(f'Z80 : programme {len(code)} octets (max {ROWOFS_A}), tables du phare {len(blob)} octets '
          f'({SHAPE_A:#06x}..{SHAPE_A + len(blob):#06x}), image {len(image)}')


if __name__ == '__main__':
    main()
