; gfx.asm - verse l'OAM fantome (0x5600, palettes 0x5700) dans le K2GE. ldirw : forme 95 11.
        $MAXIMUM
        module gfx
        public _oam_flush
f_code section code large align=1,1
_oam_flush:
        push xbc
        push xix
        push xiy
        ld xiy,0x5600
        ld xix,0x8800
        ld bc,128
        ldirw (xix+),(xiy+)
        ld xiy,0x5700
        ld xix,0x8c00
        ld bc,32
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
