"""Align the piano parts with our exact melody timeline, in units of 1/24 of a beat.
No external fetches. Data only, never executes files from the score archives.
"""
from pathlib import Path
import base64, json, zipfile, io, math, sys
from statistics import median
from collections import defaultdict, Counter
from itertools import groupby
sys.stdout.reconfigure(encoding='utf8')
root=Path(__file__).resolve().parents[1]
tmp=root/'tests/results'
sys.path.insert(0,str(tmp/'musicdeps'))
import mido
from pypinyin import lazy_pinyin
out={}; counts=[]; report=Counter()
def track_notes(tr,ppqn):
    t=0;started=defaultdict(list);rows=[]
    melody=tr.name.strip().upper()=='MELODY'
    for msg in tr:
        t+=msg.time
        if msg.type=='note_on' and msg.velocity:
            # Match the lead reduction and bridge alignment on an overlapping
            # same-pitch retrigger. Piano voices still release independently.
            if melody:started[msg.note].clear()
            started[msg.note].append((t,msg.velocity))
        elif msg.type in ('note_off','note_on') and started[msg.note]:
            begin,velocity=started[msg.note].pop(0)
            if t>begin:rows.append((begin/ppqn,t/ppqn,msg.note,velocity))
    return sorted(rows)
def pack(song,tr,ppqn,offset,finish,move):
    notes=track_notes(tr,ppqn)
    pcs=[(k,v) for k,v in Counter([n[2] for n in notes]).items() if v>=3]
    shift=move
    # Keep the piano in its native tessitura when the harmonica melody moves octaves.
    velocity=median([n[3] for n in notes] or [74])
    data=bytearray()
    last=0;seen=set();onsets=0
    def vl(x):
        while x>127:
            data.append((x&127)|128);x>>=7
        data.append(x)
    for a,b,m,v in notes:
        if b<=offset+.025 or a>=finish-.01:continue
        i=round(24*max(0,a-offset))
        j=round(24*(min(b,finish)-offset))
        if j<=i:continue
        m+=shift
        while m<25:m+=12
        while m>95:m-=12
        if (i,m)in seen:continue
        seen.add((i,m))
        if i>last:onsets+=1
        vl(i-last);vl(min(j-i,24*12))
        data.extend((m,max(18,min(117,round(76*(v/velocity)**.86)))))
        last=i
    if onsets<4:
        print('Insufficient backing',song);return
    counts.append(len(seen))
    out[song]=base64.b64encode(data).decode('ascii')
    if song in ['pop-516','pop-761','jay-daoxiang','jay-qinghuaci']:
        print(song,len(seen),'notes',round(offset,3),round(finish-offset,3),'beats','shift',move, 'first',sorted(seen)[:6])
pop=zipfile.ZipFile(tmp/'pop-source.zip')
rows=[json.loads(l[:-1])for l in (root/'assets/pop.js').read_text('utf8').splitlines() if l.startswith('[')]
for row in rows:
    num=row[0];grid=row[10]
    base='POP909-Dataset-master/POP909/'+num+'/'
    mid=mido.MidiFile(file=io.BytesIO(pop.read(base+num+'.mid')))
    t={x.name.strip().upper():x for x in mid.tracks}
    pulses=[list(map(float,l.split())) for l in pop.read(base+'beat_midi.txt').decode().splitlines() if l.strip()]
    beat0=next((i for i,line in enumerate(pulses)if len(line)>2 and line[2]>.5),0)
    tempo=next((msg.tempo for tr in mid.tracks for msg in tr if msg.type=='set_tempo'),500000)
    origin=pulses[0][0]/(tempo/1e6)+beat0
    lead=track_notes(t['MELODY'],mid.ticks_per_beat)
    start=round((lead[0][0]-origin)*grid)
    lastStart=round((lead[-1][0]-origin)*grid)
    final=max((n for n in lead if round((n[0]-origin)*grid)==lastStart),key=lambda n:n[2])
    end=max(lastStart+1,round((final[1]-origin)*grid))
    offset=origin+start/grid
    move=(row[8]+6)%12-6
    if 'PIANO' not in t:
        print('Missing piano',num);continue
    pack('pop-'+num,t['PIANO'],mid.ticks_per_beat,offset,origin+end/grid,move)
    report['pop']+=1
jay=json.loads((root/'assets/jay.js').read_text('utf8').split('window.Wind.jaySongs=')[1].strip(';\n'))
for tag in ['piano','musicbox']:
    z=zipfile.ZipFile(tmp/(tag+'-source.zip'))
    for path in z.namelist():
        if not path.endswith('.mid'):continue
        song=next((s for s in jay if s['name']in path),None)
        if not song:continue
        mid=mido.MidiFile(file=io.BytesIO(z.read(path)))
        ratio=1 if tag=='piano' else 2 if song['name']in ('兰亭序','反方向的钟')else 4
        ppqn=mid.ticks_per_beat*ratio
        lead=track_notes(mid.tracks[1],ppqn)
        first=lead[7 if song['name']=='稻香' else 0]
        offset=round(first[0]*24)/24
        end=round(max(n[1] for n in lead)*24)/24
        move=-3 if song['name']=='等你下课' and song['root']==72 else 0
        pack(song['id'],mid.tracks[2],ppqn,offset,end,move)
        report['jay']+=1
dest=root/'assets/backing.js'
dest.write_text('/* Encoded piano events aligned to the melody onsets. Sources in SOURCES.md. */\nwindow.Wind.pianoParts='+json.dumps(out,separators=(',',':'))+';\n',encoding='utf8')
print(report,'parts',len(out),'events',sum(counts),'range',min(counts),max(counts),'bytes',dest.stat().st_size)
