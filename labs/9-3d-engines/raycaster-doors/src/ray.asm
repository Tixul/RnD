; ray.asm - RAYONS : the ray caster (hot code, in RAM, section f_ramc).
;
; _cast : one ray (DDA on the 32 x 32 map copied to 0x5D00, a byte per cell, 0 = empty).
;   in : 0x5400 word rpx, 0x5402 word rpy (8.8 cells), 0x5404 word rx, 0x5406 word ry (the direction, 1.0 = 256),
;        0x5408 long: the record to fill.
;   out (record): +0 y0, +1 y1 (= 96 - y0), +2 v0, +4 dv (8.8, texel = v >> 8), +8 pal, +9 side, +10 perp, +12 u, +13 t.
;   DLT[r] = 65536 / r: the distance between two grid lines; the tables Y0T, V0T, DVT, FOGT are indexed by perp >> 1.
;
; _pair : one tile column = two rays together, ONE WORD per screen line (w = the left ray, a = the right one),
;   5 segments: zeros, the taller wall alone, both, the taller alone, zeros (the walls are centred on line 48).
;   in : 0x5440 long dest (VRAM, contiguous tiles: a line is 2 bytes further), 0x5444 long base (a 256-byte texture block
;        + 128: the index is SIGNED), 0x5448 long dv (dvL << 16 | dvR), 0x5450 5 x (long v = vL << 16 | vR, byte mode,
;        byte count). Mode 0 zeros, 1 left, 2 right, 3 both. v's high byte = the texel's index in the block, minus 128.
        $MAXIMUM
        module ray
        public _cast, _render_asm, _snapr, _snaps, _yeux, _portes
        extern large _px
        extern large _py
        extern large _PORTX
        extern large _PORTY
        extern large _dt
        extern large _etx
        extern large _ety
        extern large _DLT
        extern large _PT
        extern large _OCOL
        extern large _ORNG
        extern large _obs
        extern large _rob
        extern large _sob
f_ramc section code large align=1,1
_cast:                                  ; (called by _render_asm only: no register saved)
        ld xiy,_DLT
        ld wa,(0x5404)
        bit 7,w
        jr nz,xneg
        ld bc,(0x54a2)
        ld xiz,1
        jr xgo
xneg:   neg wa
        ld bc,(0x54a0)
        ld xiz,-1
xgo:    add wa,wa
        ld ix,(xiy+wa)
        ld wa,ix
        mul xwa,bc
        srl 8,xwa
        ld hl,wa
        ld wa,(0x5406)
        bit 7,w
        jr nz,yneg
        ld bc,(0x54a6)
        ld xde,32
        jr ygo
yneg:   neg wa
        ld bc,(0x54a4)
        ld xde,-32
ygo:    add wa,wa
        ld iy,(xiy+wa)
        ld (0x5434),xde
        ld wa,iy
        mul xwa,bc
        srl 8,xwa
        ld de,wa
        ld xbc,(0x54a8)
        ld xwa,(0x5434)
; ---- the DDA: hl = sx, de = sy, ix = dx, iy = dy, xbc = the cell, xiz = kx, xwa = ky
r_dd:   cp hl,de
        jr nc,dyy
        add hl,ix
        add xbc,xiz
        cp (xbc),0
        jr z,r_dd
        cpb (xbc),128
        jp nc,dorx
        sub hl,ix
        ld xix,xbc
        sub xix,xiz
        ld a,(xix)
        and a,0x80
        ld (0x56c8),a
        ld xix,(0x5408)
        ldb (xix+9),0
        ld a,(0x5405)
        ld d,0
        bit 7,a
        jr nz,s0f
        ld d,15
s0f:    ld wa,(0x5406)
        ld e,(0x5402)
        jp hit
dyy:    add de,iy
        add xbc,xwa
        cp (xbc),0
        jr z,r_dd
        cpb (xbc),128
        jp nc,dory
        ld xix,xbc
        sub xix,xwa
        ld a,(xix)
        and a,0x80
        ld (0x56c8),a
        sub de,iy
        ld hl,de
        ld xix,(0x5408)
        ldb (xix+9),3
        ld a,(0x5407)
        ld d,0
        bit 7,a
        jr z,s1f
        ld d,15
s1f:    ld wa,(0x5404)
        ld e,(0x5400)
        jp hit
