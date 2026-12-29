"""Use optional public TTML boundaries as evidence for sung syllable length, never as a source of pitches.
Only numeric times go into the website. Reject poor matches and mismatched versions and preserve melismas.
"""
from song_build import *
import xml.etree.ElementTree as et

def seconds(t):
    s=0
    for x in t.rstrip('s').split(':'):s=s*60+float(x)
    return s

def words(path):
    result=[]
    for line in et.fromstring(path.read_bytes()).findall('.//{*}p'):
        words=[]
        for word in line:
            if 'begin' not in word.attrib or 'end' not in word.attrib:continue
            if any(k.endswith('role') and v.startswith('x-') for k,v in word.attrib.items()):continue
            a=seconds(word.get('begin'));b=seconds(word.get('end'))
            if b>a and (not words or a>words[-1][0]+.03):words.append((a,b))
        if words:result.append(words)
    return result

def locate(id,on,verbose=False):
    path=tmp/f'{id}-vocal.ttml'
    if not path.exists():return {},{}
    lines=words(path)
    if not lines:return {},{}
    notes=np.asarray(on)
    def difference(query,offset):
        target=query+np.asarray(offset)[...,None]
        near=np.clip(np.searchsorted(notes,target),1,len(notes)-1)
        l=notes[near-1]-target;r=notes[near]-target
        return np.where(abs(l)<abs(r),l,r)
    first=np.array([w[0][0] for w in lines if len(w)>=3])
    stamps=np.array([x for w in lines for x,y in w])
    if len(first)<6 or len(stamps)<60:return {},{}
    # Distinct verses and the number of aligned word starts discriminate alternate recordings.
    windows=notes[:18,None]-first[None,:4]
    grid=np.unique(np.round((windows[:,:,None]+np.arange(-.21,.211,.02)).ravel(),2))
    def cost(x):
        return np.mean(np.exp(-(x/.107)**2),axis=-1)
    all_scores=[]
    for parts in np.array_split(grid,math.ceil(len(grid)/96)):
        all_scores.extend(.38*cost(difference(first,parts))+.62*cost(difference(stamps,parts)))
    offset=float(grid[int(np.argmax(all_scores))])
    for loop in range(2):
        residual=difference(stamps,offset)
        offset+=float(np.median(residual[abs(residual)<.126]))
    d0=difference(first,offset)
    coverage=np.mean(abs(d0)<.15);align=np.mean(abs(difference(stamps,offset))<.134)
    meta={'delta':round(offset,4),'lines':len(lines),'lineHit':round(float(coverage),3),
          'syllableHit':round(float(align),3),'score':round(float(max(all_scores)),3)}
    if coverage<.66 or align<.65 or max(all_scores)<.55:return {},meta
    matches={}
    for number,line in enumerate(lines):
        ons=np.array([w[0] for w in line])+offset
        idx=np.searchsorted(notes,ons)
        prev=np.clip(idx-1,0,len(on)-1)
        nxt=np.clip(idx,0,len(on)-1)
        idx=np.where(abs(notes[prev]-ons)<abs(notes[nxt]-ons),prev,nxt)
        errors=abs(notes[idx]-ons)
        if np.mean(errors<.14)<.60 or errors[0]>.178:continue
        for j,(x,y) in enumerate(line):
            k=int(idx[j])
            # Long final vowels can anticipate the downbeat. Require that
            # the entire row still maps one-to-one before widening tolerance.
            limit=.225 if len(line)>=5 and np.all(np.diff(idx)==1) else .16
            if errors[j]>limit or k in matches:continue
            if (j and k<=idx[j-1]) or (j+1<len(ons) and k>=idx[j+1]):continue
            stop=y+offset
            following=ons[j+1] if j<len(ons)-1 else None
            # Multiple pitched notes can share one vowel. Its recorded end is
            # evidence only for the last note in the group.
            last=int(np.searchsorted(notes,stop-.105,side='right')-1)
            if j+1<len(ons):last=min(last,int(idx[j+1])-1)
            last=max(k,last)
            if last-k>5 or notes[last]-notes[k]>3.8:last=k
            if stop<notes[k]+.048:continue
            if following is not None and following-stop<.14:stop=following
            for ix in range(k,last+1):
                if ix in matches:continue
                cut=stop if ix==last else notes[ix+1]
                if ix<len(notes)-1:cut=min(cut,notes[ix+1]+.12)
                matches[ix]=(float(ons[j]) if ix==k else None,float(cut),ix==last and j==len(line)-1,number)
    meta['notes']=len(matches)
    return matches,meta

