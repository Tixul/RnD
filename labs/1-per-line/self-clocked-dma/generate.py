"""Compile signals as dense tables, CPU events, and DMA time/value streams."""
import colorsys
import hashlib
import json
import math
from pathlib import Path
HERE=Path(__file__).resolve().parent
PHASES=32


def emit(name,data,kind='unsigned short'):
    return [f'const {kind} __far {name}[] = {{']+[','.join(map(str,data[i:i+12]))+',' for i in range(0,len(data),12)]+['};']


def rgb(h,v=1):
    r,g,b=(round(x*15) for x in colorsys.hsv_to_rgb(h%1,.85,v))
    return r | g<<4 | b<<8


def main():
    # One physical slot has eight guarded lifetimes; 63 other slots are fixed.
    ys=[7,25,44,62,81,99,118,136]
    event_sets=[[y+12 for y in ys[:-1]], [19,37,56,74,93,111,130],
                [2+3*i+(i%3==1) for i in range(47)],list(range(1,151))]
    values=[];dense=[];cpu=[];clocks=[];initial=[]
    starts=[];cpu_starts=[];clock_starts=[];counts=[];first=[];plans=[]
    for profile,events in enumerate(event_sets):
        assert all(b>a for a,b in zip(events,events[1:]))
        clock_starts.append(len(clocks));counts.append(len(events));first.append(events[0]+2)
        delays=[b-a for a,b in zip(events,events[1:])]+[0]
        assert all(1<=n<=255 for n in delays[:-1])
        clocks+=delays
        for phase in range(PHASES):
            if profile==0:
                xs=[20+i*11+round(4*math.sin(phase*2*math.pi/PHASES+i)) for i in range(8)]
                states=[0x1801 | (x | y<<8)<<16 for x,y in zip(xs,ys)]
                objects=[dict(x=x,y=y) for x,y in zip(xs,ys)]
            elif profile==3:
                # Every adjacent state differs: a real high-entropy temporal
                # signal, not an avoidable duplicate in the event stream.
                states=[(0x400|((i+phase)&255)) | (0x900|((i*7+phase)&255))<<16
                        for i in range(len(events)+1)]
                objects=[]
            else:
                states=[rgb(i/(len(events)+1)+phase/PHASES) | rgb(i/(len(events)+1)+phase/PHASES+.45,.7)<<16
                        for i in range(len(events)+1)]
                objects=[]
            initial.append(states[0]);starts.append(len(values));values+=states[1:]
            cpu_starts.append(len(cpu))
            for delay,value in zip(delays,states[1:]):cpu += [delay,value&65535,value>>16]
            # HINT #1 is line198, #2 line0. index=y+1 is displayed on line y.
            full=[states[0]]
            for y in range(151):
                index=sum(line<=y for line in events)
                full.append(states[index])
            dense+=full
            plans.append(dict(profile=profile,phase=phase,events=events,states=states,objects=objects))
    tiles=[0x0140,0x0550,0x1AA4,0x6FF9,0x1AA4,0x0550,0x0140,0]
    header=['#define PHASES 32u','#define PROFILES 4u']
    for n,d,k in [('TILES',tiles,'unsigned short'),('CLOCKS',clocks,'unsigned char'),
                  ('CLOCK_START',clock_starts,'unsigned short'),('COUNT',counts,'unsigned short'),
                  ('FIRST',first,'unsigned short'),('INITIAL',initial,'unsigned long'),
                  ('VALUES',values,'unsigned long'),('VALUE_START',starts,'unsigned short'),
                  ('CPU_EVENTS',cpu,'unsigned short'),('CPU_START',cpu_starts,'unsigned short'),
                  ('DENSE',dense,'unsigned long')]:header+=emit(n,d,k)
    (HERE/'src/data.h').write_text('\n'.join(header)+'\n')
    report=dict(phases=PHASES,guard=4,counts=counts,plans=plans,tiles=tiles,
                note='Sparse DMA changes its own timer period; Timer1 counts Timer0 matches and transfers payload.')
    (HERE/'build/plans.json').write_text(json.dumps(report,indent=2))
    print('Signals:',len(plans),'changes:',counts,'dense bytes/phase:608, sparse:',[n*5 for n in counts])


if __name__=='__main__':main()
