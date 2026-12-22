; vox.asm - written by tools/gen_vox.py (VOXEL_TEXTURE), do not edit.
        $MAXIMUM
        module vox
        public _vox_cams, _vox_kts, _vox_pente, _vox_draw, _vox_end, _vox_cam, _vox_hm, _vox_dbl, _vox_kt, _vox_ent, _vox_fil, v_next
f_code section code large align=1,1
_vox_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        push sr
        ldf 2                   ; bank of the palettes: A the last one, BC map cell, DE threshold, QDE columns, XHL table
r_pal:  ld xhl,0x6600
        ld a,(0x650f)
        ld xbc,0
        ld qde,40
        ldf 0
        ld xiy,(0x6504)
        add xiy,177
v_col:  ld xhl,(0x6508)
        ld xix,(xhl+)
        ld (0x6508),xhl
        ld bc,0xffff            ; left column: no palette to choose
        bit 0,iy
        jr nz,v_g
        ld bc,17536
v_g:
        db 0xd7,0x28,0x99
        ld bc,(0x6512)
        db 0xd7,0x24,0x99
        ld xhl,xix              ; depart : 6 texels
        add xhl,xix
        add xhl,xix
        add xhl,xhl
        ld (0x6528),xhl         ; 6 d: the middle of a far segment
        add xhl,(0x6500)
        ld xiz,17408
        ld xde,0
pj0:    ld xbc,0x2d0000
hm0:    ld xwa,0x210000
cg:     ld c,0x55
        add xix,xix
        ld (0x6524),xix
        add xix,xix
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s0
        ld c,0
        ld de,(xbc)
        sub de,iz
        add iz,de
p0:    calr t_pres2
c0:    ld c,0x55
s0:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s1
        ld c,2
        ld de,(xbc)
        sub de,iz
        add iz,de
p1:    calr t_pres2
c1:    ld c,0x55
s1:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s2
        ld c,4
        ld de,(xbc)
        sub de,iz
        add iz,de
p2:    calr t_pres2
c2:    ld c,0x55
s2:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s3
        ld c,6
        ld de,(xbc)
        sub de,iz
        add iz,de
p3:    calr t_pres4
c3:    ld c,0x55
s3:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s4
        ld c,8
        ld de,(xbc)
        sub de,iz
        add iz,de
p4:    calr t_pres4
c4:    ld c,0x55
s4:
        add xix,xix
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s5
        ld c,10
        ld de,(xbc)
        sub de,iz
        add iz,de
p5:    calr t_pres8
c5:    ld c,0x55
s5:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s6
        ld c,12
        ld de,(xbc)
        sub de,iz
        add iz,de
p6:    calr t_pres8
c6:    ld c,0x55
s6:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s7
        ld c,14
        ld de,(xbc)
        sub de,iz
        add iz,de
p7:    calr t_pres8
c7:    ld c,0x55
s7:
        add xix,(0x6524)
        add xix,(0x6524)
cz:     cp (xiz+20),0x55  ; nothing can stick out any more: the column is done
        jrl nc,v_fin
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s8
        ld c,16
        ld de,(xbc)
        sub de,iz
        add iz,de
p8:    calr t_ltex
c8:    ld c,0x55
s8:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s9
        ld c,18
        ld de,(xbc)
        sub de,iz
        add iz,de
p9:    calr t_ltex
c9:    ld c,0x55
s9:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s10
        ld c,20
        ld de,(xbc)
        sub de,iz
        add iz,de
p10:    calr t_ltex
c10:    ld c,0x55
s10:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s11
        ld c,22
        ld de,(xbc)
        sub de,iz
        add iz,de
p11:    calr t_ltex
c11:    ld c,0x55
s11:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s12
        ld c,24
        ld de,(xbc)
        sub de,iz
        add iz,de
p12:    calr t_ltex
c12:    ld c,0x55
s12:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s13
        ld c,26
        ld de,(xbc)
        sub de,iz
        add iz,de
p13:    calr t_ltex
c13:    ld c,0x55
s13:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s14
        ld c,28
        ld de,(xbc)
        sub de,iz
        add iz,de
p14:    calr t_ltex
c14:    ld c,0x55
s14:
v_fin:  ld xhl,0
        ld hl,iz
        and l,0xe0
        ld a,(xhl+29)           ; lines covered
        ld xbc,0
        ld bc,(0x650c)          ; the old summit of this column in this tile set
        incw 1,(0x650c)
        ld xde,0
        ld e,(xbc)
        ld (xbc),a
        sub e,a
        jr ule,v_plein
        sll 5,de
        ld de,(xde+17434)
        ld a,0                  ; the sky takes back what stuck out
        call xde