def adapt(notes,clock,grid,id,root,bar,phase,source=None):
    """Shape the melody using supported vocal endpoints and actual note onsets.
    Two-byte offsets in 2ms units are applied to the solo only, preserving the
    beat map that drives the accompaniment, cursor, and metronome.
    """
    at=lambda u:bounds(clock,u/grid)
    loc=[[t,b] for b,t in clock]
    unit=lambda t:bounds(loc,t)*grid
    written=[at(t) for t,_,*_ in notes]
    on=source or written
    matches,meta=locate(id,written)
    off0=at(notes[0][0])
    # Original note positions can fall off a legible sixteenth/triplet grid.
    moved=[]
    for i,t in enumerate(written):
        match=matches.get(i)
        dt=on[i]-t
        if match and match[0]!=None:
            # Word times include consonants that precede the pitched vowel.
            # Keep most of the measured inflection within the current subdivision.
            dt=.76*(match[0]-t)+.24*dt
        prev=t-written[i-1] if i else 0
        following=written[i+1]-t if i<len(written)-1 else at(notes[-1][1])-t
        moved.append(t+np.clip(dt,-min(.115,.29*prev),min(.115,.29*following)) if i else t)
    new=[];edits=[];offsets=[];changes=Counter()
    for i,(start,end,m,*other) in enumerate(notes):
        old=end
        last=i+1==len(notes)
        nextU=notes[i+1][0] if not last else end
        stop=moved[i+1] if not last else at(end)
        gap=stop-at(end)
        seconds=at(end)-written[i]
        ioi=stop-moved[i]
        step=(nextU-start)/grid
        desired=at(end)
        match=matches.get(i)
        if match:
            _,cut,boundary,_=match
            if last:
                # A final sustained vowel can be longer than the piano key-down.
                desired=max(desired,min(cut,written[i]+6.5))
                nextU=max(nextU,math.ceil(unit(desired)))
            elif stop-cut<(.155 if not boundary else .095):
                desired=stop
            else:
                desired=min(stop,max(moved[i]+.085,cut))
            if desired<at(end)-.055 and (not boundary and (stop-desired)<.24):desired=stop
        elif not last and end==nextU:desired=stop
        elif not last and gap>0:
            # A real rest always remains in the written part after a long gap.
            # On short syllables, retain air where keyboard key-up was abrupt.
            if gap<=.205 and step<=1.05 and seconds>=.12:desired=stop
            elif gap>=.23 and seconds<.78 and step>=.99 and seconds<ioi*.54:
                add=min(.39,seconds*.76,(gap-.12)*.62)
                if step>=2 and seconds<.56:add=min(.52,seconds*1.21,(gap-.25)*.42)
                if add>.025:desired=at(end)+add
        if not last and stop-desired<.075:desired=stop
        end=max(start+1,min(nextU,round(unit(desired))))
        if not last and abs(desired-stop)<1e-5:end=nextU
        if last:end=max(end,old)
        residual=desired-at(end)
        if not last and end==nextU:residual=min(stop-at(end),residual)
        if last:residual=0
        if abs(residual)<.004:residual=0
        # Playback clamps endpoints against the following attack. Store the
        # original clock origin and never write an extra attack for a tied note.
        offsets.extend([max(-127,min(127,round(500*(moved[i]-written[i])))),
                        max(-127,min(127,round(500*residual)))])
        if new and start<=new[-1][0]:raise ValueError('overlapping starts')
        new.append((start,end,m))
        if end!=old:
            edits.append([i,start,old,end])
            changes['extended' if end>old else 'shortened']+=1
    data=base64.b64encode(bytes(x%256 for x in offsets)).decode('ascii') if any(offsets) else ''
    return new,data,dict(**meta,**changes,changed=len(edits),notesTotal=len(notes),edits=edits)
