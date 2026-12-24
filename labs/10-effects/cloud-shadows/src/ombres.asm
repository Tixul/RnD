; ombres.asm - OMBRES_NUAGES : the shadows of the clouds on SCR1 (in RAM at 0x6000: the first hot RAM is full; from ROM: 14 lines).
; Parameters at 0x5FA0: long GT (the first cell's byte), long CL (the clouds, N/8 x N/8, ALIGNED ON 64 KB: the high half of
;   xwa stays CL's, w and a are the row and the column), word map address (SCR1), byte cx (cloud column), byte ocy, byte n.
; 0x5FB0: 3 words, the map value of a cell for 0 (blank), 1 (25 %), 2 (50 %).
; A cell: g = GT[gy][gx] (the ground line seen there), t = CL[(g - ocy) & 255][cx], map = TW[t].
; The caller cuts rows and columns where GT or the map wraps (a run never wraps).
        $MAXIMUM
        module ombres
        public _shrow, _shcol
f_ramo section code large align=1,1                ; copied to 0x6000 at boot (ngpc.lcf)
_shrow:
        push xbc
        push xde
        push xhl
        push xix
        push xiz
        call s_par
r_lp:   ld w,(xix+)
        sub w,e
        ld a,d
        ld a,(xwa)
        add a,a
        ld wa,(xiz+a)
        ld (xhl+),wa
        inc 1,d
        djnz b,r_lp
        jr s_fin
_shcol:
        push xbc
        push xde
        push xhl
        push xix
        push xiz
        call s_par
c_lp:   ld w,(xix)
        add xix,256
        sub w,e
        ld a,d
        ld a,(xwa)
        add a,a
        ld wa,(xiz+a)
        ld (xhl),wa
        add xhl,64
        djnz b,c_lp
s_fin:  pop xiz
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
s_par:  ld xix,(0x5fa0)
        ld xwa,(0x5fa4)
        ld xhl,0
        ld hl,(0x5fa8)
        ld xiz,0x5fb0
        ld d,(0x5fab)
        ld e,(0x5fac)
        ld b,(0x5fad)
        ret
        end
