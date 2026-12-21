; poly.asm - POLYGONES_RASTER: the RAM kernels, copied by main.c to 0x5B00 and called there.
;
; _poly_run: the lines of one INTERVAL (between two vertex heights: same faces, same order).
;   Fixed RAM: 0x6020 long dest (scroll entry of the first line), 0x6026/27 k1, k2 (S1Y, S2Y of
;   the first line), 0x6028.. xL, x1, x2, xR and 0x6030.. their slopes (8.8 words), 0x6024 byte =
;   k1 after the last line (= k1 - count, count < 256: ends the loop).
;   Per line: scroll (128 - x2, k1, 128 - x1, k2) then window (L, -, max(R - L, 0), -) 612 bytes
;   further. Twin: convert.kernel(). HL and DE hold 0x80FF - x: their high byte IS 128 - (x >> 8).
;   The 4 slopes and the end value are PATCHED into the instructions (code in RAM).
;
; _xform_run: rotation + projection of the vertices (twin: rot() + projection in convert.compute).
;   0x6040 long signed char xyz triples, 0x6044 ca, sa, cb, sb, cx, cy (words), 0x6050 count,
;   0x6054 long out: sx words, sy 16 bytes further. 0x6058 long RECIP table, 0x605C y, 0x605E DCAM.
        $MAXIMUM
        module poly
        public _poly_run, _poly_end, _xform_run
KER     equ 0x5b00
f_code section code large align=1,1
_poly_run:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld wa,(0x6030)
        ld (KER+p_sl-_poly_run+2),wa
        ld wa,(0x6036)
        ld (KER+p_sr-_poly_run+2),wa
        ld wa,(0x6032)
        ld (KER+p_s1-_poly_run+2),wa
        ld wa,(0x6034)
        ld (KER+p_s2-_poly_run+2),wa
        ld a,(0x6024)
        ld (KER+p_end-_poly_run+2),a
        ld xix,(0x6020)
        ld bc,(0x6026)
        ld iy,(0x6028)
        ld de,0x80ff
        sub de,(0x602a)
        ld hl,0x80ff
        sub hl,(0x602c)
        ld iz,(0x602e)
p_line:
        ld (xix+),h
        ld (xix+),c
        ld (xix+),d
        ld (xix+),b
        ld wa,iy
        ld (xix+608),w
        ld wa,iz
        sub w,(xix+608)
        jr nc,p_w
        ld w,0
p_w:
        ld (xix+610),w
p_sl:   add iy,0x1234
p_s1:   sub de,0x1234
p_s2:   sub hl,0x1234
p_sr:   add iz,0x1234
        dec 1,b
        dec 1,c
p_end:  cp c,0x55
        jr nz,p_line
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret

_xform_run:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xix,(0x6040)
        ld xiy,(0x6054)
x_vert:
        ld a,(xix+)
        exts wa
        ld bc,wa
        ld a,(xix+)
        exts wa
        ld (0x605c),wa
        ld a,(xix+)
        exts wa
        ld de,wa
        ld wa,bc                ; x1 = (x*ca - z*sa) >> 8
        muls xwa,(0x6044)
        ld hl,de
        muls xhl,(0x6046)
        sub wa,hl
        sra 8,wa
        ld iz,wa
        ld wa,bc                ; z1 = (x*sa + z*ca) >> 8
        muls xwa,(0x6046)
        ld hl,de
        muls xhl,(0x6044)
        add wa,hl
        sra 8,wa
        ld de,wa
        ld wa,(0x605c)          ; z2 = (y*sb + z1*cb) >> 8
        muls xwa,(0x604a)
        ld hl,de
        muls xhl,(0x6048)
        add wa,hl
        sra 8,wa
        add wa,(0x605e)
        add wa,wa
        extz xwa
        add xwa,(0x6058)
        ld bc,(xwa)             ; reciprocal of the depth
        ld wa,iz                ; sx = cx + ((x1*r + 8192) >> 14)
        muls xwa,bc
        add xwa,8192
        sra 14,xwa
        add wa,(0x604c)
        ld (xiy),wa
        ld wa,(0x605c)          ; y2 = (y*cb - z1*sb) >> 8
        muls xwa,(0x6048)
        ld hl,de
        muls xhl,(0x604a)
        sub wa,hl
        sra 8,wa
        muls xwa,bc
        add xwa,8192
        sra 14,xwa
        add wa,(0x604e)
        ld (xiy+16),wa
        add xiy,2
        decw 1,(0x6050)
        j nz,KER+x_vert-_poly_run
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_poly_end:
        end