; ---- a DOOR cell (map 0x80 | orientation << 6 | number): the door is the plane at the middle of the cell, crossed
; by the steps of its orientation (0: x, 1: y); open = _rob+96+number (0 closed .. 255). Hit if the ray reaches the
; plane before leaving the cell AND the hit point (w8, along the door) >= open; then the texture column = w8 - open
; (the door slides into the wall), t = 9, no mirror. Else the DDA goes on (dpass). Temps: 0x56C0 the cell (4 bytes),
; 0x56C4 the low byte of the coordinate, 0x56C5 the number, 0x56C7 the opening, 0x56C8 "the cell before was a door", 0x56CA the distance.
dorx:   ld (0x56c0),xbc
        ld a,(xbc)
        bit 6,a
        jp nz,dpass
        and a,15
        ld (0x56c5),a
        ld wa,ix
        srl 1,wa
        ld bc,hl
        sub bc,ix
        add bc,wa
        cp bc,de
        jp nc,dpass
        ld (0x56ca),bc
        ld a,(0x5402)
        ld (0x56c4),a
        ld wa,(0x5406)
        call dw8
        call dopn
        jp c,dpass
        ld xbc,(0x56c0)
        ld xix,(0x5408)
        ldb (xix+9),0
        ld d,0
        ld wa,(0x5406)
        ld e,(0x5402)
        sub e,(0x56c7)
        ld hl,(0x56ca)
        jp hit
dory:   ld (0x56c0),xbc
        ld a,(xbc)
        bit 6,a
        jp z,dpass
        and a,15
        ld (0x56c5),a
        ld wa,iy
        srl 1,wa
        ld bc,de
        sub bc,iy
        add bc,wa
        cp bc,hl
        jp nc,dpass
        ld (0x56ca),bc
        ld a,(0x5400)
        ld (0x56c4),a
        ld wa,(0x5404)
        call dw8
        call dopn
        jp c,dpass
        ld xbc,(0x56c0)
        ld xix,(0x5408)
        ldb (xix+9),3
        ld d,0
        ld wa,(0x5404)
        ld e,(0x5400)
        sub e,(0x56c7)
        ld hl,(0x56ca)
        jp hit
dpass:  ld xbc,(0x56c0)
        ld xwa,(0x5434)
        jp r_dd
; w8 = the low byte of the coordinate along the door at distance bc (the same arithmetic as hit)
dw8:    bit 7,w
        jr nz,dwn
        mul xwa,bc
        srl 8,xwa
        add a,(0x56c4)
        ret
dwn:    neg wa
        mul xwa,bc
        srl 8,xwa
        ld w,(0x56c4)
        sub w,a
        ld a,w
        ret
; carry = a (w8) < the door's opening (through the gap); 0x56C7 = the opening
dopn:   ld xbc,0
        ld c,(0x56c5)
        add xbc,_rob+96
        ld c,(xbc)
        ld (0x56c7),c
        cp a,c
        ret
; ---- hl = perp, wa = the other component, e = the low byte of the other coordinate, d = 15 to mirror u
hit:    cp hl,8
        jr nc,p_ok
        ld hl,8
p_ok:   ld (xix+10),hl
        ld c,(xbc)
        bit 7,c
        jr z,hw
        ld c,10
        jr hd
hw:     ld b,(0x56c8)
        cp b,0
        jr z,hd
        ld c,12
hd:     dec 1,c
        ld (xix+13),c
        ld (0x543c),c
        ld bc,hl
        bit 7,w
        jr nz,su_n
        mul xwa,bc
        srl 8,xwa
        add a,e
        jr su_u
su_n:   neg wa
        mul xwa,bc
        srl 8,xwa
        ld w,e
        sub w,a
        ld a,w
su_u:   srl 4,a
        xor a,d
        ld (xix+12),a
; ---- the table (i = perp >> 1, at most 4095): 8 bytes y0, fog, v0, dv
        ld wa,hl
        srl 1,wa
        cp wa,4095
        jr c,t_ok
        ld wa,4095
t_ok:   extz xwa
        sll 3,xwa
        ld xiy,_PT
        add xiy,xwa
        ld a,(xiy)
        ld (xix+0),a
        ld c,96
        sub c,a
        ld (xix+1),c
        ld a,(xiy+1)
        add a,(xix+9)
        ld c,(0x543c)
        and c,1
        ld b,c
        sll 1,b
        add b,c
        sll 1,b
        add a,b
        ld (xix+8),a
        ld wa,(xiy+2)
        ld (xix+2),wa
        ld wa,(xiy+4)
        ld (xix+4),wa
        ret

