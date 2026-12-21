        $MAXIMUM
        module slot_dma
        public _arm_xy, _arm_full, _dma_remaining
f_code section code large align=1,1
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
_arm_xy:
        call purge
        ld xwa,0x5000
        ldcl dmas0,xwa
        ld xwa,0x8802
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_arm_full:
        call purge
        ld xwa,0x5004
        ldcl dmas0,xwa
        ld xwa,0x8800
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,10
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_dma_remaining:
        ldcw hl,dmac0
        ret
        end
