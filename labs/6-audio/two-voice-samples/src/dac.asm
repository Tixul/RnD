; dac.asm - two-voice-samples (from z80-dac-samples and dac-stream, console-proven arming):
; TWO sample streams, one per converter, by two micro-DMA channels, BYTE transfers.
;   channel 0 : start vector 0x0C = INT5 (the Z80 writing 0xC000) -> 0xA3 (left)   : the MELODY
;   channel 1 : start vector 0x12 = INTT2 (Timer2, 8 kHz)          -> 0xA2 (right)  : the DRUMS
; Parameters in fixed RAM (set by main.c just before the call):
;   0x6000 (long) source address in the cartridge
;   0x6004 (word) number of BYTE transfers
; Mode 8 = byte transfer, destination fixed, source incremented.
; Each arming clears ONLY its own pending request (INT5 flag in 0x71 / INTT2 flag in 0x74):
; re-arming one voice must not drop a sample of the other.
        $MAXIMUM
        module dac_2voix
        public _dac_arm0, _dac_arm1, _dac_stop0, _dac_stop1, _dac_left0, _dac_left1
f_code section code large align=1,1
_dac_stop0:
        ldb (0x7c),0
        ret
_dac_stop1:
        ldb (0x7d),0
        ret
_dac_arm0:
        ldb (0x7c),0
; INTE45 = 0x0C : INT4 (VBlank) level 4, its flag kept (bit 3 = 1) ; INT5 level 0, flag CLEARED
        ldb (0x71),0x0c
; a request that would still be pending is consumed by a 1-byte dummy transfer
        ld xwa,0x6010
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x0c
        ldb (0x7c),0
        ld xwa,(0x6000)
        ldcl dmas0,xwa
        ld xwa,0xa3
        ldcl dmad0,xwa
        ld wa,(0x6004)
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x0c
        ret
_dac_arm1:
        ldb (0x7d),0
; INTET23 : INTT2 flag (bit 3) cleared, INTT3 flag (bit 7) left alone, levels kept
        ld a,(0x74)
        and a,0xf7
        or a,0x80
        ld (0x74),a
        ld xwa,0x6011
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac1,wa
        ld a,8
        ldcb dmam1,a
        ldb (0x7d),0x12
        ldb (0x7d),0
        ld xwa,(0x6000)
        ldcl dmas1,xwa
        ld xwa,0xa2
        ldcl dmad1,xwa
        ld wa,(0x6004)
        ldcw dmac1,wa
        ld a,8
        ldcb dmam1,a
        ldb (0x7d),0x12
        ret
_dac_left0:
        ldcw hl,dmac0
        ret
_dac_left1:
        ldcw hl,dmac1
        ret
        end
