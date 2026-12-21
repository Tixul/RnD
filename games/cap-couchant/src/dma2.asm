; dma2.asm - two micro-DMA channels fed by the H-blank (from ../couleurs_2dma), retargeted:
;   channel 0 on INTT0: 4 bytes per line -> 0x8282 (plane 1 palette 0, colours 1-2)
;   channel 1 on INTT1: 2 bytes per line -> 0x83E0 (backdrop colour)
; Called FIRST in VBlank (entry 0 lands at line 198). Parameters (fixed RAM):
;   0x6040 (long) source of channel 0    0x6044 (long) source of channel 1
;   0x6050 4 bytes, target of the dummy transfers
        $MAXIMUM
        module dma2
        public _dma2_arm, _dma2_left0, _dma2_left1
f_code section code large align=1,1
_dma2_arm:
        ldb (0x7c),0
        ldb (0x7d),0
; drop stale INTT0 / INTT1 requests, then let a 1-byte dummy transfer on each channel
; swallow one that would still be pending.
        ldb (0x73),0x00         ; VIRAGE : ecrit en CONSTANTE (0x73 se lit 0xFF sur l'emulateur ;
                                ; INTT0 / INTT1 niveau 0 : seul le micro-DMA les prend)
        ld xwa,0x6050
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac0,wa
        ldcw dmac1,wa
        ld a,8
        ldcb dmam0,a
        ldcb dmam1,a
        ldb (0x7c),0x10
        ldb (0x7d),0x11
        ldb (0x7c),0
        ldb (0x7d),0
; channel 0 -> plane 1 palette 0, colours 1-2 (4 bytes, source incremented)
        ld xwa,(0x6040)
        ldcl dmas0,xwa
        ld xwa,0x8282
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,0x0a
        ldcb dmam0,a
        ldb (0x7c),0x10
; channel 1 -> backdrop (2 bytes, source incremented)
        ld xwa,(0x6044)
        ldcl dmas1,xwa
        ld xwa,0x83e0
        ldcl dmad1,xwa
        ld wa,152
        ldcw dmac1,wa
        ld a,0x09
        ldcb dmam1,a
        ldb (0x7d),0x11
        ret
_dma2_left0:
        ldcw hl,dmac0
        ret
_dma2_left1:
        ldcw hl,dmac1
        ret
        end
