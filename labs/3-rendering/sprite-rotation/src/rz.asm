; rz.asm - ROTATION_SPRITE. _rz_draw: the 16 tiles (256 bytes) of a 32x32 sprite, rotated and
; zoomed, by inverse mapping (see generate.py). POSITION-INDEPENDENT (jr/djnz only): C copies it
; to RAM 0x5800 and calls it there (code fetched from the cartridge is slow).
; Fixed RAM: 0x6000 U0, 0x6002 V0, 0x6004 dU/dx, 0x6006 dV/dx, 0x6008 dU/dy, 0x600A dV/dy (words),
;            0x600C dest (long, 256-byte buffer), 0x6010 texture (long, 64 KiB aligned),
;            0x6014 rows left, 0x6016 / 0x6018 u, v at the start of the row (scratch).
; Registers in the loop: XWA upper word = texture bank, W = v >> 8, A = u >> 8 then the texel;
; DE = u, HL = v, IX = dU/dx, IZ = dV/dx, B = 4 packed pixels, C = groups left, XIY = dest.
; Tile row word: odd byte = pixels 0..3 (bits 7-6 = pixel 0), even byte = pixels 4..7.
; _vcopy: (0x6020) long src, (0x6024) long dst, (0x6028) word count of WORDS (ldirw).
        $MAXIMUM
        module rz
        public _rz_draw, _rz_end, _vcopy
f_code section code large align=1,1
_rz_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xwa,(0x6010)
        ld ix,(0x6004)
        ld iz,(0x6006)
        ld xiy,(0x600c)
        ld de,(0x6000)
        ld hl,(0x6002)
        ld (0x6016),de
        ld (0x6018),hl
        ld bc,32
        ld (0x6014),bc
rz_row:
        ld c,4
rz_grp:
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld (xiy+1),b
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld w,h
        ld a,d
        ld a,(xwa)
        sll 2,b
        or b,a
        add de,ix
        add hl,iz
        ld (xiy+0),b
        add xiy,16
        dec 1,c                 ; 8-bit dec: sets Z
        jrl nz,rz_grp
        ld de,(0x6016)
        ld hl,(0x6018)
        ld bc,(0x6008)
        add de,bc
        ld bc,(0x600a)
        add hl,bc
        ld (0x6016),de
        ld (0x6018),hl
        ld bc,(0x6014)
        sub bc,1
        ld (0x6014),bc
        jr z,rz_done
        ld a,c
        and a,7
        jr z,rz_tilerow
        sub xiy,62
        jrl rz_row
rz_tilerow:
        sub xiy,14
        jrl rz_row
rz_done:
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_rz_end:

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
