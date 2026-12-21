; vox.asm - written by tools/gen_vox.py (VOXEL_LISIBLE), do not edit.
        $MAXIMUM
        module vox
        public _vox_draw, _vox_end, _vox_run, _vox_cam, _vox_hm, v_dessin, v_ciel, v_new, l_loop, r_loop, r_att, v_next, v_loin
f_code section code large align=1,1
_vox_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiy,(0x6504)
        add xiy,129             ; left half of the first tile, middle of the column
        ldw (0x6510),40
        ld xhl,0x6680           ; aucun bord connu
        ld xwa,0x80808080
        ld b,8
v_vide: ld (xhl+),xwa
        ld (xhl+),xwa
        ld (xhl+),xwa
        ld (xhl+),xwa
        djnz b,v_vide
        ld (0x657e),0
v_col:  incb 1,(0x657e)
        ld a,(0x657e)
        and a,3
        cp a,1
        jr nz,pj0
        calr v_temps
pj0:    ld xbc,0x2d0000
        ld xhl,(0x6508)
        ld xix,(xhl+)
        ld (0x6508),xhl
hm0:    ld xwa,0x210000
        ld xhl,xix
        bit 0,iy
        jrl z,v_right
        add xhl,xix             ; start: 6 texels
        add xhl,xix
        add xhl,xhl
        add xhl,(0x6500)
        add xix,xix
        ld xiz,0x00004400
        ld xde,0
        push de                 ; end of the list
cg:     ld c,0x55
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s0
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e0
        push de
        push iz
        ld e,a
e0:    ld c,0
        ld iz,(xbc)
c0:    ld c,0x55
s0:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s1
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e1
        push de
        push iz
        ld e,a
e1:    ld c,2
        ld iz,(xbc)
c1:    ld c,0x55
s1:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s2
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e2
        push de
        push iz
        ld e,a
e2:    ld c,4
        ld iz,(xbc)
c2:    ld c,0x55
s2:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s3
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e3
        push de
        push iz
        ld e,a
e3:    ld c,6
        ld iz,(xbc)
c3:    ld c,0x55
s3:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s4
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e4
        push de
        push iz
        ld e,a
e4:    ld c,8
        ld iz,(xbc)
c4:    ld c,0x55
s4:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s5
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e5
        push de
        push iz
        ld e,a
e5:    ld c,10
        ld iz,(xbc)
c5:    ld c,0x55
s5:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s6
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e6
        push de
        push iz
        ld e,a
e6:    ld c,12
        ld iz,(xbc)
c6:    ld c,0x55
s6:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s7
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e7
        push de
        push iz
        ld e,a
e7:    ld c,14
        ld iz,(xbc)
c7:    ld c,0x55
s7:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s8
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e8
        push de
        push iz
        ld e,a
e8:    ld c,16
        ld iz,(xbc)
c8:    ld c,0x55
s8:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s9
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e9
        push de
        push iz
        ld e,a
e9:    ld c,18
        ld iz,(xbc)
c9:    ld c,0x55
s9:
        ld (0x6570),xsp
        ld (0x6574),iz
        ld (0x6576),de
        add xix,xix
        jr v_loin
v_right:                        ; the right column resumes at the end of the near segment: 26 texels = (8 + 4 + 1) x 2
        add xix,xix             ; 2 d
        ld xhl,xix
        add xix,xix             ; 4 d
        add xhl,xix
        add xhl,xix             ; 10 d
        add xhl,xix
        add xhl,xix
        add xhl,xix
        add xhl,xix             ; 26 d
        add xhl,(0x6500)
        ld xsp,(0x6570)
        ld xiz,0
        ld iz,(0x6574)
        ld xde,0
        ld de,(0x6576)
cr:     ld c,0x55
v_loin:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s10
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e10
        push de
        push iz
        ld e,a
e10:    ld c,20
        ld iz,(xbc)
c10:    ld c,0x55
s10:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s11
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e11
        push de
        push iz
        ld e,a
e11:    ld c,22
        ld iz,(xbc)
c11:    ld c,0x55
s11:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s12
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e12
        push de
        push iz
        ld e,a
e12:    ld c,24
        ld iz,(xbc)
c12:    ld c,0x55
s12:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s13
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e13
        push de
        push iz
        ld e,a
e13:    ld c,26
        ld iz,(xbc)
c13:    ld c,0x55
s13:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s14
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e14
        push de
        push iz
        ld e,a
