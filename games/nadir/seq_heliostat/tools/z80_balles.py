"""HELIOSTAT - programme Z80 : musique + balles. Code issu des travaux R&D de Tixul :
NB = 38 balles au plus, dont seules les NLIM premieres peuvent naitre (les autres sprites servent aux debris).
Memoire Z80 (0x7000 + adresse) : 0..3FF programme ; 400..7FF 4 tables de vitesses ; 800 etat (NB x 8) ; 940, A00 tables OAM ;
pile sous E00 ; E00 anneau musique ; F00 variables. Ecrit src/z80img.h. step() = jumeau Python."""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE.parent / 'outils'))
from z80asm import assemble  # noqa: E402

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
NB = 38
SPEEDS = (224, 320, 416, 544)          # 0,875 / 1,25 / 1,625 / 2,125 pixel par image
TAB_A, STATE_A, BUFS, IMAGE_END = 0x0400, 0x0800, (0x0940, 0x0A00), 0x0B80
BORD_A, R_BORD = 0x0B00, 18            # naissance au bord du coeur : 64 angles x (dx, dy)
HR = 3                                  # demi-cote de la zone de touche (pixels)
V = dict(WR=0x0F00, RD=0x0F01, TICK=0x0F02, UND=0x0F03, IDLE=0x0F04, ENABLE=0x0F06, PX=0x0F07, PY=0x0F08,
         READY=0x0F09, HITS=0x0F0A, LATE=0x0F0C, LASTT=0x0F0D, BACKI=0x0F0E, SKIP=0x0F0F, ANG=0x0F10,
         RUN=0x0F11, STEP=0x0F12, BACKP=0x0F14, EX=0x0F16, EY=0x0F17, ASTEP=0x0F18, NSPAWN=0x0F19,
         PER=0x0F1A, PCNT=0x0F1B, TABH=0x0F1C, AIMREQ=0x0F1D, AIMANG=0x0F1E, CLEAR=0x0F1F, GSTEP=0x0F20,
         LIVE=0x0F21, NLIM=0x0F22, BORD=0x0F23)


def tables():
    out = []
    for sp in SPEEDS:
        t = []
        for a in range(64):
            t.append((round(math.cos(2 * math.pi * a / 64) * sp) & 0xFFFF,
                      round(math.sin(2 * math.pi * a / 64) * sp) & 0xFFFF))
        out.append(t)
    return out


bord = lambda a: (round(R_BORD * math.cos(2 * math.pi * a / 64)), round(R_BORD * math.sin(2 * math.pi * a / 64)))
TABS = tables()

