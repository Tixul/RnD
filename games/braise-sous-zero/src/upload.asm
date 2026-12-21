        $MAXIMUM
        module game_video
        public _upload_frame, _upload_frame_end, _upload_map, _upload_map_end
        extern large _oam_shadow, _pal_shadow, _hud_shadow
f_code section code large align=1,1
_upload_frame:
        push xix
        push xiy
        ld xiy,_oam_shadow
        ld xix,0x8800
        ld bc,128
        ldirw (xix+),(xiy+)
        ld xiy,_pal_shadow
        ld xix,0x8C00
        ld bc,32
        ldirw (xix+),(xiy+)
        ld xiy,_hud_shadow
        ld xix,0x9800
        ld bc,20
        ldirw (xix+),(xiy+)
        ld xix,0x9840
        ld bc,20
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        ret
_upload_frame_end:
_upload_map:
        push xix
        push xiy
        ld xiy,(0x5600)
        ld xix,0x9000
        ld bc,608
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        ret
_upload_map_end:
        end