e14:    ld c,28
        ld iz,(xbc)
c14:    ld c,0x55
s14:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s15
        inc 1,qwa
        ld a,(xwa)
        dec 1,qwa
        cp a,e
        jr z,e15
        push de
        push iz
        ld e,a
e15:    ld c,30
        ld iz,(xbc)
c15:    ld c,0x55
s15:
        push xix
        add xix,xix
        add xix,(xsp)
        inc 4,xsp
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s16
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e16
        push de
        push iz
        ld e,a
e16:    ld c,32
        ld iz,(xbc)
c16:    ld c,0x55
s16:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s17
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e17
        push de
        push iz
        ld e,a
e17:    ld c,34
        ld iz,(xbc)
c17:    ld c,0x55
s17:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s18
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e18
        push de
        push iz
        ld e,a
e18:    ld c,36
        ld iz,(xbc)
c18:    ld c,0x55
s18:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s19
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e19
        push de
        push iz
        ld e,a
e19:    ld c,38
        ld iz,(xbc)
c19:    ld c,0x55
s19:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s20
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e20
        push de
        push iz
        ld e,a
e20:    ld c,40
        ld iz,(xbc)
c20:    ld c,0x55
s20:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s21
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e21
        push de
        push iz
        ld e,a
e21:    ld c,42
        ld iz,(xbc)
c21:    ld c,0x55
s21:
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s22
        inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        cp a,e
        jr z,e22
        push de
        push iz
        ld e,a
e22:    ld c,44
        ld iz,(xbc)
c22:    ld c,0x55
s22:
v_dessin:
        ld xhl,0
        ld hl,iz
        and l,0xe0
        ld a,(xhl+29)           ; lines covered
        ld xix,0
        ld ix,(xhl+30)          ; where to enter the run
        ld xbc,0
        ld (0x657f),a
        cp e,0
        jr z,v_plat
        ld (0x6578),88         ; the crest: above it = the sky
        ld w,0
        ld bc,(xsp)
        cp (0x657d),1
        jr z,v_plat
        calr w_bord
v_plat: ld (0x6578),a
        ld a,(0x657f)           ; how high the column goes, bevel included
        ld bc,(0x650c)          ; the old summit of this column in this tile set
        incw 1,(0x650c)
        ld w,(xbc)
        ld (xbc),a
        cp w,a
        jr ule,v_new
v_ciel: ld l,w                  ; the sky takes back what stuck out
        ld h,0
        sll 5,hl
        add hl,17408
        ld bc,(xhl+30)
        ld xiz,0
        ld iz,(0x657f)
        and iz,0xff
        sll 5,iz
        ld iz,(xiz+17438)
        ld w,a
        ld a,0
        ld (xiz),0x0e
        call xbc
        ld (xiz),0xbd
        ld a,w
v_new:  bit 0,iy
        jr z,r_init             ; right half of the tile (even byte): palettes are chosen too
        ld xiz,xsp              ; the list is read without popping it: its near part is used again on the right
l_loop: ld a,(xde+0x6560)       ; matiere -> 4 pixels
        ld hl,(xiz+)            ; the pass below stops at this row
        cp hl,17440
        jr c,l_last
        and l,0xe0
        ld bc,(xhl+30)
        ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        ld ix,bc
        ld a,(xhl+29)
        ld w,e
        ld de,(xiz+)
        cp a,(0x657d)
        jr nc,l_suit
        ld bc,(xiz)
        calr w_bord
l_suit: ld (0x6578),a
        jr l_loop
l_last:
        ld w,(0x6578)
        ld hl,(0x657a)
        incw 2,(0x657a)
        ld bc,(xhl)
        ld (xhl),a
        ld (xhl+1),w
        cp c,a
        jr nz,l_tout
        cp b,w
        jr nc,l_fini          ; it is all there
        ld l,b
        ld h,0
        sll 5,hl
        add hl,17408
        ld bc,(xhl+30)
        cp l,0
        jr nz,l_part
        cp h,68
        jr z,l_tout
l_part: ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        jr l_fini
l_tout: call xix
l_fini:
        dec 1,xiy
        jrl v_next
r_init: ld xbc,0                ; the top pass spills up to the tile of the higher crest of the two columns
        ld bc,(0x650c)
        ld l,(xbc-2)
        cp l,a
        jr ule,r_i3
        ld a,l
