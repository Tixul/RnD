        $MAXIMUM
        module grid_kernels
        public _fragment, _fragment_end, _clear, _clear_end, _upload, _upload_end
        public _geometry, _geometry_end, _move_objects, _move_objects_end
        public _move_oam, _move_oam_end, _upload_oam, _upload_oam_end
        extern large _maps, _patterns, _last_fragment, _atlas_source, _LOOKUP, _POINT_BITS
        extern large _composites, _fragments, _duplicates, _errors, _shape, _count, _gx, _gy
        extern large _xpos, _ypos, _vx, _vy
f_code section code large align=1,1
_fragment:
        push xix
        push xiy
        push xiz
        ld iz,(0x5610)
        extz xiz
        sll 1,xiz
        ld bc,(0x5612)
        ld xhl,_maps
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jrl z,frag_first
        ldw (0x5614),wa
        cp wa,226
        jrl nc,frag_existing
        cp wa,bc
        jrl z,frag_duplicate
        ld iz,(_composites)
        cp iz,112
        jrl nc,frag_overflow
        incw 1,(_composites)
        ld wa,iz
        add wa,226
        ld (xhl),wa
        extz xiz
        sll 4,xiz
        ld xhl,_patterns
        add xhl,xiz
        ld iz,(0x5610)
        extz xiz
        sll 1,xiz
        ld xix,_last_fragment
        add xix,xiz
        ld (xix),bc
        ld wa,(_shape)
        cp wa,0
        jr nz,frag_new_dense
        ld wa,(0x540e)
        cp wa,0
        jrl nz,frag_point_new
frag_new_dense:
        ld wa,(0x5614)
        sub wa,1
        extz xwa
        sll 4,xwa
        ld xde,(_atlas_source)
        add xde,xwa
        ld wa,bc
        sub wa,1
        extz xwa
        sll 4,xwa
        ld xiy,(_atlas_source)
        add xiy,xwa
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        inc 2,xde
        inc 2,xiy
        inc 2,xhl
        ld wa,(xde)
        or wa,(xiy)
        ld (xhl),wa
        jrl frag_done
frag_existing:
        ld xde,_last_fragment
        add xde,xiz
        cp bc,(xde)
        jrl z,frag_duplicate
        ld (xde),bc
        ld wa,(0x5614)
        sub wa,226
        extz xwa
        sll 4,xwa
        ld xhl,_patterns
        add xhl,xwa
        ld wa,(_shape)
        cp wa,0
        jr nz,frag_existing_dense
        ld wa,(0x540e)
        cp wa,0
        jrl nz,frag_point_existing
frag_existing_dense:
        ld wa,bc
        sub wa,1
        extz xwa
        sll 4,xwa
        ld xde,(_atlas_source)
        add xde,xwa
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        inc 2,xde
        inc 2,xhl
        ld wa,(xde)
        or wa,(xhl)
        ld (xhl),wa
        jrl frag_done
frag_first:
        ld (xhl),bc
        jrl frag_done
frag_duplicate:
        incw 1,(_duplicates)
        jrl frag_done
frag_overflow:
        incw 1,(_errors)
        jrl frag_done
frag_point_new:
        ld xiz,xhl
        ld wa,0
        ld (xhl+0),wa
        ld (xhl+2),wa
        ld (xhl+4),wa
        ld (xhl+6),wa
        ld (xhl+8),wa
        ld (xhl+10),wa
        ld (xhl+12),wa
        ld (xhl+14),wa
        ld wa,(0x5614)
        sub wa,1
        ld de,wa
        and de,7
        sll 1,de
        ld xhl,_POINT_BITS
        ld de,(xhl+de)
        and wa,56
        srl 2,wa
        extz xwa
        ld xhl,xiz
        add xhl,xwa
        or de,(xhl)
        ld (xhl),de
        jr frag_point_one
frag_point_existing:
        ld xiz,xhl
frag_point_one:
        ld wa,bc
        sub wa,1
        ld de,wa
        and de,7
        sll 1,de
        ld xhl,_POINT_BITS
        ld de,(xhl+de)
        and wa,56
        srl 2,wa
        extz xwa
        ld xhl,xiz
        add xhl,xwa
        or de,(xhl)
        ld (xhl),de
        jrl frag_done
frag_done:
        pop xiz
        pop xiy
        pop xix
        ret
_fragment_end:
_clear:
        ld xde,_maps
        ld bc,289
        ld wa,0
clear_loop:
        ld (xde),wa
        inc 2,xde
        sub bc,1
        jr nz,clear_loop
        ret
_clear_end:
_upload:
        push xix
        push xiy
        push xiz
        ld bc,(_composites)
        cp bc,0
        jr z,upload_maps
        sll 3,bc
        ld xiy,_patterns
        ld xix,0xAE20
        ldirw (xix+),(xiy+)
upload_maps:
        ld xiy,_maps
        ld xix,0x9000
        ld iz,17
upload_rows:
        ld bc,17
        ldirw (xix+),(xiy+)
        add xix,30
        sub iz,1
        jr nz,upload_rows
        pop xiz
        pop xiy
        pop xix
        ret
_upload_end:
_geometry:
        push xix
        push xiy
        push xiz
        ldw (_composites),0
        ldw (_fragments),0
        ldw (_duplicates),0
        call 0x6300
        ld wa,(_shape)
        extz xwa
        sll 8,xwa
        add xwa,xwa
        ld xde,_LOOKUP
        add xde,xwa
        ldl (0x5624),xde
        ld wa,(_count)
        cp wa,0
        jrl z,geom_done
        ldw (0x5618),wa
        ld xix,_xpos
        ld xiy,_ypos