; ---------------------------------------------------------------- _render_asm: the 20 tile columns of the hidden plane
; in : 0x5400/02 rpx, rpy; 0x5470 ax, 0x5472 ay (the direction of ray 0, x 16), 0x5474 ddx, 0x5476 ddy (per ray);
;      0x5478 word: the first tile of the plane; 0x547A word: its map (0x9000 / 0x9800).
; temps 0x547C..0x549F. Records L 0x5410, R 0x5420 (+14: v0 + the texture column bias).
_render_asm:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld wa,0
        ld a,(0x5400)
        ld (0x54a0),wa
        ld bc,256
        sub bc,wa
        ld (0x54a2),bc
        ld a,(0x5402)
        ld (0x54a4),wa
        ld bc,256
        sub bc,wa
        ld (0x54a6),bc
        ld xbc,0
        ld c,(0x5403)
        sll 5,bc
        ld a,(0x5401)
        add bc,wa
        ld xwa,0x5d00
        add xwa,xbc
        ld (0x54a8),xwa
        call objets
        call objmask
        ldb (0x547c),20
        ldb (0x54da),0
r_col:
        ld wa,(0x5470)
        sra 4,wa
        ld (0x5404),wa
        ld wa,(0x5472)
        sra 4,wa
        ld (0x5406),wa
        ld xwa,0x5410
        ld (0x5408),xwa
        call _cast
        call r_step
        ld wa,(0x5470)
        sra 4,wa
        ld (0x5404),wa
        ld wa,(0x5472)
        sra 4,wa
        ld (0x5406),wa
        ld xwa,0x5420
        ld (0x5408),xwa
        call _cast
        call r_step
        call colobj
        call pairc
        call objdraw
        ld a,(0x54da)
        inc 1,a
        ld (0x54da),a
        ld wa,(0x5478)
        add wa,12
        ld (0x5478),wa
        ld wa,(0x547a)
        add wa,2
        ld (0x547a),wa
        ld a,(0x547c)
        dec 1,a
        ld (0x547c),a
        jp nz,r_col
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
r_step: ld wa,(0x5470)
        add wa,(0x5474)
        ld (0x5470),wa
        ld wa,(0x5472)
        add wa,(0x5476)
        ld (0x5472),wa
        ret
sh4:    cp wa,0
        jr lt,sh4n
        srl 4,wa
        ret
sh4n:   neg wa
        srl 4,wa
        neg wa
        ret
; ---- one tile column: the taller wall T (smaller y0, xiy), the other S (xiz)
pairc:  ld a,(0x5410)
        ld b,(0x5420)
        ld xiy,0x5410
        ld xiz,0x5420
        ld c,1
        cp a,b
        jr ule,pt
        ld xiy,0x5420
        ld xiz,0x5410
        ld c,2
pt:     ld (0x5480),c
        ld a,(xiy+0)
        ld b,(xiz+0)
        ld w,a
        ld d,(0x54d8)
        and d,0xf8
        sub w,d
        ld (0x5481),w
        ld w,b
        sub w,a
        ld (0x5482),w
        ld w,96
        sub w,b
        sub w,b
        ld (0x5483),w
        ld w,95
        sub w,(0x54d8)
        and w,0xf8
        add w,8
        sub w,96
        add w,a
        ld (0x5484),w
        ld w,(0x54d8)
        srl 3,w
        ld (0x5485),w
        ld w,95
        sub w,(0x54d8)
        srl 3,w
        ld (0x5486),w
; the palette of the column (the nearer wall) and its map value
        ld a,(xiy+8)
        ld w,0
        sll 1,a
        ld (0x549d),a
        ld wa,(0x549c)
        and wa,0x1e00
        add wa,(0x5478)
        ld (0x549c),wa
; two IDENTICAL rays (a near wall: a texel spans both): one fetch per line
        ld a,(0x5410)
        cp a,(0x5420)
        jr nz,tx_n
        ld wa,(0x5412)
        cp wa,(0x5422)
        jr nz,tx_n
        ld wa,(0x5414)
        cp wa,(0x5424)
        jr nz,tx_n
        ld wa,(0x541c)
        cp wa,(0x542c)
        jr nz,tx_n
        jp sm