v_plein: bit 0,iy
        jr z,v_droite
        ld (0x651e),hl
        ld xiy,(0x6504)
        add xiy,176
        jrl v_next
v_droite: cp hl,(0x651e)        ; the tiles touched by the higher crest of the two columns
        jr nc,v_d1
        ld hl,(0x651e)
v_d1:   add hl,96
        db 0xd7,0x28,0xf3
        jr c,v_d2
        ld iz,hl
        calr r_der
v_d2:   incw 4,(0x6520)
        incw 2,(0x6512)
        ld xiy,(0x6504)
        add xiy,176
        ld (0x6504),xiy
        add xiy,177
v_next:
        db 0xd7,0x2a,0x1c,0x03
        jrl v_bout
        db 0xd7,0x2a,0xcf,0x14,0x00
        jrl nz,v_col
; half way: the time. When late, runs 5..7 of the right half are plain. 0x6580 start time, 0x6582 address of the frame counter
        ld xde,0
        ld de,(0x6582)
v_relit: ld hl,(xde)
        ld a,(0x8009)
        cp hl,(xde)
        jr nz,v_relit
        cp a,152
        jr c,v_t1
        cp a,154
        jr c,v_relit
        sub a,199
v_t1:   add a,47
        ld w,0
        mul xhl,199
        add hl,wa
        sub hl,(0x6580)
        ld (0x6584),hl
v_moit: cp hl,243
        jrl le,v_col
        ldw (0x4f40+p5+1-_vox_draw),t_moy-p5-3
        ldw (0x4f40+p6+1-_vox_draw),t_moy-p6-3
        ldw (0x4f40+p7+1-_vox_draw),t_moy-p7-3
        ldw (0x4f40+lt0+2-_vox_draw),640
        ld (0x652c),16
        jrl v_col
v_bout: pop sr
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; a near run: one texture read per line. Step per line = 8 d / m: a table in
; the cartridge [m][heading][column pair], whose bases are in RAM at 0x6660 + 32 m
t_pres2: cp b,0x55
        jrl z,t_mer
        db 0xd7,0x28,0xf6
        jr c,tp2
        calr r_att
tp2:    cp de,640
        jrl ugt,t_lent
        incf
        db 0xe7,0xdc,0x8b
        db 0xe7,0xd8,0x89
        ld xbc,(xbc+0x6660)
        add bc,(0x6520)
        ld xde,(xbc)
        sub xhl,xix
        add xhl,xhl             ; two texels per map cell; the bits shifted out choose the page
pg2:    ld wa,0x000c
        adc a,a
        ldcf 0,ql
        adc a,a
        ld qwa,wa
        db 0xe7,0xd8,0x89
        add xde,xde             ; m lines = m / 2 reads; the entry is in the row, bytes 20 and 21
        ld bc,(xbc+17428)
        jp xbc
t_un:   add xhl,xix             ; a single line: the point that was hit
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        decf
        ret
t_pres4: cp b,0x55
        jrl z,t_mer
        db 0xd7,0x28,0xf6
        jr c,tp4
        calr r_att
tp4:    cp de,640
        jrl ugt,t_lent
        incf
        db 0xe7,0xdc,0x8b
        db 0xe7,0xd8,0x89
        ld xbc,(xbc+0x6660)
        add bc,(0x6520)
        ld xde,(xbc)
        sub xhl,xix
        add xhl,xhl             ; two texels per map cell; the bits shifted out choose the page
pg4:    ld wa,0x000c
        adc a,a
        ldcf 0,ql
        adc a,a
        ld qwa,wa
        db 0xe7,0xd8,0x89
        ld bc,(xbc+17438)
        jp xbc
t_moy:  cp de,800
        jrl c,t_loin
t_pres8: cp b,0x55
        jrl z,t_mer
        db 0xd7,0x28,0xf6
        jr c,tp8
        calr r_att
tp8:    cp de,640
        jrl ugt,t_lent
        incf
        db 0xe7,0xdc,0x8b
        db 0xe7,0xd8,0x89
        ld xbc,(xbc+0x6664)
        add bc,(0x6520)
        ld xde,(xbc)
        sub xhl,xix
        add xhl,xhl             ; two texels per map cell; the bits shifted out choose the page
