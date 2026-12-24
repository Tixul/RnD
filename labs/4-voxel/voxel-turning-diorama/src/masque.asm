; masque.asm - VOXEL_DIORAMA : an object (actor, shadow, crystal) hidden AT THE PIXEL by the scenery in front of it.
; Parameters at 0x58E0: long src (ROM: NL layers of NT x NR tiles, row by row, then the union layer U if SIL),
;   long dst (RAM), byte NT, byte NR, byte NL, byte SIL, word NT*NR, word result (OR of all masks, 0 = nothing hidden).
; 0x58D0 long address in OCC of the object's first column (row of its ground line), byte 0x58D6 base = its ground
;   line as a row of the object. 0x58F0 <- one byte per pixel column = base - OCC[x], clamped 0..255 = first hidden row
;   (>= NR*8: not hidden).
; ECUM 0x5910: per tile column, 32 words = 2-bit masks of the hidden pixels, row by row (cumulated downwards).
; Then every tile row costs: word = (src | e) ^ e ; on the first layer with SIL: | (U & e & 0x5555) = silhouette colour 1.
        $MAXIMUM
        module masque
        public _masque, _occdec
f_ramc section code large align=1,1
_masque:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xix,(0x58d0)                 ; 0. first hidden row of every column (rows of OCC are padded: no wrap here)
        ld c,(0x58d6)                   ; base (0..255)
        ld xhl,0x58f0
        ld a,(0x58e8)
        sll 3,a
        ld e,a
        ld d,255                        ; smallest start
m_oc:   ld b,(xix+)
        ld a,255
        cp b,0
        jr z,m_o2                       ; 0 = nothing in front
        ld a,c
        sub a,b
        jr nc,m_o2
        ld a,0
m_o2:   ld (xhl+),a
        cp a,d
        jr nc,m_o3
        ld d,a
m_o3:   djnz e,m_oc
        ld a,d
        ld (0x590e),a
        ld a,(0x58e9)
        sll 3,a
        ld w,a
        ld a,(0x590e)
        cp a,w
        jr c,m_go
        ld wa,0                         ; nothing hidden: the caller sends the ROM tiles as they are
        ld (0x58ee),wa
        jp m_fin
m_go:   ld xhl,0x5910                   ; 1. clear ECUM: NR*4 longs in each tile column
        ld a,(0x58e8)
        ld e,a
        ld xwa,0
m_cc:   ld xiy,xhl
        ld b,(0x58e9)
        sll 2,b
m_clr:  ld (xiy+),xwa
        djnz b,m_clr
        add xhl,64
        djnz e,m_cc
        ld a,(0x58e9)                   ; 2. first hidden row of every column -> its bit
        sll 3,a
        ld d,a                          ; d = NR*8
        ld a,(0x58e8)
        sll 3,a
        ld e,a                          ; e = NT*8 columns
        ld c,0
        ld xix,0x58f0
m_col:  ld a,(xix+)
        cp a,d
        jr nc,m_nxt
        ld xhl,0
        ld l,c
        srl 3,l
        sll 6,hl                        ; tile column * 64
        extz wa
        sll 1,wa
        add hl,wa
        add xhl,0x5910
        ld a,c                          ; v6: the 2-bit mask of the column from a table (no shift loop)
        and a,7
        extz wa
        extz xwa
        sll 1,xwa
        add xwa,m_tab
        ld wa,(xwa)
        or (xhl),wa
m_nxt:  inc 1,c
        cp c,e
        jr c,m_col
        ld iz,0                         ; 3. cumulate downwards, total in iz
        ld xhl,0x5910
        ld a,(0x58e8)
        ld e,a
m_pc:   ld ix,0
        ld b,d
        ld xiy,xhl
m_pr:   or ix,(xiy)
        ld wa,ix                        ; v6: stored complemented: masking = src AND ~e
        cpl wa
        ld (xiy+),wa
        djnz b,m_pr
        or iz,ix
        add xhl,64
        djnz e,m_pc
        ld (0x58ee),iz
        cp iz,0
        jr nz,m_mask
        ld xhl,(0x58e0)                 ; nothing hidden: straight copy of the layers
        ld xde,(0x58e4)
        ld a,(0x58ea)
        ld w,a
m_cl:   ld bc,(0x58ec)
        sll 3,bc
        ldirw (xde+),(xhl+)
        djnz w,m_cl
        jp m_fin
m_mask: ld xix,(0x58e0)                 ; 4. mask
        ld xde,(0x58e4)
        ld xiy,xix
        ld a,(0x58ea)
        ld w,a
m_up:   ld xbc,0
        ld bc,(0x58ec)
        sll 4,xbc
        add xiy,xbc
        djnz w,m_up                     ; xiy = U
        ld a,(0x58ea)
        ld (0x5908),a                   ; layers left
        ld a,(0x58eb)
        ld (0x5909),a                   ; silhouette on this layer
m_L:    ld xhl,0x5910                   ; v6: ECUM pointer walked, not recomputed per tile
        ld (0x59f0),xhl                 ; start of the tile row in ECUM (+16 per tile row)
        ld a,(0x58e9)
        ld (0x590a),a                   ; tile rows left
