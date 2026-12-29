"""Build offline practice leads from the POP909 MELODY tracks. Does not fetch or execute external code."""
import sys, pathlib, zipfile, io, json, math
from collections import Counter, defaultdict
import openpyxl, numpy as np
from statistics import median
from itertools import groupby

sys.stdout.reconfigure(encoding='utf-8')
ROOT=pathlib.Path(__file__).resolve().parents[1]
out=ROOT/'tests'/'results'
sys.path.insert(0,str(out/'musicdeps'))
import mido
from pypinyin import lazy_pinyin
z=zipfile.ZipFile(out/'pop-source.zip')
base="POP909-Dataset-master/POP909/"
rows=list(openpyxl.load_workbook(io.BytesIO(z.read(base+'index.xlsx')),read_only=True).active.values)[1:]
def read(num,f):
    return z.read(base+num+'/'+f)
def py(s):
    words=lazy_pinyin(s)
    return ''.join(words)+' '+''.join(w[0] for w in words if w)
def get_key(num, pitches):
    # Relative major reference for numbered notation. The recording's dominant key
    # is used as a hint; the melody is used when the accompaniment changes key.
    keys=Counter()
    for line in read(num,'key_audio.txt').decode().splitlines():
        info=line.split()
        if len(info)<3:continue
        key=info[2].split(':')
        if key[0][0] not in 'CDEFGAB':continue
        count=[0,2,4,5,7,9,11]['CDEFGAB'.index(key[0][0])]
        count+=key[0].count('#')-key[0].count('b')
        if len(key)>1 and key[1].startswith('min'):count+=3
        keys[count%12]+=float(info[1])-float(info[0])
    default=keys.most_common(1)[0][0] if keys else 0
    counts=Counter(m%12 for m in pitches)
    def penalty(k):
        return sum(counts[(k+x)%12] for x in (1,3,6,8,10))-.06*len(pitches)*(k==default)
    key=min(range(12),key=penalty)
    options=[(60+key+12*i)for i in (0,1)]
    return min(options,key=lambda r:abs(r+4-median(pitches)))
def degree(midi,root):
    if midi is None:return '0'
    o,k=divmod(midi-root,12)
    return ('1','#1','2','#2','3','4','#4','5','#5','6','#6','7')[k]+("'"*o if o>0 else ','*(-o))
# 16th grid. Unspellable durations are tied across beats.
marks={1:'//',2:'/',3:'/.',4:'',6:'.',8:':2',12:':3',16:':4'}
def split_ev(events,root,length,tick0,grid):
    lengths=marks if grid==4 else {1:':1/6',2:':1/3',3:'/',4:':2/3',6:'',9:'.',12:':2',18:':3',24:':4'}
    pos=tick0%length
    src=[]
    for m,duration in events:
        while duration:
            part=min(duration,length-pos)
            if part not in lengths:
                if pos%grid:part=min(part,grid-pos%grid)
                part=max(n for n in lengths if n<=part)
            duration-=part
            n=degree(m,root)+lengths[part]
            if m is not None and duration:n+='~'
            src.append(n)
            pos+=part
            if pos==length:src.append('|');pos=0
    return ' '.join(src)
