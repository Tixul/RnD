        $MAXIMUM
        module ram_kernels
        public _kern_base, _kern_base_end
        public _kern_alu, _kern_alu_end
        public _kern_move, _kern_move_end
        public _kern_branch, _kern_branch_end
f_code section code large align=1,1
; cc900 u16 result in HL. Only caller-saved WA/BC/DE/HL used.
; No call, absolute code pointer or jump table INSIDE any copied range.
; All internal branches are relative; data lives at fixed work-RAM 0x5600.
; Use SUB for loop control: 16/32-bit register INC/DEC preserve Z.
_kern_base:
        ld hl,0
        ret
_kern_base_end:

; 64 turns x 8 additions = 512. The 16-bit sum intentionally cannot overflow.
_kern_alu:
        ld hl,0
        ld de,64
alu_loop:
        add hl,1
        add hl,1
        add hl,1
        add hl,1
        add hl,1
        add hl,1
        add hl,1
        add hl,1
        sub de,1
        jr nz,alu_loop
        ret
_kern_alu_end:

; Update 64 words by +7 and sum the new values. Input is reset to 0..63.
; Expected result 2016 + 64*7 = 2464; verifier checks EVERY output word too.
_kern_move:
        ld xde,0x5600
        ld bc,64
        ld hl,0
move_loop:
        ld wa,(xde)
        add wa,7
        ld (xde),wa
        add hl,wa
        inc 2,xde
        sub bc,1
        jr nz,move_loop
        ret
_kern_move_end:

; Count words below 32. Expected result 32; mixes taken/not-taken branches.
_kern_branch:
        ld xde,0x5600
        ld bc,64
        ld hl,0
branch_loop:
        ld wa,(xde)
        cp wa,32
        jr nc,branch_skip
        inc 1,hl
branch_skip:
        inc 2,xde
        sub bc,1
        jr nz,branch_loop
        ret
_kern_branch_end:
        end