r_i3:   ld w,88
        sub w,a
        srl 3,w
        cp w,10
        jr ule,r_i1
        ld w,10
r_i1:   ld xiz,0x6520
        ld c,w
        ld b,0
        add bc,bc
        add iz,bc
        sll 5,bc
        add bc,(0x6512)
        ld qwa,bc
        incw 2,(0x6512)
        ldb (0x6516),22
r_loop: ld a,(xde+0x6560)
        pop hl
        cp hl,17440
        jr c,r_last
        ld w,l
        and w,31                ; first sample of the pass
        and l,0xe0
        ld bc,(xhl+30)
        ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        ld a,(xhl+29)
        ld ix,bc
        cp a,(xiz)
        jr nc,r_no
        push ix
        calr r_att
        pop ix
r_no:   dec 1,w
        ld (0x6516),w
        cp w,10
        jr c,r_meme             ; segment proche : la meme frontiere qu'a gauche
        ld w,e
        pop de
        cp a,(0x657d)
        jr nc,r_suit
        ld bc,(xsp)
        calr w_bord
r_suit: ld (0x6578),a
        jrl r_loop
r_meme: ld (0x6578),a
        pop de
        jrl r_loop
r_last: or hl,hl
        jr z,r_end0
        pop hl
        pop hl
r_end0:
        ld w,(0x6578)
        ld hl,(0x657a)
        incw 2,(0x657a)
        ld bc,(xhl)
        ld (xhl),a
        ld (xhl+1),w
        cp c,a
        jr nz,r_tout
        cp b,w
        jr nc,r_fini          ; it is all there
        ld l,b
        ld h,0
        sll 5,hl
        add hl,17408
        ld bc,(xhl+30)
        cp l,0
        jr nz,r_part
        cp h,68
        jr z,r_tout
r_part: ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        jr r_fini
r_tout: call xix
r_fini:
        ld a,0
        ld w,0
        calr r_att
        add xiy,177
v_next: decw 1,(0x6510)
        jrl nz,v_col
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; Sloped edge: the border (W above, E below) at height A was at A0 in the neighbouring column (table 0x6680, [W << 3 | E]
; -> height, column). If 2 <= |A0 - A| <= 15, a ramp of 4 pixels joins them. BC = bottom row of the pass below, (0x6578) =
; top of the one above. Returns A = solid top of the pass below, XIX = its entry in the run; 0x657f = A0 if it goes higher.
w_bord: ld d,w
        ld l,w
        sll 3,l
        or l,e
        add l,l
        or l,0x80
        ld h,0x66
        ld w,(0x657e)
        ex (xhl),wa
        ld l,(xhl)
        sub w,(0x657e)
        cp w,0xfe               ; the previous column, or the one before it
        jr c,w_non
        sub a,l
        jr c,w_bas
        cp a,16
        jr nc,w_non
        cp a,2
        jr c,w_non
        ld h,a
        add h,l
        cp h,(0x6578)
        jr ugt,w_non
        ld (0x657f),h
        push ix
        push hl
        ld w,a
        ld l,0x67
        calr w_trace
        pop hl
        pop ix
        ld a,l
        ret
w_non:  ld a,l
        ld d,0
        ret
w_bas:  neg a
        cp a,16
        jr nc,w_non
        cp a,2
        jr c,w_non
        ld w,a
        ld a,l
        sub a,w
        push hl
        ld l,a
        ld h,0
        sll 5,hl
        add hl,17439
        cp hl,bc
        jr nc,w_bas2
        pop hl
        jr w_non
w_bas2: and l,0xe0
        ld ix,(xhl+30)
        pop hl
        ld h,l
        ld l,0x68
        push ix
        push wa
        calr w_trace
        pop wa
        pop ix
        ret
; H = lines below the top of the bevel, W = lines, L = page of the masks, D / E = materials. D goes back to 0.
w_trace: ld c,h
        ld b,0
        add bc,bc
        ld ix,iy
        add ix,48
        sub ix,bc
        ld b,w
        ld h,l
        ld l,w
        sll 4,l
        ld a,d
        and a,3
        mul wa,0x55
        ld c,a
        ld d,0
        ld a,(xde+0x6560)
        xor a,c
        ld w,a
w_ligne: ld a,(xhl+)
        and a,w
        xor a,c
        ld (xix+),a
        inc 1,ix
        djnz b,w_ligne
        ret
