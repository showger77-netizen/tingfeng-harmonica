"""Derive a title / filename / artist index, without including score text or lyrics.
Usage: python tests/build_search.py  (see SOURCES.md for the pinned source zip)
"""
from pathlib import Path
from collections import Counter
import json, re, sys, hashlib, zipfile, gzip, base64, unicodedata
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parents[1]
tmp=ROOT/'tests/results'
sys.path.insert(0,str(tmp/'musicdeps'))
from pypinyin import lazy_pinyin
revision='927def61f3dcae7cbeb54e7ca7777205e4b76fc4'
z=zipfile.ZipFile(tmp/'jp-source.zip')
assert z.comment.decode()==revision, 'Check source revision'
data=[]
counts=Counter()
seen=set()
note=re.compile(r"^([cqs dh]?)([#b,']*)([0-7x])([#b,']*)([cqs dh]?)(\.{0,2})$".replace(' ',''))
meters=('2/4','3/4','4/4','5/4','6/4','7/4','8/4','9/4','2/8','3/8','4/8','5/8','6/8','7/8','9/8','12/8','2/2','3/2','4/2')
def clean(v):
    return re.sub(r'[\s\x00-\x1f]+',' ',v).strip()
def eligible(path):
    filename=path.rsplit('/',1)[1][:-4]
    if len(filename)>150 or re.search(r'[\\/\x00-\x1f]',filename):return 'filename'
    txt=z.read(path).decode('utf8')
    if '%--'not in txt:return 'format'
    header,body=txt.split('%--',1)
    fields=dict(re.findall(r'^(\w+)=(.*)$',header,re.M))
    status=fields.get('status','')
    if status not in ('ok','ocr'):return 'status'
    title=clean(fields.get('title',''))
    if not title or len(title)>80:return 'name'
    artist=clean(fields.get('artist','')[:78])
    if not artist:
        match=re.search('歌手/([^,/]+)',fields.get('tagroute',''))
        if match:artist=clean(match[1])
    alias=clean(fields.get('alias','')[:100])
    body=re.sub(r'(?m)^%.*$|^\w+=.*$','',body.split('%END')[0])
    tokens=body.split()
    if not tokens or len(tokens)>3300:return 'length'
    signature=(title,hashlib.sha256(' '.join(tokens).encode('utf8')).digest())
    if signature in seen:return 'duplicate'
    pitches=[]
    x=rest=bad=contradiction=0
    for t in tokens:
        if t in ('NextScore','|','~','-','KeepLength','(',')') or t in meters:continue
        a=note.fullmatch(t)
        if not a:return 'notation'
        mark=a[2]+a[4]
        if a[3]=='x':x+=1;continue
        if a[3]=='0':rest+=1;continue
        octaves=mark.count("'")-mark.count(',')
        if abs(octaves)>3:return 'octaves'
        contradiction+=int("'" in mark and "," in mark)
        pitch=60+12*octaves+[0,2,4,5,7,9,11][int(a[3])-1]+mark.count('#')-mark.count('b')
        if pitches and abs(pitch-pitches[-1])>=10:bad+=1
        pitches.append(pitch)
    n=len(pitches)
    if n<16 or len(set(pitches))<3 or n/(n+x+rest)<.52:return 'sparse'
    if x>max(3,n*.16):return 'unpitched'
    if bad/n>.52 or contradiction/n>.22 or max(pitches)-min(pitches)>46:return 'noisy'
    if max(pitches)-min(pitches)>37 or bad/n>.14 or contradiction/n>.05:grade=2
    else:grade=1 if status=='ocr' else 0
    hint=grade*100+round(100*(bad+contradiction+2*x)/n)
    seen.add(signature)
    data.append((title,artist,filename if filename!=title else '',n,grade,alias,hint))
    return 'accepted'
for path in z.namelist():
    if '/scores/' in path and path.endswith('.txt'):counts[eligible(path)]+=1
rows=sorted(data,key=lambda a:(a[0],a[6],-a[3],a[2]))
print(counts,'titles',len(set(a[0] for a in rows)),'groups',Counter(a[4] for a in rows))
print('examples', [a for a in rows if a[0] in ['起风了','稻香','青花瓷','孤勇者','后来','千千阙歌','小城夏天','如愿','雪之梦','海阔天空','红色高跟鞋','安静','至少还有你','龙猫','突然的自我','成都','一路生花','夜的钢琴曲','蓝色多瑙河']][:50])
def dump(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
raw=[]
for a in rows:
    entry=list(a[:5])
    if a[5]:entry.append(a[5])
    raw.append(entry)
chars=set(''.join(a[0]+a[1] for a in rows))
py={c:lazy_pinyin(c)[0] for c in sorted(chars) if '\u3400'<=c<='\u9fff'}
payload=dump([py,raw]).encode('utf8')
name=ROOT/'assets/jianpu-index.js'
name.write_text('/* Metadata only: jianpu-db titles, filenames and available artist credits. See SOURCES.md. */\nwindow.Wind.jpIndex='+dump({'revision':revision,'titles':len(set(a[0] for a in rows)),'entries':len(rows),'data':base64.b64encode(gzip.compress(payload,compresslevel=9,mtime=0)).decode()})+';\n',encoding='utf-8')
print(name.name,name.stat().st_size)
