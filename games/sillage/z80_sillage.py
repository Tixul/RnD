"""SILLAGE (repris tel quel de GALERIE v3, games/galerie/z80_galerie.py) - programme Z80 : MUSIQUE + TABLE DE DEFILEMENT PAR LIGNE de la galerie.

Le TLCS-900 garde le decoupage en zones / sous-intervalles (gal_zone de main.c) et ecrit, pour
chaque sous-intervalle, 10 octets dans la RAM du Z80 (un BLOC par tampon) ; le Z80 remplit la
table de defilement (4 octets par ligne : S1X, S1Y, S2X, S2Y) dans SA RAM, et le micro-DMA
canal 0 la lit directement la (0x7000 + adresse) pour 0x8032. Les couleurs par ligne (canal 1)
restent cote TLCS. Meme principe que games/abysse (fenetre par ligne) et Over Rev Z80.

Methode reprise de games/abysse (z80_abysse.py) : le TLCS decoupe, le Z80 fait une boucle courte ;
lecteur de musique = celui d'abysse (format du lecteur ultraleger, ..\\son.inc inchange :
anneau 0x0E00, WR 0x0F00, RD 0x0F01, TICK 0x0F02).

Carte memoire du Z80 (vue du TLCS-900 en 0x7000 + adresse) :
  0x0000..0x01FF  programme
  0x0200..0x02CF  SXT (defilement X par indice de bord, page alignee)
  0x0300..0x03CF  V8T (8 x rangee)
  0x0400 / 0x0660 / 0x08C0  TAMPONS 0, 1, 2 de defilement (152 lignes x 4 octets ; lignes
                  136..151 = bandeau, deja dans l'image chargee, jamais reecrites)
  0x0B20 / 0x0BC4 / 0x0C68  BLOCS de travail des tampons 0, 1, 2 (164 octets chacun) :
                  +0 reserve, +1 nombre de sous-intervalles, puis 10 octets par sous-intervalle :
                  sL (2), sR (2), eL - sL (2), eR - sR (2), y0, n  (bords 8.8 biaises de EB)
  0x0D0C..0x0DFF  pile
  0x0E00          anneau de musique (son.inc)
  0x0F00 WR  0x0F01 RD  0x0F02 TICK  0x0F03 UND  0x0F04 SKIP  0x0F05 LASTT  0x0F06 LATE
  0x0F07 JOBW (ecrit par le TLCS : travaux poses)  0x0F08 JOBR (ecrit par le Z80 : travaux finis)
  0x0F10..0x0F13 JOBQ (anneau de 4 : numero de tampon de chaque travail)
  0x0F16 IDLE (mot : tours de la boucle d'attente, pour mesurer la charge du Z80)

Protocole :
  TLCS (tunnel(b)) : remplit le bloc de b, puis JOBQ[JOBW & 3] = b, puis JOBW + 1 (EN DERNIER).
  Z80 : tant que JOBR != JOBW : travail JOBQ[JOBR & 3], puis JOBR + 1.
  VBlank du TLCS : lit JOBR EN PREMIER ; ne montre le tampon b que si JOBR a depasse le numero
  du travail de b (jseq[b]) ; sinon l'image compte comme ratee (missed).
  set_kind attend que le Z80 ait tout fini (JOBR == JOBW) : au plus 2 travaux en cours, jamais
  un bloc reecrit pendant que le Z80 le lit.
Ecrit src/z80img.h."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'common'))
from z80asm import assemble  # noqa: E402

PROG_END = 0x0200
SXT_A, V8T_A = 0x0200, 0x0300
BUFS = (0x0400, 0x0660, 0x08C0)
SLOTS = (0x0B20, 0x0BC4, 0x0C68)
SLOT_SZ = 0xA4
MAXSUB = (SLOT_SZ - 2) // 10           # 16
STACK_LO = SLOTS[2] + SLOT_SZ          # 0x0D0C
HUD, ROW_HUD, ROW_BLANK1 = 136, 26, 31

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

Z80_SRC = f"""
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
SKIP equ 0x0f04
LASTT equ 0x0f05
LATE equ 0x0f06
JOBW equ 0x0f07
JOBR equ 0x0f08
REM equ 0x0f09
NSUB equ 0x0f0a
SUBP equ 0x0f0c
JOBQ equ 0x0f10
BUFA equ 0x0f14
IDLE equ 0x0f16
SXTH equ {SXT_A >> 8}
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld (LASTT), a
main:
    ld a, (TICK)
    ld hl, LASTT
    cp (hl)
    call nz, frame_work
    ld a, (JOBW)
    ld hl, JOBR
    cp (hl)
    jr nz, job
    ld hl, (IDLE)
    inc hl
    ld (IDLE), hl
    jr main
job:
; ---- un travail : le tampon JOBQ[JOBR & 3]
    ld a, (hl)
    and 3
    add a, 0x10
    ld l, a
    ld h, 0x0f
    ld a, (hl)
    add a, a
    add a, a
    ld l, a
    ld h, 0
    ld de, JOBT
    add hl, de
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld c, (hl)
    inc hl
    ld b, (hl)
    ld (BUFA), bc
    ex de, hl
    inc hl
    ld a, (hl)
    inc hl
    or a
    jp z, jdone
    ld (NSUB), a