m_ty:   ld a,(0x58e8)
        ld (0x590b),a                   ; tiles left in the row
        ld xhl,(0x59f0)
m_tx:   ld a,(0x5909)
        cp a,0
        jr nz,m_s
        ld xwa,(xix+)                   ; v6: two rows per AND (masks stored complemented)
        and xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xix+)
        and xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xix+)
        and xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xix+)
        and xwa,(xhl+)
        ld (xde+),xwa
        jp m_nt
m_s:    ld wa,(xhl+14)                  ; silhouette layer: an untouched tile (last row of ~e all ones) is copied
        cp wa,0xffff
        jr nz,m_s1
        ld xwa,(xix+)
        ld (xde+),xwa
        ld xwa,(xix+)
        ld (xde+),xwa
        ld xwa,(xix+)
        ld (xde+),xwa
        ld xwa,(xix+)
        ld (xde+),xwa
        add xiy,16
        add xhl,16
        jp m_nt
m_s1:
        ld xbc,(xhl+)                   ; ~e of two rows
        ld xwa,(xix+)
        and xwa,xbc
        xor xbc,0xffffffff              ; e
        ld xiz,(xiy+)
        and xiz,xbc
        and xiz,0x55555555              ; hidden pixels of the union layer -> colour 1
        or xwa,xiz
        ld (xde+),xwa
        ld xbc,(xhl+)                   ; ~e of two rows
        ld xwa,(xix+)
        and xwa,xbc
        xor xbc,0xffffffff              ; e
        ld xiz,(xiy+)
        and xiz,xbc
        and xiz,0x55555555              ; hidden pixels of the union layer -> colour 1
        or xwa,xiz
        ld (xde+),xwa
        ld xbc,(xhl+)                   ; ~e of two rows
        ld xwa,(xix+)
        and xwa,xbc
        xor xbc,0xffffffff              ; e
        ld xiz,(xiy+)
        and xiz,xbc
        and xiz,0x55555555              ; hidden pixels of the union layer -> colour 1
        or xwa,xiz
        ld (xde+),xwa
        ld xbc,(xhl+)                   ; ~e of two rows
        ld xwa,(xix+)
        and xwa,xbc
        xor xbc,0xffffffff              ; e
        ld xiz,(xiy+)
        and xiz,xbc
        and xiz,0x55555555              ; hidden pixels of the union layer -> colour 1
        or xwa,xiz
        ld (xde+),xwa
m_nt:   add xhl,48                      ; next tile column of ECUM (each body has read 16 bytes)
        ld a,(0x590b)
        dec 1,a
        ld (0x590b),a
        jp nz,m_tx
        ld xhl,(0x59f0)
        add xhl,16
        ld (0x59f0),xhl
        ld a,(0x590a)
        dec 1,a
        ld (0x590a),a
        jp nz,m_ty
        ld a,0
        ld (0x5909),a
        ld a,(0x5908)
        dec 1,a
        ld (0x5908),a
        jp nz,m_L
m_fin:  pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; v2 (DIORAMA_GEANT) _occdec: the OCC table is compressed (monde.py occ_code). From a checkpoint: 0x5F80 long the
;   byte of 2-bit codes of its column (64 k), 0x5F84 long the byte of its next nibble, 0x5F88 byte value, 0x5F89 byte
;   nibble phase (0 low, 1 high), 0x5F8A word count. 0x5F00 <- value at 64 k, then count more columns.
;   Code: 0 same, 1 +1, 2 -1, 3 a nibble: -7..+7, or 8 = absolute value in the next two nibbles (low, high).
_occdec:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xix,(0x5f80)
        ld xiy,(0x5f84)
        ld d,(0x5f88)
        ld e,(0x5f89)
        ld bc,(0x5f8a)
        ld xiz,0x5f00
        ld (xiz+),d
        cp bc,0
        jr z,o_fin
        ld a,(xix+)
        srl 2,a                         ; the code of column 64 k is the checkpoint's
        ld w,3
o_lp:   ld h,a
        and h,3
        srl 2,a
        dec 1,w
        jr nz,o_c
        ld a,(xix+)
        ld w,4
o_c:    cp h,0
        jr z,o_put
        cp h,1
        jr nz,o_m
        inc 1,d
        jr o_put
o_m:    cp h,2
        jr nz,o_e
        dec 1,d
        jr o_put
o_e:    call o_nib
        cp l,8
        jr z,o_abs
        jr c,o_pos
        or l,0xf0
o_pos:  add d,l
        jr o_put
o_abs:  call o_nib
        ld d,l
        call o_nib
        sll 4,l
        or d,l
o_put:  ld (xiz+),d
        djnz bc,o_lp
o_fin:  pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
o_nib:  ld l,(xiy)
        cp e,0
        jr nz,o_n1
        and l,0x0f
        ld e,1
        ret
o_n1:   srl 4,l
        inc 1,xiy
        ld e,0
        ret
m_tab:
	db	0x00, 0xc0, 0x00, 0x30, 0x00, 0x0c, 0x00, 0x03
	db	0xc0, 0x00, 0x30, 0x00, 0x0c, 0x00, 0x03, 0x00
        end
