        $MAXIMUM
        module window_kernels
        public _k0, _k0_end, _ip0, _ip0_end, _k1, _k1_end, _ip1, _ip1_end, _k2, _k2_end, _ip2, _ip2_end, _k3, _k3_end, _ip3, _ip3_end, _k4, _k4_end, _ip4, _ip4_end, _k5, _k5_end, _ip5, _ip5_end, _k6, _k6_end, _ip6, _ip6_end, _k7, _k7_end, _ip7, _ip7_end
f_code section code large align=1,1
_k0:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk0:
        ld wa,(xix+)
        add wa,7
        xor wa,0x5A5A
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk0
        pop xiy
        pop xix
        ret
_k0_end:
_k1:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk1:
        ld wa,(xix+)
        ld de,wa
        add wa,wa
        add wa,de
        add wa,wa
        add wa,de
        add wa,13
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk1
        pop xiy
        pop xix
        ret
_k1_end:
_k2:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk2:
        ld wa,(xix+)
        cp wa,128
        jr c,smallk2
        ld wa,128
smallk2:
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk2
        pop xiy
        pop xix
        ret
_k2_end:
_k3:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk3:
        ld wa,(xix+)
        cp wa,32
        jr c,lowk3
        xor wa,0xF3F3
        jr donek3
lowk3:
        add wa,7
donek3:
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk3
        pop xiy
        pop xix
        ret
_k3_end:
_k4:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk4:
        ld wa,(xix+)
        add wa,de
        ld de,wa
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk4
        pop xiy
        pop xix
        ret
_k4_end:
_k5:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,42405
loopk5:
        ld wa,(xix+)
        xor wa,de
        ld de,wa
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk5
        pop xiy
        pop xix
        ret
_k5_end:
_k6:
        push xix
        push xiy
        push xiz
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk6:
        ld wa,(xix+)
        ld iz,wa
        sub wa,de
        ld de,iz
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk6
        pop xiz
        pop xiy
        pop xix
        ret
_k6_end:
_k7:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5700
        ld bc,32
        ld hl,0
        ld de,0
loopk7:
        ld wa,(xix+)
        ld de,wa
        add wa,wa
        xor wa,de
        add wa,0x1F3D
        xor wa,0xCC33
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopk7
        pop xiy
        pop xix
        ret
_k7_end:
_ip0:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip0:
        ld wa,(xix+)
        add wa,7
        xor wa,0x5A5A
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip0
        pop xiy
        pop xix
        ret
_ip0_end:
_ip1:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip1:
        ld wa,(xix+)
        ld de,wa
        add wa,wa
        add wa,de
        add wa,wa
        add wa,de
        add wa,13
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip1
        pop xiy
        pop xix
        ret
_ip1_end:
_ip2:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip2:
        ld wa,(xix+)
        cp wa,128
        jr c,smallip2
        ld wa,128
smallip2:
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip2
        pop xiy
        pop xix
        ret
_ip2_end:
_ip3:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip3:
        ld wa,(xix+)
        cp wa,32
        jr c,lowip3
        xor wa,0xF3F3
        jr doneip3
lowip3:
        add wa,7
doneip3:
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip3
        pop xiy
        pop xix
        ret
_ip3_end:
_ip4:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip4:
        ld wa,(xix+)
        add wa,de
        ld de,wa
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip4
        pop xiy
        pop xix
        ret
_ip4_end:
_ip5:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,42405
loopip5:
        ld wa,(xix+)
        xor wa,de
        ld de,wa
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip5
        pop xiy
        pop xix
        ret
_ip5_end:
_ip6:
        push xix
        push xiy
        push xiz
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip6:
        ld wa,(xix+)
        ld iz,wa
        sub wa,de
        ld de,iz
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip6
        pop xiz
        pop xiy
        pop xix
        ret
_ip6_end:
_ip7:
        push xix
        push xiy
        ld xix,0x5600
        ld xiy,0x5600
        ld bc,32
        ld hl,0
        ld de,0
loopip7:
        ld wa,(xix+)
        ld de,wa
        add wa,wa
        xor wa,de
        add wa,0x1F3D
        xor wa,0xCC33
        ld (xiy+),wa
        add hl,wa
        sub bc,1
        jr nz,loopip7
        pop xiy
        pop xix
        ret
_ip7_end:
        end
