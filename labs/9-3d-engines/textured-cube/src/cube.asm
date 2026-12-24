; cube.asm - CUBE_TEXTURE : a cube with TEXTURED faces, drawn by the TLCS-900 into the tiles of the hidden plane
; (hot code, in RAM, section f_ramc). The same integer computation as modele.py, step by step.
;
; in : 0x5400 ax, 0x5402 ay, 0x5404 az (0..1023), 0x5406 D (distance), 0x5408 tb (first tile of the plane),
;      0x540A mb (its map), 0x540C long: the plane's rectangle (4 bytes tc0, tc1, tr0, tr1: the tiles used last time).
; Screen units : X16 = columns of 2 px x 16 (80 columns), Y16 = lines x 16 (96 lines).
; RAM : 0x5420 X16[8], 0x5430 Y16[8], 0x5440 x[8], 0x5450 y[8], 0x5460 z[8] (rotated), 0x5470.. temps,
;       0x5500 TOP[80] and 0x56E0 BOT[80] (3 words per column: y16, u, v ; u, v = 0..4095 = the texel x 256),
;       0x5900 the 12 textures (256 bytes: u * 16 + v, colour x 0x55).
        $MAXIMUM
        module cube
        public _render_asm
        extern large _SN
f_ramc section code large align=1,1
_render_asm:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
; ---------------------------------------------------------------- A: the 8 vertices (rotate x, then y, then z; project)
; the 3 axes (64, 0, 0), (0, 64, 0), (0, 0, 64) rotated (x, then y, then z) -> 0x54c0 + 6 k (x, y, z)
        ldb (0x5470),0
vx:     ld wa,0
        ld (0x5472),wa
        ld (0x5474),wa
        ld (0x5476),wa
        ld xhl,0
        ld l,(0x5470)
        add hl,hl
        ld wa,64
        ld (xhl+0x5472),wa
        ld wa,(0x5400)
        ld xix,0x5474
        ld xiy,0x5476
        call rotp
        ld wa,(0x5402)
        ld xix,0x5476
        ld xiy,0x5472
        call rotp
        ld wa,(0x5404)
        ld xix,0x5472
        ld xiy,0x5474
        call rotp
        ld xhl,0
        ld l,(0x5470)
        ld wa,6
        mul xhl,wa
        ld wa,(0x5472)
        ld (xhl+0x54c0),wa
        ld wa,(0x5474)
        ld (xhl+0x54c2),wa
        ld wa,(0x5476)
        ld (xhl+0x54c4),wa
        ld a,(0x5470)
        inc 1,a
        ld (0x5470),a
        cp a,3
        jp nz,vx
; vertex i = the sum of +- the axes (bit k of i: +)
        ldb (0x5470),0
va:     ld b,(0x5470)
        ld hl,0
        bit 0,b
        jr z,vs1
        add hl,(0x54c0)
        jr ve1
vs1:    sub hl,(0x54c0)
ve1:
        bit 1,b
        jr z,vs2
        add hl,(0x54c6)
        jr ve2
vs2:    sub hl,(0x54c6)
ve2:
        bit 2,b
        jr z,vs3
        add hl,(0x54cc)
        jr ve3
vs3:    sub hl,(0x54cc)
ve3:
        ld (0x5472),hl
        ld hl,0
        bit 0,b
        jr z,vs4
        add hl,(0x54c2)
        jr ve4
vs4:    sub hl,(0x54c2)
ve4:
        bit 1,b
        jr z,vs5
        add hl,(0x54c8)
        jr ve5
vs5:    sub hl,(0x54c8)
ve5:
        bit 2,b
        jr z,vs6
        add hl,(0x54ce)
        jr ve6
vs6:    sub hl,(0x54ce)
ve6:
        ld (0x5474),hl
        ld hl,0
        bit 0,b
        jr z,vs7
        add hl,(0x54c4)
        jr ve7
