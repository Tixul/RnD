"""Bounded-motion scenes. No prebaked collision outcomes or trajectories."""
import json,random
from pathlib import Path
HERE=Path(__file__).resolve().parent
def scenes():
    rng=random.Random(921150)
    result=[]
    for mode in range(4):
        bounds=([0,511*16,0,255*16] if mode in (0,3) else [0,159*16,0,151*16])
        hero=[64*16,96*16,60*16,92*16]
        if mode==2:bounds=[76*16,84*16,72*16,80*16];hero=[78*16,82*16,74*16,78*16]
        actors=[]
        for i in range(128):
            actors.append([rng.randint(bounds[0],bounds[1]),rng.randint(bounds[2],bounds[3]),rng.choice([-32,-16,16,32]),rng.choice([-32,-16,16,32])])
        ox,oy=bounds[0],bounds[2]
        for a in actors:a[0]-=ox;a[1]-=oy
        result.append(dict(origin=[ox,oy],bounds=[0,bounds[1]-ox,0,bounds[3]-oy],
                           hero_bounds=[hero[0]-ox,hero[1]-ox,hero[2]-oy,hero[3]-oy],hero=[80*16-ox,76*16-oy,32,16],actors=actors))
    return result
def step(v,speed,lo,hi):
    v+=speed
    if v<lo:return lo,-speed
    if v>hi:return hi,-speed
    return v,speed
def advance(actors,hero,scene,clock):
    b=scene['bounds'];h=scene['hero_bounds']
    for a in actors:
        a[0],a[2]=step(a[0],a[2],b[0],b[1]);a[1],a[3]=step(a[1],a[3],b[2],b[3])
    hero[0],hero[2]=step(hero[0],hero[2],h[0],h[1]);hero[1],hero[3]=step(hero[1],hero[3],h[2],h[3])
def reference(actors,hero):return bytes(int(abs(a[0]-hero[0])<96 and abs(a[1]-hero[1])<128) for a in actors)
def main():
    data=scenes();lines=[]
    def array(name,values):
        lines.append('static const u16 __far '+name+'[] = {\n'+'\n'.join(','.join(str(x&65535) for x in values[i:i+12])+',' for i in range(0,len(values),12))+'\n};')
    array('BOUNDS',[x for s in data for x in s['bounds']+s['hero_bounds']]);array('ACTORS',[x for s in data for a in s['actors'] for x in a])
    (HERE/'src/data.h').write_text('\n'.join(lines)+'\n');(HERE/'build/scenes.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':main()
