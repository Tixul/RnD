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
        public _masque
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
        ld b,c
        and b,7
        ld wa,0xc000
        jr z,m_b0
m_sh:   srl 2,wa
        djnz b,m_sh
m_b0:   or (xhl),wa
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
        ld (xiy+),ix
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
m_L:    ld a,0
        ld (0x590a),a                   ; ty
m_ty:   ld a,0
        ld (0x590b),a                   ; tx
m_tx:   ld xhl,0
        ld a,(0x590b)
        ld l,a
        sll 6,hl
        ld xbc,0
        ld a,(0x590a)
        ld c,a
        sll 4,bc
        add hl,bc
        add xhl,0x5910
        ld wa,(xhl+14)                  ; cumulated: the last row of the tile says if anything is hidden in it
        cp wa,0
        jr nz,m_t1
        ld xwa,(xix+)                   ; untouched tile: straight copy
        ld (xde+),xwa
        ld xwa,(xix+)
        ld (xde+),xwa
        ld xwa,(xix+)
        ld (xde+),xwa
        ld xwa,(xix+)
        ld (xde+),xwa
        ld a,(0x5909)
        cp a,0
        jr z,m_t0
        add xiy,16
m_t0:   jp m_nt
m_t1:   ld a,(0x5909)
        cp a,0
        jp nz,m_s
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        ld bc,(xhl+)
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        ld (xde+),wa
        jp m_nt
m_s:    ld a,8
        ld (0x590c),a
m_sr:   ld bc,(xhl+)
        ld iz,(xiy+)
        and iz,bc
        and iz,0x5555
        ld wa,(xix+)
        or wa,bc
        xor wa,bc
        or wa,iz
        ld (xde+),wa
        ld a,(0x590c)
        dec 1,a
        ld (0x590c),a
        jr nz,m_sr
m_nt:   ld a,(0x590b)
        inc 1,a
        ld (0x590b),a
        cp a,(0x58e8)
        jp c,m_tx
        ld a,(0x590a)
        inc 1,a
        ld (0x590a),a
        cp a,(0x58e9)
        jp c,m_ty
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
        end
