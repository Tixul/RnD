"""Writes src/vox.asm: the engine of VOXEL_LISIBLE, unrolled, copied to RAM at KER by main.c.
Casting: XHL position (v 8.8 << 16 | u 8.8), XIX step, XWA map (QWA = page), B height, C = cam - 128 (patched in the code
when the camera moves), QBC = PROJ page, XIZ = RAM row of the current summit, one byte further per sample, E = material.
At each change of material, two words on the stack: material, then summit row + sample number. No pixel is written.
Drawing: the list is read back from top to bottom; an unrolled run of 88 writes, entered at the summit of the pass, and a RET
is planted on the line where the pass below starts. Right columns: the palette of the tiles, in the same go.
Fixed RAM: 0x6500 long position; 0x6504 long tiles of the hidden set; 0x6508 long rays; 0x650C word old summits (40 bytes);
0x6510 word columns; 0x6512 word high byte of the map cell; 0x6516 last sample of the pass; 0x6517 set << 6;
0x6518 long current cell; 0x6520 per tile row (middle line + 1, flat ground sample), ends with 0; 0x6560 material -> 4 pixels;
0x6570 long stack and 0x6574 / 0x6576 row and material at the end of the near segment; 0x6578 summit of the pass;
0x657A word bottom of the column (material, lines) already on screen in this set. The near segment (10 samples, 26 texels) is cast ONCE
for two columns: there the map is coarser than the columns.
0x6600 [jeu << 6 | famille << 5 | echantillon] -> octet haut de la case (palette)."""
import runpy
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]; G = runpy.run_path(str(HERE / 'generate.py'), run_name='gen')
H, SEGS, NZ, ROWS, FARK = (G[n] for n in ('H', 'SEGS', 'NZ', 'ROWS', 'FARK')); o = []; w = o.append
HM, PROJ = 0x21, 0x2D
PAS, DEPART = 12, 20   # the brake: column c should start before DEPART + PAS * c lines
w(f"""; vox.asm - written by tools/gen_vox.py (VOXEL_LISIBLE), do not edit.
        $MAXIMUM
        module vox
        public _vox_draw, _vox_end, _vox_run, _vox_cam, _vox_hm, v_dessin, v_ciel, v_new, l_loop, r_loop, r_att, v_next, v_loin
f_code section code large align=1,1
_vox_draw:
        push xbc
        push xde
        push xhl
        push xix
        push xiy
        push xiz
        ld xiy,(0x6504)
        add xiy,129             ; left half of the first tile, middle of the column
        ldw (0x6510),{G['COLS']}
        ld xhl,0x6680           ; aucun bord connu
        ld xwa,0x80808080
        ld b,8
v_vide: ld (xhl+),xwa
        ld (xhl+),xwa
        ld (xhl+),xwa
        ld (xhl+),xwa
        djnz b,v_vide
        ld (0x657e),0
v_col:  incb 1,(0x657e)
        ld a,(0x657e)
        and a,3
        cp a,1
        jr nz,pj0
        calr v_temps
pj0:    ld xbc,0x{PROJ:02x}0000
        ld xhl,(0x6508)
        ld xix,(xhl+)
        ld (0x6508),xhl
hm0:    ld xwa,0x{HM:02x}0000
        ld xhl,xix
        bit 0,iy
        jrl z,v_right
        add xhl,xix             ; depart : {G['Z0']} texels
        add xhl,xix
        add xhl,xhl
        add xhl,(0x6500)
        add xix,xix
        ld xiz,0x{ROWS:08x}
        ld xde,0
        push de                 ; end of the list
cg:     ld c,0x55""")
k = 0; cams = ['cg+1-_vox_draw', 'cr+1-_vox_draw']; assert G['Z0'] == 6 and SEGS[0] == (10, 2) and SEGS[1][1] == 4
for s, (n, st) in enumerate(SEGS):
    if s: assert st in (2 * SEGS[s - 1][1], 3 * SEGS[s - 1][1])
    if s == 1:
        w(f"""        ld (0x6570),xsp
        ld (0x6574),iz
        ld (0x6576),de
        add xix,xix
        jr v_loin
v_right:                        ; the right column resumes at the end of the near segment: 26 texels = (8 + 4 + 1) x 2
        add xix,xix             ; 2 d
        ld xhl,xix
        add xix,xix             ; 4 d
        add xhl,xix
        add xhl,xix             ; 10 d
        add xhl,xix
        add xhl,xix
        add xhl,xix
        add xhl,xix             ; 26 d
        add xhl,(0x6500)
        ld xsp,(0x6570)
        ld xiz,0
        ld iz,(0x6574)
        ld xde,0
        ld de,(0x6576)
cr:     ld c,0x55
v_loin:""")
    elif s and st == 3 * SEGS[s - 1][1]: w('        push xix\n        add xix,xix\n        add xix,(xsp)\n        inc 4,xsp')
    elif s: w('        add xix,xix')
    for _ in range(n):
        pg = 2 if k >= FARK else 1
        w(f"""        add xhl,xix
        ld w,qh
        ld a,h
        ld b,(xwa)
        sub b,c
        cp b,(xiz+)
        jr ule,s{k}
        inc {pg},qwa
        ld a,(xwa)
        dec {pg},qwa
        cp a,e
        jr z,e{k}
        push de
        push iz
        ld e,a
e{k}:    ld c,{2 * k}
        ld iz,(xbc)
c{k}:    ld c,0x55
s{k}:""")
        cams.append(f'c{k}+1-_vox_draw'); k += 1