pg8:    ld wa,0x000c
        adc a,a
        ldcf 0,ql
        adc a,a
        ld qwa,wa
        db 0xe7,0xd8,0x89
        ld bc,(xbc+17438)
        jp xbc
; more lines than the table knows: two multiplications
t_lent: incf
        db 0xe7,0xdc,0x8b
        sub xhl,xix
        db 0xe7,0xd8,0x89
        ld bc,(xbc+17432)
        ld wa,qix
        muls xwa,bc
        ld de,qwa
        ld qde,de
        ld wa,ix
        muls xwa,bc
        ld de,qwa
        add xde,xde
        add xhl,xhl             ; two texels per map cell; the bits shifted out choose the page
pg0:    ld wa,0x000c
        adc a,a
        ldcf 0,ql
        adc a,a
        ld qwa,wa
        db 0xe7,0xd8,0x89
        ld bc,(xbc+17438)
        jp xbc
; a far run: one read per line in the far 256 x 256 map, steps of 12 cells; table bases in the row, bytes 16..19
t_ltex: cp b,0x55
        jrl z,t_mer
        db 0xd7,0x28,0xf6
        jr c,lt0
        calr r_attl
lt0:    cp de,128
        jr c,tl0
        incf
        db 0xe7,0xdc,0x8b
        sub xhl,xix
        db 0xe7,0xd8,0x89
        cp bc,960
        jr ugt,lt_l
        ld xbc,(xbc+17424)
        add bc,(0x6520)
        ld xde,(xbc)
        jr r_lt
lt_l:   ld bc,(xbc+17432)
        ld wa,qix
        muls xwa,bc
        ld de,qwa
        ld qde,de
        ld wa,ix
        muls xwa,bc
        ld de,qwa
r_lt:
        db 0xd7,0xe2,0x03,0x22,0x00
        db 0xe7,0xd8,0x89
        ld bc,(xbc+17438)
        jp xbc
; a far run: plain
t_loin: cp b,0x55
        jr z,t_mer
        db 0xd7,0x28,0xf6
        jr c,tl0
        calr r_attl
tl0:    inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        ld de,(xde+17434)
        jp xde
t_mer:  ld a,0
        ld de,(xde+17434)
        jp xde
; the tiles reached: palette = family of the ground hit and distance; r_der: with the last palette
r_der:  ldf 2
        jr r_a1
r_attl: ldf 2
        db 0xe7,0x0c,0x88
        sub xwa,(0x6528)
        jr r_a0
r_att:  ldf 2                   ; the family is read near the middle of the segment
        db 0xe7,0x0c,0x88
        sub xwa,(0x6524)
r_a0:   ld a,w
        db 0xc7,0xe3,0x88
r_fam:
        db 0xd7,0xe2,0x03,0x22,0x00
        ld a,(xwa)
        db 0xc7,0xf8,0x88
        and w,31
        or a,w
        ld l,a
        ld a,(xhl)
r_a1:   ld (xbc),a
        sub bc,64
        inc 1,d
        cp iz,de
        jr nc,r_a1
        ldf 0
        ret
t_gros: pushw 0                 ; more than 32 lines: a whole run, then the rest
        pushw 0x4f40+t_gros2-_vox_draw
        jr t_serie
t_gros2: incf
        db 0xd7,0xd8,0xca,0x00,0x04
        db 0xd7,0xd8,0x89
        ld bc,(xbc+17438)
        jp xbc
t_serie:
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        decf
        ret
t_doubl:
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        decf
        ret
t_doubi:
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        add xhl,xde
        ld w,qh
        ld a,h
        ld b,(xwa)
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        db 0xf4,0xf5,0x42
        decf
        ret
t_plein:
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        db 0xf4,0xf5,0x41
        ret
_vox_end:
_vox_cam:
        dw cg+1-_vox_draw
        dw c0+1-_vox_draw
        dw c1+1-_vox_draw
        dw c2+1-_vox_draw
        dw c3+1-_vox_draw
        dw c4+1-_vox_draw
        dw c5+1-_vox_draw
        dw c6+1-_vox_draw
        dw c7+1-_vox_draw
        dw c8+1-_vox_draw
        dw c9+1-_vox_draw
        dw c10+1-_vox_draw
        dw c11+1-_vox_draw
        dw c12+1-_vox_draw
        dw c13+1-_vox_draw
        dw c14+1-_vox_draw
        dw 0
        dw t_pres2+2-_vox_draw,t_pres4+2-_vox_draw,t_pres8+2-_vox_draw,t_loin+2-_vox_draw,t_ltex+2-_vox_draw,0
