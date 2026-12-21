; ombre.asm - s16 plafond(u16 u, u16 v) : hauteur sous laquelle on est a l'ombre en (u, v) (8.8).
; Jumeau de soleil.plafond(). Table RAYON : NRAYON triplets d'octets (du, dv, dh), dernier suivi de dh = 0.
; Copie en RAM avec f_ramc. La page de la carte des hauteurs vient de _hmap (page de 64 Kio, octets bas = 0).
        $MAXIMUM
        module ombre
        extern large _hmap, _rayon_adr
        public _plafond
f_ramc section code large align=1,1
_plafond:
        push xbc
        push xde
        push xix
        ld e,(xsp+17)           ; texel u
        ld d,(xsp+19)           ; texel v
        ld xix,(_rayon_adr)
        ld xhl,(_hmap)
        ld bc,0x0e00            ; B = 14 points, C = le plus haut
p_1:    ld wa,(xix+)            ; W = dv, A = du
        add a,e
        ld l,a
        add w,d
        ld h,w
        ld a,(xhl)
        sub a,(xix+)
        jr c,p_2
        cp a,c
        jr ule,p_2
        ld c,a
p_2:    djnz b,p_1
        ld l,c
        ld h,0
        pop xix
        pop xde
        pop xbc
        ret
        end
