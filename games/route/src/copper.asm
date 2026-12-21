; copper.asm - ROUTE : un mot par HBlank dans le defilement du plan 2 (0x8034 H, 0x8035 V), micro-DMA
; canal 0 sur INTT0 (Timer0 = broche HBlank). Table (152 mots) dans la RAM du Z80 (0x7500 / 0x7700),
; calculee par le Z80. Adresse de la table en 0x6000 (long). Appelee en VBlank.
; Reprise de z80-scroll-tables/copper.asm, MAIS 0x73 ecrit en CONSTANTE (il se lit 0xFF sur l'emulateur :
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
        ld xwa,0x8034
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
        end