_vox_kt:                        ; or, towards t_pres8, towards t_loin: runs 5..7 go plain when the picture is too expensive
        dw p5+1-_vox_draw,t_pres8-p5-3,t_moy-p5-3
        dw p6+1-_vox_draw,t_pres8-p6-3,t_moy-p6-3
        dw p7+1-_vox_draw,t_pres8-p7-3,t_moy-p7-3
_vox_hm:
        dw hm0+3-_vox_draw
        dw pj0+3-_vox_draw
        dw pg0+1-_vox_draw
        dw pg4+1-_vox_draw
        dw r_pal+2-_vox_draw
        dw pg8+1-_vox_draw
        dw pg2+1-_vox_draw
        dw cz+3-_vox_draw
        dw r_fam+3-_vox_draw
        dw r_lt+3-_vox_draw
        dw lt0+2-_vox_draw
        dw v_moit+2-_vox_draw
_vox_dbl:                       ; the entry in the doubled run, 0..88 lines
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_doubl+135-_vox_draw
        dw t_doubi+120-_vox_draw
        dw t_doubl+120-_vox_draw
        dw t_doubi+105-_vox_draw
        dw t_doubl+105-_vox_draw
        dw t_doubi+90-_vox_draw
        dw t_doubl+90-_vox_draw
        dw t_doubi+75-_vox_draw
        dw t_doubl+75-_vox_draw
        dw t_doubi+60-_vox_draw
        dw t_doubl+60-_vox_draw
        dw t_doubi+45-_vox_draw
        dw t_doubl+45-_vox_draw
        dw t_doubi+30-_vox_draw
        dw t_doubl+30-_vox_draw
        dw t_doubi+15-_vox_draw
        dw t_doubl+15-_vox_draw
        dw t_doubi+0-_vox_draw
        dw t_doubl+0-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
        dw t_un-_vox_draw
_vox_ent:                       ; the entry in the textured run, 0..88 lines
        dw t_serie+384-_vox_draw
        dw t_serie+372-_vox_draw
        dw t_serie+360-_vox_draw
        dw t_serie+348-_vox_draw
        dw t_serie+336-_vox_draw
        dw t_serie+324-_vox_draw
        dw t_serie+312-_vox_draw
        dw t_serie+300-_vox_draw
        dw t_serie+288-_vox_draw
        dw t_serie+276-_vox_draw
        dw t_serie+264-_vox_draw
        dw t_serie+252-_vox_draw
        dw t_serie+240-_vox_draw
        dw t_serie+228-_vox_draw
        dw t_serie+216-_vox_draw
        dw t_serie+204-_vox_draw
        dw t_serie+192-_vox_draw
        dw t_serie+180-_vox_draw
        dw t_serie+168-_vox_draw
        dw t_serie+156-_vox_draw
        dw t_serie+144-_vox_draw
        dw t_serie+132-_vox_draw
        dw t_serie+120-_vox_draw
        dw t_serie+108-_vox_draw
        dw t_serie+96-_vox_draw
        dw t_serie+84-_vox_draw
        dw t_serie+72-_vox_draw
        dw t_serie+60-_vox_draw
        dw t_serie+48-_vox_draw
        dw t_serie+36-_vox_draw
        dw t_serie+24-_vox_draw
        dw t_serie+12-_vox_draw
        dw t_serie+0-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
        dw t_gros-_vox_draw