EQU = '\n'.join(f'{k} equ {v:#06x}' for k, v in V.items())
Z80_SRC = f"""
RING equ 0x0e00
{EQU}
STATE equ {STATE_A:#06x}
BUF0 equ {BUFS[0]:#06x}
BUF1 equ {BUFS[1]:#06x}
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld (LASTT), a
loop:
    ld bc, 0
waitt:
    inc bc
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    jr z, waitt
    ld (IDLE), bc
    ld b, a
    sub (hl)
    ld (hl), b
    cp 1
    jr z, ontime
    ld hl, LATE
    inc (hl)
ontime:
    call music
    ld a, (ENABLE)
    or a
    jr nz, enabled
    xor a
    ld (RUN), a
    jr loop
enabled:
    cp 3
    jr z, loop
    ld a, (RUN)
    or a
    call z, reset
    ld a, (CLEAR)
    or a
    jr z, noclr
    call reset
    xor a
    ld (CLEAR), a
noclr:
    ld a, 1
    ld (RUN), a
    call physics
    jr loop

reset:
    ld hl, STATE + 3
    ld b, {NB}
    ld de, 8
rst1:
    ld (hl), 0xff
    add hl, de
    djnz rst1
    ld a, 1
    ld (PCNT), a
    ret

physics:
    ld a, (READY)
    xor 1
    ld (BACKI), a
    ld iy, BUF0 + 2
    or a
    jr z, ph0
    ld iy, BUF1 + 2
ph0:
    ld (BACKP), iy
    xor a
    ld (LIVE), a
    ld hl, STATE
    ld b, {NB}
upd:
    push bc
    push hl
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld c, (hl)
    inc hl
    ld b, (hl)
    inc hl
    ld a, b
    inc a
    jr z, hide
    ld a, (hl)
    inc hl
    add a, e
    ld e, a
    ld a, (hl)
    inc hl
    adc a, d
    ld d, a
    ld a, (hl)
    inc hl
    add a, c
    ld c, a
    ld a, (hl)
    adc a, b
    ld b, a
    pop hl
    push hl
    ld a, d
    cp 160
    jr nc, kill
    ld a, b
    cp 152
    jr nc, kill
    ld a, (PX)
    sub d
    jr nc, hx
    neg
hx:
    cp {HR}
    jr nc, keep
    ld a, (PY)
    sub b
    jr nc, hy
    neg
hy:
    cp {HR}
    jr nc, keep
    ld a, (ENABLE)
    cp 2
    jr nz, keep
    ld hl, HITS
    inc (hl)
    pop hl
    push hl
    jr kill
keep:
    ld (hl), e
    inc hl
    ld (hl), d
    inc hl
    ld (hl), c
    inc hl
    ld (hl), b
    ld (iy+0), d
    ld (iy+1), b
    ld hl, LIVE
    inc (hl)
    jr nexb
kill:
    inc hl
    inc hl
    inc hl
    ld (hl), 0xff
hide:
    ld (iy+0), 0
    ld (iy+1), 0xc0
nexb:
    pop hl
    ld bc, 8
    add hl, bc
    ld bc, 4
    add iy, bc
    pop bc
    djnz upd
; naissances : tous les PER images, NSPAWN balles dans les emplacements morts (plus petit d'abord)
    ld hl, PCNT
    dec (hl)
    jp nz, spd
    ld a, (PER)
    ld (hl), a
    ld a, (NSPAWN)
    or a
    jp z, spd
    ld c, a
    ld a, (AIMREQ)
    or a
    jr z, noaim
    ld a, (AIMANG)
    ld (ANG), a
    xor a
    ld (AIMREQ), a
noaim:
    ld iy, (BACKP)
    ld hl, STATE + 3
    ld a, (NLIM)
    ld b, a
spl:
    ld a, (hl)
    inc a
    jr nz, spn
    push hl
    ld de, 0
    ld a, (BORD)
    or a
    jr z, nobord
    ld a, (ANG)
    add a, a
    ld l, a
    ld h, {BORD_A >> 8}
    ld d, (hl)
    inc l
    ld e, (hl)
nobord:
    pop hl
    dec hl
    dec hl
    dec hl
    ld (hl), 0x80
    inc hl
    ld a, (EX)
    add a, d
    ld (hl), a
    ld (iy+0), a
    inc hl
    ld (hl), 0x80
    inc hl
    ld a, (EY)
    add a, e
    ld (hl), a
    ld (iy+1), a
    inc hl
    push hl
    push bc
    ex de, hl
    ld a, (ANG)
    add a, a
    add a, a
    ld l, a
    ld a, (TABH)
    ld h, a
    ld bc, 4
    ldir
    pop bc
    pop hl
    dec hl
    ld a, (ASTEP)
    ld e, a
    ld a, (ANG)
    add a, e
    and 63
    ld (ANG), a
    dec c
    jr z, grp
spn:
    ld de, 8
    add hl, de
    ld de, 4
    add iy, de
    djnz spl
grp:
    ld a, (GSTEP)
    ld e, a
    ld a, (ANG)
    add a, e
    and 63
    ld (ANG), a
spd:
    ld hl, (STEP)
    inc hl
    ld (STEP), hl
    ld a, (BACKI)
    ld (READY), a
    ret
{MUSIC_SRC}
"""


