        $MAXIMUM
        module phase_geometry
        public _render_asm, _render_asm_end
        extern large _maps, _xpos, _ypos, _PHASE_ATLAS, _PHASE_LOOKUP, _SHAPE_OFFSETS
        extern large _atlas_source, _duplicate_mode, _composite_count, _fragment_count, _duplicate_count
f_code section code large align=1,1
_render_asm:
        push xix
        push xiy
        push xiz
        ld wa,(0x5400)
        cp wa,2
        jr ule,shape_ok
        ld wa,2
shape_ok:
        ldw (0x5620),wa
        extz xwa
        sll 8,xwa
        add xwa,xwa
        ld xde,_PHASE_LOOKUP
        add xde,xwa
        ldl (0x5624),xde
        ld wa,(0x5620)
        sll 1,wa
        ld xhl,_SHAPE_OFFSETS
        ld wa,(xhl+wa)
        extz xwa
        sll 4,xwa
        ld xde,_PHASE_ATLAS
        add xde,xwa
        ldl (_atlas_source),xde
        ld wa,(0x540a)
        ldw (_duplicate_mode),wa
        ldw (_composite_count),0
        ldw (_fragment_count),0
        ldw (_duplicate_count),0
        call 0x6300
        ld wa,(0x5402)
        ld bc,(0x5620)
        cp bc,0
        jr nz,limit_large
        cp wa,256
        jr ule,count_ok
        ld wa,256
        jr count_ok
limit_large:
        cp wa,64
        jr ule,count_ok
        ld wa,64
count_ok:
        cp wa,0
        jrl z,geometry_done
        ldw (0x5618),wa
        ld xix,_xpos
        ld xiy,_ypos
geometry_loop:
        ld a,(xix)
        extz wa
        ld de,wa
        ld a,(xiy)
        extz wa
        ld hl,wa
        srl 3,wa
        sll 4,wa
        ld bc,de
        srl 3,bc
        add wa,bc
        ldw (0x561e),wa
        and hl,7
        sll 3,hl
        and de,7
        or hl,de
        extz xhl
        sll 3,xhl
        ld xde,(0x5624)
        add xde,xhl
        ldl (0x5628),xde
        ld wa,(0x5620)
        cp wa,0
        jrl nz,geometry_four
        ld bc,(xde)
        ld iz,(0x561e)
        incw 1,(_fragment_count)
        sll 1,iz
        extz xiz
        ld xhl,_maps+512
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,point_occupied
        ld (xhl),bc
        jrl point_done
point_occupied:
        cp wa,226
        jr nc,point_slow
        ld xde,_maps
        add xde,xiz
        ld wa,(xde)
        cp wa,0
        jr nz,point_slow
        ld wa,(_duplicate_mode)
        cp wa,0
        jr z,point_second
        ld wa,(xhl)
        cp wa,bc
        jr nz,point_second
        incw 1,(_duplicate_count)
        jr point_done
point_second:
        ld (xde),bc
        jr point_done
point_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5c00
point_done:
        jrl geometry_next
geometry_four:
        ld xhl,(0x5628)
        ld bc,(xhl+0)
        cp bc,0
        jrl z,corner0_done
        ld iz,(0x561e)
        incw 1,(_fragment_count)
        sll 1,iz
        extz xiz
        ld xhl,_maps+512
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner0_occupied
        ld (xhl),bc
        jrl corner0_done
corner0_occupied:
        cp wa,226
        jr nc,corner0_slow
        ld xde,_maps
        add xde,xiz
        ld wa,(xde)
        cp wa,0
        jr nz,corner0_slow
        ld wa,(_duplicate_mode)
        cp wa,0
        jr z,corner0_second
        ld wa,(xhl)
        cp wa,bc
        jr nz,corner0_second
        incw 1,(_duplicate_count)
        jr corner0_done
corner0_second:
        ld (xde),bc
        jr corner0_done
corner0_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5c00
corner0_done:
        ld xhl,(0x5628)
        ld bc,(xhl+2)
        cp bc,0
        jrl z,corner1_done
        ld iz,(0x561e)
        add iz,1
        incw 1,(_fragment_count)
        sll 1,iz
        extz xiz
        ld xhl,_maps+512
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner1_occupied
        ld (xhl),bc
        jrl corner1_done
corner1_occupied:
        cp wa,226
        jr nc,corner1_slow
        ld xde,_maps
        add xde,xiz
        ld wa,(xde)
        cp wa,0
        jr nz,corner1_slow
        ld wa,(_duplicate_mode)
        cp wa,0
        jr z,corner1_second
        ld wa,(xhl)
        cp wa,bc
        jr nz,corner1_second
        incw 1,(_duplicate_count)
        jr corner1_done
corner1_second:
        ld (xde),bc
        jr corner1_done
corner1_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5c00
corner1_done:
        ld xhl,(0x5628)
        ld bc,(xhl+4)
        cp bc,0
        jrl z,corner2_done
        ld iz,(0x561e)
        add iz,16
        incw 1,(_fragment_count)
        sll 1,iz
        extz xiz
        ld xhl,_maps+512
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner2_occupied
        ld (xhl),bc
        jrl corner2_done
corner2_occupied:
        cp wa,226
        jr nc,corner2_slow
        ld xde,_maps
        add xde,xiz
        ld wa,(xde)
        cp wa,0
        jr nz,corner2_slow
        ld wa,(_duplicate_mode)
        cp wa,0
        jr z,corner2_second
        ld wa,(xhl)
        cp wa,bc
        jr nz,corner2_second
        incw 1,(_duplicate_count)
        jr corner2_done
corner2_second:
        ld (xde),bc
        jr corner2_done
corner2_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5c00
corner2_done:
        ld xhl,(0x5628)
        ld bc,(xhl+6)
        cp bc,0
        jrl z,corner3_done
        ld iz,(0x561e)
        add iz,17
        incw 1,(_fragment_count)
        sll 1,iz
        extz xiz
        ld xhl,_maps+512
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner3_occupied
        ld (xhl),bc
        jrl corner3_done
corner3_occupied:
        cp wa,226
        jr nc,corner3_slow
        ld xde,_maps
        add xde,xiz
        ld wa,(xde)
        cp wa,0
        jr nz,corner3_slow
        ld wa,(_duplicate_mode)
        cp wa,0
        jr z,corner3_second
        ld wa,(xhl)
        cp wa,bc
        jr nz,corner3_second
        incw 1,(_duplicate_count)
        jr corner3_done
corner3_second:
        ld (xde),bc
        jr corner3_done
corner3_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5c00
corner3_done:
geometry_next:
        inc 1,xix
        inc 1,xiy
        ld wa,(0x5618)
        sub wa,1
        ldw (0x5618),wa
        jrl nz,geometry_loop
geometry_done:
        pop xiz
        pop xiy
        pop xix
        ret
_render_asm_end:
        end