vs7:    sub hl,(0x54c4)
ve7:
        bit 1,b
        jr z,vs8
        add hl,(0x54ca)
        jr ve8
vs8:    sub hl,(0x54ca)
ve8:
        bit 2,b
        jr z,vs9
        add hl,(0x54d0)
        jr ve9
vs9:    sub hl,(0x54d0)
ve9:
        ld (0x5476),hl
        ld xhl,0
        ld l,(0x5470)
        add hl,hl
        ld wa,(0x5472)
        ld (xhl+0x5440),wa
        ld wa,(0x5474)
        ld (xhl+0x5450),wa
        ld wa,(0x5476)
        ld (xhl+0x5460),wa
        add wa,(0x5406)
        ld de,wa
        ld wa,(0x5472)
        ld bc,720
        muls xwa,bc
        divs xwa,de
        add wa,640
        ld (xhl+0x5420),wa
        ld wa,(0x5474)
        ld bc,1440
        muls xwa,bc
        divs xwa,de
        add wa,768
        ld (xhl+0x5430),wa
        ld a,(0x5470)
        inc 1,a
        ld (0x5470),a
        cp a,8
        jp nz,va
; ---------------------------------------------------------------- B: the rectangle of tiles (all 8 vertices)
        ld xhl,0x5420
        call mnmx
        sra 6,bc
        sra 6,de
        cp bc,0
        jr ge,rq1
        ld bc,0
rq1:    cp de,19
        jr le,rq2
        ld de,19
rq2:    ld (0x5478),c
        ld (0x5479),e
        ld xhl,0x5430
        call mnmx
        sra 7,bc
        sra 7,de
        cp bc,0
        jr ge,rq3
        ld bc,0
rq3:    cp de,11
        jr le,rq4
        ld de,11
rq4:    ld (0x547a),c
        ld (0x547b),e
; ---------------------------------------------------------------- C: clear the tiles of the rectangle
        ld a,(0x5478)
        ld (0x547c),a
cl0:    call tadr
        ld a,(0x547b)
        sub a,(0x547a)
        inc 1,a
        ld b,a
        ld xwa,0
cl1:    ld (xhl),xwa
        ld (xhl+4),xwa
        ld (xhl+8),xwa
        ld (xhl+12),xwa
        add xhl,16
        djnz b,cl1
        ld a,(0x547c)
        inc 1,a
        ld (0x547c),a
        cp a,(0x5479)
        jr ule,cl0
; ---------------------------------------------------------------- D: the map: the old rectangle -> 0, the new -> the tiles
        ld xiz,(0x540c)
        ld b,(xiz+0)
        ld c,(xiz+1)
        ld d,(xiz+2)
        ld e,(xiz+3)
        ld a,0
        call mrect
        ld b,(0x5478)
        ld c,(0x5479)
        ld d,(0x547a)
        ld e,(0x547b)
        ld a,1
        call mrect
        ld a,(0x5478)
        ld (xiz+0),a
        ld a,(0x5479)
        ld (xiz+1),a
        ld a,(0x547a)
        ld (xiz+2),a
        ld a,(0x547b)
        ld (xiz+3),a
; ---------------------------------------------------------------- E: the 6 faces
        ld xiz,tfaces
fc:     call face
        add xiz,5
        cp xiz,tfaces+30
        jp nz,fc
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; the faces: P0, P1, P2, P3 (vertex i: x, y, z = +-64 by its bits 0, 1, 2), the first texture (die n: (n - 1) * 2)
tfaces:
        db 0, 1, 3, 2, 0
        db 5, 4, 6, 7, 10
        db 4, 0, 2, 6, 2
        db 1, 5, 7, 3, 8
        db 4, 5, 1, 0, 4
        db 2, 3, 7, 6, 6
