; gfx.asm - COLOSSE : copie de la table des sprites en VBlank (ldirw).
;   sprites 0..25 (les balles) : depuis (0x6030) long = la table ecrite par le Z80 dans SA RAM
;   (0x7900 / 0x7A00), ou l'OAM fantome 0x5E80 quand le Z80 ne joue pas (titre, explosions) ;
;   sprites 26..63 : OAM fantome 0x5E80 + 104 ; palettes des 64 sprites : 0x5F80 -> 0x8C00.
        $MAXIMUM
        module gfx
        public _oam_flush
f_code section code large align=1,1
_oam_flush:
        push xbc
        push xix
        push xiy
        ld xiy,(0x6030)
        ld xix,0x8800
        ld bc,52
        ldirw (xix+),(xiy+)
        ld xiy,0x5ee8
        ld xix,0x8868
        ld bc,76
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
