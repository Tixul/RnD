"""Read-only tile-bank audit. Writes results only under this laboratory.

Counts exact, H/V-equivalent and colour-index-permutation-equivalent patterns.
Permutation counts are a LOWER BOUND without a palette budget, not an export.
Does not infer simultaneously resident tiles or rewrite gameplay resources.
"""
import argparse
import hashlib
import itertools
import json
import re
from functools import lru_cache
from pathlib import Path

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]   # root of this repository
PERMUTATIONS=[(0,)+p for p in itertools.permutations((1,2,3))]


def flip(pixels,h,v):
    return tuple(pixels[(7-y if v else y)*8+(7-x if h else x)]
                 for y in range(8) for x in range(8))


@lru_cache(maxsize=None)
def canonical(tile):
    pixels=tuple((word>>(2*(7-x)))&3 for word in tile for x in range(8))
    variants=[]
    for h,v in itertools.product((False,True),repeat=2):
        spatial=flip(pixels,h,v)
        for perm in PERMUTATIONS:
            variants.append((tuple(perm[c] for c in spatial),h,v,perm))
    full,h,v,perm=min(variants)
    hv=min(p for p,h,v,perm in variants if perm==(0,1,2,3))
    # Inversion must recover ALL original indices, including transparency.
    inverse=tuple(perm.index(c) for c in range(4))
    restored=flip(tuple(inverse[c] for c in full),h,v)
    assert restored==pixels
    # Also verify the reconstructed colour palette preserves rendered colours.
    colours=(None,0xF32,0x4AB,0x051)
    new_palette=tuple(colours[inverse[c]] for c in range(4))
    spatial_back=flip(full,h,v)
    assert tuple(new_palette[c] for c in spatial_back)==tuple(colours[c] for c in pixels)
    return pixels,hv,full


def literal_array(source,name):
    match=re.search(r'\bconst\s+u(?:8|16)\s+'+re.escape(name)+r'\s*\[\s*\d*\s*\]\s*=\s*\{([^}]+)\}',source,re.S)
    if not match:return None
    literals=[s.strip() for s in match[1].split(',') if s.strip()]
    if not all(re.fullmatch(r'(?:0[xX][0-9a-fA-F]+|[0-9]+)[uU]?',s) for s in literals):return None
    return [int(s.rstrip('uU'),16 if s.lower().startswith('0x') else 10) for s in literals]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',nargs='?',type=Path,
                    default=REPO/'common/art')
    ap.add_argument('--out',type=Path,default=HERE/'build/audit.json')
    args=ap.parse_args()
    banks=[];skipped=[];source_hashes={}
    for path in sorted(args.source.glob('*.c')):
        raw=path.read_bytes()
        source_hashes[str(path)]=hashlib.sha256(raw).hexdigest()
        source=re.sub(r'/\*.*?\*/|//[^\n]*','',raw.decode('utf-8-sig',errors='replace'),flags=re.S)
        arrays=re.findall(r'\bconst\s+u16\s+(\w+)\s*\[\s*(\d*)\s*\]\s*=\s*\{([^}]+)\}',source,re.S)
        for name,declared,body in arrays:
            if not name.endswith(('_tiles','_tuiles')) or 'map' in name.lower():continue
            literals=[s.strip() for s in body.split(',') if s.strip()]
            if not all(re.fullmatch(r'(?:0[xX][0-9a-fA-F]+|[0-9]+)[uU]?',s) for s in literals):
                skipped.append(dict(file=str(path),array=name,reason='nonliteral initializer'));continue
            words=[int(s.rstrip('uU'),16 if s.lower().startswith('0x') else 10) for s in literals]
            assert all(0<=word<=65535 for word in words),(path,name)
            if declared:assert len(words)==int(declared),(path,name,len(words),declared)
            assert len(words)%8==0,(path,name,'partial tile')
            tiles=[tuple(words[i:i+8]) for i in range(0,len(words),8)]
            variants=[canonical(tile) for tile in tiles]
            exact=len({v[0] for v in variants}); hv=len({v[1] for v in variants})
            full=len({v[2] for v in variants})
            banks.append(dict(file=str(path),array=name,stored_tiles=len(tiles),
                              exact_unique=exact,hv_unique=hv,
                              permutation_lower_bound=full,
                              duplicate_tiles=len(tiles)-exact,
                              additional_hv_reuse=exact-hv,
                              hypothetical_permutation_reuse=hv-full,
                              index_and_colour_roundtrips=len(tiles),
                              original_words_sha256=hashlib.sha256(
                                  b''.join(w.to_bytes(2,'little') for w in words)).hexdigest()))
            prefix=name.removesuffix('_tuiles').removesuffix('_tiles')
            starts=literal_array(source,prefix+'_debut')
            counts=literal_array(source,prefix+'_nb')
            if starts is None and counts is None:
                starts=literal_array(source,prefix+'_img_deb')
                counts=literal_array(source,prefix+'_img_nb')
            if starts is not None and counts is not None:
                assert len(starts)==len(counts),(path,prefix)
                assert all(start+count<=len(tiles) for start,count in zip(starts,counts))
                frames=[tiles[start:start+count] for start,count in zip(starts,counts)]
                banks[-1]['frames']=dict(count=len(frames),max_stored_tiles=max(counts),
                    max_exact_unique_tiles=max(len(set(frame)) for frame in frames),
                    sum_stored_tiles=sum(counts),
                    sum_exact_unique_tiles=sum(len(set(frame)) for frame in frames),
                    note='Per-pose storage, not whole-scene VRAM occupancy. Requires loader changes to deduplicate.')
    assert banks,'No supported tile banks found'
    total={key:sum(b[key] for b in banks) for key in (
        'stored_tiles','exact_unique','hv_unique','permutation_lower_bound',
        'duplicate_tiles','additional_hv_reuse','hypothetical_permutation_reuse',
        'index_and_colour_roundtrips')}
    report=dict(date='2026-12-06',source=str(args.source),banks=banks,totals=total,
                source_sha256=source_hashes,skipped=skipped,
                scope='Read-only, per-bank patterns; sums do not represent simultaneous VRAM residency.',
                limitations=[
                    'Does not allocate palettes or rewrite tilemap/metasprite references.',
                    'Permutation lower bound can require more than 16 palettes per hardware group.',
                    'Per-tile H/V reuse requires compatible renderer/export metadata.',
                    'Existing content can intentionally duplicate patterns to simplify animation streaming.',
                    'No frame-rate, ROM-size or actual VRAM gain has been measured.'])
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(total,indent=2))
    print('Banks:',len(banks),'skipped:',len(skipped))
    for b in sorted(banks,key=lambda b:b['duplicate_tiles']+b['additional_hv_reuse'],reverse=True)[:8]:
        print(b['array'],b['stored_tiles'],'-> exact',b['exact_unique'],'-> H/V',b['hv_unique'],
              '-> unconstrained permutation lower bound',b['permutation_lower_bound'])


if __name__=='__main__':main()
