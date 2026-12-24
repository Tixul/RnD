; hudv.asm - SECTEURS, part E: the part of the weapon's work done at EACH VBlank, in RAM (section f_ramc): the walk
; (sway), the shot (B, or every 100 frames in the demonstration), the charges, sprite 8's place (the 13 other sprites
; of the weapon are chained to it). The rest (light of the shot, crystal, bolt, digits) only when needed: hud_rare()
; in hud.c (ROM). The same logic as hud.c had in C.
        $MAXIMUM
        module hudv_asm
        public _hud_vbl
        extern large _px, _py, _demo, _hph, _hb, _hauto, _hchg, _hpx, _hpy, _lxy, _hfire, _hammo, _lammo, _hlife, _llife
        extern large _BXY, _RECUL, _hud_rare, _hshots, _hcad
f_ramo section code large align=1,1
_hud_vbl:
        push xix
; the walk: the sway runs while the camera moves, then ends its step (back to 0 or 16)
        ld wa,(_px)
        cp wa,(_hpx)
        jr nz,hv_mv
        ld wa,(_py)
        cp wa,(_hpy)
        jr nz,hv_mv
        ld wa,(_hph)
        and wa,15
        jr z,hv_sh
        jr hv_st
hv_mv:  ld wa,(_px)
        ld (_hpx),wa
        ld wa,(_py)
        ld (_hpy),wa
hv_st:  ld wa,(_hph)
        inc 1,wa
        and wa,31
        ld (_hph),wa
; the shot: c = B held ; the demonstration: an edge every 100 frames
hv_sh:  ld c,(0x6f82)
        and c,0x20
        ld wa,(_demo)
        cp wa,0
        jr z,hv_b
        ld c,0
        ld wa,(_hauto)
        inc 1,wa
        ld (_hauto),wa
        cp wa,100
        jr ult,hv_b
        ld wa,0
        ld (_hauto),wa
        ld (_hb),wa
        ld c,1
hv_b:   cp c,0
        jr z,hv_nb
        ld wa,(_hb)
        cp wa,0
        jr nz,hv_nb
        ld wa,(_hfire)
        cp wa,0
        jr nz,hv_nb
        ld wa,(_hammo)
        cp wa,0
        jr z,hv_nb
        dec 1,wa
        ld (_hammo),wa
        ld wa,(_hcad)                   ; the weapon's pace (hud.c : 12 the pistol, 30 the scattergun)
        ld (_hfire),wa
        incw 1,(_hshots)                ; (the game, obj.c: one more shot, nothing is lost between two frames)
hv_nb:  ld b,0
        ld (_hb),bc
; de = hfire before this frame (> 0: hud_rare)
        ld de,(_hfire)
        cp de,0
        jr z,hv_f0
        ld wa,de
        dec 1,wa
        ld (_hfire),wa
hv_f0:
; the charge: +1 every 20 frames, 50 at most, not during a shot ; IN THE DEMONSTRATION ONLY (the game: the ammo is picked up)
        ld wa,(_demo)
        cp wa,0
        jr z,hv_pos
        ld wa,(_hchg)
        inc 1,wa
        ld (_hchg),wa
        cp wa,20
        jr ult,hv_pos
        ld wa,0
        ld (_hchg),wa
        ld wa,(_hammo)
        cp wa,50
        jr uge,hv_pos
        ld hl,(_hfire)
        cp hl,0
        jr nz,hv_pos
        inc 1,wa
        ld (_hammo),wa
; sprite 8 = BXY[hph], its y + RECUL[hfire]
hv_pos: ld xix,_BXY
        ld wa,(_hph)
        add wa,wa
        ld bc,(xix+wa)
        ld xix,_RECUL
        ld wa,(_hfire)
        ld a,(xix+wa)
        add b,a
        cp bc,(_lxy)
        jr z,hv_r
        ld (_lxy),bc
        ld (0x8822),bc
hv_r:   cp de,0
        jr nz,hv_c
        ld wa,(_hammo)
        cp wa,(_lammo)
        jr nz,hv_c
        ld wa,(_hlife)
        cp wa,(_llife)
        jr z,hv_x
hv_c:   call _hud_rare
hv_x:   pop xix
        ret
        end
