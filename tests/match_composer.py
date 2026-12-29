"""Study paired vocal notes against jianpu-db, using distinct transposition-invariant windows."""
from composer_research import *
from collections import defaultdict
def motifs(ns,size=8):
    out=set()
    d=bytes((b-a)%12 for a,b in zip(ns,ns[1:]))
    for i in range(len(d)-size+1):
        view=d[i:i+size]
        if view.count(0)<size-3:out.add(view)
    return out
def build():
    pairs=records()
    inc=defaultdict(list)
    for i,bpm,ns,ds,rs,ls in pairs:
        for item in motifs([p for t in ns for p in t]):inc[item].append(i)
    print('motifs',len(inc))
    raw=(assets/'jianpu-index.js').read_text('utf8')
    meta=json.loads(raw.split('window.Wind.jpIndex=')[1].strip().rstrip(';'))
    py,rows=json.loads(gzip.decompress(base64.b64decode(meta['data'])))
    z=zipfile.ZipFile(tmp/'jp-source.zip');cache={};matches=defaultdict(list)
    pattern=re.compile(r"^[cqsdh]?([#b,']*)([1-7])([#b,']*)[cqsdh]?\.{0,2}$")
    def pc(t):
        if t not in cache:
            m=pattern.fullmatch(t)
            cache[t]=None if not m else ([0,2,4,5,7,9,11][int(m[2])-1]+t.count('#')-t.count('b'))%12
        return cache[t]
    for name,by,fn,count,grade,*others in rows:
        if count<50:continue
        text=z.read('jianpu-db-master/scores/'+(fn or name)+'.txt').decode('utf8').split('%--',1)[1].split('%END')[0]
        notes=[p for t in text.split() if (p:=pc(t))!=None]
        forms=motifs(notes)
        if not forms:continue
        hits=Counter(i for key in forms for i in inc.get(key,()))
        for i,c in hits.most_common(2):
            if c>=5 and (c>len(forms)*.05 or c>=16):
                matches[i].append((c,name,by,fn or name,len(forms),len(notes),grade))
    best={}
    for i,values in matches.items():
        best[i]=sorted(values,reverse=True)[:5]
    print('hits',len(best),'strong',sum(v[0][0]>15 for v in best.values()))
    (tmp/'composer-matches.json').write_text(dump(best),'utf8')
if __name__=='__main__':build()