; ---- (xix) = a, (xiy) = b, wa = the angle: a, b = (a c - b s) >> 14, (a s + b c) >> 14 ; c, s = SN (1.14)
rotp:   ld bc,wa
        add wa,256
        and wa,1023
        extz xwa
        add xwa,xwa
        ld xde,_SN
        add xde,xwa
        ld wa,(xde)
        ld (0x5480),wa
        ld wa,bc
        and wa,1023
        extz xwa
        add xwa,xwa
        ld xde,_SN
        add xde,xwa
        ld wa,(xde)
        ld (0x5482),wa
        ld wa,(xix)
        ld bc,(0x5480)
        muls xwa,bc
        ld xde,xwa
        ld wa,(xiy)
        ld bc,(0x5482)
        muls xwa,bc
        sub xde,xwa
        sra 14,xde
        ld (0x5484),de
        ld wa,(xix)
        ld bc,(0x5482)
        muls xwa,bc
        ld xde,xwa
        ld wa,(xiy)
        ld bc,(0x5480)
        muls xwa,bc
        add xde,xwa
        sra 14,xde
        ld (xiy),de
        ld wa,(0x5484)
        ld (xix),wa
        ret
; ---- 8 signed words at xhl -> bc = min, de = max
mnmx:   ld bc,(xhl)
        ld de,bc
        ld xix,xhl
        add xix,14
mm1:    add xhl,2
        ld wa,(xhl)
        cp wa,bc
        jr ge,mm2
        ld bc,wa
mm2:    cp wa,de
        jr le,mm3
        ld de,wa
mm3:    cp xhl,xix
        jr nz,mm1
        ret
; ---- xhl = the VRAM of tile column (0x547c), row tr0: 0xA000 + (tb + tc * 12 + tr0) * 16
tadr:   ld wa,0
        ld a,(0x547c)
        ld bc,12
        mul xwa,bc
        add wa,(0x5408)
        ld bc,0
        ld c,(0x547a)
        add wa,bc
        sll 4,wa
        add wa,0xa000
        ld xhl,0
        ld hl,wa
        ret
; ---- the map entries of the rectangle b..c (tile columns), d..e (rows): a = 0 -> 0, else the tile tb + tc * 12 + tr
mrect:  ld (0x5486),a
        cp b,c
        ret ugt
        cp d,e
        ret ugt
        ld a,c
        sub a,b
        inc 1,a
        ld (0x54ee),a
        ld xhl,0
        ld hl,(0x540a)
        ld wa,0
        ld a,d
        sll 6,wa
        add hl,wa
        ld wa,0
        ld a,b
        add wa,wa
        add hl,wa
        ld iy,0
        ld wa,0
        ld (0x54ea),wa
        ld (0x54ec),wa
        ld a,(0x5486)
        cp a,0
        jr z,mr0
        ld wa,1
        ld (0x54ea),wa
        ld wa,12
        ld (0x54ec),wa
        ld a,b
        ld w,0
        push bc
        ld bc,12
        mul xwa,bc
        pop bc
        add wa,(0x5408)
        ld bc,0
        ld c,d
        add wa,bc
        ld iy,wa
; the rows d..e: (0x54ee) entries, + 12 per column, + 1 per row (0 everywhere for the old rectangle)
mr0:    ld xix,xhl
        ld wa,iy
        ld b,(0x54ee)
mr1:    ld (xix),wa
        add xix,2
        add wa,(0x54ec)
        djnz b,mr1
        add xhl,64
        add iy,(0x54ea)
        inc 1,d
        cp d,e
        jr ule,mr0
        ret
; ---------------------------------------------------------------- one face (xiz -> its 5 bytes)
; 0x5488.. : X16 of P0..P3 (4 words), 0x5490.. : Y16 of P0..P3, 0x5498 the texture (long), 0x549c..: temps
face:   ld b,0
fq:     ld xhl,0
        ld l,b
        ld a,(xiz+l)
        ld xde,0
        ld e,a
        add de,de
        add hl,hl
        ld wa,(xde+0x5420)
        ld (xhl+0x5488),wa
        ld wa,(xde+0x5430)
        ld (xhl+0x5490),wa
        inc 1,b
        cp b,4
        jr nz,fq
