; mix.asm - COURSE_SON: the PCM mixer of ../../6-audio/pcm-mixer moved to micro-DMA CHANNEL 2 (channels 0
; and 1 pour the road's scroll table and backdrop on the H-blank), plus a PITCHED looping voice.
; Buffers: 4 x 160 words at 0x4C00, 0x4D40, 0x4E80, 0x4FC0. Block k plays from BUF(k & 3).
; Fixed RAM (0x6000..0x6053 belong to zm.asm / dma2.asm):
;   0x6060 long src, 0x6064 long dst, 0x6068 word count, 0x606A byte pan (mixer);
;   0x606C word phase (8.8, in/out), 0x606E word step (8.8) (pitched voice);
;   0x6070 word playing block, 0x6072 word blocks filled, 0x6074 word underruns;
;   0x6078 dummy (stale-request swallow).
; Pitched voice: one 256-byte waveform at 0x5B00 (256-aligned: L = phase >> 8 picks the sample).
; Player: channel 2, Timer2 (INTT2, start vector 0x12) at 8 kHz, mode 9 (word, src++) -> 0xA2.
; End of block: INTTC2 (vector 0x6FF8, level 6 in 0x7A) re-arms channel 2 on the next buffer.
        $MAXIMUM
        module mix
        public _pcm_start, _pcm_stop, _pcm_isr, _mix_fill, _mix_add, _mix_eng, _mix_end
f_code section code large align=1,1

_pcm_start:
        ldb (0x7e),0
        ldb (0x74),0x00         ; INTT2 / INTT3 levels 0, flags cleared (constant write)
        ldb (0x7a),0x06         ; INTTC2 level 6, INTTC3 0, flags cleared
        ld xwa,0x6078
        ldcl dmas2,xwa
        ldcl dmad2,xwa
        ld wa,1
        ldcw dmac2,wa
        ld a,8
        ldcb dmam2,a
        ldb (0x7e),0x12
        ldb (0x7e),0
        ld xwa,0x4c00
        ldcl dmas2,xwa
        ld xwa,0xa2
        ldcl dmad2,xwa
        ld wa,160
        ldcw dmac2,wa
        ld a,9
        ldcb dmam2,a
        ldb (0x7e),0x12
        ret

_pcm_stop:
        ldb (0x7e),0
        ldb (0x7a),0x00
        ret

_pcm_isr:
        push xwa
        push xbc
        ld wa,(0x6070)
        inc 1,wa
        ld (0x6070),wa
        cp wa,(0x6072)
        jr c,isr_ready          ; playing < filled: the block is mixed
        incw 1,(0x6074)         ; underrun: the stale buffer plays again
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
        ldcl dmas2,xbc
        ld wa,160
        ldcw dmac2,wa
        ld a,9
        ldcb dmam2,a
        ldb (0x7e),0x12
        pop xbc
        pop xwa
        reti

; ---- mixer, position-independent (copied to RAM 0x5900 by main.c) ----
; NB: 'dec 1,bc' does NOT set the flags on a 16-bit register (TLCS-900): loops use djnz bc.
_mix_fill:
        push xiy
        ld xiy,(0x6064)
        ld bc,(0x6068)
        ld wa,0x8080
fill_loop:
        ld (xiy),wa
        inc 2,xiy
        djnz bc,fill_loop
        pop xiy
        ret
; _mix_add: count signed bytes from src added to the words at dst: pan bit 0 -> low byte
; (0xA2), bit 1 -> high byte (0xA3). Byte arithmetic modulo 256 (sums stay within -128..127).
_mix_add:
        push xix
        push xiy
        ld xix,(0x6060)
        ld xiy,(0x6064)
        ld bc,(0x6068)
        ld w,(0x606a)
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
; _mix_eng: the FIRST voice of a block, WRITTEN (no silence fill, no read-modify-write): count
; samples of the 256-byte waveform at 0x5B00 (stored + 0x80) read at phase (8.8) += step, the
; same byte to both sides (W = A); the phase is written back (the voice goes on next block).
_mix_eng:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        ld xiy,(0x6064)
        ld bc,(0x6068)
        ld de,(0x606c)
        ld ix,(0x606e)
        ld xhl,0x5b00
eng_loop:
        ld l,d
        ld a,(xhl)
        ld w,a
        ld (xiy),wa
        inc 2,xiy
        add de,ix
        djnz bc,eng_loop
        ld (0x606c),de
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_mix_end:
        end
