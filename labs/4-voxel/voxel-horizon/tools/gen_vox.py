"""Writes src/vox.asm: the kernel of VOXEL_TEXTURE, unrolled, copied to RAM at KER by main.c.
The ray only gives the SHAPE. Each screen line between two samples reads its own point of the 512 x 512 texture (one byte =
4 pixels): position interpolated along the ray, two multiplications per run, then 6 instructions per line.
Register bank of the ray: XHL position (v 8.8 << 16 | u 8.8), XIX step, XWA map (QWA = page: height, +1 family, +2 far colour),
B height, C = cam - 128 (patched in the code), QBC = PROJ page, XIZ = RAM row of the current summit, one more byte per sample,
XDE = 32 x lines of the run. XIY = tile cell written last: going down 2 by 2.
Next bank (incf): XHL position in the texture, XDE step per line, XWA texture page, B pixels.
RAM rows 0x4400 + 32 t: 0..22 thresholds, 24 word 65536 / t, 26 word entry of the fill, 29 t, 30 word entry of the textured run.
RAM: 0x6500 long position; 0x6504 long tiles; 0x6508 long rays; 0x650C word old summits; 0x650E byte set << 6; 0x650F first palette; 
0x6512 word map cell at the bottom of the column; 
0x651E word summit of the left column. 0x6520 long heading << 8 | column pair x 4; 0x6524 and 0x6528 half steps; 0x6600 (set A) or 0x6A00 [family << 5 | sample + 1] -> high byte of the cell (palette)."""
import runpy
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]; G = runpy.run_path(str(HERE / 'generate.py'), run_name='gen')
H, SEGS, NZ, ROWS, KT = (G[n] for n in ('H', 'SEGS', 'NZ', 'ROWS', 'KT')); o = []; w = o.append
SEUIL, MT, KD = G['SEUIL'], G['MT'], G['KD']; ND = MT // 2
CZ = 3                            # byte to patch in cp (xiz+d),n
KTP = '\n'.join(f'        dw p{k}+1-_vox_draw,t_pres8-p{k}-3,t_moy-p{k}-3' for k in range(5, KT))
NCH = 32                          # unrolled lines of a textured run; beyond that, it is run several times
db = lambda *b: '        db ' + ','.join(f'0x{x:02x}' for x in b)
W_B, W_A = db(0xF4, 0xF5, 0x42), db(0xF4, 0xF5, 0x41)          # ld (-xiy:2),b and a
SUB_DE = db(0xD7, 0xD8, 0xCA, 32 * NCH & 255, 32 * NCH >> 8)    # sub de',32 x NCH
DE2_BC, BC2_BC, CP_HL_DE2, CP_IZ_DE2 = db(0xD7, 0x28, 0x99), db(0xD7, 0x24, 0x99), db(0xD7, 0x28, 0xF3), db(0xD7, 0x28, 0xF6)   # ld rde2,bc ; ld rbc2,bc ; cp hl,rde2 ; cp iz,rde2
DJ_QDE2, CP_QDE2 = db(0xD7, 0x2A, 0x1C, 3), db(0xD7, 0x2A, 0xCF, G['COLS'] // 2, 0)     # djnz qde2,+3 (DEC leaves the flags alone) ; cp qde2,20
XWA_XHL0, W_QW, W_IZL, QWA_IMM = db(0xE7, 0x0C, 0x88), db(0xC7, 0xE3, 0x88), db(0xC7, 0xF8, 0x88), db(0xD7, 0xE2, 0x03, 0x22, 0)     # ld xwa,xhl0 ; ld w,qw ; ld w,izl ; ld qwa,page
XHL_, XBC_DE, BC_DE = db(0xE7, 0xDC, 0x8B), db(0xE7, 0xD8, 0x89), db(0xD7, 0xD8, 0x89)   # ld xhl,xhl' ; ld xbc,xde' ; ld bc,de'
w(f"""; vox.asm - written by tools/gen_vox.py (VOXEL_TEXTURE), do not edit.
        $MAXIMUM
        module vox
        public _vox_cams, _vox_kts, _vox_pente, _vox_draw, _vox_end, _vox_cam, _vox_hm, _vox_dbl, _vox_kt, _vox_ent, _vox_fil, v_next
f_code section code large align=1,1
_vox_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        push sr
        ldf 2                   ; bank of the palettes: A the last one, BC map cell, DE threshold, QDE columns, XHL table
r_pal:  ld xhl,0x6600
        ld a,(0x650f)
        ld xbc,0
        ld qde,{G['COLS']}
        ldf 0
        ld xiy,(0x6504)
        add xiy,{2 * H + 1}
v_col:  ld xhl,(0x6508)
        ld xix,(xhl+)
        ld (0x6508),xhl
        ld bc,0xffff            ; left column: no palette to choose
        bit 0,iy
        jr nz,v_g
        ld bc,{ROWS + 32 * SEUIL}
v_g:
{DE2_BC}
        ld bc,(0x6512)
{BC2_BC}
        ld xhl,xix              ; depart : {G['Z0']} texels
        add xhl,xix
        add xhl,xix
        add xhl,xhl
        ld (0x6528),xhl         ; 6 d: the middle of a far segment
        add xhl,(0x6500)
        ld xiz,{ROWS}
        ld xde,0
pj0:    ld xbc,0x2d0000
hm0:    ld xwa,0x210000
cg:     ld c,0x55""")
k = 0; cams = ['cg+1-_vox_draw']; assert G['Z0'] == 6
for s, (n, st) in enumerate(SEGS):
    w({4: '        add xix,xix\n        ld (0x6524),xix\n        add xix,xix', 8: '        add xix,xix', 12: '        add xix,(0x6524)\n        add xix,(0x6524)'}[st])
    if k == KT: w(f'cz:     cp (xiz+{28 - k}),0x55  ; nothing can stick out any more: the column is done\n        jrl nc,v_fin')
    for _ in range(n):
        w(f"""        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s{k}
        ld c,{2 * k}
        ld de,(xbc)
        sub de,iz
        add iz,de
p{k}:    calr {'t_ltex' if k >= KT else 't_pres2' if k < KD else 't_pres%d' % st}
c{k}:    ld c,0x55
s{k}:""")
        cams.append(f'c{k}+1-_vox_draw'); k += 1
def page(p): return f"""        add xhl,xhl             ; two texels per map cell; the bits shifted out choose the page
{p}:    ld wa,0x000c
        adc a,a
        ldcf 0,ql
        adc a,a
        ld qwa,wa"""
w(f"""v_fin:  ld xhl,0
        ld hl,iz
        and l,0xe0
        ld a,(xhl+29)           ; lines covered
        ld xbc,0
        ld bc,(0x650c)          ; the old summit of this column in this tile set
        incw 1,(0x650c)
        ld xde,0
        ld e,(xbc)
        ld (xbc),a
        sub e,a
        jr ule,v_plein
        sll 5,de
        ld de,(xde+{ROWS + 26})
        ld a,0                  ; the sky takes back what stuck out
        call xde
v_plein: bit 0,iy
        jr z,v_droite
        ld (0x651e),hl
        ld xiy,(0x6504)
        add xiy,{2 * H}
        jrl v_next
v_droite: cp hl,(0x651e)        ; the tiles touched by the higher crest of the two columns
        jr nc,v_d1
        ld hl,(0x651e)
v_d1:   add hl,{32 * (SEUIL - 1)}
{CP_HL_DE2}
        jr c,v_d2
        ld iz,hl
        calr r_der
v_d2:   incw 4,(0x6520)
        incw 2,(0x6512)
        ld xiy,(0x6504)
        add xiy,{4 * H + 1}
        ld (0x6504),xiy
        decw 1,(0x6504)
        decw {2 * H - 0 and 1},(0x6504)
v_next:
{DJ_QDE2}
        jrl v_bout
{CP_QDE2}
        jrl nz,v_col
; half way: the time. When late, runs 5..7 of the right half are plain. 0x6580 start time, 0x6582 address of the frame counter
        ld xde,0
        ld de,(0x6582)
v_relit: ld hl,(xde)
        ld a,(0x8009)
        cp hl,(xde)
        jr nz,v_relit
        cp a,152
        jr c,v_t1
        cp a,154
        jr c,v_relit
        sub a,199
v_t1:   add a,47
        ld w,0
        mul xhl,199
        add hl,wa
        sub hl,(0x6580)
        ld (0x6584),hl
v_moit: cp hl,{G['MOITIE']}
        jrl le,v_col
        ldw (0x4f40+p5+1-_vox_draw),t_moy-p5-3
        ldw (0x4f40+p6+1-_vox_draw),t_moy-p6-3
        ldw (0x4f40+p7+1-_vox_draw),t_moy-p7-3
        ldw (0x4f40+lt0+2-_vox_draw),{32 * G['MINFS'][5]}
        ld (0x652c),16
        jrl v_col
v_bout: pop sr
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; a near run: one texture read per line. Step per line = 8 d / m: a table in
; the cartridge [m][heading][column pair], whose bases are in RAM at 0x6660 + 32 m
t_pres2: cp b,0x55
        jrl z,t_mer
{CP_IZ_DE2}
        jr c,tp2
        calr r_att
tp2:    cp de,{32 * MT}
        jrl ugt,t_lent
        incf
{XHL_}
{XBC_DE}
        ld xbc,(xbc+0x6660)
        add bc,(0x6520)
        ld xde,(xbc)
        sub xhl,xix
{page('pg2')}
{XBC_DE}
        add xde,xde             ; m lines = m / 2 reads; the entry is in the row, bytes 20 and 21
        ld bc,(xbc+{ROWS + 20})
        jp xbc
t_un:   add xhl,xix             ; a single line: the point that was hit
        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
{W_B}
        decf
        ret
t_pres4: cp b,0x55
        jrl z,t_mer
{CP_IZ_DE2}
        jr c,tp4
        calr r_att
tp4:    cp de,{32 * MT}
        jrl ugt,t_lent
        incf
{XHL_}
{XBC_DE}
        ld xbc,(xbc+0x6660)
        add bc,(0x6520)
        ld xde,(xbc)
        sub xhl,xix
{page('pg4')}
{XBC_DE}
        ld bc,(xbc+{ROWS + 30})
        jp xbc
t_moy:  cp de,{32 * G['HAUT']}
        jrl c,t_loin
t_pres8: cp b,0x55
        jrl z,t_mer
{CP_IZ_DE2}
        jr c,tp8
        calr r_att
tp8:    cp de,{32 * MT}
        jrl ugt,t_lent
        incf
{XHL_}
{XBC_DE}
        ld xbc,(xbc+0x6664)
        add bc,(0x6520)
        ld xde,(xbc)
        sub xhl,xix
{page('pg8')}
{XBC_DE}
        ld bc,(xbc+{ROWS + 30})
        jp xbc
; more lines than the table knows: two multiplications
t_lent: incf
{XHL_}
        sub xhl,xix
{XBC_DE}
        ld bc,(xbc+{ROWS + 24})
        ld wa,qix
        muls xwa,bc
        ld de,qwa
        ld qde,de
        ld wa,ix
        muls xwa,bc
        ld de,qwa
        add xde,xde
{page('pg0')}
{XBC_DE}
        ld bc,(xbc+{ROWS + 30})
        jp xbc
; a far run: one read per line in the far 256 x 256 map, steps of 12 cells; table bases in the row, bytes 16..19
t_ltex: cp b,0x55
        jrl z,t_mer
{CP_IZ_DE2}
        jr c,lt0
        calr r_attl
lt0:    cp de,{32 * G['MINF']}
        jr c,tl0
        incf
{XHL_}
        sub xhl,xix
{XBC_DE}
        cp bc,{32 * G['MF']}
        jr ugt,lt_l
        ld xbc,(xbc+{ROWS + 16})
        add bc,(0x6520)
        ld xde,(xbc)
        jr r_lt
lt_l:   ld bc,(xbc+{ROWS + 24})
        ld wa,qix
        muls xwa,bc
        ld de,qwa
        ld qde,de
        ld wa,ix
        muls xwa,bc
        ld de,qwa
r_lt:
{QWA_IMM}
{XBC_DE}
        ld bc,(xbc+{ROWS + 30})
        jp xbc
; a far run: plain
t_loin: cp b,0x55
        jr z,t_mer
{CP_IZ_DE2}
        jr c,tl0
        calr r_attl
tl0:    inc 2,qwa
        ld a,(xwa)
        dec 2,qwa
        ld de,(xde+{ROWS + 26})
        jp xde
t_mer:  ld a,0
        ld de,(xde+{ROWS + 26})
        jp xde
; the tiles reached: palette = family of the ground hit and distance; r_der: with the last palette
r_der:  ldf 2
        jr r_a1
r_attl: ldf 2
{XWA_XHL0}
        sub xwa,(0x6528)
        jr r_a0
r_att:  ldf 2                   ; the family is read near the middle of the segment
{XWA_XHL0}
        sub xwa,(0x6524)
r_a0:   ld a,w
{W_QW}
r_fam:
{QWA_IMM}
        ld a,(xwa)
{W_IZL}
        and w,31
        or a,w
        ld l,a
        ld a,(xhl)
r_a1:   ld (xbc),a
        sub bc,64
        inc 1,d
        cp iz,de
        jr nc,r_a1
        ldf 0
        ret
t_gros: pushw 0                 ; more than {NCH} lines: a whole run, then the rest
        pushw 0x4f40+t_gros2-_vox_draw
        jr t_serie
t_gros2: incf
{SUB_DE}
{BC_DE}
        ld bc,(xbc+{ROWS + 30})
        jp xbc
t_serie:""")
for _ in range(NCH): w(f"        add xhl,xde\n        ld w,qh\n        ld a,h\n        ld b,(xwa)\n{W_B}")
w('        decf\n        ret\nt_doubl:')
for _ in range(ND): w(f"        add xhl,xde\n        ld w,qh\n        ld a,h\n        ld b,(xwa)\n{W_B}\n{W_B}")
w('        decf\n        ret\nt_doubi:')
for _ in range(ND - 1): w(f"        add xhl,xde\n        ld w,qh\n        ld a,h\n        ld b,(xwa)\n{W_B}\n{W_B}")
w(W_B + '\n        decf\n        ret\nt_plein:')
for _ in range(H): w(W_A)
w("        ret\n_vox_end:\n_vox_cam:")
for c in cams: w(f"        dw {c}")
w(f"""        dw 0
        dw t_pres2+2-_vox_draw,t_pres4+2-_vox_draw,t_pres8+2-_vox_draw,t_loin+2-_vox_draw,t_ltex+2-_vox_draw,0
_vox_kt:                        ; or, towards t_pres8, towards t_loin: runs 5..7 go plain when the picture is too expensive
{KTP}
_vox_hm:
        dw hm0+3-_vox_draw
        dw pj0+3-_vox_draw
        dw pg0+1-_vox_draw
        dw pg4+1-_vox_draw
        dw r_pal+2-_vox_draw
        dw pg8+1-_vox_draw
        dw pg2+1-_vox_draw
        dw cz+{CZ}-_vox_draw
        dw r_fam+3-_vox_draw
        dw r_lt+3-_vox_draw
        dw lt0+2-_vox_draw
        dw v_moit+2-_vox_draw
_vox_dbl:                       ; the entry in the doubled run, 0..{H} lines
""" + '\n'.join('        dw t_un-_vox_draw' if m < 2 or m > MT else f'        dw t_doubi+{15 * (ND - 1 - m // 2)}-_vox_draw' if m & 1 else f'        dw t_doubl+{15 * (ND - m // 2)}-_vox_draw' for m in range(H + 1)) + f"""
_vox_ent:                       ; the entry in the textured run, 0..{H} lines
""" + '\n'.join(f"        dw t_serie+{12 * (NCH - m)}-_vox_draw" if m <= NCH else "        dw t_gros-_vox_draw" for m in range(H + 1)) + """
_vox_fil:
""" + '\n'.join(f"        dw t_plein+{3 * (H - m)}-_vox_draw" for m in range(H + 1)))
PENTE = G['PENTE']; hb = lambda *v: '        db ' + ','.join(f'0x{x:02x}' for x in v)
w(f'''f_code section code large align=1,1
; the kernel settings: (0x6530) = cam - 128 to patch everywhere, then its opposite; (0x6531) = kt
_vox_cams: push xde
        push xhl
        ld a,(0x6530)
        ld xhl,_vox_cam
        calr vc_1
        neg a
        calr vc_1
        pop xhl
        pop xde
        ret
vc_1:   ld xde,0
vc_2:   ld de,(xhl+)
        cp de,0
        ret z
        ld (xde+0x4f40),a
        jr vc_2
_vox_kts: push xbc
        push xde
        push xhl
        ld xhl,_vox_kt
        ld b,{KT - 5}
        ld c,(0x6531)
        sub c,5                 ; the first c: textured
        ld xde,0
vk_1:   ld de,(xhl+)
        ld wa,(xhl+)
        cp c,0
        jr z,vk_2
        dec 1,c
        ld (xde+0x4f40),wa
        inc 2,xhl
        djnz b,vk_1
        jr vk_3
vk_2:   ld wa,(xhl+)
        ld (xde+0x4f40),wa
        djnz b,vk_1
vk_3:   pop xhl
        pop xde
        pop xbc
        ret
; Sloped crests, after the picture: a step of 2 to {PENTE - 1} lines between two columns receives a triangle cut in the pixels of the
; higher column. XIZ summits, XDE bottom of the pair + 2, B columns left (even = left column), C previous summit (true one).
_vox_pente:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiz,0
        ld iz,(0x650c)
        sub iz,40
        ld xde,(0x6504)
        sub xde,{40 * H}
        add xde,{2 * H}
        subw (0x6512),40
        ld b,40
        ld c,(xiz)
        jp pe_c
pe_z:   pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
PAL_ICI
f_ramc section code large align=1,1
pe_c:   ld a,(xiz)
        ld l,c
        sub l,a                 ; the step on the left
        cp l,{PENTE}
        jr c,pe_1
        ld l,0
pe_1:   ld w,(xiz+1)
        cp b,1
        jr z,pe_0
        sub w,a                 ; the step on the right
        cp w,{PENTE}
        jr c,pe_2
pe_0:   ld w,0
pe_2:   cp l,w
        jr nc,pe_g
        cp w,2
        jr nc,pe_d
pe_n:   ld c,a
pe_s:   inc 1,xiz
        djnz b,pe_p
        jp pe_z
pe_p:   bit 0,b
        jrl nz,pe_c
        add xde,{2 * H}
        incw 2,(0x6512)
        jrl pe_c
pe_g:   cp l,2
        jrl c,pe_n
        ld w,l
        push bc
        calr pe_dest
        jr nz,pe_g1
        inc 1,xiy
        ld xix,xiy
        sub xix,{2 * H + 1}
        calr pe_tri
        ld ix,-2                ; the left pair: its palettes
        ld l,(xiz+1)
        jp pe_pal
pe_g1:  ld xix,xiy
        inc 1,xix
        calr pe_tri
        jr pe_f
pe_d:   push bc
        calr pe_dest
        add xhl,pe_m2-pe_m1
        bit 0,b
        jr nz,pe_d1
        ld xix,xiy
        inc 1,xiy
        calr pe_tri
        jr pe_f
pe_d1:  ld xix,xiy
        add xix,{2 * H + 1}
        calr pe_tri
        ld ix,2
        ld l,(xsp)              ; C pushed: the true summit of the left column of the pair
        jp pe_pal
; the tiles opened by the slope: palette of the neighbouring pair. A = t, C = t + D, L = the other summit of the pair
pe_pal: cp l,a
        jr c,pe_l
        ld a,l
pe_l:   add a,7
        srl 3,a
        ld b,c
        add b,7
        srl 3,b
        sub b,a
        jr ule,pe_x
        ld h,0
        ld l,a
        sll 6,hl
        ld xiy,0
        ld iy,(0x6512)
        sub iy,hl
        add ix,iy
        extz xix
pe_q:   ld a,(xix)
        ld (xiy),a
        sub ix,64
        sub iy,64
        djnz b,pe_q
PAL_FIN
pe_f:   ld a,(xiz)
        ld (xiz),c              ; for the erasing
        pop bc
        ld c,a
        jrl pe_s
; A = t, W = D -> XIY line t of the pair (+ 2), XHL masks, C = t + D; Z: left column
pe_dest: ld h,0
        ld l,a
        add hl,hl
        extz xhl
        ld xiy,xde
        sub xiy,xhl
        ld l,w
        ld h,{PENTE}
        mul hl,h
        extz xhl
        add xhl,pe_m1
        ld c,a
        add c,w
        bit 0,b
        ret
pe_tri: ld qa,a
pe_t:   ld a,(xhl+)
{hb(0xC4, 0xF1, 0xC1)}
{hb(0xF4, 0xF5, 0x41)}
        djnz w,pe_t
        ld a,qa
        ret
f_code section code large align=1,1
pe_m1:''')
nb = lambda D, l: max(1, min(4, ((D - l) * 8 // D + 1) // 2)) if l < D else 0
for M in (lambda n: 0xFF << 8 - 2 * n & 0xFF, lambda n: 0xFF >> 8 - 2 * n):
    if M(1) == 3: w('pe_m2:')
    for D in range(PENTE): w(hb(*[M(nb(D, l)) if D else 0 for l in range(PENTE)]))
w('        end')
t = '\n'.join(o) + '\n'
a, b = t.index('; the tiles opened by the slope'), t.index('PAL_FIN\n'); bloc = t[a:b]; t = (t[:a] + t[b + 8:]).replace('PAL_ICI\n', bloc + 'pe_x:   jp pe_f\n')
# the tile pointer: 0x6504 = top tile of the tile column, moves one tile column on
a = t.index("v_d2:"); b = t.index("v_next:"); t = t[:a] + f"""v_d2:   incw 4,(0x6520)
        incw 2,(0x6512)
        ld xiy,(0x6504)
        add xiy,{2 * H}
        ld (0x6504),xiy
        add xiy,{2 * H + 1}
""" + t[b:]
(HERE / 'src/vox.asm').write_text(t)
