; win.asm - the WINDOW (0x8002..0x8005) rewritten every line by micro-DMA, zero CPU.
; Called in VBlank.
;   _win_arm : ch0, INTT0 (Timer0 = HBlank pin, 152 pulses: 198, 0, 1, ..., 150), LONG src++
;              -> 0x8002: WBA.H, WBA.V, WSI.H, WSI.V. Table address in 0x6000 (long).
;              WBA.V = 0 and WSI.V = 152 in every entry: Vint comes after line WBA.V + WSI.V
;              (K2GETechRef 4-5-1), so it never moves.
;   _fog_arm : ch1, INTT1 (Timer1 counts Timer0's matches, TREG1 = 1 -> every line too),
;              WORD src++ -> 0x83F0 (out-of-window colour, OOWC = 0). Table address in 0x6004.
; Simultaneous requests: ch0 is served before ch1 (MicroDMA.txt).
; 0x73 is written as a CONSTANT (it reads 0xFF on the emulator): INTT0/INTT1 level 0.
; 0x6010..0x6013: dummy byte for the priming transfer (same as prio.asm of temporal-blend).
        $MAXIMUM
        module win
        public _win_arm, _win_stop, _win_left, _fog_arm, _fog_stop, _fog_left
f_code section code large align=1,1
_win_arm:
        ldb (0x7c),0
        ldb (0x73),0x00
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
        ld xwa,0x8002
        ldcl dmad0,xwa
        ld wa,152
        ldcw dmac0,wa
        ld a,0x0a
        ldcb dmam0,a
        ldb (0x7c),0x10
        ret
_win_stop:
        ldb (0x7c),0
        ret
_win_left:
        ldcw hl,dmac0
        ret
_fog_arm:
        ldb (0x7d),0
        ldb (0x73),0x00
        ld xwa,0x6012
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac1,wa
        ld a,8
        ldcb dmam1,a
        ldb (0x7d),0x11
        ldb (0x7d),0
        ld xwa,(0x6004)
        ldcl dmas1,xwa
        ld xwa,0x83f0
        ldcl dmad1,xwa
        ld wa,152
        ldcw dmac1,wa
        ld a,9
        ldcb dmam1,a
        ldb (0x7d),0x11
        ret
_fog_stop:
        ldb (0x7d),0
        ret
_fog_left:
        ldcw hl,dmac1
        ret
        end
