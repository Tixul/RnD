; dac.asm - z80-synth: the Z80's sample (a WORD in its RAM at 0x0F80, seen at 0x7F80) copied to
; the converters 0xA2 (right, low byte) / 0xA3 (left, high byte) by micro-DMA channel 0 at each
; INT5 (the Z80 writing 0xC000). Mode 0x11 = word, source AND destination fixed.
; Arming as in dac-stream (console-proven): a 1-byte dummy transfer consumes a stale request.
        $MAXIMUM
        module dac_synthe
        public _dac_arm, _dac_refresh, _dac_left
f_code section code large align=1,1
_dac_arm:
        ldb (0x7c),0
        ldb (0x71),0x0c
        ld xwa,0x6010
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x0c
        ldb (0x7c),0
        ld xwa,0x7f80
        ldcl dmas0,xwa
        ld xwa,0xa2
        ldcl dmad0,xwa
        ld wa,0xffff
        ldcw dmac0,wa
        ld a,0x11
        ldcb dmam0,a
        ldb (0x7c),0x0c
        ret
; the count only: called in the VBlank, it never reaches 0 (~120 transfers a frame)
_dac_refresh:
        ld wa,0xffff
        ldcw dmac0,wa
        ret
_dac_left:
        ldcw hl,dmac0
        ret
        end
