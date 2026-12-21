; gfx.asm - SPECTRE, appele en VBlank :
;  _oam_flush : OAM fantome (RAM 0x5600, 256 octets + 0x5700, 64 octets de palettes) -> 0x8800 / 0x8C00 ;
;  _pal_copy  : 193 mots de palettes depuis la table de fondu (adresse longue en 0x6040) :
;               192 -> 0x8200..0x837F (sprites, plan 1, plan 2), 1 -> 0x83E0 (fond).
; ldirw avec operandes explicites (ERRATA_MCP_LDIRW : forme 95 11, (XIX+) <- (XIY+)).
        $MAXIMUM
        module gfx
        public _oam_flush, _pal_copy, _pal0_copy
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
_pal0_copy:
        push xbc
        push xix
        push xiy
        ld xiy,0x6100
        ld xix,0x8300
        ld bc,32
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
_pal_copy:
        push xbc
        push xix
        push xiy
        ld xiy,(0x6040)
        ld xix,0x8200
        ld bc,192
        ldirw (xix+),(xiy+)
        ld xix,0x83e0
        ld bc,1
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
