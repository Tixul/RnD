; blit.asm - VOXEL_OBLIQUE. Both are called in VBlank only.
; _cells: the list LISTE (0x5D00), CNT (0x5CFE) entries of 10 bytes: long source, word tile address, word map address, word map value.
; _blk:   0x5CF0 long source, 0x5CF4 long destination, 0x5CF8 words.
        $MAXIMUM
        module blit
        public _cells, _blk
f_code section code large align=1,1
_cells:
        push xbc
        push xde
        push xhl
        push xix
        ld bc,(0x5cfe)
        cp bc,0
        jr z,c_end
        ld xix,0x5d00
        ld xde,0
c_loop: ld xhl,(xix+)
        ld de,(xix+)
        ld xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xhl+)
        ld (xde+),xwa
        ld de,(xix+)
        ld wa,(xix+)
        ld (xde),wa
        djnz bc,c_loop
c_end:  pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_blk:   push xbc
        push xde
        push xhl
        ld xhl,(0x5cf0)
        ld xde,(0x5cf4)
        ld bc,(0x5cf8)
        ldirw (xde+),(xhl+)
        pop xhl
        pop xde
        pop xbc
        ret
        end