; visible if (X1 - X0)(Y3 - Y0) - (Y1 - Y0)(X3 - X0) > 0
        ld wa,(0x548a)
        sub wa,(0x5488)
        ld bc,(0x5496)
        sub bc,(0x5490)
        muls xwa,bc
        ld xde,xwa
        ld wa,(0x5492)
        sub wa,(0x5490)
        ld bc,(0x548e)
        sub bc,(0x5488)
        muls xwa,bc
        sub xde,xwa
        jp le,fx
; lit if -Sx - Sy - 2 Sz > 300 (S: the sums of the 4 rotated vertices)
        ld de,0
        ld b,0
fl:     ld xhl,0
        ld l,b
        ld a,(xiz+l)
        ld xhl,0
        ld l,a
        add hl,hl
        ld wa,(xhl+0x5440)
        sub de,wa
        ld wa,(xhl+0x5450)
        sub de,wa
        ld wa,(xhl+0x5460)
        sub de,wa
        sub de,wa
        inc 1,b
        cp b,4
        jr nz,fl
        ld a,(xiz+4)
        cp de,300
        jr le,fl1
        inc 1,a
fl1:    ld c,a
        ld xwa,0
        ld w,c
        add xwa,0x5900
        ld (0x5498),xwa
; the 4 edges -> TOP / BOT
        ldb (0x549c),0
fe:     call edge
        ld a,(0x549c)
        inc 1,a
        ld (0x549c),a
        cp a,4
        jr nz,fe
; the columns: from the leftmost to the rightmost vertex
        ld xhl,0x5488
        ld bc,(xhl)
        ld de,bc
fm1:    add xhl,2
        ld wa,(xhl)
        cp wa,bc
        jr ge,fm2
        ld bc,wa
fm2:    cp wa,de
        jr le,fm3
        ld de,wa
fm3:    cp xhl,0x548e
        jr nz,fm1
        ld wa,bc
        sub wa,8
        call cd16
        cp wa,0
        jr ge,fm4
        ld wa,0
fm4:    ld (0x549e),wa
        ld wa,de
        sub wa,8
        call cd16
        cp wa,80
        jr le,fm5
        ld wa,80
fm5:    ld (0x54a0),wa
fsp:    ld wa,(0x549e)
        cp wa,(0x54a0)
        jp ge,fx
        call span
        ld wa,(0x549e)
        inc 1,wa
        ld (0x549e),wa
        jp fsp
fx:     ret
; ---- wa = ceil(wa / 16)
cd16:   neg wa
        sra 4,wa
        neg wa
        ret
; ---- edge (0x549c) = e: from P[e] to P[(e + 1) & 3]; u, v of the corners: 0, 4095
; 0x54a2 Xa, 0x54a4 Ya, 0x54a6 ua, 0x54a8 va, 0x54aa Xb, 0x54ac Yb, 0x54ae ub, 0x54b0 vb, 0x54b2 dst (long), 0x54b6 W,
; 0x54b8 x, 0x54ba x1
edge:   ld a,(0x549c)
        ld xix,0x54a2
        call epnt
        ld a,(0x549c)
        inc 1,a
        and a,3
        ld xix,0x54aa
        call epnt
        ld wa,(0x54aa)
        cp wa,(0x54a2)
        ret z
        ld xbc,0x5500
        jr gt,ed1
; going left: bottom chain, the ends swapped
        ld xbc,0x56e0
        ld xwa,(0x54a2)
        ld xde,(0x54aa)
        ld (0x54aa),xwa
        ld (0x54a2),xde
        ld xwa,(0x54a6)
        ld xde,(0x54ae)
        ld (0x54ae),xwa
        ld (0x54a6),xde
