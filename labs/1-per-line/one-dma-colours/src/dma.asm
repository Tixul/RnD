        $MAXIMUM
        module palette_dma
        public _arm_word, _arm_pair, _dma_remaining
f_code section code large align=1,1
; Clear Timer0's stale request, then dummy-consume any emulator-side pending
; request (same sequence as template ngpc_dma.c, campaign 2026-11-08).
purge:
        ldb (0x73),0x80
        ld xwa,0x5520
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x10
        ldb (0x7c),0
        ret
_arm_word:
        call purge
        ld xwa,0x5300
        ldcl dmas0,xwa
        ld xwa,0x8284
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_arm_pair:
        call purge
        ld xwa,0x5000
        ldcl dmas0,xwa
        ld xwa,0x8284
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,10
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_dma_remaining:
        ldcw hl,dmac0
        ret
        end
