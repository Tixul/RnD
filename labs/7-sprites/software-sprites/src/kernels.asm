        $MAXIMUM
        module phase_kernels
        public _merge3, _merge3_end, _merge2, _merge2_end
        public _clear_maps, _clear_maps_end, _upload, _upload_end
        public _load_tiles, _load_tiles_end
        extern large _maps, _patterns, _composite_count
f_code section code large align=1,1
_merge3:
        push xix
        push xiy
        ld xix,(0x5600)
        ld xiy,(0x5604)
        ld xde,(0x5608)
        ld xhl,(0x560c)
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        inc 2,xix
        inc 2,xiy
        inc 2,xde
        inc 2,xhl
        ld wa,(xix)
        or wa,(xiy)
        or wa,(xde)
        ld (xhl),wa
        pop xiy
        pop xix
        ret
_merge3_end:
_merge2:
        ld xde,(0x5600)
        ld xhl,(0x560c)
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
_merge2_return:
        ret
_merge2_end:
_clear_maps:
        ld xde,_maps
        ld bc,64
        ld wa,0
clear_loop:
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        ld (xde),wa
        inc 2,xde
        sub bc,1
        jr nz,clear_loop
        ret
_clear_maps_end:
_upload:
        push xix
        push xiy
        push xiz
        ld bc,(_composite_count)
        cp bc,0
        jr z,upload_maps
        sll 3,bc
        ld xiy,_patterns
        ld xix,44576
        ldirw (xix+),(xiy+)
upload_maps:
        ld xiy,_maps
        ld xix,37000
        ld iz,16
upload_plane1:
        ld bc,16
        ldirw (xix+),(xiy+)
        add xix,32
        sub iz,1
        jr nz,upload_plane1
        ld xix,39048
        ld iz,16
upload_plane2:
        ld bc,16
        ldirw (xix+),(xiy+)
        add xix,32
        sub iz,1
        jr nz,upload_plane2
        pop xiz
        pop xiy
        pop xix
        ret
_upload_end:
_load_tiles:
        push xix
        push xiy
        ld xiy,(0x5600)
        ld xix,(0x560c)
        ld bc,(0x5618)
        cp bc,0
        jr z,load_done
        ldirw (xix+),(xiy+)
load_done:
        pop xiy
        pop xix
        ret
_load_tiles_end:
        end