tx_n:
; the textures: same one = its block, else both columns into the scratch block (0x5C00)
        ld a,(0x541d)
        cp a,(0x542d)
        jr nz,tx2
        ld w,a
        ld a,0x80
        add w,0x58
        ld (0x54b0),wa
        ld a,(0x541c)
        ld b,(0x542c)
        jr txb
tx2:    ld w,(0x541d)
        ld a,(0x541c)
        sll 4,a
        add w,0x58
        ld xhl,0
        ld hl,wa
        ld xde,0x5c00
        call cp16
        ld w,(0x542d)
        ld a,(0x542c)
        sll 4,a
        add w,0x58
        ld hl,wa
        call cp16
        ld wa,0x5c80
        ld (0x54b0),wa
        ld a,0
        ld b,1
; the biases: the high byte of v = u * 16 + texel - 128 (the index register is signed)
txb:    sll 4,a
        xor a,0x80
        ld w,a
        ld a,0
        add wa,(0x5412)
        ld (0x541e),wa
        ld a,b
        sll 4,a
        xor a,0x80
        ld w,a
        ld a,0
        add wa,(0x5422)
        ld (0x542e),wa
; the v of the segments
        ld wa,(0x5424)
        ld (0x5488),wa
        ldw (0x548c),0
        ld wa,(0x5414)
        ld (0x548a),wa
        ld (0x548e),wa
        ld de,(xiy+14)
        ld bc,0
        ld c,(0x5482)
        ld wa,(xiy+4)
        mul xwa,bc
        add wa,de
        ld hl,wa
        ld c,(0x5483)
        ld wa,(xiy+4)
        mul xwa,bc
        add wa,hl
        ld bc,wa
        ld a,(0x5480)
        cp a,1
        jr nz,vr_t
        ld (0x5492),de
        ldw (0x5490),0
        ld (0x5496),hl
        ld wa,(xiz+14)
        ld (0x5494),wa
        ld (0x549a),bc
        ldw (0x5498),0
        jr vgo
vr_t:   ld (0x5490),de
        ldw (0x5492),0
        ld (0x5494),hl
        ld wa,(xiz+14)
        ld (0x5496),wa
        ld (0x5498),bc
        ldw (0x549a),0
; the drawing: xix = VRAM, xiy = the block + 128, xde = dvL:dvR, xiz = dvL:0
vgo:    ld wa,(0x5478)
        ld b,0
        ld c,(0x5485)
        add wa,bc
        sll 4,wa
        add wa,0xa000
        ld xix,0
        ld ix,wa
        ld xiy,0
        ld iy,(0x54b0)
        ld xde,(0x5488)
        ld xiz,(0x548c)
        ld b,(0x5481)
        call z0
        ld xhl,(0x5490)
        ld b,(0x5482)
        ld a,(0x5480)
        cp a,1
        jr nz,g1r
        call m1
        jr g2
g1r:    call m2
g2:     ld xhl,(0x5494)
        ld b,(0x5483)
        call m3
        ld xhl,(0x5498)
        ld b,(0x5482)
        ld a,(0x5480)
        cp a,1
        jr nz,g3r
        call m1
        jr g4
g3r:    call m2
g4:     ld b,(0x5484)
        call z0
; the map: ty0 zeros, the column's tiles, zeros
pmap:
        ld xhl,0
        ld hl,(0x547a)
        ld wa,0
        ld b,(0x5485)
        cp b,0
        jr z,mp1
mp0:    ld (xhl),wa
        add xhl,64
        djnz b,mp0
mp1:    ld wa,(0x549c)
        ld bc,0
        ld c,(0x5485)
        add wa,bc
        ld b,(0x5486)
        sub b,c
        inc 1,b
mp2:    ld (xhl),wa
        add xhl,64
        inc 1,wa
        djnz b,mp2
        ld wa,0
        ld b,11
        sub b,(0x5486)
        jr z,mp4
mp3:    ld (xhl),wa
        add xhl,64
        djnz b,mp3