def make(row):
    num,name,artist,_,beat,sub=row
    num=str(num).zfill(3)
    m=mido.MidiFile(file=io.BytesIO(read(num,num+'.mid')))
    lead=next((t for t in m.tracks if t.name.upper().strip()=='MELODY'),None)
    if not lead:raise ValueError('missing MELODY')
    tick=0;started={};times=[]
    for msg in lead:
        tick+=msg.time
        if msg.type=='note_on' and msg.velocity:
            started[msg.note]=tick
        elif msg.type in ('note_off','note_on') and msg.note in started:
            begin=started.pop(msg.note)
            if tick>begin:times.append((begin/m.ticks_per_beat,tick/m.ticks_per_beat,msg.note))
    times.sort()
    if len(times)<24:raise ValueError('too few events')
    speeds=[e.tempo for t in m.tracks for e in t if e.type=='set_tempo']
    us=speeds[0] if speeds else 500000
    bpm=max(30,min(240,round(6e7/median(speeds or [us]))))
    # Align to downbeat of the arranger's MIDI grid, not the unrelated audio lead-in.
    pulses=[list(map(float,l.split())) for l in read(num,'beat_midi.txt').decode().splitlines() if l.strip()]
    db=[i for i,line in enumerate(pulses) if len(line)>2 and line[2]>.5]
    bar=3 if str(beat)=='3' else 4
    if len(db)>2:
        k=Counter(b-a for a,b in zip(db,db[1:])).most_common(1)[0][0]
        if k in (3,4):bar=k
    origin=pulses[0][0]/(us/1e6)+(db[0] if db else 0)
    # Choose a triplet grid only for recordings showing a strong triplet pulse.
    intervals=np.diff([t[0] for t in times])
    triples=sum(abs(x-1/3)<.03 or abs(x-2/3)<.03 for x in intervals)
    grid=6 if triples > len(intervals)*.115 else 4
    melody=[]
    for x,y,midi in times:
        start=round((x-origin)*grid);end=max(start+1,round((y-origin)*grid))
        note=(start,end,midi)
        if melody and melody[-1][0]==start:
            if midi>melody[-1][2]:melody[-1]=note
        else:melody.append(note)
    def cost(shift):
        lo,hi=min(m[2] for m in melody)+shift,max(m[2] for m in melody)+shift
        errs=max(0,60-lo)+max(0,hi-97)
        return errs*100+(0 if shift%12==0 else 16)+abs(shift)*.04+abs((lo+hi)/2-73)*.38
    shift=min(range(-48,49),key=cost)
    pitches=[m[2]+shift for m in melody]
    if min(pitches)<60 or max(pitches)>97:raise ValueError(('range',min(pitches),max(pitches)))
    root=(get_key(num,[m[2] for m in melody])+shift-60)%12+60
    if abs(root+16-median(pitches))<abs(root+4-median(pitches)):root+=12
    events=[]
    for i,(start,end,note) in enumerate(melody):
        n=melody[i+1][0] if i+1<len(melody) else end
        end=n if n-end<=grid/4 else end
        events.append((note+shift,end-start))
        if n>end:events.append((None,n-end))
    src=split_ev(events,root,bar*grid,melody[0][0],grid)
    if any(d<=0 for m,d in events) or len(src.split())>5600:raise ValueError('malformed grid')
    # Preserve version labels. Filter genuinely identical melody/timing sequences, not covers.
    name=str(name).strip()
    artist=str(artist or '未署名').strip()
    signature=tuple((None if m is None else m-pitches[0],d) for m,d in events)
    return [num,name,artist,root,bpm,str(bar)+'/4',src,py(name)+' '+py(artist),shift,int(melody[0][0]%(bar*grid)!=0),grid,sum(p%12 in [1,3,6,8,10] for p in pitches),len(pitches),sum(d<grid/2 for m,d in events if m is not None)],signature
outRows=[];seen={};issues=[];sizes=[]
for row in rows:
    try:
        v,sig=make(row)
        if sig in seen:
            issues.append([row[:2],'same as '+seen[sig]]);continue
        seen[sig]=v[0]
        outRows.append(v)
        sizes.append(len(v[6]))
    except Exception as e:
        issues.append([row[:2],str(e)])
path=ROOT/'assets'/'pop.js'
with path.open('w',encoding='utf8',newline='\n') as fp:
    fp.write('/* Local melody reductions: POP909, Music X Lab (2020), see POP909-LICENSE.txt and SOURCES.md */\nwindow.Wind.popRows=[\n')
    for v in outRows:fp.write(json.dumps(v,ensure_ascii=False,separators=(',',':'))+',\n')
    fp.write('];\n')
(ROOT/'assets'/'POP909-LICENSE.txt').write_bytes(z.read('POP909-Dataset-master/LICENSE'))
(out/'pop-check.json').write_text(json.dumps(issues,ensure_ascii=False),encoding='utf8')
print('Accepted:',len(outRows),'sizes:',min(sizes),median(sizes),max(sizes),'bytes',path.stat().st_size)
print('Issues:',issues[:26])
print('Meters:',Counter(x[5] for x in outRows),'shifts:',Counter(x[8] for x in outRows))
for x in outRows:
    if x[0] in ('516','035','761','279','526','791','412'):print(x[:6],x[6][:90],x[8:])
