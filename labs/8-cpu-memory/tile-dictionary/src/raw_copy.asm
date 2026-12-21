        $MAXIMUM
        module raw_copy
        public _decode_raw_asm, _decode_fixed_asm, _decode_fixed_asm_end
f_code section code large align=1,1
; Explicit XIY/XIX operand form (95 11). Bare LDIRW is XHL/XDE (93 11).
; count is tiles, zero must bypass LDIRW (BC=0 would mean 65536 words).
_decode_raw_asm:
        push xix
        push xiy
        ld bc,(0x540c)
        cp bc,0
        jr z,copy_done
        sll 3,bc
        ld xiy,(0x5400)
        ld wa,(0x540a)
        extz xwa
        sll 4,xwa
        add xiy,xwa
        ld xix,0x5800
        ldirw (xix+),(xiy+)
copy_done:
        pop xiy
        pop xix
        ret

; Fixed-width tile dictionary: one 8-word block copy per decoded tile.
; Input archive/index widths have been prevalidated by the packer.
_decode_fixed_asm:
        push xix
        push xiy
        push xiz
        ld iz,(0x540c)
        cp iz,0
        jr z,fixed_done
        ld xix,0x5800
        ld xhl,(0x5400)
        add xhl,24
        ld wa,(0x5408)
        extz xwa
        sll 4,xwa
        ld xde,xhl
        add xde,xwa
        ld wa,(0x5406)
        cp wa,8
        jr z,fixed8_start
        ld wa,(0x540a)
        extz xwa
        sll 1,xwa
        add xde,xwa
fixed16_loop:
        ld wa,(xde)
        inc 2,xde
        extz xwa
        sll 4,xwa
        ld xiy,xhl
        add xiy,xwa
        ld bc,8
        ldirw (xix+),(xiy+)
        sub iz,1
        jr nz,fixed16_loop
        jr fixed_done
fixed8_start:
        ld wa,(0x540a)
        extz xwa
        add xde,xwa
fixed8_loop:
        ld a,(xde)
        inc 1,xde
        extz wa
        extz xwa
        sll 4,xwa
        ld xiy,xhl
        add xiy,xwa
        ld bc,8
        ldirw (xix+),(xiy+)
        sub iz,1
        jr nz,fixed8_loop
fixed_done:
        pop xiz
        pop xiy
        pop xix
        ret
_decode_fixed_asm_end:
        end
