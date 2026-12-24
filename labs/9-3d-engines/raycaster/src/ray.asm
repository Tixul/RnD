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
        public _cast, _render_asm
        extern large _DLT
        extern large _PT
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
        sub hl,ix
        ld xix,(0x5408)
        ldb (xix+9),0
        ld a,(0x5405)
        ld d,0
        bit 7,a
        jr nz,s0f
        ld d,15
s0f:    ld wa,(0x5406)
        ld e,(0x5402)
        jr hit
dyy:    add de,iy
        add xbc,xwa
        cp (xbc),0
        jr z,r_dd
        sub de,iy
        ld hl,de
        ld xix,(0x5408)
        ldb (xix+9),4
        ld a,(0x5407)
        ld d,0
        bit 7,a
        jr z,s1f
        ld d,15
s1f:    ld wa,(0x5404)
        ld e,(0x5400)
; ---- hl = perp, wa = the other component, e = the low byte of the other coordinate, d = 15 to mirror u
hit:    cp hl,8
        jr nc,p_ok
        ld hl,8
p_ok:   ld (xix+10),hl
        ld c,(xbc)
        dec 1,c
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
        sll 3,c
        add a,c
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
        ldb (0x547c),20
r_col:  ld wa,(0x5470)
        call sh4
        ld (0x5404),wa
        ld wa,(0x5472)
        call sh4
        ld (0x5406),wa
        ld xwa,0x5410
        ld (0x5408),xwa
        call _cast
        call r_step
        ld wa,(0x5470)
        call sh4
        ld (0x5404),wa
        ld wa,(0x5472)
        call sh4
        ld (0x5406),wa
        ld xwa,0x5420
        ld (0x5408),xwa
        call _cast
        call r_step
        call pairc
        ld wa,(0x5478)
        add wa,12
        ld (0x5478),wa
        ld wa,(0x547a)
        add wa,2
        ld (0x547a),wa
        ld a,(0x547c)
        dec 1,a
        ld (0x547c),a
        jr nz,r_col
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
        and w,7
        ld (0x5481),w
        ld w,b
        sub w,a
        ld (0x5482),w
        ld w,96
        sub w,b
        sub w,b
        ld (0x5483),w
        ld w,95
        sub w,a
        and w,0xf8
        add w,8
        sub w,96
        add w,a
        ld (0x5484),w
        ld w,a
        srl 3,w
        ld (0x5485),w
        ld w,95
        sub w,a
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
        end
