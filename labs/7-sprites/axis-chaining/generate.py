"""Compile independent-axis motion families to a physical OAM ordering."""
import itertools,json,math,random
from pathlib import Path
HERE=Path(__file__).resolve().parent

def cost(edges,order):
    return 2+sum((edges[a][0]!=edges[b][0])+(edges[a][1]!=edges[b][1]) for a,b in zip(order,order[1:]))

def euler(edges):
    adj={}
    for i,(x,y) in enumerate(edges):
        adj.setdefault(x,[]).append((32+y,i));adj.setdefault(32+y,[]).append((x,i))
    used=set();stack=[(edges[0][0],None)];out=[]
    while stack:
        v,_=stack[-1]
        while adj[v] and adj[v][-1][1] in used:adj[v].pop()
        if adj[v]:
            w,i=adj[v].pop();used.add(i);stack.append((w,i))
        else:
            _,i=stack.pop()
            if i is not None:out.append(i)
    assert len(used)==len(edges)
    return out[::-1]

def scene():
    rng=random.Random(63177);xs=list(range(32));ys=list(range(32));rng.shuffle(xs);rng.shuffle(ys)
    edges=[e for i in range(32) for e in ((xs[i],ys[i]),(xs[(i+1)%32],ys[i]))];rng.shuffle(edges)
    orders=[list(range(64)),sorted(range(64),key=lambda i:edges[i]),sorted(range(64),key=lambda i:edges[i][::-1]),euler(edges)]
    return edges,orders

