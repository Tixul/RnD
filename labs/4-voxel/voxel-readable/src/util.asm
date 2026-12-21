; util.asm - VOXEL_LISIBLE. _blk: 0x65A0 long source, 0x65A4 long destination, 0x65A8 words (VBlank only).
; _dma_arm: micro-DMA channel 1 on INTT1 (one per line): 2 bytes -> 0x83E0, the backdrop colour. 0x6544 long source, 0x6550 dummy.
        $MAXIMUM
        module util
        public _blk, _dma_arm, _dma_left, _glisse_oam, _prend_x
f_code section code large align=1,1
_blk:   push xbc
        push xde
        push xhl
        ld xhl,(0x65a0)
        ld xde,(0x65a4)
        ld bc,(0x65a8)
        ldirw (xde+),(xhl+)
        pop xhl
        pop xde
        pop xbc
        ret
; the x of the landscape's 32 sprites: 0x65b0 long bytes, 0x65b4 word first x in the OAM, 0x65b6 byte to subtract
_glisse_oam:
        push xbc
        push xhl
        push xde
        ld xhl,(0x65b0)
        ld xde,0
        ld de,(0x65b4)
        ld w,(0x65b6)
        ld b,32
go_un:  ld a,(xhl+)
        sub a,w
        ld (xde),a
        inc 4,xde
        djnz b,go_un
        pop xde
        pop xhl
        pop xbc
        ret
; the same x, taken from the OAM in RAM (0x65b4) to 0x65b0
_prend_x:
        push xbc
        push xhl
        push xde
        ld xde,(0x65b0)
        ld xhl,0
        ld hl,(0x65b4)
        ld b,32
px_un:  ld a,(xhl)
        ld (xde+),a
        inc 4,xhl
        djnz b,px_un
        pop xde
        pop xhl
        pop xbc
        ret
_dma_arm:
        ldb (0x7d),0
        ld a,(0x73)             ; a stale request is dropped, then a dummy transfer swallows one still pending
        and a,0x77
        ld (0x73),a
        ld xwa,0x6550
        ldcl dmas1,xwa
        ldcl dmad1,xwa
        ld wa,1
        ldcw dmac1,wa
        ld a,8
        ldcb dmam1,a
        ldb (0x7d),0x11
        ldb (0x7d),0
        ld xwa,(0x6544)
        ldcl dmas1,xwa
        ld xwa,0x83e0
        ldcl dmad1,xwa
        ld wa,113
        ldcw dmac1,wa
        ld a,0x09
        ldcb dmam1,a
        ldb (0x7d),0x11
        ret
_dma_left:
        ldcw hl,dmac1
        ret
        end