; ---- un sous-intervalle : pentes recopiees DANS la boucle, bords (moins une pente) dans les
; registres de rechange (BC' = bord droit, DE' = bord gauche), destination, rangee 4 - y0
sub_next:
    ld a, (hl)
    ld (psl + 1), a
    inc hl
    ld a, (hl)
    ld (psh + 1), a
    inc hl
    ld a, (hl)
    ld (prl + 1), a
    inc hl
    ld a, (hl)
    ld (prh + 1), a
    inc hl
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld c, (hl)
    inc hl
    ld b, (hl)
    inc hl
    push bc
    push de
    ld a, (hl)
    inc hl
    ld b, (hl)
    inc hl
    ld (SUBP), hl
    ld c, a
    ld l, a
    ld h, 0
    add hl, hl
    add hl, hl
    ld de, (BUFA)
    add hl, de
    ex de, hl
    ld a, b
    ld (REM), a
    ld a, 4
    sub c
    ld c, a
    exx
    pop de
    pop bc
    exx
    ld h, SXTH
; ---- par paquets de 8 lignes : le top d'image (TICK) est regarde entre deux paquets
chunk:
    ld a, (TICK)
    ld b, a
    ld a, (LASTT)
    cp b
    call nz, fw_keep
    ld a, (REM)
    cp 9
    jr c, clast
    sub 8
    ld (REM), a
    ld b, 8
    jr line
clast:
    ld b, a
    xor a
    ld (REM), a
; une ligne : 205 cycles Z80 (H = page SXT, L = indice, DE = destination, C = rangee)
line:
    exx
    ld a, c
prl:
    add a, 0
    ld c, a
    ld a, b
prh:
    adc a, 0
    ld b, a
    exx
    ld l, a
    ld a, (hl)
    ld (de), a
    inc de
    inc h
    ld a, (hl)
    add a, c
    ld (de), a
    inc de
    dec h
    exx
    ld a, e
psl:
    add a, 0
    ld e, a
    ld a, d
psh:
    adc a, 0
    ld d, a
    exx
    ld l, a
    ld a, (hl)
    ld (de), a
    inc de
    inc h
    ld a, (hl)
    add a, c
    ld (de), a
    inc de
    dec h
    dec c
    djnz line
    ld a, (REM)
    or a
    jr nz, chunk
    ld hl, NSUB
    dec (hl)
    ld hl, (SUBP)
    jp nz, sub_next
jdone:
    ld hl, JOBR
    inc (hl)
    jp main

fw_keep:
    push af
    push bc
    push de
    push hl
    call frame_work
    pop hl
    pop de
    pop bc
    pop af
    ret
frame_work:
    ld a, (TICK)
    ld hl, LASTT
    ld b, a
    sub (hl)
    ld (hl), b
    cp 1
    jr z, fw_ok
    ld hl, LATE
    inc (hl)
fw_ok:
    jp music
JOBT:
    dw {SLOTS[0]:#06x}, {BUFS[0]:#06x}, {SLOTS[1]:#06x}, {BUFS[1]:#06x}, {SLOTS[2]:#06x}, {BUFS[2]:#06x}
{MUSIC_SRC}
"""


def charge_convert():
    spec = importlib.util.spec_from_file_location('convert', HERE / 'convert.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def image():
    code, sym = assemble(Z80_SRC)
    assert len(code) <= PROG_END, (len(code), hex(PROG_END))
    cv = charge_convert()
    sxt, v8t = cv.edge_tables()
    assert len(sxt) <= 256 and len(v8t) <= 256
    img = bytearray(SLOTS[0])
    img[:len(code)] = code
    img[SXT_A:SXT_A + len(sxt)] = bytes(sxt)
    img[V8T_A:V8T_A + len(v8t)] = bytes(v8t)
    for base in BUFS:                                  # bandeau : lignes 136..151 constantes
        for i in range(HUD, 152):
            img[base + 4 * i:base + 4 * i + 4] = bytes([0, (8 * ROW_BLANK1 + 4 - i) & 255, 0,
                                                        (8 * ROW_HUD - HUD) & 255])
    assert BUFS[2] + 608 <= SLOTS[0] and STACK_LO <= 0x0DC0
    return bytes(img), code, sym


def main():
    img, code, sym = image()
    body = ',\n'.join(','.join(str(v) for v in img[i:i + 24]) for i in range(0, len(img), 24))
    out = ['/* Genere par z80_sillage.py - ne pas editer. Programme Z80 : musique + defilement par ligne. */',
           f'#define Z80_IMG_LEN {len(img)}',
           '#define Z_LATE 0x7F06', '#define Z_IDLE 0x7F16', '#define Z_JOBW 0x7F07', '#define Z_JOBR 0x7F08', '#define Z_JOBQ 0x7F10',
           f'#define Z_BUF0 {0x7000 + BUFS[0]:#06x}', f'#define Z_BUFSZ {BUFS[1] - BUFS[0]}',
           f'#define Z_SLOT0 {0x7000 + SLOTS[0]:#06x}', f'#define Z_SLOTSZ {SLOT_SZ}', f'#define Z_MAXSUB {MAXSUB}',
           f'static const u8 __far Z80_IMG[{len(img)}] = {{\n{body}\n}};']
    p = HERE / 'src' / 'z80img.h'
    tmp = p.with_suffix('.tmp')
    tmp.write_bytes(('\r\n'.join(out) + '\r\n').encode('ascii'))
    tmp.replace(p)
    print(f'Z80 : programme {len(code)} octets (max {PROG_END}), boucle par ligne {sym.get("line", 0):#06x}, '
          f'image {len(img)} octets')


if __name__ == '__main__':
    main()
