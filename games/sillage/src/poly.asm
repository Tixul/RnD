; poly.asm - RASTER-POLYGONS: the RAM kernels, copied by main.c to 0x6810 and called there.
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
        public _poly_run, _poly_end, _xform_run, _copyw, _sdiv, _muls16, _tri_draw, _act_draw, _act_faces, _ad_dk
        public _ad_v, _ad_n, _ad_f, _ad_nv, _ad_nf, _ad_ca, _ad_sa, _ad_cb, _ad_sb, _ad_k, _ad_c8, _ad_lx, _ad_ly, _ad_lz
        public _spr_blk, _sb_t, _sb_x, _sb_y, _sb_n, _sb_rs, _sb_cs, _sb_p
        extern large _sh, _nspr
KER     equ 0x6810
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
; (v3) _gal_run removed: the canyon's per-line scroll table is filled by the Z80 (z80_sillage.py).
_poly_end:
; _copyw (ROM): 0x6014 long src, 0x6018 long dst, 0x601c word count (> 0). ldirw = (XDE+) <- (XHL+).
_copyw:
        push xbc
        push xde
        push xhl
        ld xhl,(0x6014)
        ld xde,(0x6018)
        ld bc,(0x601c)
        ldirw
        pop xhl
        pop xde
        pop xbc
        ret
; _muls16 (ROM): 0x6038 word a, 0x603a word b -> 0x603c long a * b (signed). cc900 calls a library
;   (absent) for some s16 x s16 products it keeps in 32-bit registers.
_muls16:
        ld wa,(0x6038)
        muls xwa,(0x603a)
        ld (0x603c),xwa
        ret
; _sdiv (ROM): 0x6038 long a, 0x603c word b -> 0x603e word a / b (signed ; the C makes sure the
;   quotient fits).
_sdiv:
        push xbc
        ld xwa,(0x6038)
        ld bc,(0x603c)
        divs xwa,bc
        ld (0x603e),wa
        pop xbc
        ret
