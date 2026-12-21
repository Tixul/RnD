; mix.asm - PCM mixer and its double-buffered DMA player (pcm-mixer).
; Buffers: 4 x 160 words at 0x4C00, 0x4D40, 0x4E80, 0x4FC0. Block k plays from BUF(k & 3).
; (Two buffers were too few: the VBlank, 16.7 ms, slides against the 20 ms block, so it
; sometimes mixed block p+1 right at the end of block p -> 31 underruns. With 4, block p+2
; is mixed while p plays: a whole block of margin.)
; Fixed RAM: 0x6050 long src, 0x6054 long dst, 0x6058 word count, 0x605A byte pan (mixer);
;            0x6060 word playing block, 0x6062 word blocks filled, 0x6064 word underruns;
;            0x6010 dummy byte (stale-request swallow, as in dac-stream).
; Player: channel 0, Timer2 (INTT2, vector 0x12) at 8 kHz, mode 9 (word, src++) -> 0xA2
; (one word = both converters). At the END of a block (DMAC0 = 0) the INTTC0 interrupt
; (vector 0x6FF0, level 6 in 0x79) re-arms the channel on the other buffer within one sample
; period (125 us): a Timer2 request that comes meanwhile stays latched and is served on
; re-enable, so no sample is lost.
        $MAXIMUM
        module mix
        public _pcm_start, _pcm_stop, _pcm_isr, _mix_fill, _mix_add, _mix_end
f_code section code large align=1,1

_pcm_start:
        ldb (0x7c),0
        ldb (0x74),0x00         ; INTT2 level 0, flag cleared (constant write)
        ldb (0x79),0x06         ; INTTC0 level 6, INTTC1 0, flags cleared
        ld xwa,0x6010
        ldcl dmas0,xwa
        ldcl dmad0,xwa
        ld wa,1
        ldcw dmac0,wa
        ld a,8
        ldcb dmam0,a
        ldb (0x7c),0x12
        ldb (0x7c),0
        ld xwa,0x4c00
        ldcl dmas0,xwa
        ld xwa,0xa2
        ldcl dmad0,xwa
        ld wa,160
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x12
        ret

_pcm_stop:
        ldb (0x7c),0
        ldb (0x79),0x00
        ret

_pcm_isr:
        push xwa
        push xbc
        ld wa,(0x6060)
        inc 1,wa
        ld (0x6060),wa
        cp wa,(0x6062)
        jr c,isr_ready          ; playing < filled: the block is mixed
        incw 1,(0x6064)         ; underrun: the stale buffer plays again
isr_ready:
        ld xbc,0x4c00
        and a,3
        jr z,isr_buf
        ld xbc,0x4d40
        dec 1,a                 ; 8-bit dec: sets Z
        jr z,isr_buf
        ld xbc,0x4e80
        dec 1,a
        jr z,isr_buf
        ld xbc,0x4fc0
isr_buf:
        ldcl dmas0,xbc
        ld wa,160
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x12
        pop xbc
        pop xwa
        reti

; ---- mixer, position-independent (copied to RAM 0x5800 by main.c) ----
; NB: 'dec 1,bc' does NOT set the flags on a 16-bit register (TLCS-900): loops use djnz bc.
; _mix_fill: count words of 0x8080 (silence) at dst.
_mix_fill:
        push xiy
        ld xiy,(0x6054)
        ld bc,(0x6058)
        ld wa,0x8080
fill_loop:
        ld (xiy),wa
        inc 2,xiy
        djnz bc,fill_loop
        pop xiy
        ret
; _mix_add: count signed bytes from src added to the words at dst: pan bit 0 -> low byte
; (0xA2), bit 1 -> high byte (0xA3). Byte arithmetic modulo 256: exact as long as the true
; sum stays within -128..127 (5 voices x 25).
_mix_add:
        push xix
        push xiy
        ld xix,(0x6050)
        ld xiy,(0x6054)
        ld bc,(0x6058)
        ld w,(0x605a)
        cp w,3
        jr z,add_both
        cp w,1
        jr z,add_a2
add_a3:
        ld a,(xix)
        inc 1,xix
        add (xiy+1),a
        inc 2,xiy
        djnz bc,add_a3
        jr add_done
add_a2:
        ld a,(xix)
        inc 1,xix
        add (xiy),a
        inc 2,xiy
        djnz bc,add_a2
        jr add_done
add_both:
        ld a,(xix)
        inc 1,xix
        add (xiy),a
        add (xiy+1),a
        inc 2,xiy
        djnz bc,add_both
add_done:
        pop xiy
        pop xix
        ret
_mix_end:
        end
