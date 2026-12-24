; probe.asm - mid-line-probe: write a video register IN THE MIDDLE of a line.
; _probe: for each of the 5 bands of _bands (8 words each: register address, value A, value B,
; first line y0, number of probed lines n, delay step in 1/256 loop, -, -):
;   wait for line y0 - 1; then on every line change (0x8009 = current raster line):
;   write A, wait D loops (D = integer part of 0, step, 2 step... in 8.8), write B. After n lines: on the next line change, A.
;   Same register written as a WORD (A / B hold both bytes).
; If the chip reads the register while it outputs the pixels, the photo shows a DIAGONAL
; (A on the left, B on the right, the cut moving right line after line). If it reads it once
; per line, each line is all A or all B: a horizontal step whose height gives WHEN it reads.
; _calib: wait for a line change, wait _cal_n loops (same loop as the probe), then
; _cal_out = number of line changes seen meanwhile (0 = still the same line).
        $MAXIMUM
        module probe
        public _probe, _calib, _probe_end
        extern large _bands, _cal_n, _cal_out
f_code section code large align=1,1
_probe:
        push xix
        push xiy
        push xiz
        ld xix,_bands
pband:
        ld hl,(xix+0)
        extz xhl
        ld iy,(xix+2)
        ld iz,(xix+4)
        ld a,(xix+6)
        dec 1,a
        ld c,a
pwait:
        ld a,(0x8009)
        cp a,c
        jr nz,pwait
        ld b,(xix+8)
        ld de,0
pline:
pw:
        ld a,(0x8009)
        cp a,c
        jr z,pw
        ld c,a
        ld (xhl),iy
        ld a,d
        ld w,0
        inc 1,wa
pd:
        djnz wa,pd
        ld (xhl),iz
        add de,(xix+10)
        djnz b,pline
prest:
        ld a,(0x8009)
        cp a,c
        jr z,prest
        ld (xhl),iy
        add xix,16
        cp xix,_bands+80
        jr nz,pband
        pop xiz
        pop xiy
        pop xix
        ret

_calib:
        ld a,(0x8009)
        ld c,a
cw:
        ld a,(0x8009)
        cp a,c
        jr z,cw
        ld c,a
        ld wa,(_cal_n)
        inc 1,wa
cd:
        djnz wa,cd
        ld a,(0x8009)
        sub a,c
        ld (_cal_out),a
        ret
_probe_end:
        end
