; geo.asm - SECTEURS : dedans() and ou_va() of main.c in assembly, in RAM (after sol.asm, section f_ramf). The same
; integer results as the C they replace (din, fich, g_dedans in f_ramc ; g_ouva in f_ramf: the room left): the wall records (render.asm's, in ROM, gen.py: A = X2-X1, B = Y2-Y1,
; C = A Y1 - B X1) give the cross product A y - B x - C = A (y - Y1) - B (x - X1) with 2 native 16 x 16 multiplies
; (the C called the 32-bit library twice per wall, from the cartridge).
; Parameters (words) : 0x5DE8 k (sector), 0x5DEA x, 0x5DEC y, 0x5DEE r (distance to the plain walls), 0x5DF0 the
; sector one may always drop into (255: none) ; result 0x5DF2. Temporaries 0x5DF4..0x5DFD (after render's locals).
        $MAXIMUM
        module geo
        public _g_dedans, _g_ouva, _g_ouva0, _obj_boucle
        extern large _rtab, _sfl, _sce
        extern large _gcache, _gc_inv
        extern large _ohaut, _opris, _bo_i, _bo_bit, _bo_m, _boule, _ramasse, _ennemi
f_ramc section code large align=1,1

G_K     equ 0x5de8
G_X     equ 0x5dea
G_Y     equ 0x5dec
G_R     equ 0x5dee
G_E     equ 0x5df0
G_RES   equ 0x5df2
G_M     equ 0x5df4          ; the sector arrived in (byte)
G_W     equ 0x5df5          ; walls left (byte)
G_T     equ 0x5df6          ; r L (long)
G_F     equ 0x5dfa          ; k's walls: one too near (byte)
G_L     equ 0x5dfc          ; L (word)

; ---- din : is (G_X, G_Y) inside the convex sector a ? -> a = 1 / 0 (clobbers wa, bc, de, hl, xix, xiy)
din:    ld xix,(_rtab)
        extz wa
        ld xiy,(xix+40)
        ld b,(xiy+wa)
        ld xiy,(xix+36)
        ld a,(xiy+wa)
        extz wa
        ld c,18
        mul wa,c
        extz xwa
        add xwa,(xix+52)
        ld xiy,xwa
gd1:    ld wa,(xiy+0)
        ld hl,(G_Y)
        muls xhl,wa
        ld wa,(xiy+2)
        ld de,(G_X)
        muls xde,wa
        sub xhl,xde
        sub xhl,(xiy+4)
        cp xhl,0
        jr gt,dout
        add xiy,18
        djnz b,gd1
        ld a,1
        ret
dout:   ld a,0
        ret

; ---- fich : the wall records of sector a -> xiz, their count -> (G_W) (clobbers wa, bc, xix, xiy)
fich:   ld xix,(_rtab)
        extz wa
        ld xiy,(xix+40)
        ld b,(xiy+wa)
        ld (G_W),b
        ld xiy,(xix+36)
        ld a,(xiy+wa)
        extz wa
        ld c,18
        mul wa,c
        extz xwa
        add xwa,(xix+52)
        ld xiz,xwa
        ret

; ---- g_dedans : (G_RES) = (G_X, G_Y) inside sector (G_K)
_g_dedans:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        ld a,(G_K)
        call din
        extz wa
        ld (G_RES),wa
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret

; ---- obj_boucle : obj.c obj_pas()'s loop over the objects 0 .. ohaut - 1 (ohaut read again each time: a ball thrown
; now, past the current one, moves in this same step, as in the C), in RAM : the cartridge's wait states made its C
; skeleton cost more than the objects themselves. Each live object (typ != 0, not taken: bit of opris) goes to its C
; function: 10 the ball boule(o), 8 / 9 ramasse(o, ty, bit), the others ennemi(o, ty, i, bit) (OPV: in ennemi).
; Returns (HL) the OR of their results (1: the player is dead). XIZ = the object (the C keeps XIZ).
_obj_boucle:
        push xiz
        ld xiz,0x60c0
        ld wa,0
        ld (_bo_i),wa
        ld (_bo_m),wa
        inc 1,wa
        ld (_bo_bit),wa
