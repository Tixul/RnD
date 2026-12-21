; objets.asm - _repere : les objets du monde -> sprites, d'un coup (RELOGEABLE, copie en RAM a 0x5D00).
; 0x6060 cam_x, 0x6062 cam_y (1/16 texel), 0x6064 cos, 0x6066 sin (x 256), 0x6068 (long) premier objet, 0x606c nombre,
; 0x606e sortie : 1 = choc, 2 = dans un rayon. 0x6058 : 0 = pointille, 1 = le rayon tire, 2 = repos (rien). 0x6070 (long) table TZ : par z / 4 (mots longs) : 80 * 65536 / z sur 16 bits, ligne du pied, taille.
; 0x6074 (long) sprites (24 octets par objet), 0x6078 (long) palettes (6 octets par objet), 0x607c (long) FRAMES (24 octets par dessin).
; objet : i, x, y (mots), type (octet), 0. Un objet hors champ a ses sprites a la ligne 200.
        $MAXIMUM
        module objets
        public _repere, _carte_sol, _repere_end
f_code section code large align=1,1
_repere:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xix,(0x6068)
        ld xiy,(0x6074)
        ld xiz,(0x6070)
        ldw (0x606e),0
re_ob:
        ld de,(xix+2)
        sub de,(0x6060)
        ld bc,(xix+4)
        sub bc,(0x6062)
        ld wa,de                  ; z = (dx cos + dy sin) >> 8
        muls xwa,(0x6064)
        ld xhl,xwa
        ld wa,bc
        muls xwa,(0x6066)
        add xhl,xwa
        ld a,h
        ld w,ql
        cp wa,290
        jrl lt,re_hors
        cp wa,2400
        jrl gt,re_hors
        ld hl,wa
        extz xhl
        ld wa,bc                  ; l = (dy cos - dx sin) >> 8
        muls xwa,(0x6064)
        ld xbc,xwa
        ld wa,de
        muls xwa,(0x6066)
        sub xbc,xwa
        ld a,b
        ld w,qc
        ld de,wa                  ; de = l, hl = z
        cp hl,576
        jr ge,re_loin
        cp hl,448
        jr le,re_loin
        cpb (xix+6),0
        jr z,re_loin
        cpb (xix+6),5
        jr z,re_rayon
        cp wa,120
        jr ge,re_loin
        cp wa,-120
        jr le,re_loin
        orw (0x606e),1
        jr re_loin
re_rayon:
        cp wa,152
        jr ge,re_loin
        cp wa,-152
        jr le,re_loin
        orw (0x606e),2
re_loin:
        and l,0xfc
        add xhl,xiz
        ld xbc,(xhl)              ; bc = facteur, qc = ligne du pied, qb = taille
        muls xwa,bc
        ld de,qwa
        add de,80                 ; de = x
        cp de,-16
        jrl lt,re_hors
        cp de,176
        jrl gt,re_hors
        ld a,(xix+6)              ; dessin = type * 6 + taille, 24 octets
        cp a,5
        jr nz,re_type
        add a,(0x6058)            ; rayon : 5 annonce, 6 tire, 7 rien
re_type:
        ld c,a
        add a,a
        add a,c
        add a,a
        add a,qb
        ld l,a
        ld h,24
        mul hl,h
        extz xhl
        add xhl,(0x607c)
        ld a,(xhl+2)
        add a,e                   ; x du premier sprite, les autres sont enchaines
        ld w,(xhl+3)
        add w,qc
        sub w,8
        ld de,wa
        ld xwa,(xhl)
        ld qwa,de
        ld (xiy),xwa
        ld xwa,(xhl+4)
        ld (xiy+4),xwa
        ld xwa,(xhl+8)
        ld (xiy+8),xwa
        ld xwa,(xhl+12)
        ld (xiy+12),xwa
        ld xwa,(xhl+16)
        ld (xiy+16),xwa
        ld xwa,(xhl+20)
        ld (xiy+20),xwa
        inc 1,c
        ld b,c
        ld xhl,(0x6078)
        ld (xhl),bc
        ld (xhl+2),bc
        ld (xhl+4),bc
re_suite:
        add xix,8
        add xiy,24
        ld xhl,6
        add (0x6078),xhl
        decw 1,(0x606c)
        jrl nz,re_ob
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
re_hors:
        ldb (xiy+3),200
        jr re_suite
; _carte_sol : 8 rangees de 20 cases qui se suivent, deux cases par ecriture, sans lecture : 3 lignes au lieu de 6. 0x60c0 = cases 0 et 1.
_carte_sol:
        push xbc
        push xde
        push xix
        ld xwa,(0x60c0)
        ld xbc,0x00020002
        ld xix,0x92c0
        ld d,8
cs_row:
        ld (xix),xwa
        add xwa,xbc
        ld (xix+4),xwa
        add xwa,xbc
        ld (xix+8),xwa
        add xwa,xbc
        ld (xix+12),xwa
        add xwa,xbc
        ld (xix+16),xwa
        add xwa,xbc
        ld (xix+20),xwa
        add xwa,xbc
        ld (xix+24),xwa
        add xwa,xbc
        ld (xix+28),xwa
        add xwa,xbc
        ld (xix+32),xwa
        add xwa,xbc
        ld (xix+36),xwa
        add xwa,xbc
        add xix,64
        djnz d,cs_row
        pop xix
        pop xde
        pop xbc
        ret
_repere_end:
        end
