"""Read the art banks; compile a small independent arcade game.

Static coherent hazards become scrollable textures. Their Minkowski collision
and near-miss masks are compiled offline. H/V tile sharing is global.
"""
import hashlib
import importlib.util
import json
import re
from pathlib import Path
HERE=Path(__file__).resolve().parent
SRC=HERE.parents[1]/'common/art/braise'
spec=importlib.util.spec_from_file_location('audit',HERE.parents[1]/'labs/8-cpu-memory/tile-audit/audit.py')
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
tiles=[];indices={};sprite_pals=[];sources={}


def load(name):
    p=SRC/(name+'.c');sources[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    return re.sub(r'/\*.*?\*/|//[^\n]*','',p.read_text(encoding='utf-8-sig'),flags=re.S)


def hv(words,h,v):
    rows=list(reversed(words)) if v else list(words)
    return tuple(sum(((w>>(2*x))&3)<<(2*(7-x)) for x in range(8)) for w in rows) if h else tuple(rows)


def tile_id(words):
    if not any(words):return 0
    key,h,v=min((hv(words,h,v),h,v) for h in range(2) for v in range(2))
    if key not in indices:indices[key]=len(tiles)+1;tiles.append(key)
    assert hv(key,h,v)==tuple(words)
    return indices[key]|(h<<15)|(v<<14)


def pal_id(rgb):
    rgb=tuple(rgb)
    if rgb not in sprite_pals:sprite_pals.append(rgb)
    return sprite_pals.index(rgb)


def sprite(name,frames):
    text=load(name)
    arrays={s:a.literal_array(text,name+'_'+s) for s in ['tuiles','debut','nb','px','py','pal','palettes']}
    defs=arrays['palettes'];pals={defs[i]:pal_id(defs[i+1:i+4]) for i in range(0,len(defs),4)}
    pieces=[];starts=[];counts=[];opaque=[]
    for frame in frames:
        starts.append(len(pieces))
        for i in range(arrays['debut'][frame],arrays['debut'][frame]+arrays['nb'][frame]):
            words=arrays['tuiles'][i*8:i*8+8]
            if not any(words):continue
            x=arrays['px'][i];y=arrays['py'][i]
            entry=tile_id(words)|(pals[arrays['pal'][i]]<<9)
            pieces.append([x,y,entry])
            for yy,w in enumerate(words):
                for xx in range(8):
                    if (w>>(2*(7-xx)))&3:opaque.append((x+xx,y+yy))
        counts.append(len(pieces)-starts[-1])
    ax=(min(x for x,y in opaque)+max(x for x,y in opaque)+1)//2
    ay=(min(y for x,y in opaque)+max(y for x,y in opaque)+1)//2
    pieces=[[x-ax,y-ay,e] for x,y,e in pieces]
    return dict(name=name,frames=frames,starts=starts,counts=counts,pieces=pieces,anchor=[ax,ay],
                opaque_bounds=[min(x for x,y in opaque),min(y for x,y in opaque),max(x for x,y in opaque),max(y for x,y in opaque)])


def emit(name,values,kind='unsigned short'):
    out=[f'const {kind} __far {name}[] = {{']
    out += [','.join(map(str,values[i:i+12]))+',' for i in range(0,len(values),12)]
    return out+['};']


def main():
    hero=sprite('spr_braise',[0,1,2,3,5,6,7,8,19,20,21,22])
    pickup=sprite('spr_flocon',[0,1,2,3])
    enemy=sprite('spr_en_ombre',[0])
    ember=sprite('spr_obj_braise',[0,1,2,3])
    white=pal_id((0xFFF,)*3);bright=pal_id((0x2BF,)*3);dim=pal_id((0x16A,)*3)
    fond=load('fond');words=a.literal_array(fond,'fond_tuiles')
    city_tiles=[tile_id(words[i:i+8]) for i in range(0,len(words),8)]
    source_map=a.literal_array(fond,'fond_boucle');clock=a.literal_array(fond,'fond_clocher')
    for y in range(21):
        for x in range(4):
            if clock[y*4+x]:source_map[y*32+8+x]=clock[y*4+x]
    sky=tile_id([0x5555]*8)|(12<<9)
    decor=[]
    for y in range(19):
        for x in range(32):
            entry=source_map[y*32+((x+4)&31)];t=entry&511
            if not t:decor.append(sky);continue
            assert 214<=t<214+151
            decor.append(city_tiles[t-214]^(entry&0xC000)|(entry&0x1E00))
    bg_pals=[0]*64;defs=a.literal_array(fond,'fond_palettes')
    for i in range(0,len(defs),4):bg_pals[defs[i]*4+1:defs[i]*4+4]=defs[i+1:i+4]
    # Grade the reused scenery down so ice and the tiny player stay readable.
    for i,c in enumerate(bg_pals):bg_pals[i]=sum((((c>>shift)&15)*2//5)<<shift for shift in (0,4,8))
    bg_pals[14*4+1]=0x2BF;bg_pals[15*4+1]=0xFFF
    bg_pals[12*4+1]=0x211
    waves=[];all_maps=[];all_hits=[];all_near=[]
    for stage,(lanes,per_lane,stride,ystart,ygap) in enumerate([(6,12,21,34,18),(7,14,18,30,16),(8,16,16,28,14)]):
        anchors=[((k*stride+lane*(11+stage))&255,ystart+lane*ygap) for lane in range(lanes) for k in range(per_lane)]
        pixels=[0]*(256*152);hit=bytearray(112*32);near=bytearray(112*32)
        for x,y in anchors:
            for dx,dy in [(1,0),(0,1),(1,1),(2,1),(1,2)]:pixels[(y+dy)*256+((x+dx)&255)]=1
            for radius,mask in [(4,hit),(7,near)]:
                for dy in range(-radius,radius+1):
                    yy=y+1+dy
                    if not 24<=yy<136:continue
                    for dx in range(-radius,radius+1):
                        if dx*dx+dy*dy<=radius*radius:
                            xx=(x+1+dx)&255;mask[(yy-24)*32+(xx>>3)]|=1<<(xx&7)
        entries=[]
        for cy in range(19):
            for cx in range(32):
                rows=[sum(pixels[(cy*8+y)*256+cx*8+x]<<(2*(7-x)) for x in range(8)) for y in range(8)]
                entries.append(tile_id(rows))
        all_maps+=entries;all_hits+=hit;all_near+=near
        waves.append(dict(anchors=anchors,hit=list(hit),near=list(near),map=entries))
    assert len(tiles)<448 and len(sprite_pals)<=16
    header=[f'#define STATIC_TILES {len(tiles)}u',f'#define SPRITE_PALS {len(sprite_pals)}u',
        '#define FONT_BASE 448u',f'#define PAL_WHITE {white}u',f'#define PAL_BRIGHT {bright}u',f'#define PAL_DIM {dim}u']
    header+=emit('TILES',[w for t in tiles for w in t])
    header+=emit('SPRITE_PALETTES',[v for p in sprite_pals for v in (0,)+p])+emit('BG_PALETTES',bg_pals)
    header+=emit('DECOR',decor)+emit('HAZARD_MAPS',all_maps)
    header+=emit('HIT_MASKS',all_hits,'unsigned char')+emit('NEAR_MASKS',all_near,'unsigned char')
    # Original tiny Z80 SFX mailbox. No third-party sound-driver binary.
    z80=[0xF3,0x31,0xF0,0x0E,0xAF,0x32,0x04,0x0F,0x47]
    for value in (0x9F,0xBF,0xDF,0xFF):z80 += [0x3E,value,0x32,0x00,0x40,0x32,0x01,0x40]
    loop=len(z80)
    z80 += [0x3A,0x04,0x0F,0xB8,0x28,0xFA,0x47]
    for address in (0x00,0x01,0x02):z80 += [0x3A,address,0x0F,0x32,0x00,0x40,0x32,0x01,0x40]
    z80 += [0xC3,loop&255,loop>>8]
    header+=emit('SOUND_DRIVER',z80,'unsigned char')
    for prefix,obj in [('HERO',hero),('PICKUP',pickup),('ENEMY',enemy),('EMBER',ember)]:
        header+=emit(prefix+'_START',obj['starts'])+emit(prefix+'_COUNT',obj['counts'])
        header+=emit(prefix+'_DX',[p[0] for p in obj['pieces']],'signed char')
        header+=emit(prefix+'_DY',[p[1] for p in obj['pieces']],'signed char')
        header+=emit(prefix+'_PIECES',[p[2] for p in obj['pieces']])
    (HERE/'src/data.h').write_text('\n'.join(header)+'\n')
    (HERE/'manifest.json').write_text(json.dumps(dict(sources=sources,tiles=tiles,sprite_palettes=sprite_pals,
        bg_palettes=bg_pals,decor=decor,waves=waves,hero=hero,pickup=pickup,enemy=enemy,ember=ember,
        palette_white=white,palette_bright=bright,palette_dim=dim),indent=2))
    print('Tiles:',len(tiles),'sprite palettes:',len(sprite_pals),'hero anchor/bounds',hero['anchor'],hero['opaque_bounds'],
          'OAM pieces hero/pickup/enemy',max(hero['counts']),max(pickup['counts']),max(enemy['counts']))


if __name__=='__main__':main()
