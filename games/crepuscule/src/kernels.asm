; Genere par convert.py (noyaux du labo labs/7-sprites/bullet-plane) - ne pas editer.
        $MAXIMUM
        module bp_kernels
        public _k_merge, _k_merge_end, _k_frame, _k_frame_end, _k_upload, _k_upload_end
        extern large _cellmap, _patterns, _bul, _lut, _frag
        extern large _comp_count, _drops, _loopn, _paused
        extern large _free_list, _freep
f_code section code large align=1,1
_k_merge:
        push xix
        ld wa,(xhl)
        cp wa,114
        jrl nc,mg_exist
        ld de,(_comp_count)
        cp de,64
        jrl nc,mg_over
        incw 1,(_comp_count)
        sub wa,1
        extz xwa
        sll 1,xwa
        ld xix,xwa
        sll 2,xwa
        add xix,xwa
        add xix,_frag
        ld wa,de
        add wa,114
        ld (xhl),wa
        ld wa,de
        extz xwa
        sll 4,xwa
        ld xhl,_patterns
        add xhl,xwa
        ld wa,0
        ld (xhl+0),wa
        ld (xhl+2),wa
        ld (xhl+4),wa
        ld (xhl+6),wa
        ld (xhl+8),wa
        ld (xhl+10),wa
        ld (xhl+12),wa
        ld (xhl+14),wa
        ld wa,(xix)
        extz xwa
        ld xde,xhl
        add xde,xwa
        ld wa,(xix+2)
        ld (xde+0),wa
        ld wa,(xix+4)
        ld (xde+2),wa
        ld wa,(xix+6)
        ld (xde+4),wa
        ld wa,(xix+8)
        ld (xde+6),wa
        jrl mg_add
mg_exist:
        sub wa,114
        extz xwa
        sll 4,xwa
        ld xhl,_patterns
        add xhl,xwa
mg_add:
        ld wa,bc
        sub wa,1
        extz xwa
        sll 1,xwa
        ld xix,xwa
        sll 2,xwa
        add xix,xwa
        add xix,_frag
        ld wa,(xix)
        extz xwa
        add xhl,xwa
        ld wa,(xix+2)
        or (xhl+0),wa
        ld wa,(xix+4)
        or (xhl+2),wa
        ld wa,(xix+6)
        or (xhl+4),wa
        ld wa,(xix+8)
        or (xhl+6),wa
        jrl mg_done
mg_over:
        incw 1,(_drops)
mg_done:
        pop xix
        ret
_k_merge_end:
_k_frame:
        push xix
        push xiy
        push xiz
        ld wa,1
        ld (_loopn),wa
        ld xde,_cellmap+64
        ld b,18
        ld wa,0
fr_clear:
        ld (xde+0),wa
        ld (xde+2),wa
        ld (xde+4),wa
        ld (xde+6),wa
        ld (xde+8),wa
        ld (xde+10),wa
        ld (xde+12),wa
        ld (xde+14),wa
        ld (xde+16),wa
        ld (xde+18),wa
        ld (xde+20),wa
        ld (xde+22),wa
        ld (xde+24),wa
        ld (xde+26),wa
        ld (xde+28),wa
        ld (xde+30),wa
        ld (xde+32),wa
        ld (xde+34),wa
        ld (xde+36),wa
        ld (xde+38),wa
        add xde,64
        dec 1,b
        jrl nz,fr_clear
        ld wa,0
        ld (_comp_count),wa
        ld xhl,_free_list
        ld (_freep),xhl
        ld xix,_bul
        ld iz,64
        cpb (_paused),0
        jrl nz,st_loop
mv_loop:
        ld wa,(xix+128)
        cp w,0
        jrl z,mv_dead
        add wa,(xix+384)
        cp w,8
        jrl c,mv_kill
        cp w,149
        jrl nc,mv_kill
        ld bc,(xix)
        add bc,(xix+256)
        cp b,157
        jrl nc,mv_kill
        ld (xix+128),wa
        ld (xix),bc
        ld e,w
        and e,0xf8
        ld d,0
        sll 3,de
        ld a,b
        and a,0xf8
        srl 2,a
        or e,a
        extz xde
        ld xiy,_cellmap
        add xiy,xde
        ld l,w
        and l,7
        sll 3,l
        ld a,b
        and a,7
        or l,a
        ld h,0
        extz xhl
        sll 3,xhl
        ld xde,_lut
        add xhl,xde
        ld bc,(xhl)
        bit 7,b
        jrl nz,mv_multi
        ld wa,(xiy)
        cp wa,0
        jrl nz,mv_one
        ld (xiy),bc
        jrl mv_next
mv_one:
        ld xhl,xiy
        call 22528
        jrl mv_next
