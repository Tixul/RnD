        $MAXIMUM
        module root_mux
        public _cpu_irq,_cpu_irq_end,_work,_work_end
        public _arm_dma,_remaining0,_remaining1,_initialise,_initialise_end
        public _deform_loop,_deform_loop_end
f_code section code large align=1,1
_cpu_irq:
        push xwa
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        ld wa,(0x5504)
        add wa,1
        ld (0x5504),wa
        ld wa,(0x5500)
        cp wa,2
        jr z,start_dma
        ld xix,(0x5508)
        ld xiy,(0x550C)
        cp wa,0
        jr nz,root_copy
        cp xiy,0x8802
        jr nz,copy_group_b
        call 0x6200
        jr copied
copy_group_b:
        call 0x6300
        jr copied
root_copy:
        ld wa,(xix+)
        ld (xiy),wa
copied:
        ld (0x5508),xix
        ld xwa,(0x550C)
        xor wa,0x80
        ld (0x550C),xwa
        ld wa,(0x5504)
        cp wa,8
        jr z,last_event
        ldb (0x22),16
        jr finished
last_event:
        ldb (0x20),0x80
        jr finished
start_dma:
        ld xix,(0x5508)
        ld wa,(xix)
        ld (0x8802),wa
        ldb (0x20),0x80
        ldb (0x22),16
        ldb (0x23),1
        call _arm_dma
        ldb (0x20),0x83
finished:
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        pop xwa
        reti
_cpu_irq_end:
_arm_dma:
        ld xwa,(0x5520)
        ldcl dmas0,xwa
        ld xwa,0x8802
        ldcl dmad0,xwa
        ld wa,7
        ldcw dmac0,wa
        ld a,9
        ldcb dmam0,a
        ld xwa,(0x5524)
        ldcl dmas1,xwa
        ld xwa,0x8882
        ldcl dmad1,xwa
        ld wa,7
        ldcw dmac1,wa
        ld a,9
        ldcb dmam1,a
        ldb (0x7C),0x10
        ldb (0x7D),0x11
        ret
_remaining0:
        ldcw hl,dmac0
        ret
_remaining1:
        ldcw hl,dmac1
        ret
_initialise:
        push xix
        ld xix,(0x5530)
        call 0x6200
        call 0x6300
        pop xix
        ret
_initialise_end:
_deform_loop:
        push xix
        push xiy
        ld xiy,(0x5534)
        add xiy,1
        ld xix,0x8806
        ld b,2
deform_group:
        ld de,31
deform_pixel:
        ld a,(xiy+)
        ld (xix),a
        add xix,4
        sub de,1
        jr nz,deform_pixel
        add xiy,1
        add xix,4
        sub b,1
        jr nz,deform_group
        pop xiy
        pop xix
        ret
_deform_loop_end:
_work:
        ld wa,(0x5600)
        ld de,4
work_loop:
        add wa,37
        xor wa,0xA531
        sub de,1
        jr nz,work_loop
        ld (0x5600),wa
        ret
_work_end:
        end
