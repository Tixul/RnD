; ovl.asm - true-transparency: the cells of ONE shape (one phase list of generate.py) -> plane 1.
; Parameters in fixed RAM (main.c sets them):
;   0x6000 long  the phase list (5 bytes a cell: dcx, dcy x 32 (word), mask index (word) ; 0xFFFF = full)
;   0x6004 word  cells           0x6006 byte  cx0 (cell column of x0 + sx)
;   0x6008 word  cy0 * 32        0x600A word  tint palettes << 9 (tint x 4)
;   0x600C word  next edge tile (in / out)
;   0x6010 long  BGMAP           0x6014 long  BGTILES - 16 (tile t rows at + 16 t)
;   0x6018 long  PMASK           0x601C long  VRAM address of the next edge tile (in / out)
;   0x6024 long  cells write pointer (in / out): the MAP ADDRESS of each cell (0x9000 + 2 cell)    0x6028 long  valB write pointer (in / out)
        $MAXIMUM
        module ovl
        public _ovl, _commit
f_code section code large align=1,1
_ovl:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xix,(0x6000)
        ld xiy,(0x6024)
        ld xiz,(0x6028)
        ld bc,(0x6004)
o_cell: ld a,(xix+)
        add a,(0x6006)
        and a,31
        extz wa
        add wa,(xix+)
        add wa,(0x6008)
        add wa,wa
        ld de,wa
        add de,0x9000
        ld (xiy+),de
        extz xwa
        add xwa,(0x6010)
        ld hl,(xwa)
        ld de,(xix+)
        cp de,0xffff
        jp nz,o_edge
        add hl,(0x600a)
        ld (xiz+),hl
o_next: djnz bc,o_cell
        jp o_done
o_edge: ld wa,hl
        and wa,0x1e00
        add wa,(0x600a)
        or wa,(0x600c)
        ld (xiz+),wa
        and hl,0x01ff
        extz xhl
        sll 4,xhl
        add xhl,(0x6014)
        extz xde
        sll 4,xde
        add xde,(0x6018)
        ld xwa,(0x601c)
        push xbc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        ld bc,(xhl+)
        and bc,(xde+)
        ld (xwa+),bc
        pop xbc
        ld (0x601c),xwa
        ld wa,(0x600c)
        inc 1,wa
        ld (0x600c),wa
        jp o_next
o_done:
        ld (0x6024),xiy
        ld (0x6028),xiz
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; _commit (VBlank): plane 1 map. 0x6030 long old cells, 0x6034 word their number (-> 0),
; 0x6038 long new cells, 0x603C long new values, 0x6040 word their number.
_commit:
        push xbc
        push xhl
        push xix
        push xiy
        ld xix,(0x6030)
        ld bc,(0x6034)
        cp bc,0
        jr z,c_new
        ld xhl,0
c_old:  ld hl,(xix+)
        ldw (xhl),0
        djnz bc,c_old
c_new:  ld xix,(0x6038)
        ld xiy,(0x603c)
        ld bc,(0x6040)
        cp bc,0
        jr z,c_end
        ld xhl,0
c_wr:   ld hl,(xix+)
        ld wa,(xiy+)
        ld (xhl),wa
        djnz bc,c_wr
c_end:  pop xiy
        pop xix
        pop xhl
        pop xbc
        ret
        end