mp4:    ret
sm:     ld a,(0x541d)
        ld w,a
        add w,0x58
        ld a,0x80
        ld (0x54b0),wa
        ld a,(0x541c)
        sll 4,a
        xor a,0x80
        ld w,a
        ld a,0
        add wa,(0x5412)
        ld hl,wa
        ld de,(0x5414)
        ld wa,(0x5478)
        ld b,0
        ld c,(0x5485)
        add wa,bc
        sll 4,wa
        add wa,0xa000
        ld xix,0
        ld ix,wa
        ld xiy,0
        ld iy,(0x54b0)
        ld b,(0x5481)
        call z0
        ld b,(0x5483)
        call m4
        ld b,(0x5484)
        call z0
        jp pmap
m4:     cp b,0
        ret z
        ld c,b
        srl 3,c
        jr z,m4r
m4q:
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        djnz c,m4q
m4r:    and b,7
        ret z
m4l:    ld a,(xiy+h)
        ld w,a
        ld (xix+),wa
        add hl,de
        djnz b,m4l
        ret
; ---------------------------------------------------------------- the objects (list built by the C: 0x54E0 count,
; 16-byte entries at 0x5500, far to near): +0 first ray, +1 last ray + 1, +2 u0 (8.8 at the first ray), +4 du per ray,
; +6 depth, +8 y0, +9 palette, +10 v0, +12 dv, +14 texture. 0x54DA = the column; 0x54D8 = the highest top of the column.
; ---- the columns each object spans: 0x5600 + 2c, bit k = object k (rays i0 .. i1 - 1 -> columns i0/2 .. (i1-1)/2)
objmask:
        ld xhl,0x5600
        ld wa,0
        ld b,20
mz:     ld (xhl+),wa
        djnz b,mz
        ld c,(0x54e0)
        cp c,0
        ret z
        ld xiz,0x5500
        ld de,1
mk:     ld xhl,0
        ld l,(xiz+0)
        srl 1,l
        ld b,(xiz+1)
        dec 1,b
        srl 1,b
        sub b,l
        inc 1,b
        add hl,hl
        add xhl,0x5600
mc:     ld wa,(xhl)
        or wa,de
        ld (xhl+),wa
        djnz b,mc
        add de,de
        add xiz,16
        djnz c,mk
        ret
; ---- the objects of this column in front of their wall (ray 2c or 2c+1) -> 0x54EE mask; 0x54D8 the highest top
colobj: ld a,(0x5410)
        ld b,(0x5420)
        cp a,b
        jr ule,c1
        ld a,b
c1:     ld (0x54d8),a
        ld xhl,0
        ld l,(0x54da)
        add hl,hl
        add xhl,0x5600
        ld bc,(xhl)
        ld (0x54ee),bc
        cp bc,0
        ret z
        ld d,(0x54da)
        sll 1,d
        ld xiz,0x5500
        ld hl,1
cl:     srl 1,bc
        jr nc,cn
        cp d,(xiz+0)
        jr c,cr
        ld wa,(xiz+6)
        cp wa,(0x541a)
        jr c,ck
cr:     inc 1,d
        cp d,(xiz+1)
        jr nc,cd
        ld wa,(xiz+6)
        cp wa,(0x542a)
        jr c,cd1
cd:     dec 1,d
        ld wa,(0x54ee)
        xor wa,hl
        ld (0x54ee),wa
        jr cn
cd1:    dec 1,d
ck:     ld a,(xiz+8)
        cp a,(0x54d8)
        jr nc,cn
        ld (0x54d8),a
cn:     add hl,hl
        add xiz,16
        cp bc,0
        jr nz,cl
        ret
objdraw:
        ld xiz,0x5500
od_l:   ld wa,(0x54ee)
        cp wa,0
        ret z
        srl 1,wa
        ld (0x54ee),wa
        jp nc,od_x
        ldb (0x54e4),255
        ldb (0x54e5),0
        ld d,(0x54da)
        sll 1,d
        ldb (0x54dd),1
        ld wa,(0x541a)
        ld (0x54e2),wa
        call od_ray
        ld d,(0x54da)
        sll 1,d
        inc 1,d
        ldb (0x54dd),0
        ld wa,(0x542a)
        ld (0x54e2),wa
        call od_ray
        ld b,(0x54e4)
        cp b,255
        jr z,od_x
        srl 3,b
        ld c,(0x54e5)
        srl 3,c
        sub c,b
        inc 1,c
        ld xhl,0
        ld hl,(0x547a)
        ld wa,0
        ld a,b
        sll 6,wa
        add hl,wa
        ld wa,(0x5478)
        ld de,0
        ld e,b
        add wa,de
        ld d,(xiz+9)
        sll 1,d
        add w,d
