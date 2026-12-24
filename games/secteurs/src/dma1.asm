; dma1.asm - RAYONS : the background colour (0x83E0) changed on every line by the micro-DMA, zero CPU
; (after couleurs_2dma/dma2.asm): channel 0 on INTT0 (vector 0x10), Timer0 counts the H-blank pin.
; Called in VBlank. Parameter: 0x58C0 (long) the source (151 words: the colours of lines 1..151).
        $MAXIMUM
        module dma1
        public _dma1_arm
f_code section code large align=1,1
_dma1_arm:
        ldb (0x7c),0
; drop a stale INTT0 request, then let a 1-byte dummy transfer swallow one that would still be pending
        ld a,(0x73)
        and a,0xf7
        ld (0x73),a
        ld xwa,0x58c8
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x10
        ldb (0x7c),0
        ld xwa,(0x58c0)
        ldcl dmas0,xwa
        ld xwa,0x83e0
        ldcl dmad0,xwa
        ld wa,151
        ldcw dmac0,wa
        ld a,0x09
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
        end
