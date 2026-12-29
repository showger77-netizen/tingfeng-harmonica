"""Engrave expressive 1/16-beat data on a simpler grid without losing attacks.

Only the 15 SongComposer reductions opt in. The clock, pitch sequence and
phrase rests come from the existing reduction. Select spelling globally,
then store the original vocal nuance in the player's solo offsets.
"""
import base64
from functools import lru_cache
from song_build import bounds,score

def engrave(notes, encoded, clock, grid, bar, phase):
    assert grid==16 and bar==4 and phase==0 and notes[0][0]==0
    raw=base64.b64decode(encoded) if encoded else bytes(len(notes)*2)
    delta=lambda j: ((raw[j]+128)%256-128)*.002
    @lru_cache(None)
    def at(x):return bounds(clock,x/grid)
    events=[]
    for i,(x,y,m) in enumerate(notes):
        events.append((x,at(x)+delta(2*i),m))
        if i+1<len(notes) and y<notes[i+1][0]:
            events.append((y,at(y)+delta(2*i+1),None))
    last=notes[-1][1]
    events.append((last,at(last),None))
    target=[e[1] for e in events]
    # Share the length of a very short attack with its two neighbours.
    # The first and final boundaries, and all genuine rests, stay distinct.
    for iteration in range(14):
        for j in range(len(events)-1):
            short=(.082 if events[j][2] is not None else .066)-(target[j+1]-target[j])
            if short<=0:continue
            left=0 if j==0 else min(short,short*.5 if j+2<len(events) else short)
            target[j]=max(events[j][1]-.036,target[j]-left)
            if j+2<len(events):target[j+1]=min(events[j+1][1]+.036,target[j+1]+short-left)
    @lru_cache(None)
    def spelling(pos,size):
        # Use exactly the score writer's tie splitting, including bar lines.
        parts=score([(pos,pos+size,60)],60,bar,grid)[1]
        return 1.15*(len(parts)-1)+sum(1.35 if k%2 else .32 if k%4 else 0 for k in parts)
    # One path per possible tick. Unusual subdivisions remain available
    # even in runs that are too dense for a regular sixteenth-note grid.
    paths=[{0:(0,None)}]
    for j,(x,t,m) in enumerate(events[1:],1):
        options={}
        for y in (range(max(1,x-5),min(last,x+5)+1) if j+1<len(events) else (last,)):
            d=at(y)-target[j]
            if abs(at(y)-t)>.088 and y!=x:continue
            base=(d/.065)**2 + (1.45 if y%2 else .38 if y%4 else .08 if y%8 else 0)
            for p,(total,_) in paths[-1].items():
                if p>=y:continue
                dt=at(y)-at(p)
                cost=total+base+spelling(p%64,y-p)
                # Make the solo residual recoverable even at the player's
                # safety clamp for rapidly repeated notes.
                missing=max(0,d-.29*dt,target[j-1]-at(p)-.29*dt)
                cost+=(missing/.022)**2+max(0,(.084-dt)/.022)**2
                if y not in options or cost<options[y][0]:options[y]=(cost,p)
        assert options
        paths.append(options)
    pos=[last]
    for path in paths[:0:-1]:
        pos.append(path[pos[-1]][1])
    pos.reverse()
    written=[];offsets=[]
    for j,(x,t,m) in enumerate(events[:-1]):
        if m is None:continue
        y,z=pos[j:j+2]
        prev=written[-1][0] if written else 0
        nxt=pos[j+1] if events[j+1][2] is not None else pos[min(j+2,len(pos)-1)]
        dt=max(-.29*(at(y)-at(prev)),min(target[j]-at(y),.29*(at(nxt)-at(y))))
        offsets.extend([round(dt*500),round((target[j+1]-at(z))*500)])
        written.append((y,z,m))
    assert max(map(abs,offsets))<=127
    assert [m for _,_,m in written]==[m for _,_,m in notes]
    assert written[-1][1]==last
    return written,base64.b64encode(bytes(n%256 for n in offsets)).decode()
