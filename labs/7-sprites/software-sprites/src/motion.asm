        $MAXIMUM
        module phase_motion
        public _move_asm, _move_asm_end
        extern large _xpos, _ypos, _vx, _vy
f_code section code large align=1,1
_move_asm:
        push xix
        push xiy
        push xiz
        ld wa,(0x5400)
        ld d,127
        ld bc,256
        cp wa,0
        jr z,motion_limit_done
        ld d,126
        ld bc,64
        cp wa,1
        jr z,motion_limit_done
        ld d,120
motion_limit_done:
        ld wa,(0x5402)
        cp wa,bc
        jr ule,motion_count_done
        ld wa,bc
motion_count_done:
        cp wa,0
        jrl z,motion_done
        ld bc,wa
        ld xix,_xpos
        ld xiy,_ypos
        ld xiz,_vx
motion_loop:
        ld a,(xix)
        add a,(xiz+0)
        cp a,d
        jr ule,motion_x_store
        ld a,(xiz+0)
        cp a,1
        jr z,motion_x_upper
        ld a,0
        ldb (xiz+0),1
        jr motion_x_store
motion_x_upper:
        ld a,d
        ldb (xiz+0),255
motion_x_store:
        ld (xix),a
        ld a,(xiy)
        add a,(xiz+256)
        cp a,d
        jr ule,motion_y_store
        ld a,(xiz+256)
        cp a,1
        jr z,motion_y_upper
        ld a,0
        ldb (xiz+256),1
        jr motion_y_store
motion_y_upper:
        ld a,d
        ldb (xiz+256),255
motion_y_store:
        ld (xiy),a
        inc 1,xix
        inc 1,xiy
        inc 1,xiz
        sub bc,1
        jrl nz,motion_loop
motion_done:
        pop xiz
        pop xiy
        pop xix
        ret
_move_asm_end:
        end
