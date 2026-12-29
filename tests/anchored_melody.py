"""Tie MIDI melody annotations to timed syllables. Only numerical pitch/duration reaches output."""
from vocal_pairs import *
from vocal_lines import et,seconds
@lru_cache(maxsize=1)
def allrecords():return {r[0]:r for r in records()}
def ttml(k):
    lines=[]
    for i,line in enumerate(et.fromstring((tmp/f'{k}-vocal.ttml').read_bytes()).findall('.//{*}p')):
        words=[]
        for word in line:
            if not word.get('begin') or any(k.endswith('role') and v.startswith('x-') for k,v in word.attrib.items()):continue
            token=norm(word.text or '')
            a,b=seconds(word.get('begin')),seconds(word.get('end'))
            for n,ch in enumerate(token):words.append((ch,a+(b-a)*n/len(token),a+(b-a)*(n+1)/len(token),i))
        if words:lines.append(words)
    return lines
def index(record):
    i,b,ns,ds,rs,ls=record
    notes=[];ind=[];text='';beat=0
    for row,(pitches,note_len,gaps,words) in enumerate(zip(ns,ds,rs,ls)):
        assert len(words)==len(pitches)
        for pitch,d,r,word in zip(pitches,note_len,gaps,words):
            token=norm(word)
            text+=token;ind+=[len(notes)]*len(token)
            notes.append((beat/16,(beat+d)/16,pitch,row))
            beat+=d+r
    return text,ind,notes
def match_lines(code,remove=(),detail=False):
    it=allrecords()[code]
    a,ix,notes=index(it)
    lines=[line for line in ttml('sc'+str(code))if line[0][3] not in remove]
    b=''.join(x[0] for line in lines for x in line)
    seq=SequenceMatcher(None,a,b,autojunk=False)
    if detail: print(code,len(a),len(b),round(seq.ratio(),3))
    hits={j+q:i+q for i,j,l in seq.get_matching_blocks() for q in range(l)}
    off=0
    for line in lines:
        text=''.join(x[0] for x in line)
        num=line[0][3]
        ns=[ix[hits[j]] for j in range(off,off+len(line)) if j in hits]
        if detail:
            find=SequenceMatcher(None,a,text,autojunk=False).find_longest_match()
            print('%2d'%num,'%6.2f'%line[0][1],'%2d/%2d'%(len(ns),len(line)),(str(min(ns))+'-'+str(max(ns)))if ns else '--', 'other',ix[find.a],find.size,'pieces',[(ix[m.a],m.b,m.size)for m in SequenceMatcher(None,a,text,autojunk=False).get_matching_blocks()if m.size>=2])
        off+=len(line)
    return lines,notes,hits

# row numbers on the timed recording. Skip simultaneous English responses
# sung by a different voice. Restore only missing melodic lines whose position
# is independently established by the complete vocal timeline.
prepared={
    17010:('guyongzhe','孤勇者','陈奕迅','英雄联盟 双城之战 Arcane Lonely Warrior',130,4,{7:24,8:25}),
    21094:('fushishanxia','富士山下','陈奕迅','粤语 粤语歌',105,4,{20:4,21:5,22:6}),
    10679:('xiaoban','小半','陈粒','',110,6,{0:4,1:5,2:6}),
    5765:('wenbie','吻别','张学友','Jacky Cheung',122,4,{**{i:i-25 for i in range(33,39)},**{i:i-25 for i in range(43,48)}})
}
def clock_for(code,lines,rate):
    start=lines[0][0][1]
    if code==21094:
        # Four sections; the last refrain relaxes before the closing line.
        return [[x,lines[row][0][1]] for x,row in [(0,0),(64,8),(141,16),(205,24),(282,32),(334,38),(368,40)]]+[[384,lines[40][0][1]+16*60/105]]
    if code==5765:
        # Re-enter at the recorded second verse, not at a capped rest length.
        return [[0,start],[240,lines[25][0][1]],[406,lines[49][0][1]],[480,lines[49][0][1]+74*60/rate]]
    return [[0,start],[900,start+900*60/rate]]
