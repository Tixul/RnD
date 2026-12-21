"""Compile moving cohorts into flip-quotiented textures; retain local edits.

An object position is anchor + cohort_translation(t) + local_residual(t).
The first two terms can be factored out of per-object rasterization exactly.
"""
import json
import math
import random
import argparse
from pathlib import Path
HERE=Path(__file__).resolve().parent
SHAPE=[255,129,189,165,165,189,129,255]


def transform(words,h,v):
    out=list(reversed(words)) if v else list(words)
    return tuple(sum(((w>>(2*x))&3)<<(2*(7-x)) for x in range(8)) for w in out) if h else tuple(out)


def emit(name,values,kind='unsigned short'):
    lines=[f'const {kind} __far {name}[] = {{']
    lines.extend(','.join(str(v) for v in values[i:i+12])+',' for i in range(0,len(values),12))
    return lines+['};']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-background',action='store_true')
    args=parser.parse_args()
    scenes=[];header=['#define DYNAMIC_BASE 503u','#define HARDWARE_TILE 511u',
        '#define RAW_BACKGROUND '+str(int(args.raw_background))]
    for mode,n in enumerate([32,64,128,256]):
        rng=random.Random(9200+mode)
        planes=[];objects=[]
        for plane in range(2):
            pos=[(key&127,key>>7) for key in rng.sample(range(16384),n)]
            objects.append(pos);pixels=[0]*16384
            for x,y in pos:
                for dy,w in enumerate(SHAPE):
                    for dx in range(8):
                        if w&(128>>dx):pixels[((y+dy)&127)*128+((x+dx)&127)]=1
            tiles=[]
            for cy in range(16):
                for cx in range(16):
                    tiles.append(tuple(sum(pixels[(cy*8+y)*128+cx*8+x]<<(2*(7-x)) for x in range(8)) for y in range(8)))
            planes.append(tiles)
        canonical=[];index={};maps=[];raw_unique=set()
        for tiles in planes:
            entries=[]
            for tile in tiles:
                raw_unique.add(tile)
                if not any(tile):entries.append(0);continue
                representative=min(transform(tile,h,v) for h in range(2) for v in range(2))
                if representative not in index:index[representative]=len(canonical)+1;canonical.append(representative)
                flags=next((h<<15)|(v<<14) for h in range(2) for v in range(2)
                           if transform(representative,h,v)==tile)
                entry=index[representative]|flags;entries.append(entry)
                assert transform(canonical[(entry&511)-1],bool(entry&0x8000),bool(entry&0x4000))==tile
            maps.append(entries)
        assert len(canonical)<503,(mode,len(canonical))
        header += emit(f'ATLAS_{mode}',[w for tile in canonical for w in tile])
        header += emit(f'MAPS_{mode}',[v for entries in maps for v in entries])
        if args.raw_background:header += emit(f'BACK_{mode}',[w for tiles in planes for tile in tiles for w in tile])
        scenes.append(dict(mode=mode,objects_per_cohort=n,objects=objects,maps=maps,
            canonical_tiles=len(canonical),unmirrored_tiles=len(raw_unique-{(0,)*8}),
            atlas=canonical,background=planes))
        print('scene',mode,2*n,'anchors; tiles',len(raw_unique-{(0,)*8}),'->',len(canonical))
    header+=emit('ATLAS_COUNTS',[s['canonical_tiles'] for s in scenes])
    if not args.raw_background:
        header+=emit('PAIR_REVERSE',[sum(((v>>(2*x))&3)<<(2*(3-x)) for x in range(4)) for v in range(256)],'unsigned char')
    # Full phase fragments for the two local deforming objects; original
    # orientation in ROM, since CPU OR cannot use the GPU's flip attributes.
    parts=[]
    for dy in range(8):
        for dx in range(8):
            for cy in range(2):
                for cx in range(2):
                    words=[0]*8
                    for y,w in enumerate(SHAPE):
                        for x in range(8):
                            xx=x+dx;yy=y+dy
                            if w&(128>>x) and xx//8==cx and yy//8==cy:
                                words[yy%8]|=1<<(2*(7-xx%8))
                    parts.extend(words)
    header+=emit('FRAGMENTS',parts)
    # Arbitrary shared paths, not limited to constant-speed translation.
    paths=[]
    for mode in range(2):
        for t in range(256):
            if mode==0:offsets=[t,2*t,-t,t]
            else:offsets=[t+round(13*math.sin(2*math.pi*t/64)),
                round(24*math.sin(2*math.pi*t/128)),
                -2*t+round(19*math.sin(2*math.pi*t/128)),
                t+round(17*math.sin(2*math.pi*t/64))]
            paths.extend(v&255 for v in offsets)
    header+=emit('PATHS',paths,'unsigned char')
    (HERE/'src/data.h').write_text('\n'.join(header)+'\n',encoding='ascii')
    (HERE/'manifest.json').write_text(json.dumps(dict(shape=SHAPE,world=128,scenes=scenes,
        paths=paths,dynamic_base=503,hardware_tile=511,raw_background=args.raw_background),indent=2))


if __name__=='__main__':main()