def new_state():
    return dict(s=[[0, 0xFF00, 0, 0] for _ in range(NB)], ang=0, pcnt=1, hits=0)


def step(st, prm):
    """Jumeau d'une image : prm = dict(px, py, ex, ey, astep, nspawn, per, tabh, aim, aimang, gstep,
    enable). Rend les NB couples (x, y) de la table OAM."""
    oam = []
    for b in st['s']:
        if b[1] >> 8 == 0xFF:
            oam.append((0, 0xC0)); continue
        x, y = (b[0] + b[2]) & 0xFFFF, (b[1] + b[3]) & 0xFFFF
        if x >> 8 >= 160 or y >> 8 >= 152:
            b[1] |= 0xFF00; oam.append((0, 0xC0)); continue
        if abs(prm['px'] - (x >> 8)) < HR and abs(prm['py'] - (y >> 8)) < HR and prm['enable'] == 2:
            st['hits'] += 1; b[1] |= 0xFF00; oam.append((0, 0xC0)); continue
        b[0], b[1] = x, y
        oam.append((x >> 8, y >> 8))
    st['pcnt'] = (st['pcnt'] - 1) & 255
    if st['pcnt'] == 0:
        st['pcnt'] = prm['per']
        n = prm['nspawn']
        if n:
            if prm['aim']:
                st['ang'] = prm['aimang']
            tab = TABS[prm['tabh'] - (TAB_A >> 8)]
            for i, b in enumerate(st['s'][:prm['nlim']]):
                if b[1] >> 8 != 0xFF:
                    continue
                dx, dy = bord(st['ang']) if prm['bord'] else (0, 0); X, Y = (prm['ex'] + dx) & 255, (prm['ey'] + dy) & 255
                b[0], b[1] = 0x80 | (X << 8), 0x80 | (Y << 8)
                b[2], b[3] = tab[st['ang']]
                oam[i] = (X, Y)
                st['ang'] = (st['ang'] + prm['astep']) & 63
                n -= 1
                if n == 0:
                    break
            st['ang'] = (st['ang'] + prm['gstep']) & 63
    return oam


def main():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= TAB_A, len(code)
    image = bytearray(IMAGE_END)
    image[:len(code)] = code
    for k, t in enumerate(TABS):
        for a, (vx, vy) in enumerate(t):
            o = TAB_A + k * 256 + 4 * a
            image[o:o + 4] = vx.to_bytes(2, 'little') + vy.to_bytes(2, 'little')
    for a in range(64): image[BORD_A + 2 * a:BORD_A + 2 * a + 2] = bytes(v & 255 for v in bord(a))
    for k in range(NB):
        image[STATE_A + 8 * k + 3] = 0xFF
        for b in BUFS:
            image[b + 4 * k + 2:b + 4 * k + 4] = bytes([0, 0xC0])   # octets tuile / attribut : le TLCS
    body = ',\n'.join(','.join(str(v) for v in image[i:i + 24]) for i in range(0, len(image), 24))
    out = ['/* Genere par z80_balles.py - ne pas editer. */', f'#define NB {NB}', f'#define HR {HR}',
           f'#define Z80_IMAGE_LEN {len(image)}', f'#define Z_TAB 0x{0x7000 + TAB_A:04X}',
           f'#define Z_BUF0 0x{0x7000 + BUFS[0]:04X}', f'#define Z_BUF1 0x{0x7000 + BUFS[1]:04X}']
    out += [f'#define Z_{k} 0x{0x7000 + v:04X}' for k, v in V.items() if k not in ('WR', 'RD', 'TICK')]
    out.append(f'static const u8 __far Z80_IMAGE[{len(image)}] = {{\n{body}\n}};')
    p = HERE / 'src' / 'z80img.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='ascii')
    tmp.replace(p)
    print(f'Z80 : programme {len(code)} octets, image {len(image)}')


if __name__ == '__main__':
    main()
