        $MAXIMUM
        module collision_clock
        public _linear,_linear_end,_deadline,_deadline_end,_wheel,_wheel_end
        public _evaluate,_evaluate_end,_motion,_motion_end
        public _init_deadline,_init_deadline_end,_init_wheel,_init_wheel_end
        public _work,_work_end,_publication
        public _motion_fast,_motion_fast_end
f_code section code large align=1,1
; Exact unsigned interval tests. Short circuit X, coordinates Q12.4.
_linear:
        push xix
        push xiy
        push xiz
        ld xix,0x4800
        ld xiz,0
        ld de,(0x5570)
        ld bc,(0x5572)
linear_loop:
        ld wa,(xix)
        sub wa,de
        add wa,95
        cp wa,191
        jr nc,linear_miss
        ld wa,(xix+2)
        sub wa,bc
        add wa,127
        cp wa,255
        jr nc,linear_miss
        ldb (xix+8),1
        inc 1,iz
        jr linear_next
linear_miss:
        ldb (xix+8),0
linear_next:
        add xix,16
        cp xix,0x5000
        jr nz,linear_loop
        ld hl,iz
        pop xiz
        pop xiy
        pop xix
        ret
_linear_end:
_deadline:
        push xix
        push xiy
        push xiz
        ld xix,0x4800
        ld xiz,0
deadline_loop:
        ld a,(xix+9)
        cp a,(0x5508)
        jr nz,deadline_next
        call 0x6200
        ld (xix+8),a
        cp a,0
        jr z,deadline_nohit
        inc 1,iz
deadline_nohit:
        ld a,(0x5508)
        add a,c
        ld (xix+9),a
deadline_next:
        add xix,16
        cp xix,0x5000
        jr nz,deadline_loop
        ld hl,iz
        pop xiz
        pop xiy
        pop xix
        ret
_deadline_end:
; Detach the entire current bucket; all new deadlines are 1..63 ahead.
_wheel:
        push xix
        push xiy
        push xiz
        ld xiz,0
        ld xhl,0
        ld l,(0x5508)
        and l,63
        add xhl,0x5000
        ld a,(xhl)
        ldb (xhl),255
wheel_loop:
        cp a,255
        jr z,wheel_done
wheel_id:
        ld w,0
        ld xiy,0
        ld iy,wa
        ld xix,0
        ld ix,wa
        sll 4,xix
        add xix,0x4800
        call 0x6200
        ld (xix+8),a
        cp a,0
        jr z,wheel_nohit
        inc 1,iz
wheel_nohit:
        ld xhl,0
        ld l,(0x5508)
        add l,c
        and l,63
        add xhl,0x5000
        ld a,(xhl)
        ld e,(xix+10)
        ld (xix+10),a
        ld wa,iy
        ld (xhl),a
        ld a,e
        cp a,255
        jr nz,wheel_id
wheel_done:
        ld hl,iz
        pop xiz
        pop xiy
        pop xix
        ret
_wheel_end:
; Returns A=hit, C=next test delay; preserves IX/IY/IZ.
_evaluate:
        ld wa,(xix)
        sub wa,(0x5570)
        cp wa,0
        jr ge,eval_x_abs
        neg wa
eval_x_abs:
        sub wa,96
        ld de,wa
        ld wa,(xix+2)
        sub wa,(0x5572)
        cp wa,0
        jr ge,eval_y_abs
        neg wa
eval_y_abs:
        sub wa,128
        cp wa,de
        jr ge,eval_max
        ld wa,de
eval_max:
        cp wa,0
        jr ge,eval_miss
        ld c,1
        ld a,1
        ret
eval_miss:
        srl 6,wa
        add wa,1
        cp wa,64
        jr c,eval_delay
        ld wa,63
eval_delay:
        ld c,a
        ld a,0
        ret
_evaluate_end:
_motion:
        push xix
        push xiy
        push xiz
        ld xix,0x4800
        ld iy,(0x5550)
        ld de,(0x5552)
        ld iz,(0x5554)
        ld bc,(0x5556)
motion_loop:
        ld wa,(xix)
        add wa,(xix+4)
        cp wa,iy
        jr ge,motion_x_min
        ld wa,iy
        ld hl,(xix+4)
        neg hl
        ld (xix+4),hl
        jr motion_x_done
motion_x_min:
        cp wa,de
        jr le,motion_x_done
        ld wa,de
        ld hl,(xix+4)
        neg hl
        ld (xix+4),hl
motion_x_done:
        ld (xix),wa
        ld wa,(xix+2)
        add wa,(xix+6)
        cp wa,iz
        jr ge,motion_y_min
        ld wa,iz
        ld hl,(xix+6)
        neg hl
        ld (xix+6),hl
        jr motion_y_done
motion_y_min:
        cp wa,bc
        jr le,motion_y_done
        ld wa,bc
        ld hl,(xix+6)
        neg hl
        ld (xix+6),hl
motion_y_done:
        ld (xix+2),wa
        add xix,16
        cp xix,0x5000
        jr nz,motion_loop
        pop xiz
        pop xiy
        pop xix
        ret
_motion_end:
; Local nonnegative coordinates: one unsigned upper test catches both sides.
_motion_fast:
        push xix
        ld xix,0x4800
        ld de,(0x5552)
        ld bc,(0x5556)
fast_loop:
        ld wa,(xix)
        add wa,(xix+4)
        cp wa,de
        jr ule,fast_x_done
        cp wa,0
        jr ge,fast_x_upper
        ld wa,0
        jr fast_x_flip
fast_x_upper:
        ld wa,de
fast_x_flip:
        ld hl,(xix+4)
        neg hl
        ld (xix+4),hl
fast_x_done:
        ld (xix),wa
        ld wa,(xix+2)
        add wa,(xix+6)
        cp wa,bc
        jr ule,fast_y_done
        cp wa,0
        jr ge,fast_y_upper
        ld wa,0
        jr fast_y_flip
fast_y_upper:
        ld wa,bc
fast_y_flip:
        ld hl,(xix+6)
        neg hl
        ld (xix+6),hl
fast_y_done:
        ld (xix+2),wa
        add xix,16
        cp xix,0x5000
        jr nz,fast_loop
        pop xix
        ret
_motion_fast_end:
_init_deadline:
        push xix
        ld xix,0x4809
        ld a,(0x5508)
        ld bc,128
init_dead_loop:
        ld (xix),a
        add xix,16
        sub bc,1
        jr nz,init_dead_loop
        pop xix
        ret
_init_deadline_end:
_init_wheel:
        push xix
        ld xix,0x5000
        ld a,255
        ld bc,64
init_head_loop:
        ld (xix+),a
        sub bc,1
        jr nz,init_head_loop
        ld xix,0x480A
        ld a,1
        ld bc,127
init_link_loop:
        ld (xix),a
        add xix,16
        add a,1
        sub bc,1
        jr nz,init_link_loop
        ldb (xix),255
        ld xhl,0
        ld l,(0x5508)
        and l,63
        add xhl,0x5000
        ldb (xhl),0
        pop xix
        ret
_init_wheel_end:
_work:
        ld wa,(0x5544)
        ld bc,4
work_loop:
        add wa,37
        xor wa,0xA531
        sub bc,1
        jr nz,work_loop
        ld (0x5544),wa
        ret
_work_end:
_publication:
        ret
        end
