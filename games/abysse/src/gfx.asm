; gfx.asm - OAM fantome. Le jeu dessine dans 0x5600 (256 octets) + 0x5700 (64 octets de palettes).
; _oam_stage : copie ce dessin dans la zone d'attente 0x5800/0x5900 (VBlank ou le Z80 recoit les
;              parametres du phare de la MEME image) ;
; _oam_flush : verse la zone d'attente dans le K2GE (0x8800 / 0x8C00), a CHAQUE VBlank.
; -> sprites et lumiere apparaissent ensemble (le Z80 calcule la fenetre pendant l'image qui suit).
; ldirw avec operandes explicites (ERRATA_MCP_LDIRW : forme 95 11, (XIX+) <- (XIY+)).
        $MAXIMUM
        module gfx
        public _oam_flush, _oam_stage
f_code section code large align=1,1
_oam_flush:
        push xbc
        push xix
        push xiy
        ld xiy,0x5800
        ld xix,0x8800
        ld bc,128
        ldirw (xix+),(xiy+)
        ld xiy,0x5900
        ld xix,0x8c00
        ld bc,32
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
_oam_stage:
        push xbc
        push xix
        push xiy
        ld xiy,0x5600
        ld xix,0x5800
        ld bc,128
        ldirw (xix+),(xiy+)
        ld xiy,0x5700
        ld xix,0x5900
        ld bc,32
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