_vox_fil:
        dw t_plein+264-_vox_draw
        dw t_plein+261-_vox_draw
        dw t_plein+258-_vox_draw
        dw t_plein+255-_vox_draw
        dw t_plein+252-_vox_draw
        dw t_plein+249-_vox_draw
        dw t_plein+246-_vox_draw
        dw t_plein+243-_vox_draw
        dw t_plein+240-_vox_draw
        dw t_plein+237-_vox_draw
        dw t_plein+234-_vox_draw
        dw t_plein+231-_vox_draw
        dw t_plein+228-_vox_draw
        dw t_plein+225-_vox_draw
        dw t_plein+222-_vox_draw
        dw t_plein+219-_vox_draw
        dw t_plein+216-_vox_draw
        dw t_plein+213-_vox_draw
        dw t_plein+210-_vox_draw
        dw t_plein+207-_vox_draw
        dw t_plein+204-_vox_draw
        dw t_plein+201-_vox_draw
        dw t_plein+198-_vox_draw
        dw t_plein+195-_vox_draw
        dw t_plein+192-_vox_draw
        dw t_plein+189-_vox_draw
        dw t_plein+186-_vox_draw
        dw t_plein+183-_vox_draw
        dw t_plein+180-_vox_draw
        dw t_plein+177-_vox_draw
        dw t_plein+174-_vox_draw
        dw t_plein+171-_vox_draw
        dw t_plein+168-_vox_draw
        dw t_plein+165-_vox_draw
        dw t_plein+162-_vox_draw
        dw t_plein+159-_vox_draw
        dw t_plein+156-_vox_draw
        dw t_plein+153-_vox_draw
        dw t_plein+150-_vox_draw
        dw t_plein+147-_vox_draw
        dw t_plein+144-_vox_draw
        dw t_plein+141-_vox_draw
        dw t_plein+138-_vox_draw
        dw t_plein+135-_vox_draw
        dw t_plein+132-_vox_draw
        dw t_plein+129-_vox_draw
        dw t_plein+126-_vox_draw
        dw t_plein+123-_vox_draw
        dw t_plein+120-_vox_draw
        dw t_plein+117-_vox_draw
        dw t_plein+114-_vox_draw
        dw t_plein+111-_vox_draw
        dw t_plein+108-_vox_draw
        dw t_plein+105-_vox_draw
        dw t_plein+102-_vox_draw
        dw t_plein+99-_vox_draw
        dw t_plein+96-_vox_draw
        dw t_plein+93-_vox_draw
        dw t_plein+90-_vox_draw
        dw t_plein+87-_vox_draw
        dw t_plein+84-_vox_draw
        dw t_plein+81-_vox_draw
        dw t_plein+78-_vox_draw
        dw t_plein+75-_vox_draw
        dw t_plein+72-_vox_draw
        dw t_plein+69-_vox_draw
        dw t_plein+66-_vox_draw
        dw t_plein+63-_vox_draw
        dw t_plein+60-_vox_draw
        dw t_plein+57-_vox_draw
        dw t_plein+54-_vox_draw
        dw t_plein+51-_vox_draw
        dw t_plein+48-_vox_draw
        dw t_plein+45-_vox_draw
        dw t_plein+42-_vox_draw
        dw t_plein+39-_vox_draw
        dw t_plein+36-_vox_draw
        dw t_plein+33-_vox_draw
        dw t_plein+30-_vox_draw
        dw t_plein+27-_vox_draw
        dw t_plein+24-_vox_draw
        dw t_plein+21-_vox_draw
        dw t_plein+18-_vox_draw
        dw t_plein+15-_vox_draw
        dw t_plein+12-_vox_draw
        dw t_plein+9-_vox_draw
        dw t_plein+6-_vox_draw
        dw t_plein+3-_vox_draw
        dw t_plein+0-_vox_draw
f_code section code large align=1,1
; the kernel settings: (0x6530) = cam - 128 to patch everywhere, then its opposite; (0x6531) = kt
_vox_cams: push xde
        push xhl
        ld a,(0x6530)
        ld xhl,_vox_cam
        calr vc_1
        neg a
        calr vc_1
        pop xhl
        pop xde
        ret
vc_1:   ld xde,0
vc_2:   ld de,(xhl+)
        cp de,0
        ret z
        ld (xde+0x4f40),a
        jr vc_2
_vox_kts: push xbc
        push xde
        push xhl
        ld xhl,_vox_kt
        ld b,3
        ld c,(0x6531)
        sub c,5                 ; the first c: textured
        ld xde,0
vk_1:   ld de,(xhl+)
        ld wa,(xhl+)
        cp c,0
        jr z,vk_2
        dec 1,c
        ld (xde+0x4f40),wa
        inc 2,xhl
        djnz b,vk_1
        jr vk_3
vk_2:   ld wa,(xhl+)
        ld (xde+0x4f40),wa
        djnz b,vk_1
vk_3:   pop xhl
        pop xde
        pop xbc
        ret
