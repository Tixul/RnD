        $MAXIMUM
        module motion_kernels
        public _move_oam, _move_oam_end, _upload_oam, _upload_oam_end
        public _publish_fast, _publish_fast_end
        extern large _pending, _previous_cells, _scratch, _map_source, _geometry_dirty
f_code section code large align=1,1
_move_oam:
        push xix
        push xiy
        ld xix,0x4800
        ld xiy,0x4900
        ld bc,64
move_loop:
        ld a,(xix)
        add a,(xiy)
        cp a,120
        jr ule,move_x_store
        ld a,(xiy)
        cp a,1
        jr z,move_x_upper
        ld a,0
        ldb (xiy),1
        jr move_x_store
move_x_upper:
        ld a,120
        ldb (xiy),255
move_x_store:
        ld (xix),a
        ld a,(xix+1)
        add a,(xiy+1)
        cp a,120
        jr ule,move_y_store
        ld a,(xiy+1)
        cp a,1
        jr z,move_y_upper
        ld a,0
        ldb (xiy+1),1
        jr move_y_store
move_y_upper:
        ld a,120
        ldb (xiy+1),255
move_y_store:
        ld (xix+1),a
        inc 2,xix
        inc 2,xiy
        sub bc,1
        jr nz,move_loop
        pop xiy
        pop xix
        ret
_move_oam_end:
_upload_oam:
        push xix
        push xiy
        ld xix,0x4800
        ld xiy,0x8802
        ld bc,64
upload_loop:
        ld wa,(xix)
        add a,16
        add w,12
        ld (xiy),wa
        inc 2,xix
        inc 4,xiy
        sub bc,1
        jr nz,upload_loop
        pop xiy
        pop xix
        ret
_upload_oam_end:
_publish_fast:
        ld wa,(_geometry_dirty)
        cp wa,0
        ret z
        push xix
        push xiy
        push xiz
        ld xix,_previous_cells
        ld xiz,0x9000
        ld bc,0
restore_loop:
        ld de,(xix)
        cp de,65535
        jr z,restore_next
        ld hl,de
        extz xhl
        sll 1,xhl
        ld xwa,(_map_source)
        add xwa,xhl
        cp bc,4
        jr c,restore_source_ready
        add xwa,512
restore_source_ready:
        ld wa,(xwa)
        ld hl,de
        and hl,240
        add hl,de
        sll 1,hl
        extz xhl
        add xhl,xiz
        ld (xhl),wa
        ld (xhl+32),wa
        ld (xhl+1024),wa
        ld (xhl+1056),wa
restore_next:
        inc 2,xix
        inc 1,bc
        cp bc,4
        jr nz,restore_not_four
        ld xiz,0x9800
restore_not_four:
        cp bc,8
        jr nz,restore_loop
        ld xiy,_scratch
        ld xix,0xBF70
        ld bc,64
        ldirw (xix+),(xiy+)
        ld xix,_previous_cells
        ld xiy,_pending
        ld xiz,0x9000
        ld bc,0
insert_loop:
        ld de,(xiy)
        ld (xix),de
        cp de,65535
        jr z,insert_next
        ld wa,bc
        add wa,503
        ld hl,de
        and hl,240
        add hl,de
        sll 1,hl
        extz xhl
        add xhl,xiz
        ld (xhl),wa
        ld (xhl+32),wa
        ld (xhl+1024),wa
        ld (xhl+1056),wa
insert_next:
        inc 2,xix
        inc 2,xiy
        inc 1,bc
        cp bc,4
        jr nz,insert_not_four
        ld xiz,0x9800
insert_not_four:
        cp bc,8
        jr nz,insert_loop
        pop xiz
        pop xiy
        pop xix
        ret
_publish_fast_end:
        end
