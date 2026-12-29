"""Measure agreement of paired melody annotations and independently timed song lines.
Never emit lyric strings into the application or into the resulting QC files.
"""
from song_build import *
from composer_research import records,clean
from difflib import SequenceMatcher
from functools import lru_cache
han={a:b.split()[0] for l in (tmp/'cnchars.txt').read_text('utf8').splitlines() if l and not l.startswith('#') and '\t' in l for a,b in [l.split('\t')[:2]] if len(a)==1 and a!=b.split()[0]}
def norm(s): return clean(''.join(han.get(c,c) for c in s))
def synced(i):
    data=json.loads((tmp/f'sync-{i}.json').read_text('utf8'))
    for k,row in enumerate(data):
        if not row.get('syncedLyrics'):continue
        lines=[]
        for line in row['syncedLyrics'].splitlines():
            m=re.search(r'\[(\d+):([\d.]+)\]\s*(.*)',line)
            if m and norm(m[3]):lines.append((int(m[1])*60+float(m[2]),norm(m[3])))
        if lines:yield k,row,lines
def matching(record,lines):
    i,b,ns,ds,rs,ls=record
    notes=[];ind=[];text='';beat=0
    for pitches,note_len,gaps,words in zip(ns,ds,rs,ls):
        if len(words)!=len(pitches):return {}
        for pitch,d,r,word in zip(pitches,note_len,gaps,words):
            token=norm(word)
            text+=token;ind+=[len(notes)]*len(token)
            notes.append((beat/16,(beat+d)/16,pitch))
            beat+=d+r
    song=''.join(w for t,w in lines)
    align=SequenceMatcher(None,text,song,autojunk=False)
    pos={j+x:ind[i+x] for i,j,length in align.get_matching_blocks() for x in range(length)}
    cur=0;anchors=[]
    for t,w in lines:
        if cur in pos and sum(j in pos for j in range(cur,cur+len(w)))>=min(4,.68*len(w)):
            n=pos[cur]
            anchors.append((notes[n][0],t,n))
        cur+=len(w)
    if len(anchors)<4:return {}
    return dict(score=align.ratio(),vocal=len(pos)/len(text),lines=len(pos)/len(song),anchors=anchors,notes=notes)
def inspect(recs,code,sync,idx=None):
    hits=[]
    for k,row,lines in synced(sync):
        if idx!=None and k!=idx:continue
        match=matching(recs[code],lines)
        if match:hits.append((match['score'],len(match['anchors']),k,row,match))
    if not hits: print(code,'no matches');return
    score,_,k,row,res=max(hits)
    v=np.asarray(res['anchors'])
    bp=np.diff(v[:,0])/np.maximum(.01,np.diff(v[:,1]))*60
    bpm=np.median(bp)
    errs=v[:,1]-v[:,0]*60/bpm
    big=np.where(abs(np.diff(errs))>1.45)[0]
    print(code,sync,k,row['trackName'][:12],round(score,2),len(v),recs[code][1],np.round(np.quantile(bp,[.25,.5,.75]),1), 'lyrics',round(v[0,1],1),round(v[-1,1],1),'drift',round(errs[-1]-errs[0],1),'end',round(res['notes'][-1][1]-v[-1,0],1),'jumps',[(int(v[x,2]),round(float(errs[x+1]-errs[x]),1))for x in big][:6])
    return res
pairs=[(17010,22),(4937,23),(9111,24),(4529,25),(20339,26),(21031,27),(20926,28),(13897,28),(21094,32),(5765,29),(18168,31),(10679,37),(5012,30),(19565,33),(25143,34),(20947,35),(24021,10)]
if __name__=='__main__':
    recs={r[0]:r for r in records()}
    for c,s in pairs:inspect(recs,c,s)
