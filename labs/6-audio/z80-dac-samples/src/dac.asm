; dac.asm - z80-dac-samples (from dac-stream, console-proven): one sample stream to the DAC by micro-DMA, channel 0.
;
; Parameters in fixed RAM (set by main.c just before the call):
;   0x6000 (long) source address in the cartridge (data reads from the cartridge
;                 cost like RAM reads, console measurement cpu_calib_v2)
;   0x6004 (word) number of 16-bit transfers
;   0x6006 (byte) start vector : 0x0C = INT5 (the Z80 writing 0xC000), 0x12 = INTT2 (Timer2)
; Mode 9 = word transfer, destination fixed, source incremented (/Mic's udmadac, 2012):
; one word to 0xA2 writes BOTH converters (K1SoundSim: "If word accessed, write is
; initiated on both sides of L/R DAC").
        $MAXIMUM
        module dac_z80
        public _dac_arm, _dac_stop, _dac_remaining
f_code section code large align=1,1
_dac_stop:
        ldb (0x7c),0
        ret
_dac_arm:
        ldb (0x7c),0
; drop a stale request of the timers (writing 0 to the IxxC flag clears it,
; writing 1 leaves the other one alone)
        ld a,(0x73)
        and a,0xf7
        or a,0x80
        ld (0x73),a
        ld a,(0x74)
        and a,0xf7
        or a,0x80
        ld (0x74),a
; a request that would still be pending is consumed by a 1-byte dummy transfer
        ld xwa,0x6010
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ld a,(0x6006)
        ld (0x7c),a
        ldb (0x7c),0
; the real stream
        ld xwa,(0x6000)
        ldcl dmas0,xwa
        ld xwa,0xa2
        ldcl dmad0,xwa
        ld wa,(0x6004)
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ld a,(0x6006)
        ld (0x7c),a
        ret
_dac_remaining:
        ldcw hl,dmac0
        ret
        end
