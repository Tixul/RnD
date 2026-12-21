        $MAXIMUM
        module code_transport
        public _copy_code, _copy_code_end, _arm_bridge, _remaining0, _remaining1
        public _work, _work_end
        public _publication
f_code section code large align=1,1
_copy_code:
        push xix
        push xiy
        ld xiy,(0x5550)
        ld xix,(0x5554)
        ld bc,(0x5558)
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        ret
_copy_code_end:
; Synthesized memory-to-memory copy. One mailbox, TWO different vectors.
; Channel0 advances source; channel1 advances destination. Order is essential.
_arm_bridge:
        ld xwa,(0x5550)
        ldcl dmas0,xwa
        ld xwa,0x55E0
        ldcl dmad0,xwa
        ld wa,(0x555A)
        ldcw dmac0,wa
        ld a,10
        ldcb dmam0,a
        ld xwa,0x55E0
        ldcl dmas1,xwa
        ld xwa,(0x5554)
        ldcl dmad1,xwa
        ld wa,(0x555A)
        ldcw dmac1,wa
        ld a,2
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
_work:
        ld wa,(0x55D0)
        ld de,16
work_loop:
        add wa,7
        xor wa,0x5A5A
        add wa,wa
        sub de,1
        jr nz,work_loop
        ld (0x55D0),wa
        ret
_work_end:
_publication:
        ret
        end
