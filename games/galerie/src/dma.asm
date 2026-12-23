; dma.asm - RASTER-POLYGONS: two micro-DMA streams per line, zero CPU during the display.
; Called in VBlank.
;   ch0, INTT0 (Timer0 = HBlank pin, 152 pulses: 198, 0, 1, ..., 150), LONG src++
;        -> 0x8032: S1X, S1Y, S2X, S2Y (both planes' scroll = colour pair + edge position).
;        Table address in 0x6000 (long).
;   ch1, INTT1 (Timer1 counts Timer0's matches, TREG1 = 1 -> every line too), LONG src++
;        -> (0x6008): 0x8002 window (title cube) or 0x8304 palette (gallery). Table in 0x6004.
;        WBA.V = 0 and WSI.V = 152 in every entry, so the VBlank never moves (window-mask).
; Same priming transfer as win.asm (window-mask): dummy bytes 0x6010..0x6013.
; 0x73 written as a CONSTANT (reads 0xFF on the emulator): INTT0/INTT1 level 0.
        $MAXIMUM
        module dma
        public _dma_arm, _dma_stop, _dma_left0, _dma_left1
f_code section code large align=1,1
_dma_arm:
        ldb (0x7c),0
        ldb (0x7d),0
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
        ld xwa,0x6012
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac1,wa
        ld a,8
        ldcb dmam1,a
        ldb (0x7d),0x11
        ldb (0x7d),0
        ld xwa,(0x6000)
        ldcl dmas0,xwa
        ld xwa,0x8032
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,0x0a
        ldcb dmam0,a
        ld xwa,(0x6004)
        ldcl dmas1,xwa
        ld xwa,(0x6008)
        ldcl dmad1,xwa
        ld wa,152
        ldcw dmac1,wa
        ld a,(0x600c)           ; ch1 mode: 0x0a long (window) or 0x09 word (palette colour)
        ldcb dmam1,a
        ldb (0x7c),0x10
        ldb (0x7d),0x11
        ret
_dma_stop:
        ldb (0x7c),0
        ldb (0x7d),0
        ret
_dma_left0:
        ldcw hl,dmac0
        ret
_dma_left1:
        ldcw hl,dmac1
        ret
        end
