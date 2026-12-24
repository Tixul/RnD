; objc.asm - SECTEURS (the game): objcols(), all the columns of ONE projected object (section f_ramo, in RAM at 0x6280).
; The det 1 view: a column of 4 px = ONE byte per line (colour x 0x55), the lines of a column 2 bytes
; apart (tiles in columns: tile = tb + (x >> 1) 12 + (y >> 3)). For each column x from X0 to X1 - 1:
;  - the window: the one of the last event of mur.asm (0x5A40 + x 12: 3 x (iz, YT, YB), near to far) nearer
;    than the object (iz > O_IZ), the whole view otherwise; lines ya = max(Y0, YT) .. yb = min(Y1, YB);
;  - the texture column u = ACC >> 16 (ACC += DUL at each column), row v = V0 + (ya - Y0) DV (8.8);
;  - the non-zero texels (OTEX: already lit, x 0x55, one copy per light);
;  - the HALO: in the touched tiles, the uncovered light wall pixels (0xFF) turn to mid (0xAA):
;    the object's palette only changes the light one;
;  - if PAL: the map of the hidden plane (MAP) of the touched tiles takes the object's palette.
; Texture: row < 128 (the index (xix+a) is SIGNED).
        $MAXIMUM
        module objc
        public _objcols, _objrest
f_ramo section code large align=1,1
O_DV    equ 0x6270
O_X0    equ 0x6272
O_X1    equ 0x6274
O_IZ    equ 0x6276
O_Y0    equ 0x6278
O_Y1    equ 0x627a
O_ACC   equ 0x627c          ; long
O_DUL   equ 0x6280          ; long
O_TEX   equ 0x6284          ; long
O_TH    equ 0x6288
O_V0    equ 0x628a
O_TB    equ 0x628c
O_MAP   equ 0x628e
O_PAL   equ 0x6290
S_X     equ 0x6292
S_YA    equ 0x6294
S_YB    equ 0x6296
O_MSK   equ 0x6298          ; long: the tile columns to restore (objrest)
_objcols:
        push xix
        push xiy
        ld wa,(O_X0)
        ld (S_X),wa
oc_col: ld wa,(S_X)
        cp wa,(O_X1)
        jp uge,oc_fin
        extz xwa
        ld xde,xwa
        add xde,xde
        add xde,xwa
        sll 2,xde
        add xde,0x5a40
        ld c,0
        ld b,96
        ld hl,(O_IZ)
        ld wa,(xde+0)
        cp wa,hl
        jr ule,oc_ev
        ld c,(xde+2)
        ld b,(xde+3)
        ld wa,(xde+4)
        cp wa,hl
        jr ule,oc_ev
        ld c,(xde+6)
        ld b,(xde+7)
        ld wa,(xde+8)
        cp wa,hl
        jr ule,oc_ev
        ld c,(xde+10)
        ld b,(xde+11)
oc_ev:  ld de,0
        ld e,c
        ld wa,(O_Y0)
        cp de,wa
        jr uge,oc_ya
        ld de,wa
oc_ya:  ld (S_YA),de
        ld hl,0
        ld l,b
        ld wa,(O_Y1)
        cp hl,wa
        jr ule,oc_yb
        ld hl,wa
oc_yb:  ld (S_YB),hl
        cp de,hl
        jp uge,oc_nx
        ld wa,(O_ACC+2)
        ld bc,(O_TH)
        mul xwa,bc
        add xwa,(O_TEX)
        ld xix,xwa
        ld wa,(S_YA)
        sub wa,(O_Y0)
        ld bc,(O_DV)
        mul xwa,bc
        add wa,(O_V0)
        ld hl,wa
        ld wa,(S_X)
        srl 1,wa
        ld bc,12
        mul xwa,bc
        add wa,(O_TB)
        extz xwa
        sll 4,xwa
        add xwa,0xa000
        ld bc,(S_YA)
        add bc,bc
        extz xbc
        add xwa,xbc
        bit 0,(S_X)
        jr nz,oc_od
        inc 1,xwa
oc_od:  ld xde,xwa
        ld bc,(O_DV)
        ld wa,(S_YB)
        sub wa,(S_YA)
        ld w,a
        ld a,(S_YA)                     ; the HALO: the lines of the top tile above the object, light wall -> mid
        and a,7
        jr z,oc_h1
        ld xiy,xde
oc_h0:  sub xiy,2
        cp (xiy),0xff
        jr nz,oc_h2
        ld (xiy),0xaa
oc_h2:  djnz a,oc_h0
oc_h1:  jr oc_l
oc_t:   cp (xde),0xff                   ; transparent over a LIGHT wall pixel: it would take the object's colour
        jr nz,oc_s                      ; (the tile's palette) -> the walls' mid, exact
        ld (xde),0xaa
        jr oc_s
oc_l:   ld a,h
        ld a,(xix+a)
        cp a,0
        jr z,oc_t
        ld (xde),a
oc_s:   inc 2,xde
        add hl,bc
        djnz w,oc_l
        ld a,(S_YB)                     ; ... and those of the bottom tile below the object
        neg a
        and a,7
        jr z,oc_h3
oc_h4:  cp (xde),0xff
        jr nz,oc_h5
        ld (xde),0xaa
oc_h5:  inc 2,xde
        djnz a,oc_h4
oc_h3:
        ld wa,(O_PAL)
        cp wa,0
        jr z,oc_nx
        ld bc,(S_YA)
        srl 3,bc
        ld de,(S_YB)
        dec 1,de
        srl 3,de
        ld hl,(S_X)
        srl 1,hl
        ld wa,hl
        add wa,wa
        add wa,(O_MAP)
        extz xwa
        ld xiy,xwa
        ld wa,hl
        ld hl,12
        mul xwa,hl
        add wa,(O_TB)
        or wa,(O_PAL)
        add wa,bc
        ld hl,wa
        ld wa,bc
        sll 6,wa
        extz xwa
        add xwa,xiy
oc_mp:  ld (xwa),hl
        add xwa,64
        inc 1,hl
        inc 1,bc
        cp bc,de
        jr ule,oc_mp
oc_nx:  ld xwa,(O_DUL)
        add (O_ACC),xwa
        incw 1,(S_X)
        jp oc_col
oc_fin: pop xiy
        pop xix
        ret
; objrest(): the map of the hidden plane (O_MAP, tiles O_TB..) without palette in the tile columns of mask O_MSK
_objrest:
        push xix
        ld xbc,(O_MSK)
        ld wa,(O_MAP)
        extz xwa
        ld xde,xwa
        ld hl,(O_TB)
or_c:   cp xbc,0
        jr z,or_f
        srl 1,xbc
        jr nc,or_n
        ld xix,xde
        push hl
        ld w,12
or_r:   ld (xix),hl
        add xix,64
        inc 1,hl
        djnz w,or_r
        pop hl
or_n:   add xde,2
        add hl,12
        jr or_c
or_f:   pop xix
        ret
        end
