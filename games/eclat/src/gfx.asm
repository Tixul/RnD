; gfx.asm - copie de l'OAM fantome (RAM 0x5E80, 256 octets + 0x5F80, 64 octets de palettes)
; vers le K2GE (0x8800 / 0x8C00), appelee en VBlank (ldirw, forme explicite).
        $MAXIMUM
        module gfx
        public _oam_flush
f_code section code large align=1,1
_oam_flush:
        push xbc
        push xix
        push xiy
        ld xiy,0x5e80
        ld xix,0x8800
        ld bc,128
        ldirw (xix+),(xiy+)
        ld xiy,0x5f80
        ld xix,0x8c00
        ld bc,32
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