mv_multi:
        res 7,b
        cp bc,0
        jrl z,mv_c0
        ld wa,(xiy+0)
        cp wa,0
        jrl nz,mv_s0
        ld (xiy+0),bc
        jrl mv_c0
mv_s0:
        push xhl
        ld xhl,xiy
        call 22528
        pop xhl
mv_c0:
        ld bc,(xhl+2)
        cp bc,0
        jrl z,mv_c1
        ld wa,(xiy+2)
        cp wa,0
        jrl nz,mv_s1
        ld (xiy+2),bc
        jrl mv_c1
mv_s1:
        push xhl
        ld xhl,xiy
        add xhl,2
        call 22528
        pop xhl
mv_c1:
        ld bc,(xhl+4)
        cp bc,0
        jrl z,mv_c2
        ld wa,(xiy+64)
        cp wa,0
        jrl nz,mv_s2
        ld (xiy+64),bc
        jrl mv_c2
mv_s2:
        push xhl
        ld xhl,xiy
        add xhl,64
        call 22528
        pop xhl
mv_c2:
        ld bc,(xhl+6)
        cp bc,0
        jrl z,mv_c3
        ld wa,(xiy+66)
        cp wa,0
        jrl nz,mv_s3
        ld (xiy+66),bc
        jrl mv_c3
mv_s3:
        push xhl
        ld xhl,xiy
        add xhl,66
        call 22528
        pop xhl
mv_c3:
        jrl mv_next
mv_kill:
        ld wa,0
        ld (xix+128),wa
mv_dead:
        ld xhl,(_freep)
        ld (xhl),ix
        add xhl,2
        ld (_freep),xhl
mv_next:
        add xix,2
        sub iz,1
        jrl nz,mv_loop
        jrl fr_end
st_loop:
        ld wa,(xix+128)
        cp w,0
        jrl z,st_dead
        ld bc,(xix)
        ld e,w
        and e,0xf8
        ld d,0
        sll 3,de
        ld a,b
        and a,0xf8
        srl 2,a
        or e,a
        extz xde
        ld xiy,_cellmap
        add xiy,xde
        ld l,w
        and l,7
        sll 3,l
        ld a,b
        and a,7
        or l,a
        ld h,0
        extz xhl
        sll 3,xhl
        ld xde,_lut
        add xhl,xde
        ld bc,(xhl)
        bit 7,b
        jrl nz,st_multi
        ld wa,(xiy)
        cp wa,0
        jrl nz,st_one
        ld (xiy),bc
        jrl st_next
st_one:
        ld xhl,xiy
        call 22528
        jrl st_next
st_multi:
        res 7,b
        cp bc,0
        jrl z,st_c0
        ld wa,(xiy+0)
        cp wa,0
        jrl nz,st_s0
        ld (xiy+0),bc
        jrl st_c0
st_s0:
        push xhl
        ld xhl,xiy
        call 22528
        pop xhl
st_c0:
        ld bc,(xhl+2)
        cp bc,0
        jrl z,st_c1
        ld wa,(xiy+2)
        cp wa,0
        jrl nz,st_s1
        ld (xiy+2),bc
        jrl st_c1
st_s1:
        push xhl
        ld xhl,xiy
        add xhl,2
        call 22528
        pop xhl
st_c1:
        ld bc,(xhl+4)
        cp bc,0
        jrl z,st_c2
        ld wa,(xiy+64)
        cp wa,0
        jrl nz,st_s2
        ld (xiy+64),bc
        jrl st_c2
st_s2:
        push xhl
        ld xhl,xiy
        add xhl,64
        call 22528
        pop xhl
st_c2:
        ld bc,(xhl+6)
        cp bc,0
        jrl z,st_c3
        ld wa,(xiy+66)
        cp wa,0
        jrl nz,st_s3
        ld (xiy+66),bc
        jrl st_c3
st_s3:
        push xhl
        ld xhl,xiy
        add xhl,66
        call 22528
        pop xhl
st_c3:
        jrl st_next
st_dead:
        ld xhl,(_freep)
        ld (xhl),ix
        add xhl,2
        ld (_freep),xhl
st_next:
        add xix,2
        sub iz,1
        jrl nz,st_loop
fr_end:
        ld wa,0
        ld (_loopn),wa
        pop xiz
        pop xiy
        pop xix
        ret
_k_frame_end:
_k_upload:
        push xix
        push xiy
        push xiz
        ld bc,(_comp_count)
        cp bc,0
        jr z,up_map
        sll 3,bc
        ld xiy,_patterns
        ld xix,42784
        ldirw (xix+),(xiy+)
up_map:
        ld xiy,_cellmap+64
        ld xix,36928
        ld iz,18
up_row:
        ld bc,20
        ldirw (xix+),(xiy+)
        add xix,24
        add xiy,24
        sub iz,1
        jr nz,up_row
        pop xiz
        pop xiy
        pop xix
        ret
_k_upload_end:
        end
