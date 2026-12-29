from pathlib import Path
from collections import Counter
import json,sys,zipfile,io,math
sys.stdout.reconfigure(encoding="utf8")
ROOT=Path(__file__).resolve().parents[1]
tmp=ROOT/'tests/results'
sys.path.insert(0,str(tmp/'musicdeps'))
import mido
from pypinyin import lazy_pinyin
def midi_inputs():
    for tag in ['musicbox','piano']:
        z=zipfile.ZipFile(tmp/(tag+'-source.zip'))
        for path in z.namelist():
            if path.endswith('.mid'):
                yield tag,path.split('/')[-1][:-4],mido.MidiFile(file=io.BytesIO(z.read(path)))

# name, scale reference, playback bpm, music-box duration stretch, transpose, artwork
# Only use titles not already covered by a POP909 melody.
titles=[
    ('稻香',72,72,4,0,'sun'),('青花瓷',72,96,1,0,'lake'),('兰亭序',65,75,2,0,'flower'),
    ('等你下课',72,64,4,-3,'road'),('枫',72,60,4,0,'road'),('暗号',72,60,4,0,'moon'),
    ('反方向的钟',72,88,2,0,'moon'),('距离（我不配）',72,60,4,0,'sky'),
    ('给我一首歌的时间',73,118,1,0,'sun'),('夜的第七章',65,108,1,0,'moon')
]
def degree(midi,root):
    if midi is None:return '0'
    o,k=divmod(midi-root,12)
    return ('1','#1','2','#2','3','4','#4','5','#5','6','#6','7')[k]+("'"*o if o>0 else ','*(-o))
# A 24-point beat retains both 32nd-note and triplet values.
grid=24
barsize=grid*4
def encode(events,start,root):
    lengths={96:':4',72:':3',48:':2',36:'.',32:':4/3',24:'',18:'/.',16:':2/3',12:'/',9:'//.',8:':1/3',6:'//',4:':1/6',3:'///',2:':1/12',1:':1/24'}
    pos=start%barsize
    out=[]
    for midi,dur in events:
        while dur>0:
            part=min(dur,barsize-pos)
            if part not in lengths:
                if pos%grid:part=min(part,grid-pos%grid)
                part=max(n for n in lengths if n<=part)
            dur-=part
            out.append(degree(midi,root)+lengths[part]+('~' if midi is not None and dur else ''))
            pos+=part
            if pos==barsize:out.append('|');pos=0
    return ' '.join(out)
def extract(typ,title,mid):
    row=next((x for x in titles if x[0] in title),None)
    if not row:return
    name,root,bpm,ratio,shift,art=row
    track=mid.tracks[1]
    active={};notes={};t=0
    unit=lambda t:round(t*grid/(mid.ticks_per_beat*ratio))
    for e in track:
        t+=e.time
        if e.type=='note_on'and e.velocity>0:
            active[e.note]=t
        elif e.type in ('note_on','note_off')and e.note in active:
            start=unit(active.pop(e.note));end=unit(t)
            key=e.note+shift
            if start not in notes or notes[start][0]<key:notes[start]=(key,max(end,start+1))
    assert not active
    seq=sorted((s,m,e)for s,(m,e) in notes.items())
    if name=='稻香':
        assert all(n[1]==67 for n in seq[:8])
        seq=seq[7:] # omit the static three and a half bars accompanying the intro
    octave=0;events=[]
    for i,(start,m,end) in enumerate(seq):
        if m<60:octave+=1;m+=12
        elif m>97:octave+=1;m-=12
        assert 60<=m<=97
        nextstart=seq[i+1][0] if i+1<len(seq) else end
        end=min(nextstart,end)
        events.append((m,end-start))
        if end<nextstart:events.append((None,nextstart-end))
    src=encode(events,seq[0][0],root)
    py=lazy_pinyin(name.replace('（','').replace('）',''))
    aliases=''.join(py)+' '+''.join(c[0]for c in py)+' zhoujielun zjl jaychou'
    source='据 wfz2006 的'+('八音盒改编谱取旋律轨，时值按原编配缩回 1/'+str(ratio) if typ=='musicbox' else '钢琴谱取右手声部，同一时刻的和弦保留最高音')+'。固定练习速度，供个人学习。'
    if name=='稻香':source+='略去前奏中重复的 7 个长音。'
    if shift:source+='整体降低 3 个半音，便于吹奏。'
    if octave:source+='为适应音域调整了 '+str(octave)+' 个音的八度。'
    item=dict(id='jay-'+''.join(py),name=name,category='流行',author='周杰伦',aliases=aliases,src=src,meter='4/4',root=root,bpm=bpm,
              art=art,pickup=bool(seq[0][0]%barsize),source=source,edition='改编转写')
    print(name,'notes',len(seq),'bars',src.count('|'),'slide',sum(m is not None and m%12 in (1,3,6,8,10)for m,dur in events),'fixed',octave,'start',src[:54])
    return item
rows=[v for entry in midi_inputs() if (v:=extract(*entry))]
assert len(rows)==len(titles)
rows.sort(key=lambda t:[row[0]for row in titles].index(t['name']))
(ROOT/'assets/jay.js').write_text('/* Solo reductions for personal practice. Source credits in SOURCES.md. */\nwindow.Wind.jaySongs='+json.dumps(rows,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf-8')
