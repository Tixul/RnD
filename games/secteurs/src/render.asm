; render.asm - SECTEURS : render() of main.c ported to assembly, EXACTLY (the same integer results, 16-bit wraps
; included). The sectors front to back through the portals (a queue, QMAX 32), each wall turned (vertex cache TS/TZ/TX),
; clipped at NEAR, projected, its parameters at 0x5800 for mur.asm. Tables in ROM through RTAB (main.c).
; Locals at 0x5D60..0x5DBF.
        $MAXIMUM
        module render_asm
        public _render
        extern large _rpx, _rpy, _rpa, _reye, _rsec, _rdet, _rid, _px, _py, _pa, _eye, _sec, _det, _shown
        extern large _TZ, _TX, _TS, _qs, _qa, _qb, _nq, _rtab, _mur, _efface
f_ramc section code large align=1,1

RT_SN   equ 0
RT_VX   equ 4
RT_VY   equ 8
RT_W1   equ 12
RT_W2   equ 16
RT_WN   equ 20
RT_WT   equ 24
RT_WU   equ 28
RT_WL   equ 32
RT_SW0  equ 36
RT_SNW  equ 40
RT_SFL  equ 44
RT_SCE  equ 48
RT_WRT  equ 52          ; the level's wall records (gen.py: WRT_n)
RT_SLT  equ 56          ; (secteurs) the sectors' darkness -> PRM+0x28 (mur.asm: the light)

L_C     equ 0x5d60
L_S     equ 0x5d62
L_XC    equ 0x5d64
L_NC    equ 0x5d66
L_QI    equ 0x5d68
L_SC    equ 0x5d6a
L_XA    equ 0x5d6c
L_XB    equ 0x5d6e
L_W     equ 0x5d70
L_WE    equ 0x5d72
L_X1    equ 0x5d74
L_Y1    equ 0x5d76
L_X2    equ 0x5d78
L_Y2    equ 0x5d7a
L_Z1    equ 0x5d7c
L_XX1   equ 0x5d7e
L_Z2    equ 0x5d80
L_XX2   equ 0x5d82
L_U1    equ 0x5d84
L_U2    equ 0x5d86
L_NX    equ 0x5d88
L_FULL  equ 0x5d8a
L_P0    equ 0x5d8c
L_P1    equ 0x5d8e
L_I1    equ 0x5d90
L_I2    equ 0x5d92
L_S1    equ 0x5d94
L_S2    equ 0x5d96
L_C0    equ 0x5d98
L_C1    equ 0x5d9a
L_D     equ 0x5d9c
L_E     equ 0x5d9e
L_TMP   equ 0x5da0
L_RT    equ 0x5da4          ; RTAB copied to RAM (15 longs, to 0x5DDF)
L_KC    equ 0x5de0          ; (SCE[sc] - reye) 5, (SFL[sc] - reye) 5 of the sector being walked
L_KF    equ 0x5de2
L_CNT   equ 0x5de6          ; walls left in the sector
; (L_RT+RT_WRT): the wall records (ROM, gen.py, one table per level), 18 bytes each: 0 A = X2-X1, 2 B = Y2-Y1, 4 C = A Y1 - B X1 (long),
                            ;  8 2 W1, 10 2 W2, 12 u2 = WU + WL, 14 WN, 15 WU, 16 the texture's first page
WRS     equ 18

NEAR    equ 16
QMAX    equ 32
PRM     equ 0x5800

_render:
        push xix
        push xiy
        push xiz
        ld wa,(_px)
        ld (_rpx),wa
        ld wa,(_py)
        ld (_rpy),wa
        ld wa,(_pa)
        ld (_rpa),wa
        ld wa,(_eye)
        ld (_reye),wa
        ld wa,(_sec)
        ld (_rsec),wa
        ld wa,(_det)
        ld (_rdet),wa
        ld (PRM+0x26),wa
        ld wa,(_rid)
        inc 1,wa
        ld (_rid),wa
        ld xix,(_rtab)
        ld xiy,L_RT
        ld b,15
rtc:    ld xwa,(xix+)
        ld (xiy+),xwa
        djnz b,rtc
        ld wa,80
        ld bc,640
        cp (_rdet),0
        jr z,rdA
        ld wa,40
        ld bc,320
rdA:    ld (L_NC),wa
        ld (L_XC),bc
        ld xix,(L_RT+RT_SN)
        ld wa,(_rpa)
        add wa,256
        and wa,1023
        add wa,wa
        ld bc,(xix+wa)
        ld (L_C),bc
        ld wa,(_rpa)
        and wa,1023
        add wa,wa
        ld bc,(xix+wa)
        ld (L_S),bc
        ld wa,241
        cp (_shown),0
        jr z,rdB
        ld wa,1
