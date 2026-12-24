; mur.asm - SECTEURS : the columns of one wall (hot code, in RAM, section f_ramc). The same integer computation as
; modele.py (image: dda, the column loop, draw), step by step.
;
; in (0x5800, set by render() in main.c) : 00 S1, 02 S2 (x 16, the wall's ends on the screen), 04 c0, 06 c1 (the columns
;   to draw), 08 iz (2^18 / z), 0A uz (u iz >> 8) at S1, 14 iz, 16 uz at S2 (interpolated per column) ; 0C Kc, 0E Kf,
;   10 Knc, 12 Knf : K = (h - eye) 5 of the sector's ceiling, floor and the neighbour's (portal), the heights per column
;   being y = 768 - ((K iz) >> 10) (lines x 16) ; 20 4 = plain wall, 6 = portal ; 22 the texture (RAM address: 16
;   columns x 64 bytes, colour x 0x55) ; 24 tb (the hidden plane's first tile) ; 26 det (1 : 40 columns of 4 px).
; RAM : 0x5900 the values per column (4 bytes: iz, uz ; the heights come from iz) ; 0x5A40 the events (det 1: 40 x 3 x
;   (iz, YT, YB), for the objects' masking) ; 0x5CC0 YT[80], 0x5D10 YB[80] (the window of
;   lines still open in each column) ; 0x5830.. temps.
        $MAXIMUM
        module mur
        public _mur, _efface
        extern large _sol1
f_ramc section code large align=1,1
_mur:   push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
; the floor (sol.asm) : 0x5870 = 0xFF its plane to look up at the 1st column with floor ; 0xFE none (det 0, floor above the eye)
        ld c,0xfe
        bit 0,(0x5826)
        jr z,mf0
        ld wa,(0x580e)
        cp wa,0
        jr ge,mf0
        ld c,0xff
mf0:    ld (0x5870),c
        ld wa,(0x5802)
        sub wa,(0x5800)
        ld (0x5830),wa
        ld wa,(0x5804)
        sll 4,wa
        add wa,8
        sub wa,(0x5800)
        ld (0x5832),wa
        ld wa,(0x5806)
        sub wa,(0x5804)
        ld (0x5834),wa
        ld wa,(0x5804)
        extz xwa
        sll 2,xwa
        ld xiy,xwa
        add xiy,0x5900
        ld xix,0x5808
        ld b,2
ma1:    push bc
        call eatt
        pop bc
        add xix,2
        add xiy,2
        djnz b,ma1
; ---------------------------------------------------------------- the columns c0 .. c1 - 1
; qbc = the column's first byte in the hidden plane, line 0 : det 0 (80 columns of 2 px) 0xA000 + (tb + (x >> 2) 12) 16
;   + (x & 2 ? 0 : 1), the nibble mask (0x5860) x & 1 ? 0x0F : 0xF0 ; det 1 (40 of 4 px) 0xA000 + (tb + (x >> 1) 12) 16
;   + (x & 1 ? 0 : 1). Stepped from column to column.
        ld hl,(0x5804)
        ld qde,hl
        ld wa,hl
        extz xwa
        sll 2,xwa
        ld xiz,xwa
        add xiz,0x5900
        ld a,(0x5826)
        cp a,0
        ld wa,hl
        jr z,cb0
        srl 1,wa
        jr cb1
cb0:    srl 2,wa
cb1:    ld bc,12
        mul xwa,bc
        add wa,(0x5824)
        sll 4,wa
        add wa,0xa000
        ld bc,wa
        ld a,(0x5826)
        cp a,0
        jr z,cb2
        bit 0,l
        jr nz,cb4
        inc 1,bc
        jr cb4
cb2:    bit 1,l
        jr nz,cb3
        inc 1,bc
cb3:    ld a,0xf0
        bit 0,l
        jr z,cb5
        ld a,0x0f
cb5:    ld (0x5860),a
cb4:    ld qbc,bc
; per column : bc = top, de = bot (the window still open), ix = rc, iy = rf = clamp((y + 7) >> 4, top, bot)
; qde = x (the column), kept through draw (it only touches bc, de as 16 bits, and pops xbc whole)
mc0:    ld wa,qde
        cp wa,(0x5806)
        jp ge,mx
        ld xhl,0
        ld hl,wa
        ld bc,0
        ld de,0
        ld a,(xhl+0x5d10)
        ld e,a
        ld a,(xhl+0x5cc0)
        ld c,a
        cp a,e
        jp uge,mnx
        ld a,0
        ld (0x5858),a
        ld (0x5862),de
; the heights from this column's iz : y = 768 - ((K iz) >> 10), K = (h - eye) 5 ; rc, rf = clamp((y + 7) >> 4, top, bot)
        ld hl,(xiz+0)
        ld wa,(0x580c)
        muls xwa,hl
        sra 8,xwa
        sra 2,xwa
        cpl wa
        add wa,769
        ld (0x5864),wa
        add wa,7
        sra 4,wa
        cp wa,bc
        jr ge,k1a
        ld wa,bc
k1a:    cp wa,de
        jr le,k1b
        ld wa,de
k1b:        ld ix,wa
        ld wa,(0x580e)
        muls xwa,hl
        sra 8,xwa
        sra 2,xwa
        cpl wa
        add wa,769
        add wa,7
        sra 4,wa
        cp wa,bc
        jr ge,k3a
        ld wa,bc
k3a:    cp wa,de
        jr le,k3b
        ld wa,de
k3b:        ld iy,wa
        call _sol1                      ; the floor : lines rf .. bot - 1 of this column -> its plane
        ld a,(0x5820)
        cp a,4
        jr nz,mp
; plain wall: rc .. rf, anchored at yc ; the column is closed
        ld wa,ix
        ld bc,iy
        ld de,(0x5864)
        call draw
        ld xhl,0
        ld hl,qde
        ld a,(0x5862)
        ld (xhl+0x5cc0),a
        ld b,a
        ld c,a
        call evt
        jp mnx
; portal: rnc = min(max(clamp(ync), rc), rf) ; rnf = max(min(clamp(ynf), rf), rnc) ; upper rc .. rnc, lower rnf .. rf
mp:
        ld wa,(0x5812)
        muls xwa,hl
        sra 8,xwa
        sra 2,xwa
        cpl wa
        add wa,769
        ld (0x5866),wa
        add wa,7
        sra 4,wa
        ld (0x5868),wa
        ld wa,(0x5810)
        muls xwa,hl
        sra 8,xwa
        sra 2,xwa
        cpl wa
        add wa,769
        add wa,7
        sra 4,wa
        cp wa,bc
        jr ge,k5a
        ld wa,bc
k5a:    cp wa,de
        jr le,k5b
        ld wa,de
k5b:        cp wa,ix
        jr ge,mp1
        ld wa,ix
mp1:    cp wa,iy
        jr le,mp2
        ld wa,iy
mp2:    ld hl,(0x5868)
        cp hl,bc
        jr ge,k7a
        ld hl,bc
k7a:    cp hl,de
        jr le,k7b
        ld hl,de
k7b:        cp hl,iy
        jr le,mp3
        ld hl,iy
mp3:    cp hl,wa
        jr ge,mp4
        ld hl,wa
mp4:    ld (0x5854),wa
        ld (0x5856),hl
        ld (0x584a),iy
        ld bc,wa
        ld wa,ix
        ld de,(0x5864)
        call draw
        ld wa,(0x5856)
        ld bc,(0x584a)
        ld de,(0x5866)
        call draw
        ld xhl,0
        ld hl,qde
        ld a,(0x5854)
        ld (xhl+0x5cc0),a
        ld a,(0x5856)
        ld (xhl+0x5d10),a
        ld c,a
        ld b,(0x5854)
        call evt
; next column: the first byte steps (det 1 : x odd -1, x even +193 ; det 0 : by x & 3 : 1 mask 0F, 2 -1 mask F0, 3 mask 0F,
; 0 +193 mask F0)
mnx:    add xiz,4
        inc 1,qde
        ld hl,qde
        ld bc,qbc
        bit 0,(0x5826)
        jr z,mn0
        bit 0,l
        jr z,mn1
        dec 1,bc
        jr mn3
mn1:    add bc,193
        jr mn3
mn0:    ld a,l
        and a,3
        jr z,mn2
        cp a,2
        jr z,mn5
        ld a,0x0f
        ld (0x5860),a
        jp mc0
mn5:    dec 1,bc
        jr mn4
mn2:    add bc,193
mn4:    ld a,0xf0
        ld (0x5860),a
mn3:    ld qbc,bc
        jp mc0
mx:     pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; ---- det 1 : the column's event (iz, YT, YB) after its window changed -> the first free of its 3 slots in
; 0x5A40 + x 12 (iz = 0 : free ; near to far). The 4th and later are dropped, except the one that CLOSES the column
; (YT >= YB : the plain wall at the back) : it replaces the 3rd, so an object behind that wall stays hidden. xhl = x, b = YT, c = YB.
evt:    bit 0,(0x5826)
        ret z
        ld xwa,xhl
        sll 2,xwa
        ld xix,xwa
        add xwa,xwa
        add xix,xwa
        add xix,0x5a40
        ld de,(xiz+0)
        ld wa,(xix)
        cp wa,0
        jr z,ev0
        add xix,4
        ld wa,(xix)
        cp wa,0
        jr z,ev0
        add xix,4
        ld wa,(xix)
        cp wa,0
        jr z,ev0
        cp b,c
        ret ult
ev0:    ld (xix),de
        ld (xix+2),b
        ld (xix+3),c
        ret
; ---- once per column, only if it draws a line: u = (uz << 8) / iz -> the texture column (u >> 2) & 15 -> its ROM page ;
; dv = 209715 / iz (texels 8.8 per line)
udv:    ld bc,(xiz+0)
        ld wa,(xiz+2)
        extz xwa
        sll 8,xwa
        div xwa,bc
        srl 2,wa
        and wa,15
        add wa,(0x5822)
; the light : level = min(3, (iz > 1365 ? 0 : iz > 682 ? 1 : iz > 409 ? 2 : 3) + the sector's (0x5828)) -> + level 64 pages (4 textures x 16)
        ld hl,(0x5828)
        cp bc,1366
        jr nc,lv0
        inc 1,hl
        cp bc,683
        jr nc,lv0
        inc 1,hl
        cp bc,410
        jr nc,lv0
        inc 1,hl
lv0:    cp hl,3
        jr le,lv1
        ld hl,3
lv1:    sll 6,hl
        add wa,hl
        extz xwa
        sll 8,xwa
        ld (0x586c),xwa
        ld xwa,209715
        div xwa,bc
        ld (0x5846),wa
        ld a,1
        ld (0x5858),a
        ret
; ---- the lines wa .. bc - 1 of the column, anchored at de (y x 16) : v = ((r0 16 + 8 - yA) dv) >> 4 ; the texel =
; the byte (v >> 8) & 0xFF of the column's ROM page (its 64 texels 4 times) : xhl = page | (v >> 8), c = v & 0xFF,
; per line add c,e / adc l,d (de = dv) : no indexed read
draw:   sub bc,wa
        ret le
        bit 0,(0x5858)
        jr nz,dr0
        push xwa
        push xbc
        call udv
        pop xbc
        pop xwa
dr0:    ld hl,wa
        sll 4,hl
        add hl,8
        sub hl,de
        ld de,(0x5846)
        muls xhl,de
        sra 4,xhl
        ld xix,0
        ld ix,qbc
        add ix,wa
        add ix,wa
        ld b,c
        ld c,l
        ld a,h
        ld xhl,(0x586c)
        ld l,a
        bit 0,(0x5826)
        jp nz,dq1
        ld w,(0x5860)
; per line: the texel (v >> 8) of the column, its nibble ORed into the cleared byte (unrolled x 4)
lg0:    bit 0,b
        jr z,lg2
        dec 1,b
        ld a,(xhl)
        and a,w
        or (xix),a
        add c,e
        adc l,d
        add xix,2
        jr lg0
lg2:    bit 1,b
        jr z,lg3
        ld a,(xhl)
        and a,w
        or (xix),a
        add c,e
        adc l,d
        ld a,(xhl)
        and a,w
        or (xix+2),a
        add c,e
        adc l,d
        add xix,4
lg3:    srl 2,b
        ret z
lg1:    ld a,(xhl)
        and a,w
        or (xix),a
        add c,e
        adc l,d
        ld a,(xhl)
        and a,w
        or (xix+2),a
        add c,e
        adc l,d
        ld a,(xhl)
        and a,w
        or (xix+4),a
        add c,e
        adc l,d
        ld a,(xhl)
        and a,w
        or (xix+6),a
        add c,e
        adc l,d
        add xix,8
        djnz b,lg1
        ret
dq1:    cp de,128
        jp c,pz0
; per line: the texel = the whole byte (4 px), stored (unrolled x 4)
        bit 0,b
        jr z,dq2
        ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        add xix,2
dq2:    bit 1,b
        jr z,dq4
        ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        ld a,(xhl)
        ld (xix+2),a
        add c,e
        adc l,d
        add xix,4
dq4:    srl 2,b
        ret z
dq3:    ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        ld a,(xhl)
        ld (xix+2),a
        add c,e
        adc l,d
        ld a,(xhl)
        ld (xix+4),a
        add c,e
        adc l,d
        ld a,(xhl)
        ld (xix+6),a
        add c,e
        adc l,d
        add xix,8
        djnz b,dq3
        ret
; det 1, a near wall (dv < 128 : a texel covers 2 lines or more) : one texel for 2 lines ; an odd count : the first line alone
pz0:    bit 0,b
        jr z,pz1
        ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        add xix,2
pz1:    srl 1,b
        ret z
        add de,de
        bit 0,b
        jr z,pz2
        ld a,(xhl)
        ld (xix),a
        ld (xix+2),a
        add c,e
        adc l,d
        add xix,4
pz2:    srl 1,b
        ret z
pz3:    ld a,(xhl)
        ld (xix),a
        ld (xix+2),a
        add c,e
        adc l,d
        ld a,(xhl)
        ld (xix+4),a
        ld (xix+6),a
        add c,e
        adc l,d
        add xix,8
        djnz b,pz3
        ret
; ---- one value: (xix) at S1, (xix+12) at S2 -> (xiy), (xiy+4), .. (n = (0x5834) columns) :
; a + sign floor(t m / W), m = |b - a|, t = t0 + 16 k : quotient and remainder stepped (Bresenham), no division per column
; 0x5836 sign, 0x5838 qs, 0x583a rs (16 m / W), 0x583c q0, 0x583e r0 (t0 m / W) ; W may be over 32767 : unsigned
eatt:   push xix
        push xiy
        push xiz
        ld de,(0x5830)
        ld hl,(xix+12)
        ld bc,1
        cp hl,(xix)
        jr ge,ea1
        ld hl,(xix)
        sub hl,(xix+12)
        ld bc,-1
        jr ea0
ea1:    sub hl,(xix)
ea0:    ld (0x5836),bc
        ld wa,hl
        extz xwa
        sll 4,xwa
        div xwa,de
        ld (0x5838),xwa
        ld wa,(0x5832)
        mul xwa,hl
        div xwa,de
        ld (0x583c),xwa
        ld de,(0x5838)
        ld bc,(0x5836)
        cp bc,0
        jr gt,ea2
        neg wa
        neg de
ea2:    add wa,(xix)
        ld iz,bc
        ld ix,(0x583e)
        ld hl,(0x583a)
        ld bc,(0x5834)
el:     ld (xiy),wa
        add xiy,4
        add wa,de
        add ix,hl
        jr c,el1
        cp ix,(0x5830)
        jr c,el2
el1:    sub ix,(0x5830)
        add wa,iz
el2:    djnz bc,el
        pop xiz
        pop xiy
        pop xix
        ret
; ---------------------------------------------------------------- the hidden plane's 240 tiles -> 0 ; the windows -> 0 .. 96
_efface:
        push xbc
        push xhl
        ld wa,(0x5824)
        extz xwa
        sll 4,xwa
        add xwa,0xa000
        ld xhl,xwa
        ld xwa,0
        ld (0x5871),a                   ; no floor plane yet
        ld b,240
ef1:    ld (xhl),xwa
        ld (xhl+4),xwa
        ld (xhl+8),xwa
        ld (xhl+12),xwa
        add xhl,16
        djnz b,ef1
        ld xhl,0x5a40
        ld b,30
ef4:    ld (xhl),xwa
        ld (xhl+4),xwa
        ld (xhl+8),xwa
        ld (xhl+12),xwa
        add xhl,16
        djnz b,ef4
        ld xhl,0x5cc0
        ld b,80
ef2:    ld (xhl+),a
        djnz b,ef2
        ld xhl,0x5d10
        ld a,96
        ld b,80
ef3:    ld (xhl+),a
        djnz b,ef3
        pop xhl
        pop xbc
        ret
        end
