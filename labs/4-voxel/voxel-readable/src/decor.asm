; decor.asm - trees, houses, sails standing on the land: found, projected, tested against the relief, put in the OAM.
; Parameters: 6980 sin, 6982 cos, 6984 camera height, 6986 horizon line, 6988 long list of the cells in sight, 698C long objects of the
; island, 6990 long next OAM entry, 6994 sprites left, 6995 tests of sight allowed, 6996 which object to test again, 6997 count,
; 6998 / 6999 camera's cell - 8, 69A4 long table 131072 / z, 69A8 long sheets of the sprites, 69AC long next palette, 69B4 long height map.
; 6900: one byte per object of the 8 x 8 cells around: which cell (88) | 1 in sight, 2 hidden, 0 unknown.
        $MAXIMUM
        module decor
        public _decor, _place, _screen
f_ramc section code large align=1,1
_decor: push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld (0x6997),0
        ld xix,(0x6988)
d_cel:  ld a,(xix+)
        cp a,0xff
        jrl z,d_fin
        ld c,a
        add c,(0x6998)
        and c,15
        srl 4,a
        add a,(0x6999)
        sll 4,a
        or a,c
        ld (0x699c),a
        ld l,a
        ld h,0
        sll 3,hl
        ld xiy,(0x698c)
        add iy,hl
        ld (0x699d),0
d_slot: cp (xiy+3),0xff
        jr z,d_cel
        incb 1,(0x6997)
        ld h,(xiy)
        ld l,0x80
        sub hl,(0x6500)
        ld d,(xiy+1)
        ld e,0x80
        sub de,(0x6502)
        ld wa,hl
        muls xwa,(0x6980)
        ld bc,de
        muls xbc,(0x6982)
        sub xwa,xbc
        sla 3,xwa
        ld wa,qwa               ; z, 1/8 texel
        cp wa,104
        jrl lt,d_suiv
        cp wa,368
        jrl gt,d_suiv
        ld (0x69a0),hl
        ld (0x69a2),de
        muls xhl,(0x6982)
        muls xde,(0x6980)
        add xhl,xde
        sla 3,xhl
        ld hl,qhl               ; x
        ld bc,hl
        add bc,wa
        ld de,wa
        add de,de
        cp bc,de
        jrl ugt,d_suiv
        ld (0x699e),wa
        add wa,wa
        extz xwa
        add xwa,(0x69a4)
        ld bc,(xwa)
        muls xhl,bc
        sla 6,xhl
        ld hl,qhl
        add hl,80
        ld de,hl
        add de,12
        cp de,184
        jrl nc,d_suiv
        ld a,(xiy+2)
        ld w,0
        ld de,(0x6984)
        sub de,wa
        muls xde,bc
        sla 7,xde
        ld de,qde
        add de,(0x6986)
        cp de,24
        jrl lt,d_suiv
        cp de,114
        jrl gt,d_suiv
        ld c,(0x699c)
        ld a,c
        and a,7
        add a,a
        ld b,c
        and b,0x70
        or a,b
        or a,(0x699d)
        ld w,0x69
        extz xwa
        ld xiz,xwa
        ld b,(xiz)
        ld a,b
        xor a,c
        and a,0x88
        jr nz,d_inco
        and b,3
        jr z,d_inco
        ld a,(0x6997)
        cp a,(0x6996)
        jr nz,d_etat
        cp (0x6995),0
        jr z,d_etat
        jr d_essai
d_inco: cp (0x6995),0
        jrl z,d_suiv
d_essai: calr d_test
d_etat: bit 0,(xiz)
        jr z,d_suiv
        ld bc,(0x699e)          ; which sheet: kind and distance
        ld a,(xiy+3)
        sll 2,a
        cp bc,176
        jr c,d_t1
        inc 1,a
        cp bc,272
        jr c,d_t1
        inc 1,a
d_t1:   ld w,32
        mul wa,w
        extz xwa
        add xwa,(0x69a8)
        ld xiz,xwa
