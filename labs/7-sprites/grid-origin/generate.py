"""Generate atlas and relocation-safe single-plane renderer kernels."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
source=json.loads((HERE.parents[1] / '7-sprites/software-sprites/atlas.json').read_text())
header=['#define COMP_BASE 226u','#define MAX_COMPOSITES 112u','#define BG_BASE 338u','#define HW_TILE 346u']
for name,values in [('ATLAS',[w for bank in source['atlases'] for tile in bank for w in tile]),
                    ('LOOKUP',source['lookup']),('OFFSETS',[0,64,145]),('COUNTS',[64,81,225]),
                    ('POINT_BITS',[1<<(2*(7-x)) for x in range(8)])]:
    header+=[f'const unsigned short __far {name}[] = {{']
    header += [','.join(map(str,values[i:i+12]))+',' for i in range(0,len(values),12)]
    header+=['};']
(HERE/'src/data.h').write_text('\n'.join(header)+'\n')
source.update(composite_base=226,max_composites=112,bg_base=338,hardware_tile=346,
              caps=[224,176,64],field=[16,12,128,128],map_side=17)
(HERE/'manifest.json').write_text(json.dumps(source,indent=2))
a=['        $MAXIMUM','        module grid_kernels',
 '        public _fragment, _fragment_end, _clear, _clear_end, _upload, _upload_end',
 '        public _geometry, _geometry_end, _move_objects, _move_objects_end',
 '        public _move_oam, _move_oam_end, _upload_oam, _upload_oam_end',
 '        extern large _maps, _patterns, _last_fragment, _atlas_source, _LOOKUP, _POINT_BITS',
 '        extern large _composites, _fragments, _duplicates, _errors, _shape, _count, _gx, _gy',
 '        extern large _xpos, _ypos, _vx, _vy',
 'f_code section code large align=1,1','_fragment:',
 '        push xix','        push xiy','        push xiz',
 '        ld iz,(0x5610)','        extz xiz','        sll 1,xiz','        ld bc,(0x5612)',
 '        ld xhl,_maps','        add xhl,xiz','        ld wa,(xhl)','        cp wa,0',
 '        jrl z,frag_first','        ldw (0x5614),wa','        cp wa,226','        jrl nc,frag_existing',
 '        cp wa,bc','        jrl z,frag_duplicate',
 '        ld iz,(_composites)','        cp iz,112','        jrl nc,frag_overflow',
 '        incw 1,(_composites)','        ld wa,iz','        add wa,226','        ld (xhl),wa',
 '        extz xiz','        sll 4,xiz','        ld xhl,_patterns','        add xhl,xiz',
 '        ld iz,(0x5610)','        extz xiz','        sll 1,xiz',
 '        ld xix,_last_fragment','        add xix,xiz','        ld (xix),bc',
 '        ld wa,(_shape)','        cp wa,0','        jr nz,frag_new_dense',
 '        ld wa,(0x540e)','        cp wa,0','        jrl nz,frag_point_new','frag_new_dense:',
 '        ld wa,(0x5614)','        sub wa,1','        extz xwa','        sll 4,xwa',
 '        ld xde,(_atlas_source)','        add xde,xwa',
 '        ld wa,bc','        sub wa,1','        extz xwa','        sll 4,xwa',
 '        ld xiy,(_atlas_source)','        add xiy,xwa']
for i in range(8):
    a+=['        ld wa,(xde)','        or wa,(xiy)','        ld (xhl),wa']
    if i<7:a+=['        inc 2,xde','        inc 2,xiy','        inc 2,xhl']
a+=['        jrl frag_done','frag_existing:',
 '        ld xde,_last_fragment','        add xde,xiz','        cp bc,(xde)','        jrl z,frag_duplicate',
 '        ld (xde),bc','        ld wa,(0x5614)','        sub wa,226','        extz xwa','        sll 4,xwa',
 '        ld xhl,_patterns','        add xhl,xwa',
 '        ld wa,(_shape)','        cp wa,0','        jr nz,frag_existing_dense',
 '        ld wa,(0x540e)','        cp wa,0','        jrl nz,frag_point_existing','frag_existing_dense:',
 '        ld wa,bc','        sub wa,1','        extz xwa',
 '        sll 4,xwa','        ld xde,(_atlas_source)','        add xde,xwa']
for i in range(8):
    a+=['        ld wa,(xde)','        or wa,(xhl)','        ld (xhl),wa']
    if i<7:a+=['        inc 2,xde','        inc 2,xhl']
a+=['        jrl frag_done','frag_first:','        ld (xhl),bc','        jrl frag_done',
 'frag_duplicate:','        incw 1,(_duplicates)','        jr frag_done','frag_overflow:',
 '        incw 1,(_errors)','frag_done:','        pop xiz','        pop xiy','        pop xix','        ret','_fragment_end:',
 '_clear:','        ld xde,_maps','        ld bc,289','        ld wa,0','clear_loop:',
 '        ld (xde),wa','        inc 2,xde','        sub bc,1','        jr nz,clear_loop','        ret','_clear_end:',
 '_upload:','        push xix','        push xiy','        push xiz','        ld bc,(_composites)',
 '        cp bc,0','        jr z,upload_maps','        sll 3,bc','        ld xiy,_patterns',
 '        ld xix,0xAE20','        ldirw (xix+),(xiy+)','upload_maps:',
 '        ld xiy,_maps','        ld xix,0x9000','        ld iz,17','upload_rows:',
 '        ld bc,17','        ldirw (xix+),(xiy+)','        add xix,30','        sub iz,1','        jr nz,upload_rows',
 '        pop xiz','        pop xiy','        pop xix','        ret','_upload_end:',
 '_geometry:','        push xix','        push xiy','        push xiz',
 '        ldw (_composites),0','        ldw (_fragments),0','        ldw (_duplicates),0','        call 0x6300',
 '        ld wa,(_shape)','        extz xwa','        sll 8,xwa','        add xwa,xwa',
 '        ld xde,_LOOKUP','        add xde,xwa','        ldl (0x5624),xde',
 '        ld wa,(_count)','        cp wa,0','        jrl z,geom_done','        ldw (0x5618),wa',
 '        ld xix,_xpos','        ld xiy,_ypos','geom_loop:',
 '        ld a,(xix)','        extz wa','        add wa,(_gx)','        ld de,wa',
 '        ld a,(xiy)','        extz wa','        add wa,(_gy)','        ld hl,wa',
 '        srl 3,wa','        ld bc,wa','        sll 4,wa','        add wa,bc',
 '        ld bc,de','        srl 3,bc','        add wa,bc','        ldw (0x561e),wa',
 '        and hl,7','        sll 3,hl','        and de,7','        or hl,de',
 '        ld wa,(_shape)','        cp wa,0','        jrl nz,geom_pointer',
 '        ld bc,hl','        inc 1,bc','        ld iz,(0x561e)']
assert all(source['lookup'][p*4:p*4+4]==[p+1,0,0,0] for p in range(64))

def admission(label):
    return ['        incw 1,(_fragments)','        extz xiz','        sll 1,xiz',
     '        ld xhl,_maps','        add xhl,xiz','        ld wa,(xhl)','        cp wa,0',
     f'        jr nz,{label}_slow','        ld (xhl),bc',f'        jr {label}_done',
     f'{label}_slow:','        srl 1,iz','        ldw (0x5610),iz','        ldw (0x5612),bc',
     '        call 0x5C00',f'{label}_done:']
a+=admission('point')+['        jrl geom_next','geom_pointer:',
 '        extz xhl','        sll 3,xhl','        ld xde,(0x5624)','        add xde,xhl','        ldl (0x5628),xde','geom_four:']
for k,offset in enumerate([0,1,17,18]):
    a+=['        ld xhl,(0x5628)',f'        ld bc,(xhl+{k*2})','        cp bc,0',
         f'        jr z,corner{k}_done','        ld iz,(0x561e)']
    if offset:a += [f'        add iz,{offset}']
    a+=admission(f'corner{k}')
a+=['geom_next:','        inc 1,xix','        inc 1,xiy','        ld wa,(0x5618)','        sub wa,1',
 '        ldw (0x5618),wa','        jrl nz,geom_loop','geom_done:',
 '        pop xiz','        pop xiy','        pop xix','        ret','_geometry_end:']
# Reuse the previously verified bounded byte mover, with new exported names.
motion=(HERE.parents[1] / '7-sprites/software-sprites/src/motion.asm').read_text().split('f_code section code large align=1,1\n',1)[1]
motion=motion[:motion.rfind('        end')].replace('_move_asm','_move_objects').replace('0x5402','0x5402')
# Caps are already latched/validated by the selector; replace the count load/clamp.
start=motion.index('        ld wa,(0x5402)');end=motion.index('motion_count_done:')
motion=motion[:start]+'        ld wa,(_count)\n'+motion[end:]
a+=motion.splitlines()
a+=['_move_oam:','        push xix','        push xiy','        ld xix,0x5200','        ld xiy,0x5280','        ld bc,64','oam_loop:']
for label,offset,low,high in [('x',0,16,136),('y',1,12,132)]:
    a += [f'        ld a,(xix+{offset})',f'        add a,(xiy+{offset})',f'        cp a,{low}',
        f'        jr c,oam_{label}_low',f'        cp a,{high}',f'        jr ule,oam_{label}_store',
        f'        ld a,{high}',f'        ldb (xiy+{offset}),255',f'        jr oam_{label}_store',
        f'oam_{label}_low:',f'        ld a,{low}',f'        ldb (xiy+{offset}),1',
        f'oam_{label}_store:',f'        ld (xix+{offset}),a']
a += ['        inc 2,xix','        inc 2,xiy','        sub bc,1','        jr nz,oam_loop',
      '        pop xiy','        pop xix','        ret','_move_oam_end:',
      '_upload_oam:','        push xix','        push xiy','        ld xix,0x5200','        ld xiy,0x8802',
      '        ld bc,64','oam_upload_loop:','        ld wa,(xix)','        ld (xiy),wa',
      '        inc 2,xix','        inc 4,xiy','        sub bc,1','        jr nz,oam_upload_loop',
      '        pop xiy','        pop xix','        ret','_upload_oam_end:','        end']
(HERE/'src/kernels.asm').write_text('\n'.join(a)+'\n')

# A point contributes to one word of a tile. Avoid eight-row ORs on an
# existing composite; create a zero tile only once on its second point.
def deposit(source_lines):
    return source_lines+['        sub wa,1','        ld de,wa','        and de,7','        sll 1,de',
     '        ld xhl,_POINT_BITS','        ld de,(xhl+de)','        and wa,56','        srl 2,wa',
     '        extz xwa','        ld xhl,xiz','        add xhl,xwa','        or de,(xhl)','        ld (xhl),de']
p=['frag_point_new:','        ld xiz,xhl','        ld wa,0']
p += [f'        ld (xhl+{i*2}),wa' for i in range(8)]
p += deposit(['        ld wa,(0x5614)'])+['        jr frag_point_one','frag_point_existing:','        ld xiz,xhl','frag_point_one:']
p += deposit(['        ld wa,bc'])+['        jrl frag_done']
insert=a.index('frag_done:') if 'frag_done:' in a else -1
# frag_done shares a generated list item with the preceding overflow handler.
assert insert>=0
a[insert:insert]=['        jrl frag_done']+p
a=[line.replace('        jr frag_done','        jrl frag_done') for line in a]
(HERE/'src/kernels.asm').write_text('\n'.join(a)+'\n')

s=['        $MAXIMUM','        module grid_selector','        public _choose_fast, _choose_fast_end',
 '        extern large _shape, _count, _gx, _gy, _predicted, _histogram, _xs, _ys',
 '        extern large _xpos, _ypos, _atlas_source, _ATLAS, _OFFSETS',
 'f_code section code large align=1,1','_choose_fast:','        push xix','        push xiy','        push xiz',
 '        ld wa,(0x5400)','        cp wa,2','        jr ule,sel_shape_ok','        ld wa,2','sel_shape_ok:',
 '        ldw (_shape),wa','        ld bc,64','        cp wa,2','        jr z,sel_check_grid',
 '        ld bc,224','        cp wa,0','        jr z,sel_cap_ok',
 '        ld bc,176','sel_check_grid:','        ld wa,(0x5408)','        cp wa,0','        jr nz,sel_cap_ok','        ld bc,56',
 'sel_cap_ok:','        ld wa,(0x5402)','        cp wa,bc','        jr ule,sel_count_ok','        ld wa,bc',
 'sel_count_ok:','        ldw (_count),wa','        ld wa,(_shape)','        sll 1,wa',
 '        ld xhl,_OFFSETS','        ld wa,(xhl+wa)','        extz xwa','        sll 4,xwa',
 '        ld xde,_ATLAS','        add xde,xwa','        ldl (_atlas_source),xde',
 '        ld wa,(_shape)','        cp wa,0','        jr nz,sel_hist',
 '        ldw (_gx),0','        ldw (_gy),0','        ld wa,(_count)','        ldw (_predicted),wa','        jrl sel_done',
 'sel_hist:','        ld xde,_histogram','        ld bc,80','        ld wa,0','sel_clear:',
 '        ld (xde),wa','        inc 2,xde','        sub bc,1','        jr nz,sel_clear',
 '        ld bc,(_count)','        cp bc,0','        jr z,sel_contributions',
 '        ld xix,_xpos','        ld xiy,_ypos','sel_hist_loop:',
 '        ld a,(xix)','        and a,7','        extz wa','        sll 1,wa','        ld iz,wa','        extz xiz',
 '        ld a,(xiy)','        and a,7','        extz wa','        sll 1,wa','        ld hl,wa','        extz xhl',
 '        ld xde,_xs','        add xde,xiz','        incw 1,(xde)',
 '        ld xde,_ys','        add xde,xhl','        incw 1,(xde)',
 '        sll 3,xhl','        add xhl,xiz','        ld xde,_histogram','        add xde,xhl','        incw 1,(xde)',
 '        inc 1,xix','        inc 1,xiy','        sub bc,1','        jr nz,sel_hist_loop',
 'sel_contributions:','        ld xix,_xs','        ld xiy,_ys','        ld bc,8',
 '        ld wa,(_shape)','        cp wa,2','        jr nz,sel_small_contrib','        ld iz,(_count)',
 '        sll 2,iz','sel_large_contrib:',
 '        ld wa,(xix)','        sll 1,wa','        ld hl,0','        sub hl,wa','        ld (xix),hl',
 '        ld wa,(xiy)','        sll 1,wa','        ld hl,iz','        sub hl,wa','        ld (xiy),hl',
 '        inc 2,xix','        inc 2,xiy','        sub bc,1','        jr nz,sel_large_contrib','        jr sel_search',
 'sel_small_contrib:','        ld iz,(_count)','sel_small_loop:',
 '        ld wa,(xiy)','        add wa,iz','        ld (xiy),wa','        inc 2,xiy','        sub bc,1','        jr nz,sel_small_loop',
 'sel_search:','        ld wa,(0x5408)','        cp wa,0','        jr nz,sel_all',
 '        ld xix,_histogram','        ld xiy,_xs','        ld xiz,_ys','        ld wa,(_shape)','        cp wa,2',
 '        jr z,sel_fixed_ready','        add xix,126','        add xiy,14','        add xiz,14','sel_fixed_ready:',
 '        ld wa,(xix)','        add wa,(xiy)','        add wa,(xiz)','        ldw (_predicted),wa',
 '        ldw (_gx),0','        ldw (_gy),0','        jrl sel_done',
 'sel_all:','        ldw (0x561c),0','        ld wa,(0x5408)','        cp wa,2','        jr nz,sel_threshold_ready',
 '        ld wa,(_count)','        ld hl,wa','        ld de,wa','        ld bc,(_shape)','        cp bc,2',
 '        jr nz,sel_small_bound','        sll 8,wa','        sll 5,hl','        sub wa,hl','        add wa,de','        jr sel_store_bound',
 'sel_small_bound:','        sll 6,wa','        sll 4,hl','        add wa,hl','        add wa,de',
 'sel_store_bound:','        srl 6,wa','        ldw (0x561c),wa','sel_threshold_ready:',
 '        ldw (_predicted),65535','        ldw (0x561a),0',
 '        ld xix,_histogram','        ld xiz,_ys','sel_row:',
 '        ld xiy,_xs','        ld bc,0','sel_column:',
 '        ld wa,(xiz)','        add wa,(xiy)','        add wa,(xix)',
 '        cp wa,(_predicted)','        jr nc,sel_next','        ldw (_predicted),wa',
 '        ld wa,0','        ld hl,(_shape)','        cp hl,2','        jr z,sel_x_large','        ld wa,7',
 'sel_x_large:','        sub wa,bc','        and wa,7','        ldw (_gx),wa',
 '        ld wa,0','        cp hl,2','        jr z,sel_y_large','        ld wa,7',
 'sel_y_large:','        sub wa,(0x561a)','        and wa,7','        ldw (_gy),wa',
 '        ld wa,(_predicted)','        cp wa,(0x561c)','        jrl ule,sel_done',
 'sel_next:','        inc 2,xix','        inc 2,xiy','        inc 1,bc','        cp bc,8','        jr nz,sel_column',
 '        inc 2,xiz','        incw 1,(0x561a)','        ld wa,(0x561a)','        cp wa,8','        jr nz,sel_row',
 'sel_done:','        pop xiz','        pop xiy','        pop xix','        ret','_choose_fast_end:','        end']
(HERE/'src/selector.asm').write_text('\n'.join(s)+'\n')
