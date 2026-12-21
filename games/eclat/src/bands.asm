; bands.asm - ECLAT : interruption de bande et 2 premieres rangees, reprises TELLES QUELLES de
; labs/2-colours/palette-bands-vertical/src/bands.asm (_band_isr, _vb_rows ; la DMA du fond n'y est pas).
        $MAXIMUM
        module bands
        public _band_isr, _vb_rows
f_code section code large align=1,1
; _band_isr - INTT1 (vector TI1_INT 0x6FD8), at the pulses of lines 9 - f, 17 - f, ...
; (palette-bands-vertical: f = vertical scroll & 7; the first interval is set by the VBlank).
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
        ldb (0x23),8            ; palette-bands-vertical: VBlank starts Timer1 with TREG1 = 11 - f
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
        sub c,(0x6029)          ; lines since the pulse (palette-bands-vertical: phase 9 - f)
        and c,7
        cp c,(0x6028)
        jr ule,bi_done
        ld (0x6028),c
bi_done:
        pop xiy
        pop xix
        pop xbc
        reti
; _vb_rows - palette-bands-vertical, called in VBlank: the first two visible rows, 2 x 32 words.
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