; Sloped crests, after the picture: a step of 2 to 23 lines between two columns receives a triangle cut in the pixels of the
; higher column. XIZ summits, XDE bottom of the pair + 2, B columns left (even = left column), C previous summit (true one).
_vox_pente:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiz,0
        ld iz,(0x650c)
        sub iz,40
        ld xde,(0x6504)
        sub xde,3520
        add xde,176
        subw (0x6512),40
        ld b,40
        ld c,(xiz)
        jp pe_c
pe_z:   pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; the tiles opened by the slope: palette of the neighbouring pair. A = t, C = t + D, L = the other summit of the pair
pe_pal: cp l,a
        jr c,pe_l
        ld a,l
pe_l:   add a,7
        srl 3,a
        ld b,c
        add b,7
        srl 3,b
        sub b,a
        jr ule,pe_x
        ld h,0
        ld l,a
        sll 6,hl
        ld xiy,0
        ld iy,(0x6512)
        sub iy,hl
        add ix,iy
        extz xix
pe_q:   ld a,(xix)
        ld (xiy),a
        sub ix,64
        sub iy,64
        djnz b,pe_q
pe_x:   jp pe_f
f_ramc section code large align=1,1
pe_c:   ld a,(xiz)
        ld l,c
        sub l,a                 ; the step on the left
        cp l,24
        jr c,pe_1
        ld l,0
pe_1:   ld w,(xiz+1)
        cp b,1
        jr z,pe_0
        sub w,a                 ; the step on the right
        cp w,24
        jr c,pe_2
pe_0:   ld w,0
pe_2:   cp l,w
        jr nc,pe_g
        cp w,2
        jr nc,pe_d
pe_n:   ld c,a
pe_s:   inc 1,xiz
        djnz b,pe_p
        jp pe_z
pe_p:   bit 0,b
        jrl nz,pe_c
        add xde,176
        incw 2,(0x6512)
        jrl pe_c
pe_g:   cp l,2
        jrl c,pe_n
        ld w,l
        push bc
        calr pe_dest
        jr nz,pe_g1
        inc 1,xiy
        ld xix,xiy
        sub xix,177
        calr pe_tri
        ld ix,-2                ; the left pair: its palettes
        ld l,(xiz+1)
        jp pe_pal
pe_g1:  ld xix,xiy
        inc 1,xix
        calr pe_tri
        jr pe_f
pe_d:   push bc
        calr pe_dest
        add xhl,pe_m2-pe_m1
        bit 0,b
        jr nz,pe_d1
        ld xix,xiy
        inc 1,xiy
        calr pe_tri
        jr pe_f
pe_d1:  ld xix,xiy
        add xix,177
        calr pe_tri
        ld ix,2
        ld l,(xsp)              ; C pushed: the true summit of the left column of the pair
        jp pe_pal
pe_f:   ld a,(xiz)
        ld (xiz),c              ; for the erasing
        pop bc
        ld c,a
        jrl pe_s
; A = t, W = D -> XIY line t of the pair (+ 2), XHL masks, C = t + D; Z: left column
pe_dest: ld h,0
        ld l,a
        add hl,hl
        extz xhl
        ld xiy,xde
        sub xiy,xhl
        ld l,w
        ld h,24
        mul hl,h
        extz xhl
        add xhl,pe_m1
        ld c,a
        add c,w
        bit 0,b
        ret
pe_tri: ld qa,a
pe_t:   ld a,(xhl+)
        db 0xc4,0xf1,0xc1
        db 0xf4,0xf5,0x41
        djnz w,pe_t
        ld a,qa
        ret
f_code section code large align=1,1
pe_m1:
        db 0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xf0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xfc,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xfc,0xf0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xfc,0xf0,0xf0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xfc,0xfc,0xf0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xfc,0xfc,0xf0,0xf0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xf0,0xf0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xf0,0xf0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xfc,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00,0x00
        db 0xff,0xff,0xff,0xfc,0xfc,0xfc,0xfc,0xfc,0xfc,0xf0,0xf0,0xf0,0xf0,0xf0,0xf0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0xc0,0x00
pe_m2:
        db 0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x0f,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x3f,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x3f,0x0f,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x3f,0x0f,0x0f,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x3f,0x3f,0x0f,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0x3f,0x3f,0x0f,0x0f,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x0f,0x0f,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x0f,0x0f,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x3f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x00,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x00,0x00
        db 0xff,0xff,0xff,0x3f,0x3f,0x3f,0x3f,0x3f,0x3f,0x0f,0x0f,0x0f,0x0f,0x0f,0x0f,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x03,0x00
        end