rdB:    ld (PRM+0x24),wa
        call _efface
        ld a,(_rsec)
        ld (_qs),a
        ld a,0
        ld (_qa),a
        ld a,(L_NC)
        ld (_qb),a
        ld wa,1
        ld (_nq),wa
        ld wa,0
        ld (L_QI),wa
; ---------------------------------------------------------------- the queue
q_loop: ld wa,(L_QI)
        cp wa,(_nq)
        jrl uge,r_end
        ld b,0
        ld xix,_qs
        ld c,(xix+wa)
        ld (L_SC),bc
        ld xix,_qa
        ld c,(xix+wa)
        ld (L_XA),bc
        ld xix,_qb
        ld c,(xix+wa)
        ld (L_XB),bc
        inc 1,wa
        ld (L_QI),wa
        ld xix,(L_RT+RT_SW0)
        ld wa,(L_SC)
        ld c,(xix+wa)
        ld xix,(L_RT+RT_SNW)
        ld e,(xix+wa)
        ld d,0
        ld (L_CNT),de
        ld a,c
        ld c,WRS
        mul wa,c
        extz xwa
        add xwa,(L_RT+RT_WRT)
        ld xiz,xwa
        ld bc,(L_SC)
        add bc,bc
        ld xix,(L_RT+RT_SCE)
        ld wa,(xix+bc)
        call k5
        ld (L_KC),wa
        ld xix,(L_RT+RT_SFL)
        ld wa,(xix+bc)
        call k5
        ld (L_KF),wa
        ld bc,(L_SC)
        ld xix,(L_RT+RT_SLT)
        ld a,(xix+bc)
        ld (PRM+0x28),a
        ld a,0
        ld (PRM+0x29),a
w_loop: ld wa,(L_CNT)
        cp wa,0
        jrl z,q_loop
        dec 1,wa
        ld (L_CNT),wa
; back face: cr = (X2 - X1)(rpy - Y1) - (Y2 - Y1)(rpx - X1) = A rpy - B rpx - C (mod 2^32: the same bits)
        ld wa,(xiz+0)
        ld hl,(_rpy)
        muls xhl,wa
        ld wa,(xiz+2)
        ld bc,(_rpx)
        muls xwa,bc
        sub xhl,xwa
        sub xhl,(xiz+4)
        jr lt,front
        jrl nz,w_next
; cr = 0: the camera ON a portal of its own sector -> the whole window goes through
        ld c,(xiz+14)
        cp c,255
        jrl z,w_next
        ld wa,(L_SC)
        cp wa,(_rsec)
        jrl nz,w_next
        ld wa,(_nq)
        cp wa,QMAX
        jrl uge,w_next
        ld xix,_qs
        ld (xix+wa),c
        ld b,(L_XA)
        ld xix,_qa
        ld (xix+wa),b
        ld b,(L_XB)
        ld xix,_qb
        ld (xix+wa),b
        incw 1,(_nq)
        jrl w_next
front:  ld bc,(xiz+8)
        ld de,(xiz+10)
; the two vertices, turned once per image
        ld xix,_TS
        ld wa,(_rid)
        cp wa,(xix+bc)
        jr z,f1
        ld (xix+bc),wa
        call vnew
f1:     ld xix,_TS
        ld wa,(_rid)
        cp wa,(xix+de)
        jr z,f2
        ld (xix+de),wa
        push bc
        ld bc,de
        call vnew
        pop bc
f2:     ld xix,_TZ
        ld wa,(xix+bc)
        ld (L_Z1),wa
        ld wa,(xix+de)
        ld (L_Z2),wa
        ld xix,_TX
        ld wa,(xix+bc)
        ld (L_XX1),wa
        ld wa,(xix+de)
        ld (L_XX2),wa
; u1 u2
        ld c,(xiz+15)
        ld b,0
        ld (L_U1),bc
        ld bc,(xiz+12)
        ld (L_U2),bc
; z1 <= 0 and z2 <= 0 -> skip
        ld wa,(L_Z1)
        cp wa,0
        jr gt,zz1
        ld wa,(L_Z2)
        cp wa,0
        jrl le,w_next
zz1:
        ld c,(xiz+14)
        ld b,0
        ld (L_NX),bc
        ld wa,0
        ld (L_FULL),wa
        ld (L_P0),wa
        ld (L_P1),wa
        cp c,255
        jrl z,nport
; the portal's window: TRUE projection (z >= 1), screen edge if behind
        ld wa,(L_Z1)
        cp wa,0
        jr gt,pp0
        ld wa,(L_XA)
        jr pp0s
