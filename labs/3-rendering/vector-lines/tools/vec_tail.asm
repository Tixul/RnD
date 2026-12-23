; ------------------------------------------------------------------ 3D objects -> records
_vec_scene:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiy,(0x6040)
sc_obj:
        ld wa,(0x6044)
        cp wa,0
        jrl z,sc_done
        sub wa,1
        ld (0x6044),wa
        ld b,(0x6066)           ; motion: as many steps as frames since the last image
sc_mv:
        ld wa,(xiy+16)          ; x (1/64 px) += vx, bounce on [lo, hix]
        add wa,(xiy+20)
        cp wa,(xiy+28)
        jr ge,sc_m1
        ld wa,(xiy+28)
        ld de,(xiy+20)
        neg de
        ld (xiy+20),de
sc_m1:
        cp wa,(xiy+30)
        jr le,sc_m2
        ld wa,(xiy+30)
        ld de,(xiy+20)
        neg de
        ld (xiy+20),de
sc_m2:
        ld (xiy+16),wa
        ld wa,(xiy+18)          ; y
        add wa,(xiy+22)
        cp wa,(xiy+28)
        jr ge,sc_m3
        ld wa,(xiy+28)
        ld de,(xiy+22)
        neg de
        ld (xiy+22),de
sc_m3:
        cp wa,(xiy+32)
        jr le,sc_m4
        ld wa,(xiy+32)
        ld de,(xiy+22)
        neg de
        ld (xiy+22),de
sc_m4:
        ld (xiy+18),wa
        ld a,(xiy+24)           ; angles
        add a,(xiy+26)
        ld (xiy+24),a
        ld a,(xiy+25)
        add a,(xiy+27)
        ld (xiy+25),a
        djnz b,sc_mv
        ld wa,(xiy+16)
        sra 6,wa
        ld (xiy+4),wa           ; cx
        ld wa,(xiy+18)
        sra 6,wa
        ld (xiy+6),wa           ; cy
        ld xhl,(0x605c)         ; SIN (s8, cos = +64)
        ld de,0
        ld e,(xiy+24)
        ld a,(xhl+de)
        exts wa
        ld (xiy+8),wa           ; sin a
        add de,64
        ld a,(xhl+de)
        exts wa
        ld (xiy+10),wa          ; cos a
        ld de,0
        ld e,(xiy+25)
        ld a,(xhl+de)
        exts wa
        ld (xiy+12),wa          ; sin b
        add de,64
        ld a,(xhl+de)
        exts wa
        ld (xiy+14),wa          ; cos b
        ld xix,(xiy)            ; model
        ld xhl,(0x6048)
        ld a,0xff               ; colour record
        ld (xhl),a
        ld a,(xix+2)
        ld (xhl+1),a
        ld wa,0
        ld (xhl+2),wa
        add xhl,4
        ld (0x6048),xhl
        ld a,(xix)
        ld (0x6054),a           ; vertices left
        ld a,(xix+1)
        ld (0x6055),a           ; edges left
        add xix,4
        ld xiz,(0x6050)
sc_v:
        ld a,(xix)
        exts wa
        ld bc,wa                ; x
        ld a,(xix+2)
        exts wa
        ld de,wa                ; z
        ld wa,bc
        muls xwa,(xiy+14)
        ld hl,de
        muls xhl,(xiy+12)
        add wa,hl
        sra 7,wa
        ld (0x6058),wa          ; x1
        ld wa,de
        muls xwa,(xiy+14)
        ld hl,bc
        muls xhl,(xiy+12)
        sub wa,hl
        sra 7,wa
        ld de,wa                ; z1
        ld a,(xix+1)
        exts wa
        ld bc,wa                ; y
        muls xwa,(xiy+10)
        ld hl,de
        muls xhl,(xiy+8)
        sub wa,hl
        sra 7,wa
        ld (0x605a),wa          ; y2
        ld wa,bc
        muls xwa,(xiy+8)
        ld hl,de
        muls xhl,(xiy+10)
        add wa,hl
        sra 7,wa                ; z2
        add wa,128
        add wa,wa
        extz xwa
        ld xhl,(0x604c)
        add xhl,xwa
        ld bc,(xhl)             ; r
        ld wa,(0x6058)
        muls xwa,bc
        sra 8,wa
        add wa,(xiy+4)
        cp wa,0
        jr ge,sc_x0
        ld wa,0
sc_x0:
        cp wa,159
        jr le,sc_x1
        ld wa,159
sc_x1:
        ld (xiz),a
        ld wa,(0x605a)
        muls xwa,bc
        sra 8,wa
        add wa,(xiy+6)
        cp wa,0
        jr ge,sc_y0
        ld wa,0
sc_y0:
        cp wa,151
        jr le,sc_y1
        ld wa,151
sc_y1:
        ld (xiz+1),a
        add xiz,2
        add xix,3
        ld a,(0x6054)
        sub a,1
        ld (0x6054),a
        jrl nz,sc_v
        ld xhl,(0x6048)         ; edges -> records (indices stored x2 in the model)
        ld xde,(0x6050)
        ld w,(0x6055)
sc_e:
        ld a,(xix)
        ld bc,(xde+a)
        ld (xhl),bc
        ld a,(xix+1)
        ld bc,(xde+a)
        ld (xhl+2),bc
        inc 4,xhl
        inc 2,xix
        djnz w,sc_e
        ld (0x6048),xhl
        add xiy,40
        jrl sc_obj
sc_done:
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret

; ------------------------------------------------------------------ reset: (0x600C) list, (0x6056) entries,
; (0x601C) word added to each entry (0: CELL ; MAPI - CELL: the map image) -> word = 0
_vec_reset:
        push xbc
        push xhl
        push xde
        ld xhl,(0x600c)
        ld bc,(0x6056)
        cp bc,0
        jr z,vr_done
        ld xde,0
        ld wa,0
vr_lp:
        ld de,(xhl)
        add de,(0x601c)
        inc 2,xhl
        ld (xde),wa
        djnz bc,vr_lp
vr_done:
        pop xde
        pop xhl
        pop xbc
        ret

; ------------------------------------------------------------------ VBlank flip: (0x6020) long / (0x6024) word = list and
; entries of the image leaving the screen ; (0x6028) / (0x602C) = the new image, (0x602E) its first tile index
_vec_flip:
        push xbc
        push xde
        push xhl
        ld xde,0
        ld xhl,(0x6020)         ; the cells of the image leaving the screen -> tile 0
        ld bc,(0x6024)
        cp bc,0
        jr z,vf_new
        ld wa,0
vf_old:
        ld de,(xhl)
        add de,0x2f00           ; CELL 0x6100 -> SCR1 map 0x9000
        ld (xde),wa
        inc 2,xhl
        djnz bc,vf_old
vf_new:
        ld xhl,(0x6028)         ; the cells of the new image -> its tiles, in allocation order
        ld bc,(0x602c)
        cp bc,0
        jr z,vf_done
        ld wa,(0x602e)
vf_lp:
        ld de,(xhl)
        add de,0x2f00
        ld (xde),wa
        inc 1,wa
        inc 2,xhl
        djnz bc,vf_lp
vf_done:
        pop xhl
        pop xde
        pop xbc
        ret

_vec_copy:
        push xbc
        push xde
        push xhl
        ld xhl,(0x6024)
        ld xde,(0x6028)
        ld bc,(0x602c)
        cp bc,0
        jr z,vc_done
        ldirw (xde+),(xhl+)
vc_done:
        pop xhl
        pop xde
        pop xbc
        ret
_vec_end:
        end
