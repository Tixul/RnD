; rogne.asm - void rogne(u16 *o) : efface d'une case 16 x 16 (4 tuiles) ce que le relief cache.
; rogne_m : 16 couples (moitie gauche, moitie droite) de bits gardes, un par rangee ; ils se cumulent en descendant.
; La table est rendue toute a FFFF. Une seule passe par case, quel que soit le nombre de colonnes rognees.
; Copie en RAM avec f_ramc (la table avec f_rame : elle est donc a FFFF au depart).
        $MAXIMUM
        module rogne
        public _rogne, _rogne_m
f_rame section code large align=1,1
_rogne_m:
        dw 0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff
        dw 0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff
        dw 0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff
        dw 0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff,0xffff
f_ramc section code large align=1,1
_rogne:
        push xbc
        push xde
        push xix
        push xiy
        ld xhl,(xsp+20)         ; o
        ld xix,_rogne_m
        ld xiy,0xffffffff
        ld de,iy
        ld wa,iy
        ld bc,0x0802            ; B = 8 rangees, C = 2 etages de tuiles
r_1:    and de,(xix)
        and wa,(xix+2)
        ld (xix+),xiy
        and (xhl),de
        and (xhl+16),wa
        inc 2,xhl
        djnz b,r_1
        add xhl,16
        ld b,8
        djnz c,r_1
        pop xiy
        pop xix
        pop xde
        pop xbc
        ret
        end
