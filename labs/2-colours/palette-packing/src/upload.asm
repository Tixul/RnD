        $MAXIMUM
        module palette_upload
        public _upload_shadow, _upload_shadow_end
        extern large _oam_shadow, _pal_shadow
f_code section code large align=1,1
_upload_shadow:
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
        pop xiy
        pop xix
        ret
_upload_shadow_end:
        end
