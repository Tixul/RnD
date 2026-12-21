; dma2.asm - two micro-DMA channels, one 4-byte transfer per H-blank each.
;   channel 0 on INTT0 (vector 0x10): Timer0 counts the TI0 = H-blank pin
;   channel 1 on INTT1 (vector 0x11): Timer1 counts Timer0's matches (TO0TRG)
; Called in VBlank. Parameters (fixed RAM):
;   0x6000 (long) source of channel 0    0x6004 (long) source of channel 1
;   0x6008 (byte) 0 = no channel, 1 = channel 0 only, 2 = both
;   0x6010 4 bytes, target of the dummy transfers
        $MAXIMUM
        module dma2
        public _dma2_arm, _dma2_left0, _dma2_left1
f_code section code large align=1,1
_dma2_arm:
        ldb (0x7c),0
        ldb (0x7d),0
; drop stale INTT0 / INTT1 requests (write 0 to both flags of INTET01), then let a
; 1-byte dummy transfer on each channel swallow one that would still be pending.
        ld a,(0x73)
        and a,0x77
        ld (0x73),a
        ld xwa,0x6010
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
        ld a,(0x6008)
        cp a,0
        jr z,done
; channel 0 -> SCR2 palette 0, colours 1-2
        ld xwa,(0x6000)
        ldcl dmas0,xwa
        ld xwa,0x8302
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,0x0a
        ldcb dmam0,a
        ldb (0x7c),0x10
        ld a,(0x6008)
        cp a,1
        jr z,done
; channel 1 -> SCR2 palette 1, colours 1-2
        ld xwa,(0x6004)
        ldcl dmas1,xwa
        ld xwa,0x830a
        ldcl dmad1,xwa
        ld wa,152
        ldcw dmac1,wa
        ld a,0x0a
        ldcb dmam1,a
        ldb (0x7d),0x11
done:
        ret
_dma2_left0:
        ldcw hl,dmac0
        ret
_dma2_left1:
        ldcw hl,dmac1
        ret
        end
