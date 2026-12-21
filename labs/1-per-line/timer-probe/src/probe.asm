        $MAXIMUM
        module timer_canary
        public _irq_canary, _irq_canary_end
        public _call_canary, _call_canary_end
f_code section code large align=1,1
; First action after preserving WA: count entry, before any data/palette access.
; Standalone handler, no command stream and no OAM write.
_irq_canary:
        push xwa
        ld wa,(0x5500)
        add wa,1
        ld (0x5500),wa
        ldb (0x20),0x80
        pop xwa
        reti
_irq_canary_end:
_call_canary:
        ld wa,(0x5502)
        add wa,1
        ld (0x5502),wa
        ret
_call_canary_end:
        end
