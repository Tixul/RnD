; oam.asm - Z80_BALLES: copy the 63 sprite entries (252 bytes) of a buffer into OAM 0x8804, in
; VBlank. (0x6000) long = source (Z80 RAM 0x7600 / 0x7700, or the TLCS-900 buffer).
        $MAXIMUM
        module oam
        public _oam_copy
f_code section code large align=1,1
_oam_copy:
        push xbc
        push xix
        push xiy
        ld xiy,(0x6000)
        ld xix,0x8804
        ld bc,126
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