pp0:    ld bc,wa
        ld wa,(L_XX1)
        muls xwa,(L_XC)
        call sdiv
        ld bc,(L_XC)
        exts xbc
        add xwa,xbc
        call clampl
        sub wa,8
        call cd16
        cp wa,(L_XA)
        jr ge,pp0s
        ld wa,(L_XA)
pp0s:   ld (L_P0),wa
        ld wa,(L_Z2)
        cp wa,0
        jr gt,pp1
        ld wa,(L_XB)
        jr pp1s
pp1:    ld bc,wa
        ld wa,(L_XX2)
        muls xwa,(L_XC)
        call sdiv
        ld bc,(L_XC)
        exts xbc
        add xwa,xbc
        call clampl
        sub wa,8
        call cd16
        cp wa,(L_XB)
        jr le,pp1s
        ld wa,(L_XB)
pp1s:   ld (L_P1),wa
        ld wa,(L_Z1)
        cp wa,NEAR
        jr lt,nport
        ld wa,(L_Z2)
        cp wa,NEAR
        jr lt,nport
        ld wa,1
        ld (L_FULL),wa
nport:
; both nearer than NEAR: only the portal
        ld wa,(L_Z1)
        cp wa,NEAR
        jr ge,nn1
        ld wa,(L_Z2)
        cp wa,NEAR
        jr ge,nn1
        call qpush
        jrl w_next
nn1:
; clip at NEAR
        ld wa,(L_Z1)
        cp wa,NEAR
        jr ge,cl2
        ld bc,NEAR
        sub bc,wa
        ld (L_D),bc
        ld bc,(L_Z2)
        sub bc,wa
        ld (L_E),bc
        ld wa,(L_XX2)
        sub wa,(L_XX1)
        muls xwa,(L_D)
        ld bc,(L_E)
        call sdiv
        add wa,(L_XX1)
        ld (L_XX1),wa
        ld wa,(L_U2)
        sub wa,(L_U1)
        muls xwa,(L_D)
        ld bc,(L_E)
        call sdiv
        add wa,(L_U1)
        ld (L_U1),wa
        ld wa,NEAR
        ld (L_Z1),wa
        jr cl3
cl2:    ld wa,(L_Z2)
        cp wa,NEAR
        jr ge,cl3
        ld bc,NEAR
        sub bc,wa
        ld (L_D),bc
        ld bc,(L_Z1)
        sub bc,wa
        ld (L_E),bc
        ld wa,(L_XX1)
        sub wa,(L_XX2)
        muls xwa,(L_D)
        ld bc,(L_E)
        call sdiv
        add wa,(L_XX2)
        ld (L_XX2),wa
        ld wa,(L_U1)
        sub wa,(L_U2)
        muls xwa,(L_D)
        ld bc,(L_E)
        call sdiv
        add wa,(L_U2)
        ld (L_U2),wa
        ld wa,NEAR
        ld (L_Z2),wa
cl3:
; i = 2^18 / z ; S = clampl(XC + ((x i 5) >> SH))
        ld xwa,262144
        div xwa,(L_Z1)
        ld (L_I1),wa
        ld xwa,262144
        div xwa,(L_Z2)
        ld (L_I2),wa
        ld wa,(L_XX1)
        muls xwa,(L_I1)
        call proj
        ld (L_S1),wa
        ld wa,(L_XX2)
        muls xwa,(L_I2)
        call proj
        ld (L_S2),wa
        cp wa,(L_S1)
        jrl le,w_next
; the columns
        ld wa,(L_S1)
        sub wa,8
        call cd16
        cp wa,(L_XA)
        jr ge,cc0
        ld wa,(L_XA)
cc0:    ld (L_C0),wa
        ld wa,(L_S2)
        sub wa,8
        call cd16
        cp wa,(L_XB)
        jr le,cc1
        ld wa,(L_XB)
cc1:    ld (L_C1),wa
        cp (L_FULL),0
        jr z,nfull
        ld wa,(L_C0)
        ld (L_P0),wa
        ld wa,(L_C1)
        ld (L_P1),wa