ed1:    ld (0x54b2),xbc
        ld wa,(0x54aa)
        sub wa,(0x54a2)
        ld (0x54b6),wa
        ld wa,(0x54a2)
        sub wa,8
        call cd16
        cp wa,0
        jr ge,ed2
        ld wa,0
ed2:    ld (0x54b8),wa
        ld wa,(0x54aa)
        sub wa,8
        call cd16
        cp wa,80
        jr le,ed3
        ld wa,80
ed3:    ld (0x54ba),wa
        sub wa,(0x54b8)
        ret le
        ld (0x54be),wa
; t0 = x0 * 16 + 8 - Xa ; each of y, u, v: a + sign (t m / W) with m = |b - a|, t = t0 + 16 k : quotient and
; remainder stepped (Bresenham), so exactly the division of the model, without a division per column
        ld wa,(0x54b8)
        sll 4,wa
        add wa,8
        sub wa,(0x54a2)
        ld (0x54bc),wa
        ld wa,(0x54b8)
        ld bc,6
        mul xwa,bc
        ld xiy,(0x54b2)
        add xiy,xwa
        ld xix,0x54a4
        call eatt
        add xiy,2
        ld xix,0x54a6
        call eatt
        add xiy,2
        ld xix,0x54a8
        jp eatt
; one attribute: (xix) = a, (xix+8) = b -> the words (xiy), (xiy+6), .. (n = (0x54be) columns)
; 0x54e0 sign, 0x54e2 qs, 0x54e4 rs (16 m / W), 0x54e6 q0, 0x54e8 r0 (t0 m / W)
eatt:   push xiy
        push xiz
        ld de,(0x54b6)
        ld hl,(xix+8)
        sub hl,(xix)
        ld bc,1
        jr ge,ea1
        neg hl
        ld bc,-1
ea1:    ld (0x54e0),bc
        ld wa,hl
        sll 4,wa
        extz xwa
        div xwa,de
        ld (0x54e2),xwa
        ld wa,(0x54bc)
        mul xwa,hl
        div xwa,de
        ld (0x54e6),xwa
        ld de,(0x54e2)
        ld bc,(0x54e0)
        cp bc,0
        jr gt,ea2
        neg wa
        neg de
ea2:    add wa,(xix)
        ld iz,bc
        ld ix,(0x54e8)
        ld hl,(0x54e4)
        ld bc,(0x54be)
el:     ld (xiy),wa
        add xiy,6
        add wa,de
        add ix,hl
        cp ix,(0x54b6)
        jr c,el2
        sub ix,(0x54b6)
        add wa,iz
el2:    djnz bc,el
        pop xiz
        pop xiy
        ret
; point a (0..3) of the face -> (xix) X16, Y16, u, v
epnt:   ld c,a
        ld xhl,0
        ld l,a
        add hl,hl
        ld wa,(xhl+0x5488)
        ld (xix+0),wa
        ld wa,(xhl+0x5490)
        ld (xix+2),wa
        ld wa,0
        cp c,1
        jr z,ep1
        cp c,2
        jr nz,ep2
ep1:    ld wa,4095
ep2:    ld (xix+4),wa
        ld wa,0
        cp c,2
        jr z,ep3
        cp c,3
        jr nz,ep4
ep3:    ld wa,4095
ep4:    ld (xix+6),wa
        ret
; ---------------------------------------------------------------- F: one column (0x549e) of the face: a vertical span
; 0x54c0 yT, uT, vT, 0x54c6 yB, uB, vB ; 0x54cc r0, 0x54ce n, 0x54d0 du, 0x54d2 dv
span:   ld wa,(0x549e)
        ld bc,wa
        add wa,wa
        add wa,bc
        add wa,wa
        extz xwa
        ld xix,xwa
        add xix,0x5500
        ld xiy,xwa
        add xiy,0x56e0
