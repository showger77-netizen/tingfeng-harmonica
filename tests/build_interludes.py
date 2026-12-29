"""Keep the written POP909 bridge in melody rests and the MIDI chord chart.
Use the same downbeat, quantized lead start and transposition as build_pop.py.
The chord annotations are in seconds, so interpolate on the *variable* MIDI beat grid.
"""
from pathlib import Path
import base64, json, zipfile, io, sys
from statistics import median
from collections import defaultdict,Counter
from bisect import bisect_right
sys.stdout.reconfigure(encoding='utf-8')
root=Path(__file__).resolve().parents[1]
tmp=root/'tests/results'
sys.path.insert(0,str(tmp/'musicdeps'))
import mido

def events(track,ppqn):
    t=0; active=defaultdict(list); result=[]
    for msg in track:
        t+=msg.time
        if msg.type=='note_on' and msg.velocity:
            if track.name.strip().upper()=='MELODY':
                active[msg.note].clear()  # Same retrigger policy as build_pop.py.
            active[msg.note].append((t,msg.velocity))
        elif msg.type in ('note_on','note_off') and active[msg.note]:
            start,v=active[msg.note].pop(0)
            if t>start: result.append((start/ppqn,t/ppqn,msg.note,v))
    return sorted(result)

def encode(rows):
    payload=bytearray()
    def variable(x):
        while x>=128:
            payload.append((x&127)|128)
            x>>=7
        payload.append(x)
    prev=0
    for a,b,n,v in rows:
        variable(a-prev);variable(b-a);payload.extend((n,v));prev=a
    return base64.b64encode(payload).decode('ascii')

types={'maj':[0,4,7],'min':[0,3,7],'maj7':[0,4,7,11],'min7':[0,3,7,10],'7':[0,4,7,10],
       'sus2':[0,2,7],'sus4':[0,5,7],'sus4(b7)':[0,5,7,10],'maj6':[0,4,7,9],'min6':[0,3,7,9],
       'dim':[0,3,6],'hdim7':[0,3,6,10],'dim7':[0,3,6,9],'aug':[0,4,8],'minmaj7':[0,3,7,11]}
def chord(label,move):
    if label=='N':return
    head,suffix=label.split(':')
    tone=([0,2,4,5,7,9,11]['CDEFGAB'.index(head[0])]+head.count('#')-head.count('b')+move)%12
    quality,_,inv=suffix.partition('/')
    bass=([0,2,4,5,7,9,11][int(inv[-1])-1]+inv.count('#')-inv.count('b'))%12 if inv else 0
    return 12*tone+bass,list(types).index(quality)

