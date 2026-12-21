; dma2.asm - two micro-DMA channels fed by the H-blank (from ../../1-per-line/two-dma-colours), retargeted:
;   channel 0 on INTT0: 4 bytes per line -> 0x8282 (plane 1 palette 0, colours 1-2)
;   channel 1 on INTT1: 2 bytes per line -> 0x83E0 (backdrop colour)
; Called FIRST in VBlank (entry 0 lands at line 198). Parameters (fixed RAM):
;   0x6540 (long) source of channel 0    0x6544 (long) source of channel 1
;   0x6550 4 bytes, target of the dummy transfers
        $MAXIMUM
        module dma2
        public _dma2_arm, _dma2_left0, _dma2_left1, _dac_arm, _dac_left, _parts_copy
f_code section code large align=1,1
_dma2_arm:
        ldb (0x7c),0
        ldb (0x7d),0
; drop stale INTT0 / INTT1 requests, then let a 1-byte dummy transfer on each channel
; swallow one that would still be pending.
        ld a,(0x73)
        and a,0x77
        ld (0x73),a
        ld xwa,0x6550
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac0,wa
        ldcw dmac1,wa
        ld a,8
        ldcb dmam0,a
        ldcb dmam1,a
        ldb (0x7c),0x10
        ldb (0x7d),0x11
        ldb (0x7c),0
        ldb (0x7d),0
; channel 0 -> plane 1 palette 0, colours 1-2 (4 bytes, source incremented)
        ld xwa,(0x6540)
        ldcl dmas0,xwa
        ld xwa,0x8282
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,0x0a
        ldcb dmam0,a
        ldb (0x7c),0x10
; channel 1 -> backdrop (2 bytes, source incremented)
        ld xwa,(0x6544)
        ldcl dmas1,xwa
        ld xwa,0x83e0
        ldcl dmad1,xwa
        ld wa,113
        ldcw dmac1,wa
        ld a,0x09
        ldcb dmam1,a
        ldb (0x7d),0x11
        ret
; channel 2 on INTT2 (Timer2, 8 kHz): 0x6548 (long) source in the cartridge, 0x654C words -> DAC (../../6-audio/dac-stream)
_dac_arm:
        ldb (0x7e),0
        ld a,(0x74)             ; a stale request of Timer2 is dropped
        and a,0xf7
        or a,0x80
        ld (0x74),a
        ld xwa,(0x6548)
        ldcl dmas2,xwa
        ld xwa,0xa2
        ldcl dmad2,xwa
        ld wa,(0x654c)
        ldcw dmac2,wa
        ld a,9
        ldcb dmam2,a
        ldb (0x7e),0x12
        ret
_dac_left:
        ldcw hl,dmac2
        ret
; the 30 sprite entries the Z80 has finished (0x7F28: which buffer) -> sprites 34..63
_parts_copy:
        push xbc
        push xix
        push xiy
        ld xiy,0x7600
        bit 0,(0x7f28)
        jr z,p_even
        ld xiy,0x7680
p_even: ld xix,0x8888
        ld bc,60
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
_dma2_left0:
        ldcw hl,dmac0
        ret
_dma2_left1:
        ldcw hl,dmac1
        ret
        end
