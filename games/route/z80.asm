; z80.asm - ROUTE : le Z80 joue la musique (lecteur ultraleger, copie du labo z80-scroll-tables) PUIS
; calcule la table raster de l'image suivante (152 x (H, V)) dans SA RAM ; la DMA du TLCS-900
; la verse dans 0x8034/0x8035 a chaque HBlank.
; Memoire Z80 : programme 0x0000.. ; DEPTH 0x0440 (104 octets, n = 0 en bas) ; tables 0x0500 /
; 0x0700 ; anneau musique 0x0E00 ; variables 0x0F00..
RING equ 0x0e00
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
READY equ 0x0f09
SKIP equ 0x0f0a
BACK equ 0x0f0e
DONE equ 0x0f12
LATE equ 0x0f13
X0 equ 0x0f20
D0 equ 0x0f22
CURV equ 0x0f24
POS equ 0x0f26
SKYX equ 0x0f27
GO equ 0x0f28
DEPTH equ 0x0440
    org 0
    di
    ld sp, RING
    ld a, (TICK)
    ld e, a
    ld ix, 0
wait:
    inc ix
    ld a, (TICK)
    cp e
    jr z, wait
    ld e, a
    ld (IDLE), ix
    push de
    call music
    call fx
    pop de
    ld a, (TICK)
    cp e
    jr z, ontime
    ld hl, LATE
    inc (hl)
ontime:
    ld ix, 0
    jr wait

; ---- ultralight music: one frame of the baked PSG stream ----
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


; ---- table raster de l'image suivante, dans le tampon que la DMA ne lit PAS ----
; ciel (lignes 0..47) : H = SKYX, V = 0.
; route (lignes 48..151), du BAS vers le haut : H = octet haut de x (8.8) ; puis dx += courbe,
; x += dx >> 4 (dx a 4 bits de fraction de plus que x : ~1 px de resolution a l'horizon) (x0 et dx0 donnes par le TLCS = decalage du joueur, lineaire en profondeur) ;
; V = 104 (copie B) si (DEPTH[n] + POS) & 16, sinon 0 (copie A) : les bandes defilent.
fx:
    ld a, (GO)
    or a
    ret z
    ld a, (READY)
    xor 1
    ld (BACK), a
    add a, a
    add a, 0x05
    ld h, a
    ld l, 0
    ld a, (SKYX)
    ld c, a
    ld b, 48
sky:
    ld (hl), c
    inc hl
    ld (hl), 0
    inc hl
    djnz sky
    ld de, 207
    add hl, de
    exx
    ld hl, (CURV)
    ld b, h
    ld c, l
    ld hl, (D0)
    ex de, hl
    ld hl, (X0)
    exx
    ld de, DEPTH
    ld a, (POS)
    ld c, a
    ld b, 104
floor:
    ld a, (de)
    add a, c
    and 16
    jr z, fa
    ld a, 104
fa:
    ld (hl), a
    dec hl
    exx
    ld a, h
    ex de, hl
    add hl, bc
    ex de, hl
    push de
    sra d
    rr e
    sra d
    rr e
    sra d
    rr e
    sra d
    rr e
    add hl, de
    pop de
    exx
    ld (hl), a
    dec hl
    inc de
    djnz floor
    ld a, (BACK)
    ld (READY), a
    ld hl, DONE
    inc (hl)
    ret