def build(row,z):
    num=row[0];grid=row[10];move=(row[8]+6)%12-6
    d='POP909-Dataset-master/POP909/'+num+'/'
    midi=mido.MidiFile(file=io.BytesIO(z.read(d+num+'.mid')))
    tracks={t.name.strip().upper():t for t in midi.tracks}
    pulses=[list(map(float,l.split()))for l in z.read(d+'beat_midi.txt').decode().splitlines() if l.strip()]
    us=next((m.tempo for t in midi.tracks for m in t if m.type=='set_tempo'),500000)
    first=pulses[0][0]/(us/1e6);origin=first+next((i for i,p in enumerate(pulses)if len(p)>2 and p[2]>.5),0)
    lead=events(tracks['MELODY'],midi.ticks_per_beat)
    seq=[];velocity=[]
    for a,b,n,v in lead:
        x=round((a-origin)*grid)
        y=max(x+1,round((b-origin)*grid))
        if seq and seq[-1][0]==x:
            if n>seq[-1][2]:
                seq[-1]=(x,y,n);velocity[-1]=v
        else:
            seq.append((x,y,n));velocity.append(v)
    zero=origin+seq[0][0]/grid
    total=round((seq[-1][1]-seq[0][0])*24/grid)
    gaps=[((y-seq[0][0])*24//grid,(x-seq[0][0])*24//grid) for (_,y,_),(x,_,_) in zip(seq,seq[1:]) if x-y>=grid*1.5]
    bridge=events(tracks.get('BRIDGE',[]),midi.ticks_per_beat)
    center=median([v for a,b,n,v in bridge] or [77]);notes=[];seen=set()
    for a,b,n,v in bridge:
        start,end=round((a-zero)*24),round((b-zero)*24)
        for lo,hi in gaps:
            x=max(start,lo);y=min(end,hi)
            if y-x<2 or x-start>4:continue
            pitch=n+move
            while pitch>88:pitch-=12
            while pitch<33:pitch+=12
            if (x,pitch) in seen:continue
            seen.add((x,pitch))
            notes.append((x,min(x+144,y),pitch,max(24,min(96,round(65*(v/center)**.76)))))
    ts=[p[0] for p in pulses]
    def unit(seconds):
        j=max(0,min(len(ts)-2,bisect_right(ts,seconds)-1))
        pos=j+(seconds-ts[j])/(ts[j+1]-ts[j])
        return max(0,min(total,round(24*(pos+first-zero))))
    harmony=[]
    for line in z.read(d+'chord_midi.txt').decode().splitlines():
        if not line.strip(): continue
        a,b,label=line.split()
        start,end=unit(float(a)),unit(float(b));voicing=chord(label,move)
        if end-start<2 or not voicing:continue
        if harmony and harmony[-1][1]==start and harmony[-1][2:]==voicing:
            harmony[-1]=(harmony[-1][0],end,*voicing)
        else:harmony.append((start,end,*voicing))
    stats['bridgeEvents']+=len(notes);stats['chords']+=len(harmony);stats['withBridge']+=bool(notes);stats['withChords']+=bool(harmony)
    assert len(velocity)==row[12],(num,len(velocity),row[12])
    if len(set(velocity))<=1:velocity=[]
    stats['dynamicSongs']+=bool(velocity);stats['dynamicAttacks']+=len(velocity)
    return [encode(harmony),encode(sorted(notes)),base64.b64encode(bytes(velocity)).decode('ascii')]

rows=[json.loads(l[:-1])for l in (root/'assets/pop.js').read_text('utf8').splitlines() if l.startswith('[')]
stats=Counter()
with zipfile.ZipFile(tmp/'pop-source.zip')as z:
    out={'pop-'+s[0]:build(s,z) for s in rows}
jay=json.loads((root/'assets/jay.js').read_text('utf8').split('window.Wind.jaySongs=')[1].strip(';\n'))
for tag in ('piano','musicbox'):
    with zipfile.ZipFile(tmp/(tag+'-source.zip'))as z:
        for path in z.namelist():
            if not path.endswith('.mid'):continue
            song=next((s for s in jay if s['name']in path),None)
            if not song:continue
            midi=mido.MidiFile(file=io.BytesIO(z.read(path)))
            ratio=1 if tag=='piano' else 2 if song['name']=='反方向的钟' else 4
            ppq=midi.ticks_per_beat*ratio;tick=0;attacks={}
            for msg in midi.tracks[1]:
                tick+=msg.time
                if msg.type=='note_on'and msg.velocity:
                    x=round(tick*24/ppq)
                    if x not in attacks or msg.note>attacks[x][0]:
                        attacks[x]=(msg.note,msg.velocity)
            levels=[attacks[t][1] for t in sorted(attacks)]
            if song['name']=='稻香':levels=levels[7:]
            if len(set(levels))>1:
                out[song['id']]=['','',base64.b64encode(bytes(levels)).decode('ascii')]
                stats['jayDynamic']+=1
dest=root/'assets/interludes.js'
dest.write_text('/* POP909 MIDI harmonies, bridge phrases and lead velocities. See SOURCES.md. */\nwindow.Wind.chordTypes='+json.dumps(list(types.values()),separators=(',',':'))+';\nwindow.Wind.interludes='+json.dumps(out,separators=(',',':'))+';\n',encoding='utf8')
print(stats,'songs',len(out),'bytes',dest.stat().st_size)
