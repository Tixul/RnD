"""One group's root controls 32 sprites; two groups alternate scanline lifetimes."""
import json,math
from pathlib import Path
HERE=Path(__file__).resolve().parent
GLYPH=[0x0550,0x1554,0x5555,0x1554,0x0550,0x1554,0x5555,0x1554]
def xpos(phase,group,life):
    return 4+round(math.sin(phase*math.tau/32+group*1.7+life*.8))
def root(phase,group,life):return xpos(phase,group,life)|((group*16+life*32)<<8)
def shape(phase,group):
    p=phase*math.tau/32+group*1.1;anchor=round(math.sin(p))
    return [8*(j%16)+round(math.sin(p+(j%16)*.7+(j//16)*1.3))-anchor for j in range(32)]
def coords(word,phase=0,group=0):
    x=word&255;y=word>>8
    return [(x+dx)|((y+8*(j//16))<<8) for j,dx in enumerate(shape(phase,group))]
def main():
    init=[];full=[];roots=[];da=[];db=[];relative=[];plans=[]
    for phase in range(32):
        init+=coords(root(phase,0,0),phase,0)+coords(root(phase,1,0),phase,1)
        for g in range(2):
            xx=shape(phase,g);relative.extend([0]+[(x-last)&255 for last,x in zip(xx,xx[1:])])
        states=[root(phase,0,0),root(phase,1,0)]
        a=[];b=[];events=[]
        for event in range(8):
            group=event&1;life=event//2+1;word=root(phase,group,life)
            roots.append(word);full+=coords(word,phase,group);states[group]=word
            if event:a.append(states[0]);b.append(states[1])
            events.append(dict(line=20+16*event,group=group,life=life,root=word))
        da+=a;db+=b
        objects=[]
        for group in range(2):
            for life in range(5):
                for j,word in enumerate(coords(root(phase,group,life),phase,group)):
                    x=word&255;y=word>>8
                    if y+8<=152:objects.append(dict(x=x,y=y,group=group,life=life,slot=group*32+j))
        assert len(objects)==304
        assert all(any(o['y']<=y<o['y']+8 for o in objects) for y in range(152))
        plans.append(dict(phase=phase,events=events,objects=objects))
    def array(name,data):return f'static const u16 __far {name}[] = {{\n'+'\n'.join(','.join(map(str,data[i:i+12]))+',' for i in range(0,len(data),12))+'\n};'
    (HERE/'src/data.h').write_text('\n'.join(array(n,d) for n,d in [('INITIAL',init),('FULL',full),('ROOTS',roots),('DMA_A',da),('DMA_B',db),('GLYPH',GLYPH)])+'\n'+'static const u8 __far RELX[] = {\n'+'\n'.join(','.join(map(str,relative[i:i+16]))+',' for i in range(0,len(relative),16))+'\n};\n')
    asm=['        $MAXIMUM','        module root_shape','        public _deform,_deform_end','f_code section code large align=1,1','_deform:','        push xiy','        ld xiy,(0x5534)']
    for i in range(64):
        if i%32:asm.extend(['        ld a,(xiy+)',f'        ld ({0x8802+i*4}),a'])
        else:asm.append('        add xiy,1')
    asm+=['        pop xiy','        ret','_deform_end:','        end']
    (HERE/'src/deform.asm').write_text('\n'.join(asm)+'\n')
    unroll=['        $MAXIMUM','        module root_baseline','        public _copy_a,_copy_a_end,_copy_b,_copy_b_end','f_code section code large align=1,1']
    for group,label in enumerate(('a','b')):
        unroll.append(f'_copy_{label}:')
        for j in range(32):unroll+=['        ld wa,(xix+)',f'        ld ({0x8802+group*128+j*4}),wa']
        unroll+=['        ret',f'_copy_{label}_end:']
    unroll+=['        end'];(HERE/'src/copies.asm').write_text('\n'.join(unroll)+'\n')
    (HERE/'build/plans.json').write_text(json.dumps(dict(glyph=GLYPH,plans=plans),indent=2))
    print('32 phases, 304 visible 8x8 placements, two formations, eight reuses/frame')
if __name__=='__main__':main()
