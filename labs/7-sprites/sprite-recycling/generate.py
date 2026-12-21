"""Compile moving objects into certified, bandwidth-limited raster write jobs.

No symmetry optimization, no pixel loss, no temporal alternation. Scheduling
is offline: this is suitable for scripted waves, not an online sprite engine.
"""
import colorsys
import hashlib
import heapq
import importlib.util
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMES = 64
GUARD = 2
SPACING = 2
WORDS = 4
GROUP_GUARD = 4
spec = importlib.util.spec_from_file_location('audit', HERE.parents[1] / '8-cpu-memory/tile-audit/audit.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


def scene(frame):
    objects = []
    for row in range(8):
        for col in range(4):
            i = row*4+col
            phase = 2*math.pi*frame/FRAMES
            x = 10+col*36+round(5*math.sin(phase*(1+i%3)+i))
            y = 7+row*17+(-1, 0, 1, 0)[col]+round(math.sin(phase*(1+col%2)+col*.7))
            objects.append(dict(id=i, x=x, y=y))
    return objects


def colours(i):
    out = []
    for sat, value in ((.9, .38), (.85, .75), (.35, 1)):
        r,g,b = (round(v*15) for v in colorsys.hsv_to_rgb(i/32, sat, value))
        out.append(r | g<<4 | b<<8)
    return out


def schedule(jobs, spacing=SPACING, capacity=WORDS):
    """EDF is optimal for equal-size word jobs with interval eligibility.

    Actual service opportunities are the even visible scanlines. The four
    writes form one short interrupt. Group transitions may be split across
    interrupts; no consumer can use the channel inside its guarded dead gap.
    """
    pending = sorted(enumerate(jobs), key=lambda p:p[1]['release'])
    cursor = 0
    ready = []
    events = []
    for line in range(0, 152, spacing):
        while cursor < len(pending) and pending[cursor][1]['release'] <= line:
            n,j = pending[cursor]
            heapq.heappush(ready, (j['deadline'], n, j))
            cursor += 1
        if ready and ready[0][0] < line:
            return None
        writes=[]
        for _ in range(capacity):
            if not ready: break
            deadline,n,j = heapq.heappop(ready)
            writes.append(j)
        if writes: events.append(dict(line=line, writes=writes))
    return events if cursor == len(pending) and not ready else None


def allocate(objects, channels, grouped=False, guard=None):
    guard=GUARD if guard is None else guard
    ordered = sorted(objects, key=lambda o:(o['y'], o['id']))
    initial=[]
    jobs=[]
    assignments=[]
    last={}
    for n,obj in enumerate(ordered):
        c=n%channels
        assignments.append(dict(**obj, channel=c))
        values=[(0x8202+c*8+j*2,v) for j,v in enumerate(colours(obj['id']))]
        values += [(0x8802+(c*4+j)*4, (obj['x']+(j%2)*8) | (obj['y']+(j//2)*8)<<8)
                   for j in range(4)]
        if n<channels:
            initial.extend(values)
        else:
            old=last[c]
            release=old['y']+16+guard
            deadline=obj['y']-guard-1
            if release>deadline:return None
            if grouped:
                jobs.append(dict(release=release,deadline=deadline,object=obj['id'],previous=old['id'],channel=c,
                                 palette=colours(obj['id']),xy=obj['x'] | obj['y']<<8))
            else:
                jobs.extend(dict(addr=addr, value=value, release=release,
                                 deadline=deadline, object=obj['id'], previous=old['id'], channel=c)
                            for addr,value in values)
        last[c]=obj
    events=schedule(jobs,capacity=1 if grouped else WORDS)
    return dict(initial=initial, jobs=jobs, events=events, assignments=assignments) if events is not None else None


def emit(name, values, kind='unsigned short'):
    return [f'const {kind} __far {name}[] = {{'] + [','.join(map(str,values[i:i+12]))+',' for i in range(0,len(values),12)] + ['};']


def main():
    minimum=[]
    for f in range(FRAMES):
        found=next((k for k in range(1,17) if allocate(scene(f),k) is not None), None)
        assert found is not None, f
        minimum.append(found)
    channels=max(minimum)
    assert channels==8, 'ASM channel count must be regenerated for this allocation'
    plans=[allocate(scene(f),channels) for f in range(FRAMES)]
    grouped=[allocate(scene(f),channels,True,GROUP_GUARD) for f in range(FRAMES)]
    assert all(grouped)
    source=HERE.parents[2]/'common/art/snowflake.c'
    tiles=a.literal_array(source.read_text(encoding='utf-8-sig'),'spr_flocon_tuiles')[:32]
    assert len(tiles)==32
    palette=[colours(i) for i in range(32)]
    # All triplets are genuinely tricolour on the original asset. Distinct full
    # triplets require distinct static palettes, regardless of index ordering.
    assert len({tuple(sorted(p)) for p in palette})==32
    assert all(len(set(p))==3 for p in palette)
    used={((w>>(2*x))&3) for w in tiles for x in range(8)}
    assert used=={0,1,2,3}
    records=[]; starts=[]; initial=[]; counts=[]; first=[]
    for p in plans:
        initial += [v for addr,v in p['initial']]
        starts.append(len(records)//9)
        counts.append(len(p['events']))
        first.append(p['events'][0]['line']+2)
        for i,event in enumerate(p['events']):
            delay=p['events'][i+1]['line']-event['line'] if i+1<len(p['events']) else 0
            writes=[(j['addr'],j['value']) for j in event['writes']]
            writes += [(0x551E,0)]*(WORDS-len(writes))
            records += [delay]+[x for pair in writes for x in pair]
    header=[f'#define CHANNELS {channels}u',f'#define PHASES {FRAMES}u',f'#define MAX_EVENTS {max(counts)}u']
    header+=emit('TILES',tiles)+emit('INITIAL',initial)+emit('EVENTS',records)
    header+=emit('EVENT_START',starts)+emit('EVENT_COUNT',counts)+emit('FIRST_DELAY',first)
    records=[]; starts=[]; group_counts=[]; first=[]
    for p in grouped:
        starts.append(len(records)//7);group_counts.append(len(p['events']));first.append(p['events'][0]['line']+2)
        for i,event in enumerate(p['events']):
            j=event['writes'][0];c=j['channel']
            delay=p['events'][i+1]['line']-event['line'] if i+1<len(p['events']) else 0
            records += [delay,0x8202+c*8,0x8802+c*16]+j['palette']+[j['xy']]
    header+=emit('GROUP_EVENTS',records)+emit('GROUP_START',starts)+emit('GROUP_COUNT',group_counts)+emit('GROUP_FIRST',first)
    (HERE/'src/data.h').write_text('\n'.join(header)+'\n')
    live=[max(sum(o['y']-GUARD<=y<=o['y']+15+GUARD for o in scene(f)) for y in range(152)) for f in range(FRAMES)]
    report=dict(channels=channels, physical_oam=channels*4, physical_palettes=channels,
                logical_oam=128, logical_actors=32, logical_palettes=32,
                minimum_cyclic_channels_by_phase=minimum, guarded_live_lower_bound_by_phase=live,
                guard_lines=GUARD, group_guard_lines=GROUP_GUARD, service_spacing=SPACING, words_per_service=WORDS,
                event_counts=counts, source=source.name, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                tiles=tiles, palettes=palette, plans=plans,grouped_plans=grouped,
                qualification='Minimum found only within cyclic allocation and this fixed service grid; not a global joint optimum.')
    (HERE/'build/plans.json').write_text(json.dumps(report,indent=2))
    print('Actors: 32, placements: 128, channels:',channels,'; grouped events:',len(grouped[0]['events']))
    print('Guarded live demand:',min(live),'..',max(live),'; generic events:',min(counts),'..',max(counts))


if __name__=='__main__':main()
