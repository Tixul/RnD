; prio.asm - plane priority (0x8030, bit 7 = SCR2 in front) per line by micro-DMA ch0.
; Called in VBlank. Parameter: 0x6000 (long) = table of 152 bytes (one per HBlank pulse:
; 198, 0, 1, ..., 150). The K2GE applies 0x8030 "from the next line" (K2GETechRef 4-4-7).
; 0x73 is written as a CONSTANT (it reads 0xFF on the emulator): INTT0 level 0 + flag cleared.
        $MAXIMUM
        module prio
        public _prio_arm, _prio_stop, _prio_left
f_code section code large align=1,1
_prio_arm:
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
        ld xwa,0x8030
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_prio_stop:
        ldb (0x7c),0
        ret
_prio_left:
        ldcw hl,dmac0
        ret
        end
