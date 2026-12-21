; copper.asm - CARREFOUR : un mot par HBlank dans le decalage des sprites (0x8020 PO.H, 0x8021 PO.V), micro-DMA
; canal 0 sur INTT0 (Timer0 = broche HBlank). Table (152 mots) en RAM (0x6100 / 0x6400), double tampon
; remplie par le CPU. Adresse de la table en 0x6000 (long). Appelee en VBlank.
; Reprise de sprite-layer-shift/copper.asm, MAIS 0x73 ecrit en CONSTANTE (il se lit 0xFF sur l'emulateur :
; jamais de lecture-modification-ecriture, piege des labos window-mask / palette-bands).
        $MAXIMUM
        module copper
        public _copper_arm
f_code section code large align=1,1
_copper_arm:
        ldb (0x7c),0
        ldb (0x73),0x00
        ld xwa,0x6010
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x10
        ldb (0x7c),0
        ld xwa,(0x6000)
        ldcl dmas0,xwa
        ld xwa,0x8020
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
        end
