; Z80: music only (ultralight player of z80_ultraleger), copied from video_tuiles.
RING equ 0x0e00
STACK_TOP equ 0x0a00
SAVESP equ 0x0f30
WR equ 0x0f00
RD equ 0x0f01
TICK equ 0x0f02
UND equ 0x0f03
IDLE equ 0x0f04
READY equ 0x0f09
SKIP equ 0x0f0a
BACK equ 0x0f0d
DONE equ 0x0f0e
LATE equ 0x0f0f
RUN equ 0x0f13
PARAMS equ 0x0f20
PHH equ 0x0f20
PHV equ 0x0f21
WH equ 0x0f28
WV equ 0x0f29
    org 0
    di
    ld sp, STACK_TOP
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

; ---- no effect here: the Z80 only plays the music ----
fx:
    ret
