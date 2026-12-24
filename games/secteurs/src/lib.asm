; lib.asm - SECTEURS : the 32-bit helpers cc900 calls for long * long and long / long (in RAM, section f_ramc).
; in : xwa, xbc ; out : XHL (what cc900 reads after the call) ; every other register kept.
        $MAXIMUM
        module lib
        public C9H_mulls, C9H_divls
f_ramc section code large align=1,1
; ---- xwa = xwa * xbc (the low 32 bits: the same signed or not) = al bl + ((ah bl + al bh) << 16)
C9H_mulls:
        push xwa
        push xbc
        push xde
        push xix
        ld xde,xwa
        ld xhl,xbc
        ld wa,de
        mul xwa,hl
        ld xix,xwa
        ld xwa,xde
        srl 8,xwa
        srl 8,xwa
        mul xwa,hl
        ld bc,wa
        ld xwa,xhl
        srl 8,xwa
        srl 8,xwa
        mul xwa,de
        add wa,bc
        extz xwa
        sll 8,xwa
        sll 8,xwa
        add xwa,xix
        ld xhl,xwa
        pop xix
        pop xde
        pop xbc
        pop xwa
        ret
; ---- xwa = xwa / xbc, signed, towards zero. |xbc| < 65536 : two hardware divisions 32 / 16 ; else bit by bit
C9H_divls:
        push xwa
        push xbc
        push xde
        push xix
        ld xix,0
        cp xwa,0
        jr ge,dv1
        ld xhl,0
        sub xhl,xwa
        ld xwa,xhl
        ld xix,1
dv1:    cp xbc,0
        jr ge,dv2
        ld xhl,0
        sub xhl,xbc
        ld xbc,xhl
        ld xde,xix
        xor xde,1
        ld xix,xde
dv2:    ld xde,xbc
        srl 8,xde
        srl 8,xde
        cp de,0
        jr nz,dvl
; the divisor fits 16 bits : high word, then (remainder : low word)
        ld xhl,xwa
        srl 8,xwa
        srl 8,xwa
        div xwa,bc
        ld de,wa
        srl 8,xwa
        srl 8,xwa
        sll 8,xwa
        sll 8,xwa
        ld wa,hl
        div xwa,bc
        ld hl,wa
        ld xwa,0
        ld wa,de
        sll 8,xwa
        sll 8,xwa
        ld de,hl
        extz xde
        add xwa,xde
        jr dv9
; general : 32 steps of shift and subtract (xhl = remainder, xwa = quotient)
dvl:    ld xhl,0
        ld e,32
dv3:    sll 1,xwa
        rl 1,xhl
        cp xhl,xbc
        jr c,dv4
        sub xhl,xbc
        inc 1,xwa
dv4:    dec 1,e
        jr nz,dv3
dv9:    cp xix,0
        jr z,dv8
        ld xhl,0
        sub xhl,xwa
        ld xwa,xhl
dv8:    ld xhl,xwa
        pop xix
        pop xde
        pop xbc
        pop xwa
        ret
        end
