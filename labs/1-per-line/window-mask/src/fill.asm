; fill.asm - the lantern's window entries for one frame, touching ONLY the lines that change.
; History (free CPU lost, lantern mode): C, full table 77 %; asm, full table, run from the
; cartridge 49 %; asm, only the disc + previous range 21 %; this version: only the lines that
; LEAVE the disc are closed, and the routine is COPIED TO RAM at boot (main.c, hot RAM).
; Position-independent on purpose (relative jumps only, data at absolute addresses).
; Entry k lands on line k - 1 (measured: same as the palettes): line y = entry y + 1.
; Entry = WBA.H, WBA.V (0), WSI.H, WSI.V (152); main.c sets every entry to "closed"
; (0, 0, 0, 152) when the mode starts, so a line is closed or opened by its WBA.H/WSI.H only
; (WSI.H = 0: the whole line takes the outside colour, WBA.H then does not matter).
; Parameters (fixed RAM, written by main.c):
;   0x6020 long  table (entry 0)      0x6024 byte cx   0x6025 byte cy   0x6026 byte r
;   0x6027 byte  text on              0x6028 long &HW[OFS[r]] (hw for dy = 0..r)
;   0x6034 byte  lo, 0x6035 byte hi: lines the last call on THIS buffer opened (lo > hi:
;                none); replaced by this call's range.   0x6036/0x6037: scratch.
        $MAXIMUM
        module fill
        public _disc_fill, _disc_fill_end
f_code section code large align=1,1

_disc_fill:
        push xix
        push xiz
; 0) last line the disc may use (l), dy max down (h) and up (= cy), new range -> 0x6036/37
        ld l,150
        ld a,(0x6027)
        cp a,0
        jr z,last_ok
        ld l,135
last_ok:
        ld a,(0x6025)           ; cy
        ld h,l
        sub h,a                 ; h = l - cy (cy above the last line: lantern path)
        ld b,(0x6026)           ; r
        ld c,b
        cp c,a
        jr c,lo_r
        ld c,a
lo_r:
        sub a,c
        ld (0x6036),a           ; lo = cy - min(r, cy)
        ld a,(0x6025)
        ld c,b
        cp c,h
        jr c,hi_r
        ld c,h
hi_r:
        add a,c
        ld (0x6037),a           ; hi = cy + min(r, h)
; 1a) close previous lines ABOVE the new range: plo .. min(phi, lo - 1)
        ld a,(0x6036)
        cp a,0
        jr z,above_done
        dec 1,a
        ld b,(0x6035)
        cp b,a
        jr c,above_end          ; phi < lo - 1
        ld b,a
above_end:
        ld a,(0x6034)           ; from = plo, to = b
        cp b,a
        jr c,above_done
        sub b,a
        inc 1,b
        extz wa
        extz xwa
        add xwa,xwa
        add xwa,xwa
        ld xix,(0x6020)
        add xix,xwa
        inc 4,xix
above_loop:
        ldb (xix+2),0
        inc 4,xix
        dec 1,b
        jr nz,above_loop
above_done:
; 1b) close previous lines BELOW the new range: max(plo, hi + 1) .. phi
        ld a,(0x6037)
        inc 1,a
        ld b,(0x6034)
        cp a,b
        jr nc,below_from
        ld a,b
below_from:
        ld b,(0x6035)
        cp b,a
        jr c,below_done         ; phi < from
        sub b,a
        inc 1,b
        extz wa
        extz xwa
        add xwa,xwa
        add xwa,xwa
        ld xix,(0x6020)
        add xix,xwa
        inc 4,xix
below_loop:
        ldb (xix+2),0
        inc 4,xix
        dec 1,b
        jr nz,below_loop
below_done:
; 2) bottom band: entries 137..151 = lines 136..150, open (text on) or closed
        ld xix,(0x6020)
        ld xwa,548              ; 137 * 4
        add xix,xwa
        ld b,15
        ld a,(0x6027)
        cp a,0
        jr z,band_closed
        ld a,160
band_open:
        ldb (xix),0
        ld (xix+2),a
        inc 4,xix
        dec 1,b
        jr nz,band_open
        jr band_done
band_closed:
        ldb (xix+2),0
        inc 4,xix
        dec 1,b
        jr nz,band_closed
band_done:
; 3) the disc, both halves at once (lines cy - dy and cy + dy share hw)
        ld a,(0x6025)           ; cy
        ld l,a                  ; dy max up
        extz wa
        extz xwa
        add xwa,xwa
        add xwa,xwa             ; 4 * cy
        ld xix,(0x6020)
        add xix,xwa
        inc 4,xix               ; entry of line cy (going up)
        ld xiz,xix              ; same (going down)
        ld xde,(0x6028)         ; hw[0]
        ld c,0                  ; dy
disc_loop:
        ld b,(xde)              ; hw
        inc 1,xde
        ld a,(0x6024)           ; cx
        ld w,a
        sub w,b                 ; left = cx - hw
        jr nc,left_ok
        ld w,0
left_ok:
        add a,b
        inc 1,a                 ; right = cx + hw + 1 (<= 247)
        cp a,160
        jr c,right_ok
        ld a,160
right_ok:
        sub a,w                 ; size
        cp l,c
        jr c,skip_up            ; dy > cy
        ld (xix),w
        ld (xix+2),a
skip_up:
        cp h,c
        jr c,skip_down          ; cy + dy > last line
        ld (xiz),w
        ld (xiz+2),a
skip_down:
        dec 4,xix
        inc 4,xiz
        inc 1,c
        ld b,(0x6026)
        cp b,c
        jr nc,disc_loop         ; r >= dy
; 4) this buffer's range, for its next use
        ld a,(0x6036)
        ld (0x6034),a
        ld a,(0x6037)
        ld (0x6035),a
        pop xiz
        pop xix
        ret
_disc_fill_end:
        end