od_p:   ld (xhl),wa
        add xhl,64
        inc 1,wa
        djnz c,od_p
od_x:   add xiz,16
        jp od_l
; ---- the visible objects (rox/roy/rtex: the C's snapshot; 0x54E1 their count; 0x54F6/F8 cos, sin), far to near
objets: ldb (0x54e0),0
        ld a,(0x54e1)
        cp a,0
        ret z
        ld (0x54e9),a
        ld xix,_rob
        ld xiy,_rob+32
        ld xiz,_rob+64
ob_l:   ld wa,(xix+)
        sub wa,(0x5400)
        ld (0x5680),wa
        ld wa,(xiy+)
        sub wa,(0x5402)
        ld (0x5682),wa
        ld bc,(xiz+)
        ld (0x569e),bc
; far away (12 cells or more on an axis): at most 2 rays wide, in the darkest fog -> not drawn (4 multiplications saved)
        ld wa,(0x5680)
        bit 7,w
        jr z,ob_ax
        neg wa
ob_ax:  cp wa,0xc00
        jp nc,ob_n
        ld wa,(0x5682)
        bit 7,w
        jr z,ob_ay
        neg wa
ob_ay:  cp wa,0xc00
        jp nc,ob_n
        ld wa,(0x5680)
        ld bc,(0x54f6)
        muls xwa,bc
        sra 8,xwa
        ld de,wa
        ld wa,(0x5682)
        ld bc,(0x54f8)
        muls xwa,bc
        sra 8,xwa
        add de,wa
        cp de,96
        jp lt,ob_n
        cp de,8190
        jp ge,ob_n
        ld wa,(0x5682)
        ld bc,(0x54f6)
        muls xwa,bc
        sra 8,xwa
        ld hl,wa
        ld wa,(0x5680)
        ld bc,(0x54f8)
        muls xwa,bc
        sra 8,xwa
        sub hl,wa
        cp hl,de
        jp gt,ob_n
        ld wa,de
        neg wa
        cp hl,wa
        jp lt,ob_n
        ld (0x5696),de
        ld xwa,98304
        divs xwa,de
        ld (0x5688),wa
        ld wa,hl
        ld bc,485
        muls xwa,bc
        divs xwa,de
        add wa,320
        ld bc,(0x5688)
        sra 1,bc
        sub wa,bc
        ld (0x568a),wa
        ld hl,wa
        add wa,4103
        srl 4,wa
        sub wa,256
        cp wa,0
        jr ge,ob_i0
        ld wa,0
ob_i0:  ld (0x568c),wa
        ld wa,hl
        add wa,(0x5688)
        add wa,4103
        srl 4,wa
        sub wa,256
        cp wa,40
        jr le,ob_i1
        ld wa,40
ob_i1:  cp wa,(0x568c)
        jp le,ob_n
        ld (0x5691),a
        ld a,(0x568c)
        ld (0x5690),a
        ld xwa,65536
        ld bc,(0x5688)
        div xwa,bc
        ld (0x5694),wa
        ld wa,(0x568c)
        sll 4,wa
        add wa,8
        sub wa,(0x568a)
        ld bc,4096
        muls xwa,bc
        ld bc,(0x5688)
        divs xwa,bc
        ld (0x5692),wa
        ld xwa,0
        ld wa,(0x5696)
        srl 1,wa
        sll 3,xwa
        add xwa,_PT
        ld xhl,xwa
        ld a,(xhl)
        ld (0x5698),a
        ld a,(xhl+6)
        add a,12
        ld (0x5699),a
        ld wa,(xhl+2)
        ld (0x569a),wa
        ld wa,(xhl+4)
        ld (0x569c),wa
; insertion, far to near (by depth +6)
        ld xwa,0
        ld a,(0x54e0)
        sll 4,wa
        add xwa,0x5500
        ld xde,xwa
ob_s:   cp xde,0x5500
        jr z,ob_put
        ld xhl,xde
        sub xhl,16
        ld wa,(xhl+6)
        cp wa,(0x5696)
        jr nc,ob_put
        push xde
        call cp16
        pop xde
        sub xde,16
        jr ob_s
ob_put: ld xhl,0x5690
        call cp16
        ld a,(0x54e0)
        inc 1,a
        ld (0x54e0),a
ob_n:   ld a,(0x54e9)
        dec 1,a
        ld (0x54e9),a
        jp nz,ob_l
        ret
od_ray: cp d,(xiz+0)
        ret c
        cp d,(xiz+1)
        ret nc
        ld wa,(xiz+6)
        cp wa,(0x54e2)
        ret nc
        ld a,d
        sub a,(xiz+0)
        ld bc,0
        ld c,a
        ld wa,(xiz+4)
        mul xwa,bc
        add wa,(xiz+2)
        ld a,w
        cp a,15
        jr ule,od_c
        ld a,15
od_c:   ld (0x54e6),a
; the opaque rows of this texture column (ORNG): only rows k0 .. k1 - 1 are visited
        ld xhl,0
        ld l,(xiz+14)
        sll 5,hl
        ld wa,0
        ld a,(0x54e6)
        add wa,wa
        add hl,wa
        add xhl,_ORNG
        ld b,(xhl)
        ld c,(xhl+1)
        cp b,c
        ret nc
        ld (0x54e7),c
        ld wa,0
        ld w,b
        sub wa,(xiz+10)
        jr c,k0z
        jr z,k0z
        add wa,(xiz+12)
        sub wa,1
        extz xwa
        ld bc,(xiz+12)
        div xwa,bc
        jr k0d
k0z:    ld wa,0
k0d:    ld (0x56a0),wa
        ld wa,0
        ld w,(0x54e7)
        sub wa,(xiz+10)
        ret c
        ret z
        add wa,(xiz+12)
        sub wa,1
        extz xwa
        ld bc,(xiz+12)
        div xwa,bc
        ld c,(xiz+8)
        sll 1,c
        ld b,96
        sub b,c
        ld de,0
        ld e,b
        cp wa,de
        jr ule,k1ok
        ld wa,de
k1ok:   sub wa,(0x56a0)
        ret c
        ret z
        ld (0x56a2),a
        ld wa,(0x56a0)
        ld bc,(xiz+12)
        mul xwa,bc
        add wa,(xiz+10)
        ld hl,wa
        ld de,(xiz+12)
        ld xwa,0
        ld a,(0x54e6)
        sll 4,a
        ld w,(xiz+14)
        add xwa,_OCOL
        ld xiy,xwa
        ld a,(xiz+8)
        add a,(0x56a0)
        ld c,a
        ld wa,(0x5478)
        sll 4,wa
        add wa,0xa000
        ld xix,0
        ld ix,wa
        ld wa,0
        ld a,c
        add wa,wa
        add ix,wa
        ld wa,0
        ld a,(0x54dd)
        add ix,wa
        ld a,c
        cp a,(0x54e4)
        jr nc,o1
        ld (0x54e4),a
o1:     add a,(0x56a2)
        dec 1,a
        cp a,(0x54e5)
        jr c,o2
        ld (0x54e5),a
o2:     ld b,(0x56a2)
        srl 1,b
        jr nc,oe
        ld a,(xiy+h)
        or a,a
        jr z,o3
        ld (xix),a
o3:     inc 2,xix
        add hl,de
        or b,b
        ret z
oe:     ld a,(xiy+h)
        or a,a
        jr z,o4
        ld (xix),a
o4:     add hl,de
        ld a,(xiy+h)
        or a,a
        jr z,o5
        ld (xix+2),a
o5:     inc 4,xix
        add hl,de
        djnz b,oe
        ret
cp16:   ld xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xhl+)
        ld (xde+),xwa
        ld xwa,(xhl+)
        ld (xde+),xwa
        ret
