; bands.asm - backdrop colour per line by micro-DMA channel 0 (INTT0, Timer0 = HBlank pin).
; Called in VBlank. Parameter: 0x6000 (long) = table of 152 words -> 0x83E0 (backdrop).
        $MAXIMUM
        module bands
        public _bg_arm, _bg_stop, _bg_left, _band_isr, _vb_rows
f_code section code large align=1,1
_bg_arm:
        ldb (0x7c),0
; drop a stale INTT0 request (flag bit 3 = 0, keep INTT1's flag and BOTH levels), then
; let a 1-byte dummy transfer swallow one that would still be pending.
; CONSTANT write, never read-modify-write: on the emulator 0x73 reads 0xFF, and the
; old 'and 0xf7 / or 0x80' put BOTH timers at level 7. 0x50 = INTT1 level 5, INTT0
; level 0, BOTH flags cleared (a stale INTT1 latched while the bands were off, in
; standard mode, must not fire here: it would advance _band_next).
        ldb (0x73),0x50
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
        ld xwa,0x83e0
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_bg_stop:
        ldb (0x7c),0
        ret
_bg_left:
        ldcw hl,dmac0
        ret
; _band_isr - INTT1 (vector TI1_INT 0x6FD8), at the pulses of lines 9 - f, 17 - f, ...
; (bandes_verticales: f = vertical scroll & 7; the first interval is set by the VBlank).
; LEAN on purpose (every state counts 19 times a frame): no test, no index arithmetic.
;   (0x6020) long = source of the next band (palettes in RAM, 20 bands of 32 words: the
;                   20th is a dummy, written at line 145 into palettes 8-15 that band 18,
;                   on 0-7, does not use);
;   (0x6024) long = destination 0x8340 / 0x8300, alternated by flipping bit 6 of its low byte;
;   (0x6028) byte = max lines between the pulse and the END of the copy ((0x6029) = pulse line & 7)
;                   (bench; 1 = in the line of the pulse, must stay < 7).
; The ldirw leaves xiy on the next band: the source walks by itself. C re-arms both
; pointers in VBlank and turns INTT1 off (0x73 = 0) before touching the palettes.
_band_isr:
        ldb (0x23),8            ; bandes_verticales: VBlank starts Timer1 with TREG1 = 11 - f
        push xbc
        push xix
        push xiy
        ld xiy,(0x6020)
        ld xix,(0x6024)
        ld bc,32
        ldirw (xix+),(xiy+)
        ld (0x6020),xiy
        xorb (0x6024),0x40
        ld c,(0x8009)
        sub c,(0x6029)          ; lines since the pulse (bandes_verticales: phase 9 - f)
        and c,7
        cp c,(0x6028)
        jr ule,bi_done
        ld (0x6028),c
bi_done:
        pop xiy
        pop xix
        pop xbc
        reti
; _vb_rows - bandes_verticales, called in VBlank: the first two visible rows, 2 x 32 words.
;   (0x6030) long = palettes of row r0 (RAM; row r0 + 1 follows), (0x6034) long = half of r0,
;   (0x6038) long = half of r0 + 1.
_vb_rows:
        push xbc
        push xix
        push xiy
        ld xiy,(0x6030)
        ld xix,(0x6034)
        ld bc,32
        ldirw (xix+),(xiy+)
        ld xix,(0x6038)
        ld bc,32
        ldirw (xix+),(xiy+)
        pop xiy
        pop xix
        pop xbc
        ret
        end
