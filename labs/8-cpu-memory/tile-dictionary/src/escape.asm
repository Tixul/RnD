        $MAXIMUM
        module row_escape
        public _decode_escape_asm
f_code section code large align=1,1
; NRE1 byte dictionary with escaped literal words. Parameters as in main.c.
; count in tiles, output 0x5800. Prevalidated archives, no bit operations per row.
_decode_escape_asm:
        push xix
        push xiy
        ld bc,(0x540c)
        cp bc,0
        jr z,escape_done
        sll 3,bc
        ld xhl,(0x5400)
        add xhl,24
        ld wa,(0x5408)
        extz xwa
        sll 1,xwa
        ld xde,xhl
        add xde,xwa
        ld wa,(xhl-16)
        add wa,1
        extz xwa
        sll 1,xwa
        ld xiy,xde
        add xiy,xwa
        ld wa,(0x540a)
        sll 1,wa
        ld wa,(xde+wa)
        extz xwa
        add xiy,xwa
        ld xix,0x5800
escape_loop:
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jr z,escape_literal
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
escape_store:
        ld (xix),wa
        inc 2,xix
        sub bc,1
        jr nz,escape_loop
escape_done:
        pop xiy
        pop xix
        ret
escape_literal:
        ld wa,(xiy)
        inc 2,xiy
        jr escape_store
        end