z0:     cp b,0
        ret z
        ld wa,0
z0l:    ld (xix+),wa
        djnz b,z0l
        ret
m1:     cp b,0
        ret z
        ld a,0
        ld c,b
        srl 2,c
        jr z,m1r
m1q:
        ld w,(xiy+qh)
        ld (xix+),wa
        add xhl,xiz
        ld w,(xiy+qh)
        ld (xix+),wa
        add xhl,xiz
        ld w,(xiy+qh)
        ld (xix+),wa
        add xhl,xiz
        ld w,(xiy+qh)
        ld (xix+),wa
        add xhl,xiz
        djnz c,m1q
m1r:    and b,3
        ret z
m1l:
        ld w,(xiy+qh)
        ld (xix+),wa
        add xhl,xiz
        djnz b,m1l
        ret
m2:     cp b,0
        ret z
        ld w,0
        ld c,b
        srl 2,c
        jr z,m2r
m2q:
        ld a,(xiy+h)
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld (xix+),wa
        add hl,de
        ld a,(xiy+h)
        ld (xix+),wa
        add hl,de
        djnz c,m2q
m2r:    and b,3
        ret z
m2l:
        ld a,(xiy+h)
        ld (xix+),wa
        add hl,de
        djnz b,m2l
        ret
m3:     cp b,0
        ret z
        ld c,b
        srl 3,c
        jr z,m3r