geom_loop:
        ld a,(xix)
        extz wa
        add wa,(_gx)
        ld de,wa
        ld a,(xiy)
        extz wa
        add wa,(_gy)
        ld hl,wa
        srl 3,wa
        ld bc,wa
        sll 4,wa
        add wa,bc
        ld bc,de
        srl 3,bc
        add wa,bc
        ldw (0x561e),wa
        and hl,7
        sll 3,hl
        and de,7
        or hl,de
        ld wa,(_shape)
        cp wa,0
        jrl nz,geom_pointer
        ld bc,hl
        inc 1,bc
        ld iz,(0x561e)
        incw 1,(_fragments)
        extz xiz
        sll 1,xiz
        ld xhl,_maps
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,point_slow
        ld (xhl),bc
        jr point_done
point_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5C00
point_done:
        jrl geom_next
geom_pointer:
        extz xhl
        sll 3,xhl
        ld xde,(0x5624)
        add xde,xhl
        ldl (0x5628),xde
geom_four:
        ld xhl,(0x5628)
        ld bc,(xhl+0)
        cp bc,0
        jr z,corner0_done
        ld iz,(0x561e)
        incw 1,(_fragments)
        extz xiz
        sll 1,xiz
        ld xhl,_maps
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner0_slow
        ld (xhl),bc
        jr corner0_done
corner0_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5C00
corner0_done:
        ld xhl,(0x5628)
        ld bc,(xhl+2)
        cp bc,0
        jr z,corner1_done
        ld iz,(0x561e)
        add iz,1
        incw 1,(_fragments)
        extz xiz
        sll 1,xiz
        ld xhl,_maps
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner1_slow
        ld (xhl),bc
        jr corner1_done
corner1_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5C00
corner1_done:
        ld xhl,(0x5628)
        ld bc,(xhl+4)
        cp bc,0
        jr z,corner2_done
        ld iz,(0x561e)
        add iz,17
        incw 1,(_fragments)
        extz xiz
        sll 1,xiz
        ld xhl,_maps
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner2_slow
        ld (xhl),bc
        jr corner2_done
corner2_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5C00
corner2_done:
        ld xhl,(0x5628)
        ld bc,(xhl+6)
        cp bc,0
        jr z,corner3_done
        ld iz,(0x561e)
        add iz,18
        incw 1,(_fragments)
        extz xiz
        sll 1,xiz
        ld xhl,_maps
        add xhl,xiz
        ld wa,(xhl)
        cp wa,0
        jr nz,corner3_slow
        ld (xhl),bc
        jr corner3_done
corner3_slow:
        srl 1,iz
        ldw (0x5610),iz
        ldw (0x5612),bc
        call 0x5C00
corner3_done:
geom_next:
        inc 1,xix
        inc 1,xiy
        ld wa,(0x5618)
        sub wa,1
        ldw (0x5618),wa
        jrl nz,geom_loop
geom_done:
        pop xiz
        pop xiy
        pop xix
        ret
_geometry_end:
_move_objects:
        push xix
        push xiy
        push xiz
        ld wa,(0x5400)
        ld d,127
        ld bc,256
        cp wa,0
        jr z,motion_limit_done
        ld d,126
        ld bc,64
        cp wa,1
        jr z,motion_limit_done
        ld d,120
motion_limit_done:
        ld wa,(_count)
motion_count_done:
        cp wa,0
        jrl z,motion_done
        ld bc,wa
        ld xix,_xpos
        ld xiy,_ypos
        ld xiz,_vx
motion_loop:
        ld a,(xix)
        add a,(xiz+0)
        cp a,d
        jr ule,motion_x_store
        ld a,(xiz+0)
        cp a,1
        jr z,motion_x_upper
        ld a,0
        ldb (xiz+0),1
        jr motion_x_store
motion_x_upper:
        ld a,d
        ldb (xiz+0),255
motion_x_store:
        ld (xix),a
        ld a,(xiy)
        add a,(xiz+256)
        cp a,d
        jr ule,motion_y_store
        ld a,(xiz+256)
        cp a,1
        jr z,motion_y_upper
        ld a,0
        ldb (xiz+256),1
        jr motion_y_store
motion_y_upper:
        ld a,d
        ldb (xiz+256),255
motion_y_store:
        ld (xiy),a
        inc 1,xix
        inc 1,xiy
        inc 1,xiz
        sub bc,1
        jrl nz,motion_loop
motion_done:
        pop xiz
        pop xiy
        pop xix
        ret
_move_objects_end:
_move_oam:
        push xix
        push xiy
        ld xix,0x5200
        ld xiy,0x5280
        ld bc,64
oam_loop:
        ld a,(xix+0)
        add a,(xiy+0)
        cp a,16
        jr c,oam_x_low
        cp a,136
        jr ule,oam_x_store
        ld a,136
        ldb (xiy+0),255
        jr oam_x_store
oam_x_low:
        ld a,16
        ldb (xiy+0),1
oam_x_store:
        ld (xix+0),a
        ld a,(xix+1)
        add a,(xiy+1)
        cp a,12
        jr c,oam_y_low
        cp a,132
        jr ule,oam_y_store
        ld a,132
        ldb (xiy+1),255
        jr oam_y_store
oam_y_low:
        ld a,12
        ldb (xiy+1),1
oam_y_store:
        ld (xix+1),a
        inc 2,xix
        inc 2,xiy
        sub bc,1
        jr nz,oam_loop
        pop xiy
        pop xix
        ret
_move_oam_end:
_upload_oam:
        push xix
        push xiy
        ld xix,0x5200
        ld xiy,0x8802
        ld bc,64
oam_upload_loop:
        ld wa,(xix)
        ld (xiy),wa
        inc 2,xix
        inc 4,xiy
        sub bc,1
        jr nz,oam_upload_loop
        pop xiy
        pop xix
        ret
_upload_oam_end:
        end
