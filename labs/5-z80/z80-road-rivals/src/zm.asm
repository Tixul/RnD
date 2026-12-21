; zm.asm - ROUTE_RIVAUX. _zm_draw: the 16 tiles (256 bytes) of a 32x32 sprite ZOOMED (no rotation)
; from a 256x256 texture (1 byte per texel, 64 KiB aligned). From ../../3-rendering/sprite-rotation/rz.asm, cut down:
; v is constant along a row (W set once per row), so a pixel is 5 instructions instead of 7; rows
; above the first drawn row are written as zeros without sampling (the cost follows the size).
; POSITION-INDEPENDENT (jr/jrl/djnz only): C copies it to RAM and calls it there.
; Fixed RAM: 0x6000 U0, 0x6002 DU, 0x6004 V0, 0x6006 DV (words), 0x6008 first drawn row (word),
;            0x600C dest (long, 256 bytes), 0x6010 texture (long), 0x6014 rows left, 0x6016 row.
; Registers: XWA upper word = texture bank, W = v >> 8, A = u >> 8 then the texel; DE = u,
; HL = v, IX = DU, B = 4 packed pixels, C = groups left, XIY = dest.
        $MAXIMUM
        module zm
        public _zm_draw, _zm_end, _vcopy
f_code section code large align=1,1
_zm_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        ld xwa,(0x6010)
        ld ix,(0x6002)
        ld xiy,(0x600c)
        ld hl,(0x6004)
        ld bc,32
        ld (0x6014),bc
        ld bc,0
        ld (0x6016),bc
zm_row:
        ld de,(0x6000)
        ld bc,(0x6016)
        sub bc,(0x6008)
        jr c,zm_zero
        ld w,h
        ld c,4
zm_grp:
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld (xiy+1),b
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        ld (xiy+0),b
        add xiy,16
        dec 1,c                 ; 8-bit dec: sets Z
        jrl nz,zm_grp
        jr zm_next
zm_zero:
        ld c,4
        ld b,0
zm_z:
        ld (xiy+0),b
        ld (xiy+1),b
        add xiy,16
        dec 1,c
        jr nz,zm_z
zm_next:
        ld bc,(0x6006)
        add hl,bc
        ld bc,(0x6016)
        add bc,1
        ld (0x6016),bc
        ld bc,(0x6014)
        sub bc,1
        ld (0x6014),bc
        jr z,zm_done
        ld a,c
        and a,7
        jr z,zm_tilerow
        sub xiy,62
        jrl zm_row
zm_tilerow:
        sub xiy,14
        jrl zm_row
zm_done:
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_zm_end:

; _vcopy: (0x6020) long src, (0x6024) long dst, (0x6028) word count of WORDS (ldirw).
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