; _tri_draw (RAM, section f_ramB, copied with the hot C): ACTEURS 3D - ONE TRIANGLE in a sprite
;   canvas laid out in COLUMNS (tile column tx = 4 tiles = 32 rows of 2 bytes, 64 bytes apart :
;   pixel row y of column tx at base + tx*64 + y*2). Twin: acteurs.tri (layout acteurs.tuiles_col).
;   Fixed RAM 0x6040 (free in the gallery: the title's _xform_run uses it): long base (VRAM),
;   0x6044 x0, y0, x1, y1, x2, y2 (8.8 words, inside the canvas), 0x6050 pattern (0x5555 * colour).
;   Rows r with centre inside [ytop, ybot); pixels [(xl+127)>>8, (xr+127)>>8) (never outside the
;   canvas: vertices >= 2 px inside, the twin asserts it). Slope = (dx<<8)/dy truncated, +-32767
;   when |dx| >> 7 >= dy. Masks written by main.c at boot, RAM 0x5FD0: left (pixels k..7) ;
;   0x5FE0: right (pixels 0..k), k = x & 7.
f_ramB section code large align=1,1
_tri_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld wa,(0x604a)
        cp wa,(0x6046)
        jr ge,td_s1
        call td_sw01
td_s1:
        ld wa,(0x604e)
        cp wa,(0x604a)
        jr ge,td_s2
        ld xbc,(0x6048)
        ld xde,(0x604c)
        ld (0x6048),xde
        ld (0x604c),xbc
td_s2:
        ld wa,(0x604a)
        cp wa,(0x6046)
        jr ge,td_s3
        call td_sw01
td_s3:
        ld wa,(0x6046)
        add wa,127
        sra 8,wa
        ld (td_r0),wa
        ld wa,(0x604a)
        add wa,127
        sra 8,wa
        ld (td_r1),wa
        ld wa,(0x604e)
        add wa,127
        sra 8,wa
        ld (td_r2),wa
        cp wa,(td_r0)
        j le,td_out
        ; s02
        ld wa,(0x604c)
        sub wa,(0x6044)
        ld bc,(0x604e)
        sub bc,(0x6046)
        call td_slope
        ld (td_s02),wa
        ; cross = (x2-x0)*(y1-y0) - (x1-x0)*(y2-y0) > 0 : middle vertex on the left
        ld wa,(0x604c)
        sub wa,(0x6044)
        ld bc,(0x604a)
        sub bc,(0x6046)
        muls xwa,bc
        ld (td_c),xwa
        ld wa,(0x6048)
        sub wa,(0x6044)
        ld bc,(0x604e)
        sub bc,(0x6046)
        muls xwa,bc
        ld xbc,(td_c)
        sub xbc,xwa
        ld a,0
        cp xbc,0
        jr le,td_lf
        ld a,1
td_lf:
        ld (td_left),a
        ; ---- upper part [r0, r1)
        ld wa,(td_r1)
        cp wa,(td_r0)
        j le,td_low
        ld wa,(0x6048)
        sub wa,(0x6044)
        ld bc,(0x604a)
        sub bc,(0x6046)
        call td_slope
        ld (td_sa),wa                  ; short edge slope (s01)
        ld wa,(td_r0)
        sla 8,wa
        add wa,128
        sub wa,(0x6046)
        ld (td_d),wa                   ; d = r0*256 + 128 - y0
        ld bc,wa
        ld wa,(td_s02)
        muls xwa,bc
        sra 8,xwa
        add wa,(0x6044)
        ld (td_xl),wa                  ; long edge x
        ld bc,(td_d)
        ld wa,(td_sa)
        muls xwa,bc
        sra 8,xwa
        add wa,(0x6044)
        ld (td_xs),wa                  ; short edge x
        ld wa,(td_r0)
        ld bc,(td_r1)
        call td_part
td_low:
        ; ---- lower part [r1, r2)
        ld wa,(td_r2)
        cp wa,(td_r1)
        j le,td_out
        ld wa,(0x604c)
        sub wa,(0x6048)
        ld bc,(0x604e)
        sub bc,(0x604a)
        call td_slope
        ld (td_sa),wa                  ; short edge slope (s12)
        ld wa,(td_r1)
        sla 8,wa
        add wa,128
        sub wa,(0x6046)
        ld bc,wa
        ld wa,(td_s02)
        muls xwa,bc
        sra 8,xwa
        add wa,(0x6044)
        ld (td_xl),wa
        ld wa,(td_r1)
        sla 8,wa
        add wa,128
        sub wa,(0x604a)
        ld bc,wa
        ld wa,(td_sa)
        muls xwa,bc
        sra 8,xwa
        add wa,(0x6048)
        ld (td_xs),wa
        ld wa,(td_r1)
        ld bc,(td_r2)
        call td_part
td_out:
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
td_sw01:
        ld xbc,(0x6044)
        ld xde,(0x6048)
        ld (0x6044),xde
        ld (0x6048),xbc
        ret
; WA = dx, BC = dy (> 0) -> WA = slope (8.8 per row)
td_slope:
        ld hl,wa
        cp hl,0
        jr ge,td_p
        neg hl
td_p:
        srl 7,hl
        cp hl,bc
        jr c,td_dv
        cp wa,0
        jr lt,td_ng
        ld wa,32767
        ret
td_ng:
        ld wa,-32767
        ret
td_dv:
        exts xwa
        sla 8,xwa
        divs xwa,bc
        ret
; rows [WA, BC) : long edge x (td_xl, td_s02), short edge x (td_xs, td_sa), side td_left
td_part:
        ld xix,(0x6040)
        ld hl,wa
        add hl,hl
        extz xhl
        add xix,xhl                    ; row WA of column 0
        sub bc,wa
        add bc,bc
        extz xbc
        ld xiz,xix
        add xiz,xbc
        ld (td_end_e-4),xiz            ; end of the rows (patched compare)
        ld a,(td_left)
        cp a,0
        jr z,td_lr
        ld wa,(td_sa)                  ; middle vertex on the left: left = short edge
        ld (td_sl_e-2),wa
        ld wa,(td_s02)
        ld (td_sr_e-2),wa
        ld de,(td_xs)
        ld bc,(td_xl)
        jr td_go
td_lr:
        ld wa,(td_s02)
        ld (td_sl_e-2),wa
        ld wa,(td_sa)
        ld (td_sr_e-2),wa
        ld de,(td_xl)
        ld bc,(td_xs)
td_go:
        add de,127
        add bc,127
        ld xhl,0
        ld xwa,0
td_row:
        ld a,d                         ; pixels [a, b) : inside the canvas (vertices >= 2 px in)
        cp a,b
        j nc,td_nx
        ld l,a
        and a,0x18
        ld w,0
        sll 3,wa                       ; column of a * 64
        ld xiy,xix
        add xiy,xwa
        and l,7
        add l,l
        ld wa,(xhl+0x5fd0)             ; left mask (pixels k..7)
        ld (td_ml),wa
        ld l,b
        dec 1,l
        ld a,l
        and a,0x18
        ld w,0
        sll 3,wa                       ; column of b - 1
        ld xiz,xix
        add xiz,xwa
        and l,7
        add l,l
        ld wa,(xhl+0x5fe0)             ; right mask (pixels 0..k)
        cp xiy,xiz
        j nz,td_multi
        and wa,(td_ml)
        ld hl,(xiy)
        xor hl,(0x6050)
        and hl,wa
        xor (xiy),hl
        ld hl,0
        j td_nx
td_multi:
        ld (td_mr),wa
        ld wa,(td_ml)
        ld hl,(xiy)
        xor hl,(0x6050)
        and hl,wa
        xor (xiy),hl
        add xiy,64
        cp xiy,xiz
        jr z,td_last
        ld wa,(0x6050)
td_mid:
        ld (xiy),wa
        add xiy,64
        cp xiy,xiz
        jr nz,td_mid
td_last:
        ld wa,(td_mr)
        ld hl,(xiy)
        xor hl,(0x6050)
        and hl,wa
        xor (xiy),hl
        ld hl,0
td_nx:
        add de,0x1234
td_sl_e:
        add bc,0x1234
td_sr_e:
        add xix,2
        cp xix,0x12345678
td_end_e:
        j nz,td_row
        ret
td_c:
        db 0,0,0,0
td_r0:
        db 0,0
td_r1:
        db 0,0
td_r2:
        db 0,0
td_s02:
        db 0,0
td_sa:
        db 0,0
td_d:
        db 0,0
td_xl:
        db 0,0
td_xs:
        db 0,0
td_ml:
        db 0,0
td_mr:
        db 0,0
td_left:
        db 0
; _act_draw (RAM, f_ramB): ACTEURS 3D - ONE ACTOR (twin: acteurs.actor). Canvas cleared by main.c,
;   0x6040 = its VRAM address. Rotation of the vertices (sx, sy 8.8 in ad_vs), then for each face
;   (_act_draw = the vertices only ; _act_faces = one convex PART, called by main.c for each part
;   from the farthest to the nearest) whose rotated normal has nz < 0: light level from the rotated normal, pattern to 0x6050, its 3
;   projected vertices to 0x6044.. and _tri_draw. 16-bit products / sums and arithmetic shifts,
;   exactly the former C (main.c actor). Parameters (written by main.c): ad_v / ad_n / ad_f model
;   pointers (vertices s8 x3, normals s8 x3, faces u8 x3), ad_nv, ad_nf, angles ad_ca .. ad_sb,
;   ad_k = rad * 4, ad_c8 = canvas centre (8.8), ad_lx .. ad_lz light.
_act_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiy,(_ad_v)
        ld xiz,ad_vs
        ld ix,(_ad_nv)
ad_vl:
        ld a,(xiy)
        exts wa
        ld de,wa                       ; x
        ld a,(xiy+2)
        exts wa
        ld hl,wa                       ; z
        ld wa,de
        muls xwa,(_ad_ca)
        ld bc,wa
        ld wa,hl
        muls xwa,(_ad_sa)
        add wa,bc
        sra 8,wa                       ; xr = (x ca + z sa) >> 8
        muls xwa,(_ad_k)
        add wa,(_ad_c8)
        ld (xiz),wa                    ; sx = c8 + xr k
        ld wa,hl
        muls xwa,(_ad_ca)
        ld bc,wa
        ld wa,de
        muls xwa,(_ad_sa)
        sub bc,wa
        sra 8,bc                       ; z1 = (z ca - x sa) >> 8
        ld wa,bc
        muls xwa,(_ad_sb)
        ld bc,wa
        ld a,(xiy+1)
        exts wa
        muls xwa,(_ad_cb)
        sub wa,bc
        sra 8,wa                       ; yr = (y cb - z1 sb) >> 8
        muls xwa,(_ad_k)
        ld bc,(_ad_c8)
        sub bc,wa
        ld (xiz+2),bc                  ; sy = c8 - yr k
        add xiy,3
        add xiz,4
        sub ix,1
        j nz,ad_vl
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; _act_faces : les faces d'UNE piece convexe (ad_n, ad_f, ad_nf ; ad_dk = piece sombre : teinte 1)
_act_faces:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiy,(_ad_n)
        ld xiz,(_ad_f)
        ld ix,(_ad_nf)
ad_fl:
        ld a,(xiy)
        exts wa
        ld de,wa                       ; x
        ld a,(xiy+2)
        exts wa
        ld hl,wa                       ; z
        ld wa,hl
        muls xwa,(_ad_ca)
        ld bc,wa
        ld wa,de
        muls xwa,(_ad_sa)
        sub bc,wa
        sra 8,bc                       ; z1
        ld wa,bc
        muls xwa,(_ad_cb)
        ld (ad_t),wa
        ld a,(xiy+1)
        exts wa
        ld (ad_y),wa
        muls xwa,(_ad_sb)
        add wa,(ad_t)
        sra 8,wa                       ; nz = (y sb + z1 cb) >> 8
        cp wa,0
        j ge,ad_nf
        ld (ad_nz),wa
        ld wa,de
        muls xwa,(_ad_ca)
        ld (ad_t),wa
        ld wa,hl
        muls xwa,(_ad_sa)
        add wa,(ad_t)
        sra 8,wa
        ld de,wa                       ; xr
        ld wa,bc
        muls xwa,(_ad_sb)
        ld (ad_t),wa
        ld wa,(ad_y)
        muls xwa,(_ad_cb)
        sub wa,(ad_t)
        sra 8,wa                       ; yr
        muls xwa,(_ad_ly)
        ld bc,wa
        ld wa,de
        muls xwa,(_ad_lx)
        add bc,wa
        ld wa,(ad_nz)
        muls xwa,(_ad_lz)
        add wa,bc
        sra 6,wa                       ; dot = (xr lx + yr ly + nz lz) >> 6
        ld bc,0x5555
        cp wa,8
        jr lt,ad_lv
        ld bc,0xaaaa
        cp wa,30
        jr lt,ad_lv
        ld bc,0xffff
ad_lv:
        ld a,(_ad_dk)
        cp a,0
        jr z,ad_lw
        ld bc,0x5555
ad_lw:
        ld (0x6050),bc
        ld xhl,0
        ld l,(xiz)
        sla 2,l
        ld xde,ad_vs
        add xde,xhl
        ld xwa,(xde)
        ld (0x6044),xwa
        ld l,(xiz+1)
        sla 2,l
        ld xde,ad_vs
        add xde,xhl
        ld xwa,(xde)
        ld (0x6048),xwa
        ld l,(xiz+2)
        sla 2,l
        ld xde,ad_vs
        add xde,xhl
        ld xwa,(xde)
        ld (0x604c),xwa
        call _tri_draw
ad_nf:
        add xiy,3
        add xiz,3
        sub ix,1
        j nz,ad_fl
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_ad_v:
        db 0,0,0,0
_ad_n:
        db 0,0,0,0
_ad_f:
        db 0,0,0,0
_ad_nv:
        db 0,0
_ad_nf:
        db 0,0
_ad_ca:
        db 0,0
_ad_sa:
        db 0,0
_ad_cb:
        db 0,0
_ad_sb:
        db 0,0
_ad_k:
        db 0,0
_ad_c8:
        db 0,0
_ad_lx:
        db 0,0
_ad_ly:
        db 0,0
_ad_lz:
        db 0,0
_ad_dk:
        db 0,0
ad_t:
        db 0,0
ad_y:
        db 0,0
ad_nz:
        db 0,0
ad_vs:
        db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
        db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
        db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
; _spr_blk (RAM, f_ramB): the sb_n x sb_n sprites of one actor into the shadow OAM, exactly
;   main.c spr() for each (tile sb_t + r * sb_rs + c * sb_cs at x + 8c, y + 8r, palette sb_p):
;   kept if nspr < 48, -8 < x < 160 and -8 < y <= HUD - 8 = 128.
_spr_blk:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xix,(_sh)
        ld de,(_sb_y)
        ld wa,(_sb_t)
        ld (sb_rt),wa
        ld b,(_sb_n)
sb_r:
        ld c,(_sb_n)
        ld hl,(_sb_x)
        ld iy,(sb_rt)
sb_c:
        cp hl,-8
        j le,sb_nx
        cp hl,160
        j ge,sb_nx
        cp de,-8
        j le,sb_nx
        cp de,128
        j gt,sb_nx
        ld wa,(_nspr)
        cp wa,48
        j uge,sb_nx
        extz xwa
        ld xiz,xix
        add xiz,xwa
        ld a,(_sb_p)
        ld (xiz+192),a
        ld wa,(_nspr)
        inc 1,wa
        ld (_nspr),wa
        sla 2,wa
        extz xwa
        ld xiz,xix
        add xiz,xwa
        ld wa,iy
        ld (xiz-4),a
        ld a,w
        and a,1
        or a,0x18
        ld (xiz-3),a
        ld a,l
        ld (xiz-2),a
        ld a,e
        ld (xiz-1),a
sb_nx:
        add hl,8
        add iy,(_sb_cs)
        dec 1,c
        j nz,sb_c
        add de,8
        ld wa,(sb_rt)
        add wa,(_sb_rs)
        ld (sb_rt),wa
        dec 1,b
        j nz,sb_r
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_sb_t:
        db 0,0
_sb_x:
        db 0,0
_sb_y:
        db 0,0
_sb_n:
        db 0,0
_sb_rs:
        db 0,0
_sb_cs:
        db 0,0
_sb_p:
        db 0,0
sb_rt:
        db 0,0
        end