ob1:    ld wa,(_bo_i)
        cp wa,(_ohaut)
        jrl nc,ob9
        ld a,(xiz+7)
        cp a,0
        jr z,ob8
        ld wa,(_opris)
        and wa,(_bo_bit)
        jr nz,ob8
        ld a,(xiz+7)
        extz wa
        cp wa,10
        jr nz,ob2
        push xiz
        call _boule
        inc 4,xsp
        or (_bo_m),hl
        jr ob8
ob2:    cp wa,8
        jr z,ob3
        cp wa,9
        jr nz,ob4
ob3:    ld bc,(_bo_bit)
        push bc
        push wa
        push xiz
        call _ramasse
        lda xsp,xsp+8
        jr ob8
ob4:    ld bc,(_bo_bit)
        push bc
        ld bc,(_bo_i)
        push bc
        push wa
        push xiz
        call _ennemi
        lda xsp,xsp+10
        or (_bo_m),hl
ob8:    inc 1,(_bo_i)
        lda xiz,xiz+12
        ld wa,(_bo_bit)
        add wa,wa
        ld (_bo_bit),wa
        jrl ob1
ob9:    ld hl,(_bo_m)
        pop xiz
        ret

; ---- g_ouva : g_ouva0 through a cache (main.c gcache, 16 x 8 bytes : k, r, e, the result, x, y ; the slot :
; (x + 3 y + k) & 15) : the same question in the same world, the same answer (r and e : their low bytes, 4 / 20 / 24 and a
; sector or 255). main.c sets gc_inv when the world changes (a level, a door, a lift) : every slot is emptied (k = 255).
_g_ouva:
        push xbc
        push xhl
        ld a,(_gc_inv)
        cp a,0
        jr z,gc1
        ld a,0
        ld (_gc_inv),a
        ld xhl,_gcache
        ld b,16
gc0:    ld (xhl),0xff
        add xhl,8
        djnz b,gc0
gc1:    ld wa,(G_Y)
        ld bc,wa
        add wa,wa
        add wa,bc
        add wa,(G_X)
        add a,(G_K)
        and a,15
        extz wa
        sll 3,wa
        extz xwa
        ld xhl,_gcache
        add xhl,xwa
        ld a,(G_K)
        cp a,(xhl)
        jr nz,gc5
        ld a,(G_R)
        cp a,(xhl+1)
        jr nz,gc5
        ld a,(G_E)
        cp a,(xhl+2)
        jr nz,gc5
        ld wa,(G_X)
        cp wa,(xhl+4)
        jr nz,gc5
        ld wa,(G_Y)
        cp wa,(xhl+6)
        jr nz,gc5
        ld a,(xhl+3)
        extz wa
        ld (G_RES),wa
        jr gc9
gc5:    call _g_ouva0
        ld a,(G_K)
        ld (xhl),a
        ld a,(G_R)
        ld (xhl+1),a
        ld a,(G_E)
        ld (xhl+2),a
        ld a,(G_RES)
        ld (xhl+3),a
        ld wa,(G_X)
        ld (xhl+4),wa
        ld wa,(G_Y)
        ld (xhl+6),wa
gc9:    pop xhl
        pop xbc
        ret

