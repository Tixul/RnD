        $MAXIMUM
        module time_value_dma
        public _cpu_irq, _cpu_irq_end, _arm_dense, _arm_sparse
        public _remaining0, _remaining1, _work, _work_end
f_code section code large align=1,1
; Baseline: one sparse CPU ISR per change. Same target and values as DMA.
_cpu_irq:
        push xwa
        push xbc
        push xde
        ld wa,(0x5504)
        add wa,1
        ld (0x5504),wa
        ld xde,(0x5500)
        ld wa,(xde+)
        cp wa,0
        jr z,cpu_last
        ldb (0x22),a
        jr cpu_armed
cpu_last:
        ldb (0x20),0x80
cpu_armed:
        ld xwa,(xde+)
        ld xbc,(0x5530)
        ld (xbc),xwa
        ld (0x5500),xde
        pop xde
        pop xbc
        pop xwa
        reti
_cpu_irq_end:
_arm_dense:
        ld xwa,(0x5524)
        ldcl dmas0,xwa
        ld xwa,(0x5530)
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,10
        ldcb dmam0,a
        ld wa,0
        ldcw dmac1,wa
        ldb (0x7c),0x10
        ret
_arm_sparse:
        ld xwa,(0x5520)
        ldcl dmas0,xwa
        ld xwa,0x22
        ldcl dmad0,xwa
        ld wa,(0x5528)
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ld xwa,(0x5524)
        ldcl dmas1,xwa
        ld xwa,(0x5530)
        ldcl dmad1,xwa
        ld wa,(0x5528)
        ldcw dmac1,wa
        ld a,10
        ldcb dmam1,a
        ldb (0x7c),0x10
        ldb (0x7d),0x11
        ret
_remaining0:
        ldcw hl,dmac0
        ret
_remaining1:
        ldcw hl,dmac1
        ret
; Identical background arithmetic workload in every engine/profile.
_work:
        ld wa,(0x5600)
        ld de,16
work_loop:
        add wa,7
        xor wa,0x5A5A
        add wa,wa
        sub de,1
        jr nz,work_loop
        ld (0x5600),wa
        ret
_work_end:
        end
