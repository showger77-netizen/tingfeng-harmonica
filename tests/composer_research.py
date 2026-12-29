"""Reduce the Chinese paired part of SongComposer once for local matching.
The upstream file includes three speed and several pitch variants. Never use the
training augmentation as the original recording, and never publish sung text.
"""
from song_build import *
import gzip
from itertools import groupby
def paired():
    buf=b''
    for i in range(20):
        chunk=(tmp/f'composer-{i*33554432}.dat').read_bytes()
        assert len(chunk)==33554432
        buf+=chunk
        if i==0:buf=buf.split(b'"cn": [',1)[1]
        lines=buf.split(b'\n      },')
        buf=lines.pop()
        for line in lines:
            if b'"en": [' in line:
                yield json.loads(line.split(b'\n    ],',1)[0]);return
            yield json.loads(line+b"}")
def clean(s):
    return re.sub('[^a-z0-9一-鿿]','',s.lower())
def key(r):
    return clean(''.join(''.join(s)for s in r['lyrics']))
def records():
    return json.loads(gzip.decompress((tmp/'song-pairs.json.gz').read_bytes()))
def build():
    seen=set();picked=[];stats=Counter()
    for text,group in groupby(enumerate(paired()),lambda j:key(j[1])):
        items=list(group);stats[len(items)]+=1
        if len(text)<30 or text in seen:continue
        tempi=sorted(set(row['bpm'] for i,row in items))
        ix,r=next((i,e)for i,e in items if e['bpm']==tempi[len(tempi)//2])
        ns=r['notes'];ds=r['notes_duration'];rs=r['rest_duration'];ls=r['lyrics']
        if not len(ns)==len(ds)==len(rs)==len(ls) or any(len(n)!=len(a)or len(a)!=len(b)for n,a,b in zip(ns,ds,rs)):continue
        if not all(type(v)==int and 0<=v<=127 for t in ns for v in t):continue
        if sum(map(len,ns))<100:continue
        picked.append([ix,r['bpm'],ns,ds,rs,ls])
        seen.add(text)
    print(len(picked),stats.most_common(10))
    (tmp/'song-pairs.json.gz').write_bytes(gzip.compress(dump(picked).encode(),compresslevel=3))
if __name__=='__main__':build()
