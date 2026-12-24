; render.asm -- copy the changed chunks of a sand grid to the field tiles (z80-sand).
;
; In: _r_grid = the grid (64 x 40 cells, one byte each, nibbles already placed), _chg_shadow =
; the 40 bytes of changed chunks taken by _take_chg (bit c of row y = cells 8c..8c+7). Each set bit is cleared and the
; chunk written as 2 tile row words (cells 0-3, 4-7: byte of pixels 0-3 = cell0 | cell1) on the
; 2 lines of its row: tile row y / 4, lines (y & 3) * 2, +1 ; tiles FIELD_TILE0 (256) + 16 per
; tile row. Copied to RAM (0x5800) and run there: from the cartridge it is ~5 x slower
; (instruction fetch wait states). Position independent (relative jumps only).
        $MAXIMUM
        module sable_render
        public _take_chg, _render_asm, _render_asm_end
        extern large _r_grid, _r_chg, _chg_shadow
f_code section code large align=1,1
; take the changed-chunk bytes: (_r_chg) -> _chg_shadow, then (_r_chg) cleared. Done while the
; engine is idle, so no mark is lost; the copy itself (_render_asm) then reads _chg_shadow.
_take_chg:
        ld xhl,(_r_chg)
        ld xde,_chg_shadow
        ld bc,40
        ldir (xde+),(xhl+)
        ld xhl,(_r_chg)
        ld b,20
tz:
        ldw (xhl),0
        add xhl,2
        djnz b,tz
        ret
_render_asm:
        push xix
        push xiy
        ld xix,(_r_grid)
        ld xiy,_chg_shadow
        ld xhl,0xB000
        ld b,10                         ; 10 tile rows of 4 cell rows
trow:
        ld xwa,(xiy)                    ; the 4 mark bytes of this tile row at once
        cp xwa,0
        jr nz,trow_do
        add xiy,4
        add xix,256
        add xhl,256
        djnz b,trow
        jrl rend
trow_do:
        ld c,4
rrow:
        ld d,(xiy)
        cp d,0
        jr z,rskip
        ldb (xiy),0
        push xix
        push xhl
        ld e,8
rch:
        srl 1,d
        jr nc,rnext
        ld wa,(xix)
        or a,w
        ld w,a
        ld a,(xix+2)
        or a,(xix+3)
        ld (xhl),wa
        ld (xhl+2),wa
        ld a,(xix+4)
        or a,(xix+5)
        ld w,a
        ld a,(xix+6)
        or a,(xix+7)
        ld (xhl+16),wa
        ld (xhl+18),wa
rnext:
        add xix,8
        add xhl,32
        cp d,0
        jr z,rdone
        djnz e,rch
rdone:
        pop xhl
        pop xix
rskip:
        inc 1,xiy
        add xix,64
        add xhl,4
        djnz c,rrow
        add xhl,240
        dec 1,b
        jrl nz,trow
rend:
        pop xiy
        pop xix
        ret
_render_asm_end:
        end