def build_words(code):
    slug,title,artist,alias,bpm,grid,replace=prepared[code]
    lines,notes,hits=match_lines(code,(40,45) if code==17010 else ())
    words=sum(lines,[])
    a,ix,ns=index(allrecords()[code])
    starts={};lengths={};indices={};cur=0
    for line in lines:
        j=line[0][3];starts[j]=cur;lengths[j]=len(line)
        indices[j]=[ix[hits[k]] if k in hits else None for k in range(cur,cur+len(line))]
        cur+=len(line)
    for j,other in replace.items():
        assert len(indices[j])==len(indices[other]) and all(k==None for k in indices[j])
        indices[j]=indices[other].copy()
    # Here the second singer enters during a long note. Retain the moving
    # lead and its echo, not two simultaneous voices.
    if code==17010:
        indices[39]=[342,343,344,345,351,352,353,354]
    if code==10679:
        for j in [8,27]:
            i=indices[j].index(None)
            indices[j][i]=indices[j][i-1]+1
    if code==5765:
        for j in [17,42]:
            i=indices[j].index(None)
            indices[j][i]=indices[j][i-1]+1
    ids=sum(indices.values(),[])
    assert len(ids)==len(words) and None not in ids
    # Recover only short, supported melismas in the same annotated syllable.
    onsets=[];flags=[]
    for j,((ch,x,y,l),k) in enumerate(zip(words,ids)):
        y=min(y,words[j+1][1]) if j+1<len(words) else y
        p,q,m,row=notes[k]
        l2=ids[j+1] if j+1<len(ids) else k+1
        extra=l2-k-1
        if not (1<=extra<=2 and y-x>.20*(extra+1) and notes[l2-1][3]==row):extra=0
        if extra and (notes[k+extra][1]-p>6 or any(abs(notes[jj][2]-m)>6 for jj in range(k+1,k+extra+1))):extra=0
        group=notes[k:k+extra+1];extent=group[-1][1]-p
        ticks=[x]+[x+(a-p)*(y-x)/extent for a,b,_,_ in group[1:]]+[y]
        if extra and min(np.diff(ticks))<.105:group=group[:1];ticks=[x,y]
        for h,(_,_,pitch,_) in enumerate(group):onsets.append((ticks[h],ticks[h+1],pitch))
    kt=clock_for(code,lines,bpm);inv=[[t,x]for x,t in kt]
    # Preserve the original attacks while representing them on a readable grid.
    # If two syllables quantize together, move the written onset to a free slot.
    def convert(g):
        wanted=[bounds(inv,x)for x,y,m in onsets]
        pos=np.rint(np.array(wanted)*g).astype(int)
        for i in range(1,len(pos)):
            if pos[i]<=pos[i-1]:pos[i]=pos[i-1]+1
        if max(abs(pos/g-wanted))*60/bpm>.126:return
        out=[]
        for i,(x,y,m) in enumerate(onsets):
            end=bounds(inv,y)
            at=wanted[i]
            if round(at*g)!=pos[i]:at=pos[i]/g
            out.append((at,max(end,at+.05),m))
        return out
    notes=convert(grid)
    if notes is None:grid*=2;notes=convert(grid)
    assert notes
    return notes,kt,grid,len(words),len(lines),sum(lengths[j]for j in replace)
def word_editions(make):
    for code,(slug,title,artist,aliases,bpm,grid,replace) in prepared.items():
        ns,kt,g,count,lines,adapted=build_words(code)
        source=(f'SongComposer 配对旋律 #{code} · 依据 AMLL 的 {lines} 行演唱时间重排，'
                f'含 {len(replace)} 句按同曲对应旋律补配，省略和声与首尾器乐。')
        make(slug,title,artist,'华语',ns,kt,'section',source,'https://huggingface.co/datasets/Mar2Ding/songcompose_data',
             aliases=aliases,grid=g,timingid='sc'+str(code),edition='全曲改编')
