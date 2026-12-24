; decode.asm - tile-video: decode one video image of the stream into the HIDDEN plane.
; In (fixed globals): _dec_src = stream address of the image (advanced past it on return),
; _dec_map = map base of the hidden plane (0x9000 / 0x9800), _dec_pal = its palette base + 2
; (0x8282 / 0x8302). Image format (encoder.py): u16 n, n x (u16 slot, 8 words pattern);
; u16 m, m x (u16 map byte offset, u16 word); 16 x 3 palette words (entries 1..3 of each palette).
; The pattern and palette copies are LDIRW blocks; tile n goes to 0xA000 + 16 n.
        $MAXIMUM
        module video_dec
        public _decode
        extern large _dec_src, _dec_map, _dec_pal
f_code section code large align=1,1
_decode:
        push xix
        ld xhl,(_dec_src)
        ld wa,(xhl)
        inc 2,xhl
        cp wa,0
        jr z,vtdone
vtile:
        ld de,(xhl)
        inc 2,xhl
        extz xde
        sll 4,xde
        add xde,0xa000
        ld bc,8
        ldirw (xde+),(xhl+)
        djnz wa,vtile
vtdone:
        ld wa,(xhl)
        inc 2,xhl
        ld xix,(_dec_map)
        cp wa,0
        jr z,vmdone
vmap:
        ld de,(xhl)
        inc 2,xhl
        extz xde
        add xde,xix
        ld bc,(xhl)
        inc 2,xhl
        ld (xde),bc
        djnz wa,vmap
vmdone:
        ld xde,(_dec_pal)
        ld w,16
vpal:
        ld bc,3
        ldirw (xde+),(xhl+)
        add xde,2
        djnz w,vpal
        ld (_dec_src),xhl
        pop xix
        ret
        end
