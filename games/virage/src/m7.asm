; m7.asm - mode7-lod (from mode7-floor, + a level of detail per row). _m7_draw: the 160 floor tiles (2560 bytes) in 2x2-pixel blocks, 32 sample
; rows x 80 samples (see generate.py). POSITION-INDEPENDENT (jr/jrl/djnz only): C copies it to
; RAM 0x5800 and calls it there.
; Fixed RAM: 0x6000 CU, 0x6002 CV (words, 8.8 camera), 0x6004 dest (long, 2560-byte buffer),
;            0x6008 texture (long, 64 KiB bank), 0x600C row-table pointer (long, 256 bytes per
;            angle: 32 x (U0, V0, DU, DV)), 0x6010 rows left (word), 0x6012 row start (long),
;            0x601C LOD threshold T (word; 0x6012..0x6015 is the row-start long): a row is drawn in 4x2 blocks while rows left > T,
;            0x6018 LOD texture (long, 64 KiB bank, texels stored c * 0x55 = 4 pixels).
; LOD row: DU, DV doubled, 2 samples per tile row (each sample = one byte = 4 pixels).
; Loop registers: XWA upper word = texture bank, W = v >> 8, A = u >> 8 / texel; DE = u, HL = v,
; IX = DU, IZ = DV, B = 2 samples (4 pixels, texels are pre-doubled c * 5), C = groups left,
; XIY = dest. A group = 4 samples = 8 pixels = one tile row, written on 2 lines (+0 and +2).
; _vcopy: (0x6020) long src, (0x6024) long dst, (0x6028) word count of WORDS (ldirw).
        $MAXIMUM
        module m7
        public _m7_draw, _m7_end, _vcopy
f_code section code large align=1,1
_m7_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xwa,(0x6008)
        ld xiy,(0x6004)
        ld (0x6012),xiy
        ld bc,32
        ld (0x6010),bc
m7_row:
        ld xwa,(0x6008)
        ld xiz,(0x600c)
        ld de,(xiz+0)
        ld bc,(0x6000)
        add de,bc
        ld hl,(xiz+2)
        ld bc,(0x6002)
        add hl,bc
        ld ix,(xiz+4)
        ld bc,(xiz+6)
        add xiz,8
        ld (0x600c),xiz
        ld iz,bc
        ld bc,(0x6010)
        sub bc,(0x601c)
        jr ugt,m7_lod
        ld c,20
m7_grp:
        ld w,h
        ld a,d
        ld b,(xwa)
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 4,b
        or b,a
        add de,ix
        add hl,iz
        ld (xiy+1),b
        ld (xiy+3),b
        ld w,h
        ld a,d
        ld b,(xwa)
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 4,b
        or b,a
        add de,ix
        add hl,iz
        ld (xiy+0),b
        ld (xiy+2),b
        add xiy,16
        dec 1,c                 ; 8-bit dec: sets Z
        jrl nz,m7_grp
        jr m7_next
m7_lod:
        ld xwa,(0x6018)
        add ix,ix
        add iz,iz
        ld c,20
m7_lgrp:
        ld w,h
        ld a,d
        ld b,(xwa)
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        add de,ix
        add hl,iz
        ld (xiy+1),b
        ld (xiy+3),b
        ld (xiy+0),a
        ld (xiy+2),a
        add xiy,16
        dec 1,c
        jr nz,m7_lgrp
m7_next:
; next sample row: +4 bytes inside the tile row, or the next tile row (+320) every 4 rows
        ld bc,(0x6010)
        sub bc,1
        ld (0x6010),bc
        jr z,m7_done
        ld xiy,(0x6012)
        ld a,c
        and a,3
        jr z,m7_trow
        add xiy,4
        ld (0x6012),xiy
        jrl m7_row
m7_trow:
        add xiy,308
        ld (0x6012),xiy
        jrl m7_row
m7_done:
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_m7_end:

_vcopy:
        push xbc
        push xix
        push xiy
        ld xiy,(0x6020)
        ld xix,(0x6024)
        ld bc,(0x6028)
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