; r0 = max(0, (yT + 7) >> 4), r1 = min(96, (yB + 7) >> 4) (ceil((y - 8) / 16)) ; n = r1 - r0
        ld hl,(xix)
        ld wa,hl
        add wa,7
        sra 4,wa
        cp wa,0
        jr ge,sp1
        ld wa,0
sp1:    ld (0x54cc),wa
        ld de,(xiy)
        ld bc,de
        add bc,7
        sra 4,bc
        cp bc,96
        jr le,sp2
        ld bc,96
sp2:    sub bc,wa
        ret le
        ld (0x54ce),c
; off = r0 * 16 + 8 - yT ; dy = yB - yT ; du, dv = (delta * 16) / dy (0 if dy < 16)
        sll 4,wa
        add wa,8
        sub wa,hl
        ld (0x54d4),wa
        sub de,hl
        ld xhl,0
        cp de,16
        jr ge,sp3
        ld wa,(xix+2)
        ld bc,(xix+4)
        jr sp4
sp3:    ld wa,(xiy+2)
        sub wa,(xix+2)
        exts xwa
        sll 4,xwa
        divs xwa,de
        ld (0x54d0),wa
        ld wa,(xiy+4)
        sub wa,(xix+4)
        exts xwa
        sll 4,xwa
        divs xwa,de
        ld (0x54d2),wa
; the step: (du << 4) << 16 + dv
        exts xwa
        ld xhl,xwa
        ld wa,(0x54d0)
        sll 4,wa
        ld (0x54da),wa
        ldw (0x54d8),0
        add xhl,(0x54d8)
; the first line: u = uT + (off du) >> 4, v likewise
        ld wa,(0x54d4)
        ld bc,(0x54d0)
        muls xwa,bc
        sra 4,xwa
        add wa,(xix+2)
        ld (0x54dc),wa
        ld wa,(0x54d4)
        ld bc,(0x54d2)
        muls xwa,bc
        sra 4,xwa
        add wa,(xix+4)
        ld bc,wa
        ld wa,(0x54dc)
; Pk = (u << 4) << 16 + v
sp4:    sll 4,wa
        ld (0x54da),wa
        ldw (0x54d8),0
        ld xde,(0x54d8)
        ld wa,bc
        exts xwa
        add xde,xwa
; the destination: 0xA000 + (tb + (x >> 2) * 12) * 16 + r0 * 2 + (x & 2 ? 0 : 1) ; the mask: x & 1 ? 0x0F : 0xF0
        ld wa,(0x549e)
        srl 2,wa
        ld bc,wa
        add wa,wa
        add wa,bc
        sll 2,wa
        add wa,(0x5408)
        sll 4,wa
        add wa,0xa000
        ld bc,(0x54cc)
        add bc,bc
        add wa,bc
        ld xix,0
        ld ix,wa
        ld a,(0x549e)
        bit 1,a
        jr nz,sp5
        inc 1,xix
sp5:    ld c,0xf0
        bit 0,a
        jr z,sp6
        ld c,0x0f
sp6:    ld xiy,(0x5498)
        ld b,(0x54ce)
        ld wa,0
; per line: the texel (u >> 8 & 0xF0 | v >> 8), its nibble ORed into the cleared byte (unrolled x 2)
        bit 0,b
        jr z,sl0
        ld a,qd
        and a,0xf0
        or a,d
        ld a,(xiy+wa)
        and a,c
        or (xix),a
        add xde,xhl
        add xix,2
sl0:    srl 1,b
        ret z
sl:     ld a,qd
        and a,0xf0
        or a,d
        ld a,(xiy+wa)
        and a,c
        or (xix),a
        add xde,xhl
        ld a,qd
        and a,0xf0
        or a,d
        ld a,(xiy+wa)
        and a,c
        or (xix+2),a
        add xde,xhl
        add xix,4
        djnz b,sl
        ret
        end
