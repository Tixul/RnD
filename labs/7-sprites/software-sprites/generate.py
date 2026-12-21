"""Build an exact translation-fragment atlas and unrolled RAM-capable kernels."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
SHAPES=[[128],[192,192],[255,129,189,165,165,189,129,255]]
# Shapes are left-aligned 8-bit rows; dimensions 1,2,8.
SIZES=[1,2,8]
all_atlases=[];lookup=[];offsets=[];counts=[]
for rows,size in zip(SHAPES,SIZES):
    atlas=[];indices={}
    phases=[]
    for dy in range(8):
        for dx in range(8):
            parts=[]
            for cy in range(2):
                for cx in range(2):
                    words=[0]*8
                    for y in range(size):
                        for x in range(size):
                            if rows[y]&(128>>x):
                                xx=x+dx;yy=y+dy
                                if xx//8==cx and yy//8==cy:words[yy%8]|=1<<(2*(7-xx%8))
                    key=tuple(words)
                    if not any(words):parts.append(0);continue
                    if key not in indices:indices[key]=len(atlas)+1;atlas.append(key)
                    parts.append(indices[key])
            phases.extend(parts)
    lookup.extend(phases)
    offsets.append(sum(len(a) for a in all_atlases));counts.append(len(atlas));all_atlases.append(atlas)
atlas=[tile for bank in all_atlases for tile in bank]
max_composites=256//3
comp_base=max(counts)+1;font_base=comp_base+max_composites;hw_tile=font_base+64
assert hw_tile<512,(len(atlas),hw_tile)
header=[f'#define ATLAS_COUNT {max(counts)}u',f'#define COMP_BASE {comp_base}u',
        f'#define MAX_COMPOSITES {max_composites}u',f'#define FONT_BASE {font_base}u',f'#define HW_TILE {hw_tile}u']
for name,values in [('PHASE_ATLAS',[w for tile in atlas for w in tile]),('PHASE_LOOKUP',lookup),
                    ('SHAPE_OFFSETS',offsets),('SHAPE_COUNTS',counts)]:
    header.append(f'const unsigned short __far {name}[] = {{')
    header.extend(','.join(str(v) for v in values[i:i+12])+',' for i in range(0,len(values),12))
    header.append('};')
(HERE/'src/atlas.h').write_text('\n'.join(header)+'\n',encoding='ascii')
common=['        $MAXIMUM','        module phase_kernels',
        '        public _merge3, _merge3_end, _merge2, _merge2_end',
        '        public _clear_maps, _clear_maps_end, _upload, _upload_end',
        '        public _load_tiles, _load_tiles_end',
        '        extern large _maps, _patterns, _composite_count',
        'f_code section code large align=1,1',
        '_merge3:','        push xix','        push xiy',
        '        ld xix,(0x5600)','        ld xiy,(0x5604)',
        '        ld xde,(0x5608)','        ld xhl,(0x560c)']
for i in range(8):
    common+=['        ld wa,(xix)','        or wa,(xiy)','        or wa,(xde)','        ld (xhl),wa']
    if i<7:common+=['        inc 2,xix','        inc 2,xiy','        inc 2,xde','        inc 2,xhl']
common+=['        pop xiy','        pop xix','        ret','_merge3_end:',
         '_merge2:','        ld xde,(0x5600)','        ld xhl,(0x560c)']
for i in range(8):
    common+=['        ld wa,(xde)','        or wa,(xhl)','        ld (xhl),wa']
    if i<7:common+=['        inc 2,xde','        inc 2,xhl']
common+=['_merge2_return:','        ret','_merge2_end:',
         '_clear_maps:','        ld xde,_maps','        ld bc,64','        ld wa,0','clear_loop:']
for _ in range(8):common+=['        ld (xde),wa','        inc 2,xde']
common+=['        sub bc,1','        jr nz,clear_loop','        ret','_clear_maps_end:',
         '_upload:','        push xix','        push xiy','        push xiz',
         '        ld bc,(_composite_count)','        cp bc,0','        jr z,upload_maps',
         '        sll 3,bc','        ld xiy,_patterns',f'        ld xix,{0xA000+comp_base*16}',
         '        ldirw (xix+),(xiy+)','upload_maps:','        ld xiy,_maps']
for plane,address in [(1,0x9088),(2,0x9888)]:
    common += [f'        ld xix,{address}','        ld iz,16',f'upload_plane{plane}:',
               '        ld bc,16','        ldirw (xix+),(xiy+)','        add xix,32',
               '        sub iz,1',f'        jr nz,upload_plane{plane}']
common+=['        pop xiz','        pop xiy','        pop xix','        ret','_upload_end:',
         '_load_tiles:','        push xix','        push xiy','        ld xiy,(0x5600)',
         '        ld xix,(0x560c)','        ld bc,(0x5618)','        cp bc,0','        jr z,load_done',
         '        ldirw (xix+),(xiy+)','load_done:','        pop xiy','        pop xix','        ret',
         '_load_tiles_end:','        end']
(HERE/'src/kernels.asm').write_text('\n'.join(common)+'\n',encoding='ascii')
manifest=dict(shapes=SHAPES,sizes=SIZES,atlas=atlas,atlases=all_atlases,lookup=lookup,atlas_count=max(counts),
              composite_base=comp_base,max_composites=max_composites,font_base=font_base,hardware_tile=hw_tile,
              logical_field=[32,16,128,128],bound='C <= floor(F/3), F<=256 in the supported configurations')
(HERE/'atlas.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('Resident atlas max:',max(counts),'composites:',max_composites,'total tile IDs:',hw_tile+1)

# Fast fragment admission and inline OR composition; placed in spare RAM at 5C00.
fast=['        $MAXIMUM','        module fast_fragment','        public _fast_fragment, _fast_fragment_end',
      '        extern large _maps, _patterns, _last_fragment, _atlas_source',
      '        extern large _composite_count, _duplicate_count, _bound_errors, _duplicate_mode',
      'f_code section code large align=1,1','_fast_fragment:',
      '        push xix','        push xiy','        push xiz',
      '        ld iz,(0x5610)','        extz xiz','        sll 1,xiz',
      '        ld bc,(0x5612)','        ld xhl,_maps+512','        add xhl,xiz','        ld wa,(xhl)',
      '        cp wa,0','        jrl z,fragment_first',
      '        ldw (0x5614),wa',f'        cp wa,{comp_base}','        jrl nc,fragment_composite_test',
      '        ld wa,(_duplicate_mode)','        cp wa,0','        jr z,fragment_not_dup',
      '        ld wa,(0x5614)','        cp wa,bc','        jrl z,fragment_duplicate','fragment_not_dup:',
      '        ld xde,_maps','        add xde,xiz','        ld iz,(xde)','        cp iz,0','        jr nz,fragment_new',
      '        ld (xde),bc','        jrl fragment_done','fragment_new:',
      '        ld wa,(_duplicate_mode)','        cp wa,0','        jr z,fragment_allocate',
      '        cp iz,bc','        jrl z,fragment_duplicate','fragment_allocate:',
      '        ldw (0x5616),iz','        ld iz,(0x5610)','        extz xiz','        sll 1,xiz',
      '        ld xix,_last_fragment','        add xix,xiz','        ld (xix),bc',
      '        ld iz,(_composite_count)',f'        cp iz,{max_composites}',
      '        jrl nc,fragment_overflow','        incw 1,(_composite_count)',
      '        ld wa,iz',f'        add wa,{comp_base}','        ld (xhl),wa','        ldw (xde),0',
      '        extz xiz','        sll 4,xiz','        ld xhl,_patterns','        add xhl,xiz']
for address,reg in [(0x5614,'xix'),(0x5616,'xiy'),(0x5612,'xde')]:
    fast += [f'        ld wa,({address})','        sub wa,1','        extz xwa','        sll 4,xwa',
             f'        ld {reg},(_atlas_source)',f'        add {reg},xwa']
for i in range(8):
    fast+=['        ld wa,(xix)','        or wa,(xiy)','        or wa,(xde)','        ld (xhl),wa']
    if i<7:fast+=['        inc 2,xix','        inc 2,xiy','        inc 2,xde','        inc 2,xhl']
fast+=['        jrl fragment_done','fragment_composite_test:',
       '        ld xde,_last_fragment','        add xde,xiz',
       '        ld wa,(_duplicate_mode)','        cp wa,0','        jr z,fragment_existing_not_dup',
       '        cp bc,(xde)','        jrl z,fragment_duplicate','fragment_existing_not_dup:',
       '        ld (xde),bc','        ld wa,(0x5614)','fragment_existing:',f'        sub wa,{comp_base}',
       '        extz xwa','        sll 4,xwa','        ld xhl,_patterns','        add xhl,xwa',
       '        ld wa,(0x5612)','        sub wa,1','        extz xwa','        sll 4,xwa',
       '        ld xde,(_atlas_source)','        add xde,xwa']
for i in range(8):
    fast+=['        ld wa,(xde)','        or wa,(xhl)','        ld (xhl),wa']
    if i<7:fast+=['        inc 2,xde','        inc 2,xhl']
fast+=['        jr fragment_done','fragment_first:','        ld (xhl),bc',
       '        jr fragment_done','fragment_duplicate:',
       '        incw 1,(_duplicate_count)','        jr fragment_done','fragment_overflow:',
       '        incw 1,(_bound_errors)','fragment_done:','        pop xiz','        pop xiy','        pop xix','        ret',
       '_fast_fragment_end:','        end']
(HERE/'src/fast_fragment.asm').write_text('\n'.join(fast)+'\n',encoding='ascii')

geometry=['        $MAXIMUM','        module phase_geometry','        public _render_asm, _render_asm_end',
 '        extern large _maps, _xpos, _ypos, _PHASE_ATLAS, _PHASE_LOOKUP, _SHAPE_OFFSETS',
 '        extern large _atlas_source, _duplicate_mode, _composite_count, _fragment_count, _duplicate_count',
 'f_code section code large align=1,1','_render_asm:','        push xix','        push xiy','        push xiz',
 '        ld wa,(0x5400)','        cp wa,2','        jr ule,shape_ok','        ld wa,2','shape_ok:',
 '        ldw (0x5620),wa','        extz xwa','        sll 8,xwa','        add xwa,xwa',
 '        ld xde,_PHASE_LOOKUP','        add xde,xwa','        ldl (0x5624),xde',
 '        ld wa,(0x5620)','        sll 1,wa','        ld xhl,_SHAPE_OFFSETS','        ld wa,(xhl+wa)',
 '        extz xwa','        sll 4,xwa','        ld xde,_PHASE_ATLAS','        add xde,xwa',
 '        ldl (_atlas_source),xde','        ld wa,(0x540a)','        ldw (_duplicate_mode),wa',
 '        ldw (_composite_count),0','        ldw (_fragment_count),0','        ldw (_duplicate_count),0',
 '        call 0x6300','        ld wa,(0x5402)','        ld bc,(0x5620)','        cp bc,0',
 '        jr nz,limit_large','        cp wa,256','        jr ule,count_ok','        ld wa,256','        jr count_ok',
 'limit_large:','        cp wa,64','        jr ule,count_ok','        ld wa,64','count_ok:',
 '        cp wa,0','        jrl z,geometry_done','        ldw (0x5618),wa',
 '        ld xix,_xpos','        ld xiy,_ypos','geometry_loop:',
 '        ld a,(xix)','        extz wa','        ld de,wa','        ld a,(xiy)','        extz wa','        ld hl,wa',
 '        srl 3,wa','        sll 4,wa','        ld bc,de','        srl 3,bc','        add wa,bc',
 '        ldw (0x561e),wa','        and hl,7','        sll 3,hl','        and de,7','        or hl,de',
 '        extz xhl','        sll 3,xhl','        ld xde,(0x5624)','        add xde,xhl','        ldl (0x5628),xde',
 '        ld wa,(0x5620)','        cp wa,0','        jrl nz,geometry_four',
 '        ld bc,(xde)','        ld iz,(0x561e)','        incw 1,(_fragment_count)']
def admission(label):
    return ['        sll 1,iz','        extz xiz','        ld xhl,_maps+512','        add xhl,xiz',
      '        ld wa,(xhl)','        cp wa,0',f'        jr nz,{label}_occupied','        ld (xhl),bc',f'        jrl {label}_done',
      f'{label}_occupied:',f'        cp wa,{comp_base}',f'        jr nc,{label}_slow',
      '        ld xde,_maps','        add xde,xiz','        ld wa,(xde)','        cp wa,0',f'        jr nz,{label}_slow',
      '        ld wa,(_duplicate_mode)','        cp wa,0',f'        jr z,{label}_second',
      '        ld wa,(xhl)','        cp wa,bc',f'        jr nz,{label}_second','        incw 1,(_duplicate_count)',
      f'        jr {label}_done',f'{label}_second:','        ld (xde),bc',f'        jr {label}_done',
      f'{label}_slow:','        srl 1,iz','        ldw (0x5610),iz','        ldw (0x5612),bc','        call 0x5c00',
      f'{label}_done:']
geometry+=admission('point')+['        jrl geometry_next','geometry_four:']
for corner,offset in enumerate([0,1,16,17]):
    geometry += ['        ld xhl,(0x5628)',f'        ld bc,(xhl+{corner*2})','        cp bc,0',
                 f'        jrl z,corner{corner}_done','        ld iz,(0x561e)']
    if offset:geometry += [f'        add iz,{offset}']
    geometry += ['        incw 1,(_fragment_count)']+admission(f'corner{corner}')
geometry += ['geometry_next:','        inc 1,xix','        inc 1,xiy','        ld wa,(0x5618)','        sub wa,1',
             '        ldw (0x5618),wa','        jrl nz,geometry_loop','geometry_done:',
             '        pop xiz','        pop xiy','        pop xix','        ret','_render_asm_end:','        end']
(HERE/'src/geometry.asm').write_text('\n'.join(geometry)+'\n',encoding='ascii')

# Motion uses byte arithmetic; each coordinate is constrained to [0,limit].
# Underflow becomes 255 and is caught by the same unsigned bound comparison.
motion=['        $MAXIMUM','        module phase_motion','        public _move_asm, _move_asm_end',
 '        extern large _xpos, _ypos, _vx, _vy',
 'f_code section code large align=1,1','_move_asm:',
 '        push xix','        push xiy','        push xiz',
 '        ld wa,(0x5400)','        ld d,127','        ld bc,256',
 '        cp wa,0','        jr z,motion_limit_done','        ld d,126','        ld bc,64',
 '        cp wa,1','        jr z,motion_limit_done','        ld d,120','motion_limit_done:',
 '        ld wa,(0x5402)','        cp wa,bc','        jr ule,motion_count_done','        ld wa,bc',
 'motion_count_done:','        cp wa,0','        jrl z,motion_done','        ld bc,wa',
 '        ld xix,_xpos','        ld xiy,_ypos','        ld xiz,_vx','motion_loop:']
for label,pos,delta in [('x','xix',0),('y','xiy',256)]:
    motion += [f'        ld a,({pos})',f'        add a,(xiz+{delta})','        cp a,d',
       f'        jr ule,motion_{label}_store',f'        ld a,(xiz+{delta})','        cp a,1',
       f'        jr z,motion_{label}_upper','        ld a,0',f'        ldb (xiz+{delta}),1',
       f'        jr motion_{label}_store',f'motion_{label}_upper:','        ld a,d',
       f'        ldb (xiz+{delta}),255',f'motion_{label}_store:',f'        ld ({pos}),a']
motion += ['        inc 1,xix','        inc 1,xiy','        inc 1,xiz','        sub bc,1',
           '        jrl nz,motion_loop','motion_done:','        pop xiz','        pop xiy','        pop xix',
           '        ret','_move_asm_end:','        end']
(HERE/'src/motion.asm').write_text('\n'.join(motion)+'\n',encoding='ascii')
