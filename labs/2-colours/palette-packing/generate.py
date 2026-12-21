"""Build the executable witness from solved palette/atlas assignments."""
import json
from pathlib import Path
import importlib.util
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('compiler',HERE/'compile.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)


def emit(name,values):
    out=[f'const unsigned short __far {name}[] = {{']
    out += [','.join(map(str,values[i:i+12]))+',' for i in range(0,len(values),12)]
    return out+['};']


def main():
    joint=json.loads((HERE/'data/joint.json').read_text())
    design=json.loads((HERE/'data/synthetic.json').read_text())
    bank=c.load_bank(c.SRC/'spr_moyenne.c')
    baseline=c.export(bank['rgb'],bank['original_palettes'])
    baseline.update(name='MOYENNE ORIGINAL',rgb=bank['rgb'],logical_palettes=bank['original_palettes'],source_sha256=bank['source_sha256'])
    pairs=c.synthetic(pair_only=True)
    scenes=[pairs,design,baseline]
    for budget in [3,16]:
        record=next(r for r in joint if r['name']=='spr_moyenne' and r['result']['budget']==budget)
        out=record['result'];assert out['feasible']
        scene=dict(out,name='MOYENNE '+str(len(out['palettes']))+' PALS',rgb=bank['rgb'],logical_palettes=bank['original_palettes'],source_sha256=bank['source_sha256'])
        scenes.append(scene)
    pixels=[tuple(-1 if (x+y)%5==0 else 0 if x<4 else 0xF40 for y in range(8) for x in range(8)),
            tuple(-1 if x in (0,7) else 0 if y&1 else 0x020 for y in range(8) for x in range(8))]
    opacity=c.export(pixels,[(0x020,0xF40,0)])
    opacity.update(name='OPAQUE BLACK TEST',rgb=pixels,logical_palettes=[(0,0xF40),(0x020,0)])
    scenes.append(opacity)
    alias,real_alias=c.alias_examples(bank)
    scenes.append(alias)
    if real_alias:scenes.append(real_alias)
    scenes[0]['name']='48 PAIRS / 16 PALS';scenes[1]['name']='40 STYLES / 16 PALS'
    header=[f'#define SCENE_COUNT {len(scenes)}u','#define FONT_BASE 448u','#define BG_TILE 447u']
    for i,scene in enumerate(scenes):
        # Remove unused palette banks after validating the selected witness.
        used=sorted({e['palette'] for e in scene['entries']});renumber={p:k for k,p in enumerate(used)}
        scene['palettes']=[scene['palettes'][p] for p in used]
        for e in scene['entries']:e['palette']=renumber[e['palette']]
        assert len(scene['tiles'])<=446 and len(scene['palettes'])<=16
        for source,e in zip(scene['rgb'],scene['entries']):
            p=c.flip(scene['tiles'][e['tile']],e['h'],e['v']);pal=scene['palettes'][e['palette']]
            assert tuple(-1 if v==0 else pal[v-1] for v in p)==tuple(source)
        words=[sum(tile[y*8+x]<<(2*(7-x)) for x in range(8)) for tile in scene['tiles'] for y in range(8)]
        pals=[]
        for p in scene['palettes']:pals += [0xF0F]+list(p)+[0xD4D]*(3-len(p))
        entries=[(e['tile']+1)|(e['palette']<<9)|(e['h']<<15)|(e['v']<<14) for e in scene['entries']]
        scene['descriptors']=entries
        header+=emit(f'TILES_{i}',words)+emit(f'PALS_{i}',pals)+emit(f'ENTRIES_{i}',entries)
    header+=emit('TILE_COUNTS',[len(s['tiles']) for s in scenes])
    header+=emit('PAL_COUNTS',[len(s['palettes']) for s in scenes])
    header+=emit('ENTRY_COUNTS',[len(s['entries']) for s in scenes])
    header+=emit('STYLE_COUNTS',[len(s['logical_palettes']) for s in scenes])
    for table,key in [('TILE_PTRS','TILES'),('PAL_PTRS','PALS'),('ENTRY_PTRS','ENTRIES')]:
        header.append(f'const unsigned short __far * const __far {table}[] = {{'+','.join(f'{key}_{i}' for i in range(len(scenes)))+'};')
    header.append('const char __far * const __far NAMES[] = {'+','.join('"'+s['name']+'"' for s in scenes)+'};')
    (HERE/'src/data.h').write_text('\n'.join(header)+'\n')
    (HERE/'manifest.json').write_text(json.dumps(dict(scenes=scenes,font_base=448,bg_tile=447,
        compiler_source_sha256=c.sha(HERE/'compile.py'),joint_report_sha256=c.sha(HERE/'data/joint.json')),indent=2))
    print('Scenes:',[(s['name'],len(s['tiles']),len(s['palettes'])) for s in scenes])


if __name__=='__main__':main()
