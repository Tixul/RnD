        $MAXIMUM
        module grid_selector
        public _choose_fast, _choose_fast_end
        extern large _shape, _count, _gx, _gy, _predicted, _histogram, _xs, _ys
        extern large _xpos, _ypos, _atlas_source, _ATLAS, _OFFSETS
f_code section code large align=1,1
_choose_fast:
        push xix
        push xiy
        push xiz
        ld wa,(0x5400)
        cp wa,2
        jr ule,sel_shape_ok
        ld wa,2
sel_shape_ok:
        ldw (_shape),wa
        ld bc,64
        cp wa,2
        jr z,sel_check_grid
        ld bc,224
        cp wa,0
        jr z,sel_cap_ok
        ld bc,176
sel_check_grid:
        ld wa,(0x5408)
        cp wa,0
        jr nz,sel_cap_ok
        ld bc,56
sel_cap_ok:
        ld wa,(0x5402)
        cp wa,bc
        jr ule,sel_count_ok
        ld wa,bc
sel_count_ok:
        ldw (_count),wa
        ld wa,(_shape)
        sll 1,wa
        ld xhl,_OFFSETS
        ld wa,(xhl+wa)
        extz xwa
        sll 4,xwa
        ld xde,_ATLAS
        add xde,xwa
        ldl (_atlas_source),xde
        ld wa,(_shape)
        cp wa,0
        jr nz,sel_hist
        ldw (_gx),0
        ldw (_gy),0
        ld wa,(_count)
        ldw (_predicted),wa
        jrl sel_done
sel_hist:
        ld xde,_histogram
        ld bc,80
        ld wa,0
sel_clear:
        ld (xde),wa
        inc 2,xde
        sub bc,1
        jr nz,sel_clear
        ld bc,(_count)
        cp bc,0
        jr z,sel_contributions
        ld xix,_xpos
        ld xiy,_ypos
sel_hist_loop:
        ld a,(xix)
        and a,7
        extz wa
        sll 1,wa
        ld iz,wa
        extz xiz
        ld a,(xiy)
        and a,7
        extz wa
        sll 1,wa
        ld hl,wa
        extz xhl
        ld xde,_xs
        add xde,xiz
        incw 1,(xde)
        ld xde,_ys
        add xde,xhl
        incw 1,(xde)
        sll 3,xhl
        add xhl,xiz
        ld xde,_histogram
        add xde,xhl
        incw 1,(xde)
        inc 1,xix
        inc 1,xiy
        sub bc,1
        jr nz,sel_hist_loop
sel_contributions:
        ld xix,_xs
        ld xiy,_ys
        ld bc,8
        ld wa,(_shape)
        cp wa,2
        jr nz,sel_small_contrib
        ld iz,(_count)
        sll 2,iz
sel_large_contrib:
        ld wa,(xix)
        sll 1,wa
        ld hl,0
        sub hl,wa
        ld (xix),hl
        ld wa,(xiy)
        sll 1,wa
        ld hl,iz
        sub hl,wa
        ld (xiy),hl
        inc 2,xix
        inc 2,xiy
        sub bc,1
        jr nz,sel_large_contrib
        jr sel_search
sel_small_contrib:
        ld iz,(_count)
sel_small_loop:
        ld wa,(xiy)
        add wa,iz
        ld (xiy),wa
        inc 2,xiy
        sub bc,1
        jr nz,sel_small_loop
sel_search:
        ld wa,(0x5408)
        cp wa,0
        jr nz,sel_all
        ld xix,_histogram
        ld xiy,_xs
        ld xiz,_ys
        ld wa,(_shape)
        cp wa,2
        jr z,sel_fixed_ready
        add xix,126
        add xiy,14
        add xiz,14
sel_fixed_ready:
        ld wa,(xix)
        add wa,(xiy)
        add wa,(xiz)
        ldw (_predicted),wa
        ldw (_gx),0
        ldw (_gy),0
        jrl sel_done
sel_all:
        ldw (0x561c),0
        ld wa,(0x5408)
        cp wa,2
        jr nz,sel_threshold_ready
        ld wa,(_count)
        ld hl,wa
        ld de,wa
        ld bc,(_shape)
        cp bc,2
        jr nz,sel_small_bound
        sll 8,wa
        sll 5,hl
        sub wa,hl
        add wa,de
        jr sel_store_bound
sel_small_bound:
        sll 6,wa
        sll 4,hl
        add wa,hl
        add wa,de
sel_store_bound:
        srl 6,wa
        ldw (0x561c),wa
sel_threshold_ready:
        ldw (_predicted),65535
        ldw (0x561a),0
        ld xix,_histogram
        ld xiz,_ys
sel_row:
        ld xiy,_xs
        ld bc,0
sel_column:
        ld wa,(xiz)
        add wa,(xiy)
        add wa,(xix)
        cp wa,(_predicted)
        jr nc,sel_next
        ldw (_predicted),wa
        ld wa,0
        ld hl,(_shape)
        cp hl,2
        jr z,sel_x_large
        ld wa,7
sel_x_large:
        sub wa,bc
        and wa,7
        ldw (_gx),wa
        ld wa,0
        cp hl,2
        jr z,sel_y_large
        ld wa,7
sel_y_large:
        sub wa,(0x561a)
        and wa,7
        ldw (_gy),wa
        ld wa,(_predicted)
        cp wa,(0x561c)
        jrl ule,sel_done
sel_next:
        inc 2,xix
        inc 2,xiy
        inc 1,bc
        cp bc,8
        jr nz,sel_column
        inc 2,xiz
        incw 1,(0x561a)
        ld wa,(0x561a)
        cp wa,8
        jr nz,sel_row
sel_done:
        pop xiz
        pop xiy
        pop xix
        ret
_choose_fast_end:
        end
