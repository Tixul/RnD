"""Compile exact RGB tiles into palette-limited, flip-aware indexed atlases.

Transparency is a distinct token (-1); opaque RGB zero stays opaque.
Source game assets are read only. MILP statuses/bounds are recorded explicitly.
"""
import collections
import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import re
import numpy as np
from scipy.optimize import Bounds,LinearConstraint,milp
from scipy.sparse import coo_array
HERE=Path(__file__).resolve().parent
SRC=HERE.parents[2]/'common/art'
spec=importlib.util.spec_from_file_location('audit',HERE.parents[1] / '8-cpu-memory/tile-audit/audit.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def flip(p,h,v):return tuple(p[(7-y if v else y)*8+(7-x if h else x)] for y in range(8) for x in range(8))


def canonical(p):
    return min((flip(p,h,v),h,v) for h in range(2) for v in range(2))


def colours(tile):return frozenset(c for c in tile if c!=-1)


def structure_key(tile):
    variants=[]
    for h,v in itertools.product(range(2),repeat=2):
        names={};out=[]
        for c in flip(tile,h,v):
            if c==-1:out.append(0)
            else:
                if c not in names:names[c]=len(names)+1
                out.append(names[c])
        variants.append(tuple(out))
    return min(variants)


def structural_bound(rgb):
    """Lower bound ONLY for bijective opaque-index recoloring and H/V flips.

    Repeated RGB entries can merge index classes and invalidate it as a bound
    for unrestricted hardware palettes. See merge_alias_pair for a witness.
    """
    return len({structure_key(t) for t in rgb})


def merge_alias_pair(a,b):
    """Common refinement of two color partitions; <=3 cells fits one tile.

    Alpha must agree after a GPU flip: nonzero color indices never become
    transparent merely by changing their palette RGB values.
    """
    for h,v in itertools.product(range(2),repeat=2):
        other=flip(b,h,v)
        if any((x==-1)!=(y==-1) for x,y in zip(a,other)):continue
        pairs={};indexed=[]
        for x,y in zip(a,other):
            if x==-1:indexed.append(0);continue
            if (x,y) not in pairs:pairs[x,y]=len(pairs)+1
            indexed.append(pairs[x,y])
        if 0<len(pairs)<=3:
            pal_a=tuple(x for x,y in pairs);pal_b=tuple(y for x,y in pairs)
            out=dict(tiles=[tuple(indexed)],palettes=[pal_a,pal_b],
                entries=[dict(tile=0,palette=0,h=0,v=0),dict(tile=0,palette=1,h=h,v=v)],rgb=[a,b])
            for original,e in zip(out['rgb'],out['entries']):
                p=flip(indexed,e['h'],e['v']);pal=out['palettes'][e['palette']]
                assert tuple(-1 if n==0 else pal[n-1] for n in p)==tuple(original)
            return out
    return None


def alias_examples(bank):
    template=tuple(0 if x in (0,7) or y in (0,7) else
        1 if x in (3,4) and y in (3,4) else 2 if x<4 else 3 for y in range(8) for x in range(8))
    a=tuple(-1 if n==0 else (0xB35,0xB35,0x29C)[n-1] for n in template)
    b=tuple(-1 if n==0 else (0,0x9D3,0x9D3)[n-1] for n in template)
    synthetic=merge_alias_pair(a,b);assert synthetic and structural_bound([a,b])==2
    synthetic.update(name='ALIASED COLORS',logical_palettes=[(0xB35,0x29C),(0,0x9D3)],
        explanation='Two distinct bijective pattern classes, one common refinement, repeated RGB palette entries.')
    unique=sorted({canonical(t)[0] for t in bank['rgb'] if len(colours(t))==2})
    groups=collections.defaultdict(list)
    for tile in unique:groups[canonical(tuple(int(x!=-1) for x in tile))[0]].append(tile)
    for group in groups.values():
        for a,b in itertools.combinations(group,2):
            if structure_key(a)==structure_key(b):continue
            witness=merge_alias_pair(a,b)
            if witness:
                witness.update(name='REAL ALIASED PAIR',logical_palettes=[tuple(sorted(colours(a))),tuple(sorted(colours(b)))],
                    source=bank['source'],source_sha256=bank['source_sha256'],
                    explanation='Two real two-color tiles with different bijective pattern classes share one 3-index tile.')
                return synthetic,witness
    return synthetic,None


def load_bank(path):
    text=re.sub(r'/\*.*?\*/|//[^\n]*','',path.read_text(encoding='utf-8-sig'),flags=re.S)
    name=path.stem
    words=audit.literal_array(text,name+'_tuiles');which=audit.literal_array(text,name+'_pal')
    defs=audit.literal_array(text,name+'_palettes')
    assert words and which is not None and defs and len(defs)%4==0
    assert len(words)//8==len(which)
    palettes={defs[i]:tuple(defs[i+1:i+4]) for i in range(0,len(defs),4)}
    indexed=[tuple((w>>(2*(7-x)))&3 for w in words[i:i+8] for x in range(8)) for i in range(0,len(words),8)]
    rgb=[tuple(-1 if c==0 else palettes[pal][c-1] for c in tile) for tile,pal in zip(indexed,which)]
    return dict(name=name,source=path.name,source_sha256=sha(path),rgb=rgb,indexed=indexed,
                original_palettes=sorted(set(palettes[p] for p in which)),palette_ids=which)


def solve_cover(requirements):
    req=sorted({frozenset(r) for r in requirements if r},key=lambda r:(len(r),tuple(sorted(r))))
    forced=[r for r in req if len(r)==3]
    left=[r for r in req if not any(r<=p for p in forced)]
    if not left:return forced,dict(optimal=True,forced=len(forced),additional=0)
    universe=sorted(set().union(*left));candidates={}
    choices=itertools.combinations(universe,min(3,len(universe)))
    for candidate in choices:
        candidate=frozenset(candidate);covered=tuple(i for i,r in enumerate(left) if r<=candidate)
        if covered:candidates.setdefault(covered,candidate)
    masks=list(candidates);rr=[];cc=[]
    for j,key in enumerate(masks):
        for i in key:rr.append(i);cc.append(j)
    matrix=coo_array((np.ones(len(rr)),(np.array(rr,dtype=np.int32),np.array(cc,dtype=np.int32))),shape=(len(left),len(masks))).tocsc()
    result=milp(np.ones(len(masks)),integrality=np.ones(len(masks)),bounds=Bounds(0,1),
        constraints=LinearConstraint(matrix,1,np.inf),options=dict(time_limit=20,mip_rel_gap=0))
    assert result.x is not None,result.message
    selected=[candidates[masks[j]] for j,v in enumerate(result.x) if v>.5]
    assert all(any(r<=p for p in forced+selected) for r in req)
    return forced+selected,dict(optimal=result.status==0,status=int(result.status),message=result.message,
        forced=len(forced),additional=len(selected),bound=float(result.mip_dual_bound),gap=float(result.mip_gap),candidates=len(masks))


def encode(tile,palette):
    p=tuple(0 if c==-1 else palette.index(c)+1 for c in tile)
    return canonical(p)


def export(rgb,palettes,assign=None):
    tiles=[];indices={};entries=[]
    for i,source in enumerate(rgb):
        allowed=[j for j,p in enumerate(palettes) if colours(source)<=set(p)]
        assert allowed
        if assign is None:
            variants=[(encode(source,palettes[j]),j) for j in allowed]
            # Prefer an already resident indexed pattern, then deterministic order.
            (key,h,v),pal=min(variants,key=lambda z:(z[0][0] not in indices,z[0][0],z[1]))
        else:
            pal=assign[i];key,h,v=encode(source,palettes[pal])
        if key not in indices:indices[key]=len(tiles);tiles.append(key)
        entries.append(dict(tile=indices[key],palette=pal,h=h,v=v))
        restored=flip(key,h,v)
        assert tuple(-1 if c==0 else palettes[pal][c-1] for c in restored)==source
    return dict(tiles=tiles,palettes=palettes,entries=entries)


def joint_compile(bank,budget,seconds=15):
    rgb=bank['rgb']
    # One variable per unique colored tile orbit. Fixed ordered palettes may
    # realize different indexed patterns; choose both under a hardware budget.
    unique=sorted({canonical(p)[0] for p in rgb});requirements=[colours(p) for p in unique]
    colour_sets,_=solve_cover(requirements)
    # Candidate color sets include actual full triples and all useful unions
    # for single-/two-color requests; all original palette sets are included.
    colour_sets=set(colour_sets)|{frozenset(p) for p in bank['original_palettes']}
    # Keep a bounded, explicit candidate family. Mixing arbitrary extra colors
    # makes the solver much larger and is not needed to reach the independent
    # structural bound in some of these banks. Optimality is qualified below.
    palettes=sorted({p for s in colour_sets for p in itertools.permutations(sorted(s))})
    # Pad only after solving. Palette tuples may contain fewer than 3 colors.
    patterns={};options=[]
    for tile,req in zip(unique,requirements):
        opts=[]
        for j,p in enumerate(palettes):
            if req<=set(p):
                key,h,v=encode(tile,p)
                if key not in patterns:patterns[key]=len(patterns)
                opts.append((j,patterns[key]))
        assert opts;options.append(sorted(set(opts)))
    npal=len(palettes);ntile=len(patterns);nz=sum(map(len,options));nvars=npal+ntile+nz
    rr=[];cc=[];vv=[];lo=[];hi=[]
    def row(items,lower,upper):
        r=len(lo);lo.append(lower);hi.append(upper)
        for c,v in items:rr.append(r);cc.append(c);vv.append(v)
    row([(j,1) for j in range(npal)],0,budget)
    z=npal+ntile
    for opts in options:
        row([(z+k,1) for k in range(len(opts))],1,np.inf)
        for j,k in opts:
            row([(z,1),(j,-1)],-np.inf,0)
            row([(z,1),(npal+k,-1)],-np.inf,0);z+=1
    matrix=coo_array((np.asarray(vv,dtype=float),(np.asarray(rr,dtype=np.int32),np.asarray(cc,dtype=np.int32))),shape=(len(lo),nvars)).tocsc()
    # Lexicographic objective: one fewer tile outweighs every possible palette.
    cost=np.zeros(nvars);cost[:npal]=1/(npal+1);cost[npal:npal+ntile]=1
    result=milp(cost,integrality=np.ones(nvars),bounds=Bounds(0,1),
        constraints=LinearConstraint(matrix,lo,hi),options=dict(time_limit=seconds,mip_rel_gap=0))
    if result.x is None:return dict(feasible=False,budget=budget,status=int(result.status),message=result.message)
    used=[j for j in range(npal) if result.x[j]>.5];selected=[palettes[j] for j in used]
    # Re-export from the selected palettes rather than trusting fractional
    # tolerance in z. Restrict choices to tile patterns selected by the MILP.
    chosen_keys={key for key,k in patterns.items() if result.x[npal+k]>.5}
    assignment=[]
    for tile in rgb:
        valid=[j for j,p in enumerate(selected) if colours(tile)<=set(p) and encode(tile,p)[0] in chosen_keys]
        assert valid,'Solver witness does not cover original tile'
        assignment.append(valid[0])
    out=export(rgb,selected,assignment)
    assert len(out['palettes'])<=budget
    assert len(out['tiles'])<=len(chosen_keys)
    forced={r for r in requirements if len(r)==3}
    candidate_complete=len(forced)==budget and set(colour_sets)==forced
    lower=structural_bound(rgb)
    out.update(feasible=True,budget=budget,optimal_in_candidate_family=result.status==0,
        tile_optimal_for_bijective_recolouring=len(out['tiles'])==lower or (candidate_complete and result.status==0),
        global_optimal_at_budget=candidate_complete and result.status==0,
        bijective_pattern_bound=lower,candidate_complete=candidate_complete,
        optimality_scope='Bijective recoloring only, except a complete candidate family forced by full triples at the exact palette budget. Repeated RGB palette entries are not searched.',
        candidate_policy='Observed palette color sets and minimum-cover witness, with every ordering.',
        status=int(result.status),message=result.message,
        objective=float(result.fun),dual_bound=float(result.mip_dual_bound),gap=float(result.mip_gap),
        candidate_palettes=npal,candidate_patterns=ntile,variables=nvars)
    return out


def synthetic(pair_only=False):
    # Lines of the affine plane over F_3: every unordered pair is on one line.
    points=list(itertools.product(range(3),repeat=2));lines=set()
    for dx,dy in [(0,1),(1,0),(1,1),(1,2)]:
        for x,y in points:lines.add(frozenset((((x+t*dx)%3),((y+t*dy)%3)) for t in range(3)))
    triples=sorted([tuple(sorted(points.index(p) for p in line)) for line in lines]);assert len(triples)==12
    pairs=list(itertools.combinations(range(9),2))
    assert all(sum(set(pair)<=set(line) for line in triples)==1 for pair in pairs)
    colors=[0x124,0x24B,0x38F,0x4A2,0x6CE,0x8F3,0xA48,0xC95,0xFED]
    original=[];logical=[];palettes=[tuple(colors[i] for i in t) for t in triples]
    def shape(a,b):
        return tuple(-1 if x in (0,7) or y in (0,7) else a if x in (1,6) or y in (1,6) else b for y in range(8) for x in range(8))
    for a,b in pairs:
        original.append(shape(colors[a],colors[b]));logical.append((colors[a],colors[b],0x100+len(logical)))
    for i in range(4):
        p=(0x231+i*0x111,0x542+i*0x111,0x983+i*0x111)
        assert not set(p)&set(colors);palettes.append(p);logical.append(p)
        if pair_only:
            logical.pop()
            for a,b in itertools.combinations(p,2):
                original.append(shape(a,b));logical.append((a,b,0x100+len(logical)))
        else:
            original.append(tuple(-1 if x in (0,7) or y in (0,7) else p[(x+y)%3] for y in range(8) for x in range(8)))
    assert len(set(itertools.chain.from_iterable(palettes)))==21
    out=export(original,palettes)
    out.update(name='affine_48_pairs' if pair_only else 'affine_40_styles',rgb=original,logical_palettes=logical,
        proof=('48 distinct required pairs, at most 3 pairs/palette => >=16. The construction achieves 16.' if pair_only else
              '36 required pairs on 9 colors, at most 3 pairs/palette => >=12; affine lines achieve 12. '
              'Four disjoint required triples force 4 more palettes, hence exactly 16.'),
        negative='All 45 pairs on 10 colors need >=ceil(10*ceil(9/2)/3)=17 palettes, despite only 10 colors.')
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bank',action='append',help='Optional bank name; default spr_moyenne.')
    parser.add_argument('--seconds',type=float,default=10)
    args=parser.parse_args()
    banks=[load_bank(p) for p in sorted(SRC.glob('spr_*.c'))]
    inventory=[]
    for bank in banks:
        pooled,proof=solve_cover([colours(t) for t in bank['rgb']])
        baseline=export(bank['rgb'],bank['original_palettes'])
        inventory.append(dict(name=bank['name'],tiles_stored=len(bank['rgb']),
            original_palette_count=len(bank['original_palettes']),minimum_palette_count=len(pooled),palette_proof=proof,
            baseline_hv_tiles=len(baseline['tiles']),source_sha256=bank['source_sha256']))
    (HERE/'build/inventory.json').write_text(json.dumps(inventory,indent=2))
    print('Real bank palette counts:',[(r['name'],r['original_palette_count'],r['minimum_palette_count']) for r in inventory],flush=True)
    design=synthetic();(HERE/'build/synthetic.json').write_text(json.dumps(design,indent=2))
    results=[]
    for name in (args.bank or ['spr_moyenne']):
        bank=next(b for b in banks if b['name']==name)
        for budget in [len(bank['original_palettes']),8,16]:
            out=joint_compile(bank,budget,seconds=args.seconds)
            record=dict(name=name,source=bank['source'],source_sha256=bank['source_sha256'],
                baseline_palettes=len(bank['original_palettes']),baseline_hv_tiles=next(r['baseline_hv_tiles'] for r in inventory if r['name']==name),
                source_tiles=len(bank['rgb']),result=out)
            results.append(record)
            (HERE/'build/joint.json').write_text(json.dumps(results,indent=2))
            print(name,'budget',budget,'->',len(out.get('tiles',[])),'tiles',len(out.get('palettes',[])),
                'palettes; bijective optimum',out.get('tile_optimal_for_bijective_recolouring'),flush=True)
    (HERE/'build/joint.json').write_text(json.dumps(results,indent=2))


if __name__=='__main__':main()
