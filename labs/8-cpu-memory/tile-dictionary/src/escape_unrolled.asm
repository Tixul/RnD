        $MAXIMUM
        module escape_unrolled
        public _decode_escape_unrolled, _decode_escape_unrolled_end
f_code section code large align=1,1
_decode_escape_unrolled:

        push xix
        push xiy
        ld bc,(0x540c)
        cp bc,0
        jrl z,unrolled_done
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

unrolled_loop:
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal0
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store0:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal1
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store1:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal2
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store2:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal3
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store3:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal4
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store4:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal5
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store5:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal6
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store6:
        ld (xix),wa
        inc 2,xix
        ld a,(xiy)
        inc 1,xiy
        cp a,255
        jrl z,unrolled_literal7
        extz wa
        sll 1,wa
        ld wa,(xhl+wa)
unrolled_store7:
        ld (xix),wa
        inc 2,xix
        sub bc,1
        jrl nz,unrolled_loop
unrolled_done:
        pop xiy
        pop xix
        ret
unrolled_literal0:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store0
unrolled_literal1:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store1
unrolled_literal2:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store2
unrolled_literal3:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store3
unrolled_literal4:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store4
unrolled_literal5:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store5
unrolled_literal6:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store6
unrolled_literal7:
        ld wa,(xiy)
        inc 2,xiy
        jrl unrolled_store7
_decode_escape_unrolled_end:
        end