d_spr:  cp (0x6994),0
        jr z,d_fin
        ld b,(xiz+3)
        add b,e
        cp b,105
        jr nc,d_sp2
        ld c,(xiz+2)
        add c,l
        ld wa,(xiz)
        push xix
        ld xix,(0x6990)
        ld (xix+),wa
        ld (xix+),bc
        ld (0x6990),xix
        ld xix,(0x69ac)
        ld a,(xiz+4)
        ld (xix+),a
        ld (0x69ac),xix
        pop xix
        decb 1,(0x6994)
d_sp2:  ld a,(xiz+5)
        add xiz,8
        cp a,0
        jr z,d_spr
d_suiv: incb 1,(0x699d)
        cp (0x699d),2
        jrl z,d_cel
        inc 4,xiy
        jrl d_slot
d_fin:  ld a,(0x6994)
        cp a,0
        jr z,d_f2
        ld b,a
        ld xix,(0x6990)
d_f1:   ldw (xix),0
        inc 4,xix
        djnz b,d_f1
d_f2:   pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; the point 69c0 / 69c2 seen from the camera: 69c6 depth, 69c8 side, 1/8 texel
_place: push xbc
        push xde
        push xhl
        ld hl,(0x69c0)
        sub hl,(0x6500)
        ld de,(0x69c2)
        sub de,(0x6502)
        ld wa,hl
        muls xwa,(0x6980)
        ld bc,de
        muls xbc,(0x6982)
        sub xwa,xbc
        sla 3,xwa
        ld wa,qwa
        ld (0x69c6),wa
        muls xhl,(0x6982)
        muls xde,(0x6980)
        add xhl,xde
        sla 3,xhl
        ld wa,qhl
        ld (0x69c8),wa
        pop xhl
        pop xde
        pop xbc
        ret
; the same point, height 69c4, on the screen: 69ca, 69cc ; HL = 0 when it is out of sight
_screen: push xbc
        push xde
        ld wa,(0x69c6)
        cp wa,64
        jr lt,s_non
        cp wa,1270
        jr gt,s_non
        ld hl,(0x69c8)
        ld bc,hl
        add bc,wa
        ld de,wa
        add de,de
        cp bc,de
        jr ugt,s_non
        add wa,wa
        extz xwa
        add xwa,(0x69a4)
        ld bc,(xwa)
        muls xhl,bc
        sla 6,xhl
        ld hl,qhl
        add hl,80
        ld (0x69ca),hl
        add hl,15
        cp hl,191
        jr nc,s_non
        ld de,(0x6984)
        sub de,(0x69c4)
        muls xde,bc
        sla 7,xde
        ld de,qde
        add de,(0x6986)
        ld (0x69cc),de
        add de,15
        cp de,141
        jr nc,s_non
        ld hl,1
        jr s_oui
s_non:  ld hl,0
s_oui:  pop xde
        pop xbc
        ret
; does the relief hide the object (xiy)? 14 points of the 16 between the camera and it
d_test: push xhl
        push xde
        push xix
        push xiy
        push xiz
        decb 1,(0x6995)
        ld a,(xiy+2)
        ld w,0
        inc 4,wa
        sub wa,(0x6984)
        ld (0x69b0),wa
        ld ix,(0x69a0)
        sra 4,ix
        ld iy,(0x69a2)
        sra 4,iy
        ld iz,(0x6984)
        sla 4,iz
        ld hl,(0x6500)
        ld de,(0x6502)
        ld xwa,(0x69b4)
        ld b,14
        ld c,1
d_pas:  add hl,ix
        add de,iy
        add iz,(0x69b0)
        ld w,d
        ld a,h
        ld a,(xwa)
        ld w,0
        sll 4,wa
        cp wa,iz
        jr gt,d_cache
        djnz b,d_pas
        jr d_vu
d_cache: ld c,2
d_vu:   ld a,(0x699c)
        and a,0x88
        or a,c
        pop xiz
        pop xiy
        pop xix
        pop xde
        pop xhl
        ld (xiz),a
        ret
        end