def bottom(p):                   # the bottom pass: what this tile set already shows is kept. A = pixels, XIX = entry
    return f"""        ld w,(0x6578)
        ld hl,(0x657a)
        incw 2,(0x657a)
        ld bc,(xhl)
        ld (xhl),a
        ld (xhl+1),w
        cp c,a
        jr nz,{p}_tout
        cp b,w
        jr nc,{p}_fini          ; it is all there
        ld l,b
        ld h,0
        sll 5,hl
        add hl,{ROWS}
        ld bc,(xhl+30)
        cp l,0
        jr nz,{p}_part
        cp h,{ROWS >> 8}
        jr z,{p}_tout
{p}_part: ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        jr {p}_fini
{p}_tout: call xix
{p}_fini:"""
w(f"""v_dessin:
        ld xhl,0
        ld hl,iz
        and l,0xe0
        ld a,(xhl+29)           ; lines covered
        ld xix,0
        ld ix,(xhl+30)          ; where to enter the run
        ld xbc,0
        ld (0x657f),a
        cp e,0
        jr z,v_plat
        ld (0x6578),{H}         ; the crest: above it = the sky
        ld w,0
        ld bc,(xsp)
        cp (0x657d),1
        jr z,v_plat
        calr w_bord
v_plat: ld (0x6578),a
        ld a,(0x657f)           ; how high the column goes, bevel included
        ld bc,(0x650c)          ; the old summit of this column in this tile set
        incw 1,(0x650c)
        ld w,(xbc)
        ld (xbc),a
        cp w,a
        jr ule,v_new
v_ciel: ld l,w                  ; the sky takes back what stuck out
        ld h,0
        sll 5,hl
        add hl,{ROWS}
        ld bc,(xhl+30)
        ld xiz,0
        ld iz,(0x657f)
        and iz,0xff
        sll 5,iz
        ld iz,(xiz+{ROWS+30})
        ld w,a
        ld a,0
        ld (xiz),0x0e
        call xbc
        ld (xiz),0xbd
        ld a,w
v_new:  bit 0,iy
        jr z,r_init             ; right half of the tile (even byte): palettes are chosen too
        ld xiz,xsp              ; the list is read without popping it: its near part is used again on the right
l_loop: ld a,(xde+0x6560)       ; matiere -> 4 pixels
        ld hl,(xiz+)            ; the pass below stops at this row
        cp hl,{ROWS + 32}
        jr c,l_last
        and l,0xe0
        ld bc,(xhl+30)
        ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        ld ix,bc
        ld a,(xhl+29)
        ld w,e
        ld de,(xiz+)
        cp a,(0x657d)
        jr nc,l_suit
        ld bc,(xiz)
        calr w_bord
l_suit: ld (0x6578),a
        jr l_loop
l_last:
{bottom('l')}
        dec 1,xiy
        jrl v_next
r_init: ld xbc,0                ; the top pass spills up to the tile of the higher crest of the two columns
        ld bc,(0x650c)
        ld l,(xbc-2)
        cp l,a
        jr ule,r_i3
        ld a,l
r_i3:   ld w,{H}
        sub w,a
        srl 3,w
        cp w,10
        jr ule,r_i1
        ld w,10
r_i1:   ld xiz,0x6520
        ld c,w
        ld b,0
        add bc,bc
        add iz,bc
        sll 5,bc
        add bc,(0x6512)
        ld qwa,bc
        incw 2,(0x6512)
        ldb (0x6516),{NZ - 1}
r_loop: ld a,(xde+0x6560)
        pop hl
        cp hl,{ROWS + 32}
        jr c,r_last
        ld w,l
        and w,31                ; first sample of the pass
        and l,0xe0
        ld bc,(xhl+30)
        ld (xbc),0x0e
        call xix
        ld (xbc),0xbd
        ld a,(xhl+29)
        ld ix,bc
        cp a,(xiz)
        jr nc,r_no
        push ix
        calr r_att
        pop ix
r_no:   dec 1,w
        ld (0x6516),w
        cp w,{SEGS[0][0]}
        jr c,r_meme             ; segment proche : la meme frontiere qu'a gauche
        ld w,e
        pop de
        cp a,(0x657d)
        jr nc,r_suit
        ld bc,(xsp)
        calr w_bord
r_suit: ld (0x6578),a
        jrl r_loop
r_meme: ld (0x6578),a
        pop de
        jrl r_loop
r_last: or hl,hl
        jr z,r_end0
        pop hl
        pop hl
r_end0:
{bottom('r')}
        ld a,0
        ld w,0
        calr r_att
        add xiy,{2 * H + 1}
v_next: decw 1,(0x6510)
        jrl nz,v_col
        pop xiz
        pop xiy
        pop xix
        pop xhl
        pop xde
        pop xbc
        ret
; Sloped edge: the border (W above, E below) at height A was at A0 in the neighbouring column (table 0x6680, [W << 3 | E]
; -> height, column). If 2 <= |A0 - A| <= 15, a ramp of 4 pixels joins them. BC = bottom row of the pass below, (0x6578) =
; top of the one above. Returns A = solid top of the pass below, XIX = its entry in the run; 0x657f = A0 if it goes higher.
w_bord: ld d,w
        ld l,w
        sll 3,l
        or l,e
        add l,l
        or l,0x80
        ld h,0x66
        ld w,(0x657e)
        ex (xhl),wa
        ld l,(xhl)
        sub w,(0x657e)
        cp w,0xfe               ; the previous column, or the one before it
        jr c,w_non
        sub a,l
        jr c,w_bas
        cp a,16
        jr nc,w_non
        cp a,2
        jr c,w_non
        ld h,a
        add h,l
        cp h,(0x6578)
        jr ugt,w_non
        ld (0x657f),h
        push ix
        push hl
        ld w,a
        ld l,0x67
        calr w_trace
        pop hl
        pop ix
        ld a,l
        ret
w_non:  ld a,l
        ld d,0
        ret
w_bas:  neg a
        cp a,16
        jr nc,w_non
        cp a,2
        jr c,w_non
        ld w,a
        ld a,l
        sub a,w
        push hl
        ld l,a
        ld h,0
        sll 5,hl
        add hl,{ROWS+31}
        cp hl,bc
        jr nc,w_bas2
        pop hl
        jr w_non
w_bas2: and l,0xe0
        ld ix,(xhl+30)
        pop hl
        ld h,l
        ld l,0x68
        push ix
        push wa
        calr w_trace
        pop wa
        pop ix
        ret
; H = lines below the top of the bevel, W = lines, L = page of the masks, D / E = materials. D goes back to 0.
w_trace: ld c,h
        ld b,0
        add bc,bc
        ld ix,iy
        add ix,{2 * H - 128}
        sub ix,bc
        ld b,w
        ld h,l
        ld l,w
        sll 4,l
        ld a,d
        and a,3
        mul wa,0x55
        ld c,a
        ld d,0
        ld a,(xde+0x6560)
        xor a,c
        ld w,a
w_ligne: ld a,(xhl+)
        and a,w
        xor a,c
        ld (xix+),a
        inc 1,ix
        djnz b,w_ligne
        ret
; Every 4 columns: the time. When late, no more sloped edges (limit 1) for the rest of the picture.
; 0x6580 = start time of the picture, 0x6582 = address of the frame counter, 0x6584 = where to note the limit (tests). Nothing to keep here.
v_temps: ld xde,0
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
        ld c,(0x657e)
        mul bc,{PAS}
        add bc,{DEPART}
        ld a,(0x657d)
        cp hl,bc
        jr le,v_t3
        ld a,1                  ; late: no more sloped edges
v_t3:   ld (0x657d),a
        ld de,(0x6584)
        incw 1,(0x6584)
        ld (xde),a
        ret
; the tiles whose middle is above line A. E = material, W = first sample
r_att:  cp a,(xiz)
        ret nc
        ld l,(xde+0x6568)       ; family << 5 | set << 6
        ld h,(0x6516)
        ld ix,qwa
        ld b,0x66
        inc 1,iz
r_a1:   ld c,(xiz+)             ; flat ground sample, clamped to those of the pass
        cp c,h
        jr ule,r_a2
        ld c,h
r_a2:   or c,l
        ld c,(xbc)
        ld (xix),c
        add ix,64
        cp a,(xiz+)
        jr c,r_a1
        dec 1,iz
        ld qwa,ix
        ret""")
w('_vox_run:')
for r in range(H, 0, -1): w(f"        ld (xiy{2 * (H - r) - 128:+d}),a")
w("        ret\n_vox_end:\n_vox_cam:")
for c in cams: w(f"        dw {c}")
w("        dw 0\n_vox_hm:\n        dw hm0+3-_vox_draw\n        dw pj0+3-_vox_draw\n        end")
(HERE / 'src/vox.asm').write_text('\n'.join(o) + '\n')