nfull:  ld wa,(L_C0)
        cp wa,(L_C1)
        jrl ge,nomur
        ld (PRM+0x04),wa
        ld wa,(L_C1)
        ld (PRM+0x06),wa
        ld wa,(L_S1)
        ld (PRM+0x00),wa
        ld wa,(L_S2)
        ld (PRM+0x02),wa
        ld wa,(L_I1)
        ld (PRM+0x08),wa
        ld wa,(L_U1)
        muls xwa,(L_I1)
        sra 8,xwa
        ld (PRM+0x0a),wa
        ld wa,(L_I2)
        ld (PRM+0x14),wa
        ld wa,(L_U2)
        muls xwa,(L_I2)
        sra 8,xwa
        ld (PRM+0x16),wa
        ld wa,(L_KC)
        ld (PRM+0x0c),wa
        ld wa,(L_KF)
        ld (PRM+0x0e),wa
        ld xix,(L_RT+RT_SCE)
        ld xiy,(L_RT+RT_SFL)
        ld bc,(L_NX)
        cp c,255
        jr z,mplein
        add bc,bc
        ld wa,(xix+bc)
        call k5
        ld (PRM+0x10),wa
        ld wa,(xiy+bc)
        call k5
        ld (PRM+0x12),wa
        ld wa,6
        jr mtype
mplein: ld wa,4
mtype:  ld (PRM+0x20),wa
        ld wa,(xiz+16)
        ld (PRM+0x22),wa
        call _mur
nomur:  call qpush
w_next: add xiz,WRS
        jrl w_loop
r_end:  pop xiz
        pop xiy
        pop xix
        ret

; ---------------------------------------------------------------- helpers
; vnew: bc = 2 v -> TZ[v], TX[v]
vnew:   push de
        push xiz
        ld xix,(L_RT+RT_VX)
        ld de,(xix+bc)
        sub de,(_rpx)
        ld xix,(L_RT+RT_VY)
        ld hl,(xix+bc)
        sub hl,(_rpy)
        ld wa,de
        muls xwa,(L_C)
        ld xiz,xwa
        ld wa,hl
        muls xwa,(L_S)
        add xwa,xiz
        sra 14,xwa
        ld xix,_TZ
        ld (xix+bc),wa
        ld wa,de
        muls xwa,(L_S)
        ld xiz,xwa
        ld wa,hl
        muls xwa,(L_C)
        sub xiz,xwa
        sra 14,xiz
        ld xix,_TX
        ld (xix+bc),iz
        pop xiz
        pop de
        ret

; sdiv: xwa (s32) / bc (s16, not 0), truncated toward zero -> xwa (s32). A quotient out of 16 bits comes back as
;   +-40000 (only ever clamped to +-30000 after, or impossible).
sdiv:   ld (L_TMP),xwa
        ld xde,xwa
        cp xde,0
        jr ge,sd1
        ld xde,0
        sub xde,xwa
sd1:    ld xhl,0
        ld hl,bc
        cp hl,0
        jr ge,sd2
        ld hl,0
        sub hl,bc
sd2:    ld xwa,xde
        srl 15,xde
        cp xde,xhl
        jr uge,sd_ov
        div xwa,hl
        extz xwa
        ld de,(L_TMP+2)
        xor de,bc
        bit 15,de
        ret z
        ld xde,0
        sub xde,xwa
        ld xwa,xde
        ret
sd_ov:  ld de,(L_TMP+2)
        xor de,bc
        ld xwa,40000
        bit 15,de
        ret z
        ld xwa,-40000
        ret

; clampl: xwa (s32) -> wa in [-30000, 30000]
clampl: cp xwa,30000
        jr gt,cl_hi
        cp xwa,-30000
        jr lt,cl_lo
        ret
cl_hi:  ld wa,30000
        ret
cl_lo:  ld wa,-30000
        ret

; cd16: wa = -((-wa) >> 4)
cd16:   neg wa
        sra 4,wa
        neg wa
        ret

; proj: xwa = x i -> wa = clampl(XC + ((x i 5) >> (11 + rdet)))
proj:   ld xbc,xwa
        sll 2,xwa
        add xwa,xbc
        sra 11,xwa
        cp (_rdet),0
        jr z,pj1
        sra 1,xwa
pj1:    ld bc,(L_XC)
        exts xbc
        add xwa,xbc
        jr clampl

; k5: wa = (wa - reye) 5
k5:     sub wa,(_reye)
        ld de,wa
        sll 2,wa
        add wa,de
        ret

; qpush: the portal (NX, P0, P1) into the queue if NX != 255, P0 < P1, nq < QMAX
qpush:  ld bc,(L_NX)
        cp c,255
        ret z
        ld wa,(L_P0)
        cp wa,(L_P1)
        ret ge
        ld wa,(_nq)
        cp wa,QMAX
        ret uge
        ld xix,_qs
        ld (xix+wa),c
        ld b,(L_P0)
        ld xix,_qa
        ld (xix+wa),b
        ld b,(L_P1)
        ld xix,_qb
        ld (xix+wa),b
        incw 1,(_nq)
        ret
        end