m3q:
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        djnz c,m3q
m3r:    and b,7
        ret z
m3l:
        ld w,(xiy+qh)
        ld a,(xiy+h)
        ld (xix+),wa
        add xhl,xde
        djnz b,m3l
        ret
; ---- the object (and door) snapshots for the C: 56 words _obs -> _rob (the render), _rob -> _sob (the image shown)
_snapr: push xbc
        push xde
        push xhl
        ld xhl,_obs
        ld xde,_rob
        jr snp
_snaps: push xbc
        push xde
        push xhl
        ld xhl,_rob
        ld xde,_sob
snp:    ld bc,56
        ldirw (xde+),(xhl+)
        pop xhl
        pop xde
        pop xbc
        ret
; ---------------------------------------------------------------- _yeux (ROM): the eyes 0..3 glide toward their cell centre
; at 3 * dt per axis; out HL: bit i = eye i is ON its centre (the C picks its next cell).
f_code section code large align=1,1
_yeux:  push xbc
        push xde
        push xix
        push xiy
        push xiz
        ld wa,(_dt)
        ld de,wa
        add de,wa
        add de,wa
        ld wa,de
        neg wa
        ld (0x56b0),wa
        ldb (0x56b4),4
        ldw (0x56b6),1
        ldw (0x56b8),0
        ld xix,_obs
        ld xiy,_etx
        ld xiz,_ety
ye:     ld a,(xiy)
        ld w,a
        ld a,128
        sub wa,(xix)
        ld b,(xiz)
        ld c,128
        sub bc,(xix+32)
        ld hl,wa
        or hl,bc
        jr nz,ymv
        ld hl,(0x56b8)
        or hl,(0x56b6)
        ld (0x56b8),hl
        jr yn
ymv:    cp wa,de
        jr le,y1
        ld wa,de
y1:     cp wa,(0x56b0)
        jr ge,y2
        ld wa,(0x56b0)
y2:     add wa,(xix)
        ld (xix),wa
        ld wa,bc
        cp wa,de
        jr le,y3
        ld wa,de
y3:     cp wa,(0x56b0)
        jr ge,y4
        ld wa,(0x56b0)
y4:     add wa,(xix+32)
        ld (xix+32),wa
yn:     add xix,2
        add xiy,2
        add xiz,2
        ld wa,(0x56b6)
        add wa,wa
        ld (0x56b6),wa
        ld a,(0x56b4)
        dec 1,a
        ld (0x56b4),a
        jr nz,ye
        ld hl,(0x56b8)
        pop xiz
        pop xiy
        pop xix
        pop xde
        pop xbc
        ret
; ---------------------------------------------------------------- _portes (ROM): the doors open (+ 8 dt) when the player
; is in or next to their cell, else close (- 4 dt); 0 .. 255 in _obs + 96 (rendered from the copy _rob + 96).
_portes:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        ld d,(_px+1)
        ld e,(_py+1)
        ld a,(_dt)
        sll 3,a
        ld c,a
        srl 1,a
        ld b,a
        ldb (0x56b4),12
        ld xix,_PORTX
        ld xiy,_PORTY
        ld xhl,_obs+96
prt:    ld a,(xix+)
        sub a,d
        inc 1,a
        cp a,2
        jr ugt,pfar
        ld a,(xiy)
        sub a,e
        inc 1,a
        cp a,2
        jr ugt,pfar
        ld a,(xhl)
        add a,c
        jr nc,po1
        ld a,255
po1:    ld (xhl),a
        jr pnx
pfar:   ld a,(xhl)
        sub a,b
        jr nc,po2
        ld a,0
po2:    ld (xhl),a
pnx:    inc 1,xiy
        inc 1,xhl
        ld a,(0x56b4)
        dec 1,a
        ld (0x56b4),a
        jr nz,prt
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
        end