def compiled(edges,order,absolute=False):
    attrs=[];xy=[];bases=[];groups=[];dest=[]
    for slot,i in enumerate(order):
        x=8+(i%8)*16;y=8+(i//8)*18;gx,gy=edges[i]
        prev=order[slot-1];px=8+(prev%8)*16;py=8+(prev//8)*18
        h=slot>0 and not absolute and gx==edges[prev][0]
        v=slot>0 and not absolute and gy==edges[prev][1]
        attrs.append(0x1801|(0x400 if h else 0)|(0x200 if v else 0))
        xy.extend(((x-px)&255 if h else 0,(y-py)&255 if v else 0))
        for axis,relative,base,g in ((0,h,x,gx),(1,v,y,32+gy)):
            if not relative:bases.append(base);groups.append(g);dest.append(0x8802+4*slot+axis)
    return dict(order=order,attrs=attrs,xy=xy,bases=bases,groups=groups,dest=dest)

def main():
    edges,orders=scene();cases=[compiled(edges,o,k==0) for k,o in enumerate(orders)]
    assert len(cases[3]['dest'])==65
    star=[(0,i) for i in range(7)]
    arms=[(0,0),(0,1),(0,2),(1,0),(2,1),(3,2)]
    exact=min(cost(arms,o) for o in itertools.permutations(range(6)))
    assert exact==8 and cost(star,list(range(7)))==8
    report=dict(edges=edges,cases=cases,lower_bound_unique_pairs=65,
                star=dict(edges=star,cost=8,note='Euler trail is sufficient, not necessary'),
                three_arms=dict(edges=arms,exact_cost=exact,lower_bound=7))
    (HERE/'build/graph.json').write_text(json.dumps(report,indent=2))
    lines=[]
    def array(typ,name,data):lines.append('static const '+typ+' '+name+'[] = {'+','.join(map(str,data))+'};')
    for k,c in enumerate(cases):
        for key in ('attrs','xy','bases','groups'):array('u16' if key=='attrs' else 'u8',f'{key}{k}',c[key])
    array('u8','COUNTS',[len(c['dest']) for c in cases]);array('u8','SINE',[(round(4*math.sin(2*math.pi*i/256)))&255 for i in range(256)])
    array('u16','GLYPH',[0x0550,0x1554,0x5555,0x1554,0x0550,0x1554,0x5555,0x1554])
    (HERE/'src/data.h').write_text('\n'.join(lines)+'\n')
    asm=['        $MAXIMUM','        module axis_kernels','        public _prep, _prep_end, _pair, _pair_end, _work, _work_end',
         '        public '+', '.join(f'_pub{k}, _pub{k}_end' for k in range(4)), 'f_code section code large align=1,1',
         '_prep:','        push xix','        push xiy','        push xiz',
         '        ld xix,(0x5550)','        ld xiy,(0x5554)','        ld xiz,0x5680','        ld xde,0x5600','        ld bc,(0x555C)',
         'prep_loop:','        ld xhl,0','        ld l,(xiy+)','        add xhl,xiz','        ld a,(xhl)','        ld h,(xix+)',
         '        add a,h','        ld (xde+),a','        sub bc,1','        jr nz,prep_loop','        pop xiz','        pop xiy','        pop xix','        ret','_prep_end:',
         '_pair:','        push xix','        push xiy','        push xiz','        ld xix,(0x5550)','        ld xiy,(0x5554)',
         '        ld xiz,0x5680','        ld xde,0x5600',
         'pair_loop:','        ld wa,(xix+)','        ld xhl,0','        ld l,(xiy+)','        add xhl,xiz','        ld b,(xhl)','        add a,b',
         '        ld xhl,0','        ld l,(xiy+)','        add xhl,xiz','        ld b,(xhl)','        add w,b','        ld (xde+),wa',
         '        cp xde,0x5680','        jr nz,pair_loop','        pop xiz','        pop xiy','        pop xix','        ret','_pair_end:']
    for k,c in enumerate(cases):
        asm.extend([f'_pub{k}:','        push xiy','        ld xiy,0x5600'])
        if k==0:
            for slot in range(64):asm.extend(['        ld wa,(xiy+)',f'        ld ({0x8802+4*slot}),wa'])
        else:
            for addr in c['dest']:asm.extend(['        ld a,(xiy+)',f'        ld ({addr}),a'])
        asm.extend(['        pop xiy','        ret',f'_pub{k}_end:'])
    for k,c in enumerate(cases):
        asm.extend([f'        public _fused{k}, _fused{k}_end',f'_fused{k}:'])
        if k==0:
            for slot in range(64):
                bx,by=c['bases'][slot*2:slot*2+2];gx,gy=c['groups'][slot*2:slot*2+2]
                asm.extend([f'        ld wa,{bx+256*by}',f'        add a,({0x5680+gx})',f'        add w,({0x5680+gy})',f'        ld ({0x8802+4*slot}),wa'])
        else:
            for b,g,addr in zip(c['bases'],c['groups'],c['dest']):
                asm.extend([f'        ld a,({0x5680+g})',f'        add a,{b}',f'        ld ({addr}),a'])
        asm.extend(['        ret',f'_fused{k}_end:'])
    asm.extend(['        public _motion, _motion_end','_motion:','        push xix','        push xiy','        push xiz',
                '        ld xix,0x56C0','        ld xiy,0x5680','        ld xiz,(0x5558)','        ld c,1','        ld b,64','        ld d,(0x5560)',
                'motion_loop:','        ld a,(xix)','        add a,c','        add a,d','        ld (xix+),a','        ld xhl,0','        ld l,a','        add xhl,xiz',
                '        ld a,(xhl)','        ld (xiy+),a','        inc 1,c','        sub b,1','        jr nz,motion_loop',
                '        pop xiz','        pop xiy','        pop xix','        ret','_motion_end:',
                '_work:','        ld wa,(0x5548)','        ld bc,4','work_loop:','        add wa,37','        xor wa,0xA531','        sub bc,1','        jr nz,work_loop','        ld (0x5548),wa','        ret','_work_end:','        end'])
    (HERE/'src/axis.asm').write_text('\n'.join(asm)+'\n')
    print('Coordinates per frame:',[len(c['dest']) for c in cases],'; three-arm exact:',exact)
if __name__=='__main__':main()
