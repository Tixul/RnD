"""Generate eight real, different, relocation-safe kernels and reference data."""
import json
from pathlib import Path
HERE=Path(__file__).resolve().parent
OPS=[
 ['ld wa,(xix+)','add wa,7','xor wa,0x5A5A'],
 ['ld wa,(xix+)','ld de,wa','add wa,wa','add wa,de','add wa,wa','add wa,de','add wa,13'],
 ['ld wa,(xix+)','cp wa,128','jr c,small','ld wa,128','small:'],
 ['ld wa,(xix+)','cp wa,32','jr c,low','xor wa,0xF3F3','jr done','low:','add wa,7','done:'],
 ['ld wa,(xix+)','add wa,de','ld de,wa'],
 ['ld wa,(xix+)','xor wa,de','ld de,wa'],
 ['ld wa,(xix+)','ld iz,wa','sub wa,de','ld de,iz'],
 ['ld wa,(xix+)','ld de,wa','add wa,wa','xor wa,de','add wa,0x1F3D','xor wa,0xCC33'],
]


def reference(k,data):
    out=[];prev=0xA5A5 if k==5 else 0
    for x in data:
        if k==0:y=(x+7)^0x5A5A
        elif k==1:y=7*x+13
        elif k==2:y=min(x,128)
        elif k==3:y=x+7 if x<32 else x^0xF3F3
        elif k==4:y=x+prev;prev=y&65535
        elif k==5:y=x^prev;prev=y
        elif k==6:y=x-prev;prev=x
        else:y=((x*2&65535)^x)+0x1F3D;y=(y&65535)^0xCC33
        out.append(y&65535)
    return out


def emit(name,data,kind='unsigned short'):
    return [f'const {kind} __far {name}[] = {{']+[','.join(map(str,data[i:i+12]))+',' for i in range(0,len(data),12)]+['};']


def main():
    asm=['        $MAXIMUM','        module window_kernels']
    asm+=['        public '+', '.join(f'_k{k}, _k{k}_end, _ip{k}, _ip{k}_end' for k in range(8))]
    asm+=['f_code section code large align=1,1']
    for in_place in (False,True):
        for k,ops in enumerate(OPS):
            name=f'ip{k}' if in_place else f'k{k}'
            asm += [f'_{name}:','        push xix','        push xiy']
            if k==6:asm+=['        push xiz']
            asm += ['        ld xix,0x5600',f'        ld xiy,{"0x5600" if in_place else "0x5700"}',
                    '        ld bc,32','        ld hl,0',f'        ld de,{0xA5A5 if k==5 else 0}',f'loop{name}:']
            for op in ops:
                for label in ('small','low','done'):op=op.replace(label,label+name)
                asm += [('' if op.endswith(':') else '        ')+op]
            asm += ['        ld (xiy+),wa','        add hl,wa','        sub bc,1',f'        jr nz,loop{name}']
            if k==6:asm+=['        pop xiz']
            asm += ['        pop xiy','        pop xix','        ret',f'_{name}_end:']
    asm+=['        end']
    (HERE/'src/kernels.asm').write_text('\n'.join(asm)+'\n')
    inputs=[];checks=[];outputs=[]
    for phase in range(32):inputs.append([((i*37+phase*13)^(0x5500 if i%7==0 else 0))&65535 for i in range(32)])
    for k in range(8):
        for data in inputs:
            out=reference(k,data);outputs.append(out);checks.append(sum(out)&65535)
    h=emit('INPUTS',[v for row in inputs for v in row])+emit('EXPECTED',checks)
    (HERE/'src/data.h').write_text('\n'.join(h)+'\n')
    (HERE/'build/reference.json').write_text(json.dumps(dict(inputs=inputs,outputs=outputs),indent=2))


if __name__=='__main__':main()
