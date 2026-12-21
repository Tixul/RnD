; proj.asm - CAP COUCHANT : projection des 4 rivaux (meme calcul, au bit pres, que l'ancien
; place_objects() en C, ~20 lignes depuis la cartouche -> ~2 lignes ici). RELOGEABLE (jr/jrl
; seulement) : main.c le copie en RAM 0x5A00 et l'appelle la.
; Entrees (RAM fixe) : 0x6060 cam_u, 0x6062 cam_v, 0x6064 cos(cap), 0x6066 sin(cap) (s16, x256),
;   0x6068 pidx, 0x606A actif (0 = tout cache), 0x606C NPATH, 0x6070 &ri, 0x6074 &rlat,
;   0x6078 PATH_X, 0x607C PATH_Y, 0x6080 PATH_A, 0x6084 SIN (longs).
; Sorties : 0x6088 &px_, 0x608C &py_, 0x6090 &pview (longs : on ecrit l'entree k+1) ;
;   0x60A8..0x60AB : 1 si le rival k est dans la zone de choc (z 368..512, |l| < 96, en 1/16 texel).
; Temporaires : 0x6096 k, 0x6098 p, 0x609A rlat, 0x609C nx, 0x609E ny, 0x60A0 dx, 0x60A2 dy,
;   0x60A4 z, 0x60A6 l, 0x60AC inv.
        $MAXIMUM
        module proj
        public _proj, _proj_end, _mapflip
f_code section code large align=1,1
_proj:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xwa,0
        ld (0x60a8),xwa           ; 4 octets de choc a 0
        ldw (0x6096),0
pj_loop:
        ld wa,(0x6096)
        extz xwa
        ld xiy,(0x608c)
        add xiy,xwa
        ldb (xiy+1),200           ; py_[k+1] = cache
        ld xix,0x60a8
        ldb (xix+wa),0
        add wa,wa
        ld xix,(0x6070)
        ld bc,(xix+wa)            ; p = ri[k]
        ld (0x6098),bc
        ld xix,(0x6074)
        ld de,(xix+wa)            ; rlat[k]
        ld (0x609a),de
        cpw (0x606a),0
        jrl z,pj_next
        ld hl,bc                  ; g = p + N - pidx (mod N)
        add hl,(0x606c)
        sub hl,(0x6068)
        cp hl,(0x606c)
        jr ult,pj_g
        sub hl,(0x606c)
pj_g:
        cp hl,150
        jr ule,pj_vis
        ld de,(0x606c)
        sub de,4
        cp hl,de
        jrl ult,pj_next
pj_vis:
        ld xix,(0x6080)
        ld a,(xix+bc)             ; cap du trajet au point p
        extz wa
        ld xiz,(0x6084)
        ld hl,wa
        add hl,hl
        ld de,(xiz+hl)
        neg de                    ; nx = -sin
        ld (0x609c),de
        add wa,64
        and wa,255
        add wa,wa
        ld de,(xiz+wa)            ; ny = cos
        ld (0x609e),de
        ld bc,(0x6098)
        add bc,bc
        ld hl,(0x609a)
        ld de,(0x609c)
        muls xhl,de               ; rlat * nx (mot bas)
        ld xix,(0x6078)
        add hl,(xix+bc)
        sub hl,(0x6060)
        sra 4,hl
        ld (0x60a0),hl            ; dx (1/16 texel)
        ld hl,(0x609a)
        ld de,(0x609e)
        muls xhl,de
        ld xix,(0x607c)
        add hl,(xix+bc)
        sub hl,(0x6062)
        sra 4,hl
        ld (0x60a2),hl            ; dy
        ld hl,(0x60a0)
        ld de,(0x6064)
        muls xhl,de               ; dx * c
        ld de,(0x60a2)
        ld wa,(0x6066)
        muls xde,wa               ; dy * s
        add xhl,xde
        sra 8,xhl
        ld (0x60a4),hl            ; z
        ld hl,(0x60a2)
        ld de,(0x6064)
        muls xhl,de               ; dy * c
        ld de,(0x60a0)
        ld wa,(0x6066)
        muls xde,wa               ; dx * s
        sub xhl,xde
        sra 8,xhl
        ld (0x60a6),hl            ; l
        ld hl,(0x60a4)
        cp hl,256
        jrl le,pj_next
        cp hl,2400
        jrl ge,pj_next
        cp hl,512                 ; zone de choc
        jr ge,pj_nob
        cp hl,368
        jr le,pj_nob
        ld de,(0x60a6)
        cp de,96
        jr ge,pj_nob
        cp de,-96
        jr le,pj_nob
        ld wa,(0x6096)
        ld xix,0x60a8
        ldb (xix+wa),1
pj_nob:
        ld xwa,30720
        ld bc,(0x60a4)
        div xwa,bc                ; inv = 30720 / z (non signe)
        ld (0x60ac),wa
        ld hl,(0x60a6)
        muls xhl,wa               ; l * inv
        sra 6,xhl
        exts xhl                  ; (s16) comme le C, puis / 6 vers zero
        ld bc,6
        divs xhl,bc
        add hl,80                 ; xs
        cp hl,-8
        jrl le,pj_next
        cp hl,168
        jrl ge,pj_next
        ld wa,(0x60ac)
        add wa,80                 ; ys
        cp wa,168
        jrl ge,pj_next
        sub hl,8
        sub wa,16
        ld bc,(0x6096)
        extz xbc
        ld xix,(0x6088)
        add xix,xbc
        ld (xix+1),l              ; px_[k+1]
        ld xix,(0x608c)
        add xix,xbc
        ld (xix+1),a              ; py_[k+1]
        ld hl,(0x60a4)
        ld a,0
        cp hl,496
        jr lt,pj_v
        ld a,1
        cp hl,576
        jr lt,pj_v
        ld a,2
        cp hl,672
        jr lt,pj_v
        ld a,3
        cp hl,928
        jr lt,pj_v
        ld a,4
        cp hl,1440
        jr lt,pj_v
        ld a,5
pj_v:
        ld xix,(0x6090)
        add xix,xbc
        ld (xix+1),a              ; pview[k+1]
pj_next:
        ld wa,(0x6096)
        add wa,1
        ld (0x6096),wa
        cp wa,4
        jrl ult,pj_loop
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
_proj_end:

; _mapflip : les 8 rangees du sol (20 mots chacune) de (0x6020) vers la carte du plan 1, rangees 11..18
; (160 mots au lieu de 244 : les colonnes 20..31 ne changent jamais).
_mapflip:
        push xbc
        push xix
        push xiy
        push xde
        ld xiy,(0x6020)
        ld xix,0x92c0
        ld d,8
mf_row:
        ld bc,20
        ldirw (xix+),(xiy+)
        add xix,24
        add xiy,24
        djnz d,mf_row
        pop xde
        pop xiy
        pop xix
        pop xbc
        ret
        end