f_ramf section code large align=1,1
; ---- g_ouva : from sector (G_K) to (G_X, G_Y) : the sector it falls in (the same or a neighbour through a portal: at
; most 24 up, 40 down unless it is (G_E), 64 of headroom), then at least (G_R) from every plain wall of it ; 255 = refused.
; Most often it stays in k : ONE pass over k's walls, the same cross product for "inside" and for the distance.
; (Called through g_ouva's cache, f_ramc ; g_ouva0 : without it.)
_g_ouva0:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld a,(G_K)
        ld (G_M),a
        ld a,0
        ld (G_F),a
        ld a,(G_K)
        call fich
og1:    call crz
        cp xhl,0
        jr gt,og4                   ; outside k : through a portal ?
        ld a,(xiz+14)
        cp a,255
        jr nz,og2
        ld a,(G_F)
        cp a,0
        jr nz,og2
        call wck
        ld (G_F),a
og2:    add xiz,18
        dec 1,(G_W)
        jr nz,og1
        ld a,(G_F)
        cp a,0
        jp nz,ovno
        ld wa,0
        ld a,(G_K)
        ld (G_RES),wa
        jp ovx
og4:    ld a,(G_K)
        call fich
ov2:    ld a,(xiz+14)
        cp a,255
        jr z,ov4
        ld (G_M),a
        call din
        cp a,0
        jr z,ov4
        ld de,0
        ld e,(G_M)
        add de,de
        ld bc,0
        ld c,(G_K)
        add bc,bc
        ld xix,_sfl
        ld hl,(xix+de)
        ld wa,(xix+bc)
        add wa,24
        cp hl,wa
        jr gt,ovno
        sub wa,64
        cp hl,wa
        jr ge,ov3
        ld a,(G_M)
        cp a,(G_E)
        jr nz,ovno
ov3:    ld xix,_sce
        ld wa,(xix+de)
        ld xix,_sfl
        sub wa,(xix+de)
        cp wa,64
        jr lt,ovno
        jr ov5
ov4:    add xiz,18
        dec 1,(G_W)
        jr nz,ov2
ovno:   ld wa,255
        ld (G_RES),wa
        jp ovx
; the plain walls of the sector arrived in : refused if nearer than r (and within the segment, r beyond its ends)
ov5:    ld a,(G_M)
        call fich
ov6:    ld a,(xiz+14)
        cp a,255
        jr nz,ov8
        call crz
        call wck
        cp a,0
        jp nz,ovno
ov8:    add xiz,18
        dec 1,(G_W)
        jr nz,ov6
        ld wa,0
        ld a,(G_M)
        ld (G_RES),wa
ovx:    pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; crz : xhl = A y - B x - C (the cross product) of the wall record xiz (clobbers wa, de)
crz:    ld wa,(xiz+0)
        ld hl,(G_Y)
        muls xhl,wa
        ld wa,(xiz+2)
        ld de,(G_X)
        muls xde,wa
        sub xhl,xde
        sub xhl,(xiz+4)
        ret
; wck : the plain wall xiz, xhl = its cross product : a = 1 if (G_X, G_Y) is nearer than r (- cr < r L) and within the
; segment, r beyond its ends (- r L < d1 < L L + r L) ; clobbers wa, bc, de, hl, xix, xiy
wck:    ld xde,0
        sub xde,xhl
        ld wa,0
        ld a,(xiz+15)
        ld bc,(xiz+12)
        sub bc,wa                   ; L (WU + L - WU)
        ld (G_L),bc
        ld wa,(G_R)
        muls xwa,bc
        ld (G_T),xwa                ; r L
        cp xde,xwa
        jr ge,wk0
        ld xix,(_rtab)
        ld xiy,(xix+8)
        ld xix,(xix+4)
        ld bc,(xiz+8)               ; 2 W1
        ld hl,(G_X)
        sub hl,(xix+bc)
        ld wa,(xiz+0)
        muls xhl,wa                 ; A (x - X1)
        ld de,(G_Y)
        sub de,(xiy+bc)
        ld wa,(xiz+2)
        muls xde,wa                 ; B (y - Y1)
        add xhl,xde                 ; d1
        ld xde,0
        sub xde,(G_T)
        cp xhl,xde
        jr le,wk0
        ld wa,(G_L)
        ld bc,wa
        muls xwa,bc                 ; L L
        add xwa,(G_T)
        cp xhl,xwa
        jr ge,wk0
        ld a,1
        ret
wk0:    ld a,0
        ret
        end
