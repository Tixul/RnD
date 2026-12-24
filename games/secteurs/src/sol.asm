; sol.asm - SECTEURS : the TEXTURED FLOOR, Doom's way (visplanes + spans), det 1 only (40 columns of 4 px). The same
; integer computation as modele.py (image: the planes ; sol: the spans).
;
; mur.asm calls _sol1 for each column it draws: the floor of the sector walked is the lines rf .. bot - 1 of that column
; (under its wall or its portal's lower wall, never drawn again). They go into a PLANE (one per floor height and sector
; light ; a new one if the column is already taken and not adjoining). After all the walls, _sol turns each plane into
; horizontal SPANS (R_MakeSpans: per column, the rows that end / begin) and draws each span: on one line the floor is at
; one distance, so the texture steps by a constant (dU, dV) from column to column : 4 byte additions per texel, no
; division, no multiplication. The texture (gen.py, sol_tex.asm) : 0x240000 + light 64 Kio (3 lights), the byte at v << 8 | u.
; The light by distance (+ the sector's) : level 3 is not drawn (the gradient shows : fog, and time saved).
;
; RAM : 0x5870 the variables ; the planes 0..3 at 0x42A0 (after the C variables), 4..7 at 0x68A0 (8 x 88 : 0 H = eye - floor, 2 kf = (floor - eye) 5, 4 the light,
;   5 minx, 6 maxx, 8 top[40], 48 bot[40] (bot inclusive ; empty : top 0xFF, bot 0)) ; 0x59A0 DX[40], 0x59F0 DY[40] (the
;   column's direction, 40 c + (2k - 39) s >> 6 ...) ; 0x5C20 the spans' first column per line.
        $MAXIMUM
        module sol
        public _sol1, _sol
F_CUR   equ 0x5870          ; byte : the wall's plane : 0xFF to look up, 0xFE none
F_N     equ 0x5871          ; byte : the planes this image (efface : 0)
F_PTR   equ 0x5872          ; word : the wall's plane address
F_C     equ 0x5874          ; cos, sin (main.c, before sol)
F_S     equ 0x5876
F_PX    equ 0x5878          ; 32 px, 32 py (main.c) : 1 texel = 8 units
F_PY    equ 0x587a
F_SX    equ 0x587c          ; s >> 5, (-c) >> 5 : the step of DX, DY per column
F_SY    equ 0x587e
F_X1    equ 0x5880          ; byte : the span's first column
F_X2    equ 0x5881          ; byte : its last
F_NT    equ 0x5882          ; byte : texels left
F_X     equ 0x5883          ; byte : the column walked (makespans)
F_MN    equ 0x5884          ; byte : minx, maxx of the plane walked
F_MX    equ 0x5885
F_NP    equ 0x5886          ; byte : planes left
F_LV    equ 0x5887          ; byte : 0x24 + the light level
F_U     equ 0x5888
F_V     equ 0x588a
F_DU    equ 0x588c
F_DV    equ 0x588e
PLA     equ 0x5e00          ; planes 0..3 (0x5E00..0x5F5F)
PLB     equ 0x5f60          ; planes 4..7 (0x5F60..0x60BF) ; 0x60C0..0x65FF : the objects (the game)
PLS     equ 88
NPL     equ 8
DXT     equ 0x59a0
DYT     equ 0x59f0
SST     equ 0x5c20
; ------------------------------------------------------------------------------------------------ in RAM (mur's column)
f_ramc section code large align=1,1
; iy = rf, de = bot (the window's bottom), qde = x ; keeps all but wa
_sol1:  cp iy,de
        ret ge
        ld a,(F_CUR)
        cp a,0xfe
        ret z
        push xbc
        push xhl
        push xix
        cp a,0xff
        jr nz,va1
        call pfind
        cp a,0xfe
        jr z,vax
va1:    ld xix,0
        ld ix,(F_PTR)
        ld wa,qde
        extz xwa
        add xix,xwa
        ld a,(xix+8)
        cp a,0xff
        jr z,vae
        cp a,e
        jr z,vat
        call palloc
        cp a,0xfe
        jr z,vax
        ld xix,0
        ld ix,(F_PTR)
        ld wa,qde
        extz xwa
        add xix,xwa
vae:    ld a,e
        dec 1,a
        ld (xix+48),a
        ld xhl,0
        ld hl,(F_PTR)
        ld wa,qde
        cp a,(xhl+5)
        jr nc,vam
        ld (xhl+5),a
vam:    cp a,(xhl+6)
        jr c,vat
        ld (xhl+6),a
vat:    ld wa,iy
        ld (xix+8),a
vax:    pop xix
        pop xhl
        pop xbc
        ret
; ------------------------------------------------------------------------------------------------ in RAM (0x6600)
f_ramf section code large align=1,1
; ---- the plane at xiy -> its spans (xiz = SST)
mksp:   ld a,(xiy+5)
        ld w,(xiy+6)
        cp a,w
        ret ugt
        ld (F_MN),a
        ld (F_MX),w
        ld (F_X),a
        ld xix,xiy
        add xix,8
        extz wa
        extz xwa
        add xix,xwa
vk0:    ld a,(F_X)
        ld c,0xff
        ld b,0
        cp a,(F_MN)
        jr z,vk9
        ld c,(xix-1)
        ld b,(xix+39)
vk9:    ld e,0xff
        ld d,0
        cp a,(F_MX)
        jr ugt,vk1
        ld e,(xix)
        ld d,(xix+40)
vk1:    cp c,e
        jr nc,vk2
        cp b,c
        jr c,vk2
        ld a,c
        call mapy
        inc 1,c
        jr vk1
vk2:    cp d,b
        jr nc,vk3
        cp b,c
        jr c,vk3
        ld a,b
        call mapy
        dec 1,b
        jr vk2
vk3:    cp e,c
        jr nc,vk4
        cp d,e
        jr c,vk4
        ld a,(F_X)
        ld (xiz+e),a
        inc 1,e
        jr vk3
vk4:    cp b,d
        jr nc,vk5
        cp d,e
        jr c,vk5
        ld a,(F_X)
        ld (xiz+d),a
        dec 1,d
        jr vk4
vk5:    ld a,(F_X)
        cp a,(F_MX)
        ret ugt
        inc 1,a
        ld (F_X),a
        inc 1,xix
        jp vk0
; ---- the span of line a, from ss[a] to F_X - 1, of the plane at xiy ; keeps xbc, xde, xix, xiy, xiz
mapy:   push xbc
        push xde
        push xix
        ld w,(xiz+a)
        ld (F_X1),w
        ld c,(F_X)
        dec 1,c
        ld (F_X2),c
        extz wa
        add wa,wa
        sub wa,95
        ld bc,wa
        ld hl,(xiy+0)
        ld de,bc
        sll 6,de
        cp hl,de
        jr c,vm1
        ld hl,32767
        jr vm2
vm1:    extz xhl
        sll 9,xhl
        div xhl,bc
vm2:    ld a,(xiy+4)
        cp hl,614
        jr c,vm3
        inc 1,a
        cp hl,1229
        jr c,vm3
        inc 1,a
        cp hl,2051
        jr c,vm3
        inc 1,a
vm3:    cp a,3
        jp nc,vmx
        add a,0x24
        ld (F_LV),a
        ld xde,0
        ld e,(F_X1)
        add de,de
        ld wa,(xde+DXT)
        muls xwa,hl
        sra 10,xwa
        add wa,(F_PX)
        ld (F_U),wa
        ld wa,(xde+DYT)
        muls xwa,hl
        sra 10,xwa
        add wa,(F_PY)
        ld (F_V),wa
        ld wa,(F_SX)
        muls xwa,hl
        sra 10,xwa
        ld (F_DU),wa
        ld wa,(F_SY)
        muls xwa,hl
        sra 10,xwa
        ld (F_DV),wa
; the first byte : 0xA000 + tb 16 + (x1 >> 1) 192 + 2 y (2 y = dy2 + 95) ; x1 odd : the byte's low half (+0), else +1
        ld wa,(0x5824)
        sll 4,wa
        add wa,0xa000
        add wa,bc
        add wa,95
        ld hl,0
        ld l,(F_X1)
        srl 1,hl
        ld de,192
        mul xhl,de
        add wa,hl
        ld xix,0
        ld ix,wa
        ld a,(F_X2)
        sub a,(F_X1)
        inc 1,a
        ld (F_NT),a
; l = U int, c = U frac, h = V int, b = V frac ; d, e = dU ; qa, w = dV ; xhl's top = 0x24 + level
        ld a,(F_LV)
        ld w,0
        ld qhl,wa
        ld de,(F_DU)
        ld wa,(F_U)
        ld c,a
        ld l,w
        ld wa,(F_V)
        ld b,a
        ld h,w
        ld wa,(F_DV)
        ld qa,w
        ld w,a
        bit 0,(F_X1)
        jr z,vn0
        ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        add xix,192
        dec 1,(F_NT)
vn0:    ld a,(F_NT)
        srl 2,a
        jr z,vn2
        ld qc,a
vn1:    ld a,(xhl)
        ld (xix+1),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        ld a,(xhl)
        ld (xix+193),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        ld a,(xhl)
        ld (xix+192),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        add xix,384
        djnz qc,vn1
vn2:    bit 1,(F_NT)
        jr z,vn3
        ld a,(xhl)
        ld (xix+1),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        ld a,(xhl)
        ld (xix),a
        add c,e
        adc l,d
        add b,w
        adc h,qa
        add xix,192
vn3:    bit 0,(F_NT)
        jr z,vmx
        ld a,(xhl)
        ld (xix+1),a
vmx:    pop xix
        pop xde
        pop xbc
        ret
; ------------------------------------------------------------------------------------------------ in ROM (rare)
f_code section code large align=1,1
; the plane of key (kf (0x580e), light (0x5828)) : the last one made -> F_CUR, F_PTR, a ; none : a new one
pfind:  ld b,(F_N)
vf1:    cp b,0
        jr z,palloc
        dec 1,b
        ld a,b
        call padr
        ld xix,0
        ld ix,wa
        ld hl,(xix+2)
        cp hl,(0x580e)
        jr nz,vf1
        ld a,(xix+4)
        cp a,(0x5828)
        jr nz,vf1
        ld (F_CUR),b
        ld (F_PTR),ix
        ld a,b
        ret
; a new plane of key (kf, light) -> F_CUR, F_PTR, a ; 8 already : 0xFE (no floor for the rest of the wall)
palloc: ld a,(F_N)
        cp a,NPL
        jr c,vp1
        ld a,0xfe
        ld (F_CUR),a
        ret
vp1:    ld (F_CUR),a
        ld c,a
        inc 1,a
        ld (F_N),a
        ld a,c
        call padr
        ld (F_PTR),wa
        ld xix,0
        ld ix,wa
        ld hl,(0x580e)
        ld (xix+2),hl
        ld a,(0x5828)
        ld (xix+4),a
        ld a,0xff
        ld (xix+5),a
        ld a,0
        ld (xix+6),a
        ld wa,(0x580e)
        neg wa
        extz xwa
        ld hl,5
        div xwa,hl
        ld (xix+0),wa
        ld xwa,0xffffffff
        ld xhl,0
        ld b,10
vp2:    ld (xix+8),xwa
        ld (xix+48),xhl
        add xix,4
        djnz b,vp2
        ld a,c
        ret
; ---- plane a -> its address in wa (keeps all but wa, hl)
padr:   cp a,4
        jr nc,vq1
        extz wa
        ld hl,PLS
        mul xwa,hl
        add wa,PLA
        ret
vq1:    sub a,4
        extz wa
        ld hl,PLS
        mul xwa,hl
        add wa,PLB
        ret
; ---- after render (main.c, det 1) : the columns' directions, then each plane's spans
_sol:   push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld a,(F_N)
        cp a,0
        jp z,vsx
        ld (F_NP),a
        ld wa,(F_C)
        ld hl,40
        muls xwa,hl
        ld xde,xwa
        ld wa,(F_S)
        ld hl,39
        muls xwa,hl
        sub xde,xwa
        ld wa,(F_S)
        ld hl,40
        muls xwa,hl
        ld xbc,xwa
        ld wa,(F_C)
        ld hl,39
        muls xwa,hl
        add xbc,xwa
        ld wa,(F_S)
        exts xwa
        add xwa,xwa
        ld xix,xwa
        ld wa,(F_C)
        exts xwa
        add xwa,xwa
        ld xiy,0
        sub xiy,xwa
        ld xhl,DXT
vs1:    ld xwa,xde
        sra 6,xwa
        ld (xhl),wa
        ld xwa,xbc
        sra 6,xwa
        ld (xhl+80),wa
        add xde,xix
        add xbc,xiy
        add xhl,2
        cp hl,DXT+80
        jr nz,vs1
        ld wa,(F_S)
        sra 5,wa
        ld (F_SX),wa
        ld wa,(F_C)
        neg wa
        sra 5,wa
        ld (F_SY),wa
        ld xiz,SST
        ld b,0
vs2:    ld a,b
        call padr
        ld xiy,0
        ld iy,wa
        push bc
        call mksp
        pop bc
        inc 1,b
        cp b,(F_NP)
        jr nz,vs2
vsx:    pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
        end
