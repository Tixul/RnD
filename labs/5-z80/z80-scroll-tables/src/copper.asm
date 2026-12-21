; copper.asm - one word per H-blank into the SCR2 scroll (0x8034 H, 0x8035 V), by micro-DMA channel 0 on INTT0 (Timer0 counting the TI0 = H-blank pin).
; Called in VBlank. Parameter: 0x6000 (long) = table of 152 words: in the Z80's RAM
; (0x7500 / 0x7700) or in the TLCS-900's RAM.
; TI0 pulses at the start of lines 198, 0..150 (ngpcspec.txt): transfer k lands during
; line k-1 and is used by line k ("reflected in the next line being drawn").
        $MAXIMUM
        module copper
        public _copper_arm, _copper_left
f_code section code large align=1,1
_copper_arm:
        ldb (0x7c),0
; drop a stale INTT0 request (write 0 to its flag, 1 to INTT1's), then let a
; 1-byte dummy transfer swallow one that would still be pending.
        ld a,(0x73)
        and a,0xf7
        or a,0x80
        ld (0x73),a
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
        ld xwa,0x8034
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_copper_left:
        ldcw hl,dmac0
        ret
        end