; Every 4 columns: the time. When late, no more sloped edges (limit 1) for the rest of the picture.
; 0x6580 = start time of the picture, 0x6582 = address of the frame counter, 0x6584 = where to note the limit (tests). Nothing to keep here.
v_temps: ld xde,0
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
        ld c,(0x657e)
        mul bc,12
        add bc,20
        ld a,(0x657d)
        cp hl,bc
        jr le,v_t3
        ld a,1                  ; late: no more sloped edges
v_t3:   ld (0x657d),a
        ld de,(0x6584)
        incw 1,(0x6584)
        ld (xde),a
        ret
; the tiles whose middle is above line A. E = material, W = first sample
r_att:  cp a,(xiz)
        ret nc
        ld l,(xde+0x6568)       ; family << 5 | set << 6
        ld h,(0x6516)
        ld ix,qwa
        ld b,0x66
        inc 1,iz
r_a1:   ld c,(xiz+)             ; flat ground sample, clamped to those of the pass
        cp c,h
        jr ule,r_a2
        ld c,h
r_a2:   or c,l
        ld c,(xbc)
        ld (xix),c
        add ix,64
        cp a,(xiz+)
        jr c,r_a1
        dec 1,iz
        ld qwa,ix
        ret
_vox_run:
        ld (xiy-128),a
        ld (xiy-126),a
        ld (xiy-124),a
        ld (xiy-122),a
        ld (xiy-120),a
        ld (xiy-118),a
        ld (xiy-116),a
        ld (xiy-114),a
        ld (xiy-112),a
        ld (xiy-110),a
        ld (xiy-108),a
        ld (xiy-106),a
        ld (xiy-104),a
        ld (xiy-102),a
        ld (xiy-100),a
        ld (xiy-98),a
        ld (xiy-96),a
        ld (xiy-94),a
        ld (xiy-92),a
        ld (xiy-90),a
        ld (xiy-88),a
        ld (xiy-86),a
        ld (xiy-84),a
        ld (xiy-82),a
        ld (xiy-80),a
        ld (xiy-78),a
        ld (xiy-76),a
        ld (xiy-74),a
        ld (xiy-72),a
        ld (xiy-70),a
        ld (xiy-68),a
        ld (xiy-66),a
        ld (xiy-64),a
        ld (xiy-62),a
        ld (xiy-60),a
        ld (xiy-58),a
        ld (xiy-56),a
        ld (xiy-54),a
        ld (xiy-52),a
        ld (xiy-50),a
        ld (xiy-48),a
        ld (xiy-46),a
        ld (xiy-44),a
        ld (xiy-42),a
        ld (xiy-40),a
        ld (xiy-38),a
        ld (xiy-36),a
        ld (xiy-34),a
        ld (xiy-32),a
        ld (xiy-30),a
        ld (xiy-28),a
        ld (xiy-26),a
        ld (xiy-24),a
        ld (xiy-22),a
        ld (xiy-20),a
        ld (xiy-18),a
        ld (xiy-16),a
        ld (xiy-14),a
        ld (xiy-12),a
        ld (xiy-10),a
        ld (xiy-8),a
        ld (xiy-6),a
        ld (xiy-4),a
        ld (xiy-2),a
        ld (xiy+0),a
        ld (xiy+2),a
        ld (xiy+4),a
        ld (xiy+6),a
        ld (xiy+8),a
        ld (xiy+10),a
        ld (xiy+12),a
        ld (xiy+14),a
        ld (xiy+16),a
        ld (xiy+18),a
        ld (xiy+20),a
        ld (xiy+22),a
        ld (xiy+24),a
        ld (xiy+26),a
        ld (xiy+28),a
        ld (xiy+30),a
        ld (xiy+32),a
        ld (xiy+34),a
        ld (xiy+36),a
        ld (xiy+38),a
        ld (xiy+40),a
        ld (xiy+42),a
        ld (xiy+44),a
        ld (xiy+46),a
        ret
_vox_end:
_vox_cam:
        dw cg+1-_vox_draw
        dw cr+1-_vox_draw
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
        dw c15+1-_vox_draw
        dw c16+1-_vox_draw
        dw c17+1-_vox_draw
        dw c18+1-_vox_draw
        dw c19+1-_vox_draw
        dw c20+1-_vox_draw
        dw c21+1-_vox_draw
        dw c22+1-_vox_draw
        dw 0
_vox_hm:
        dw hm0+3-_vox_draw
        dw pj0+3-_vox_draw
        end
