"""Exercise local music import, persistence and exact MIDI round trips."""
from browser_lab import lab
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import sys

ABC=b"""X:1
T:Soft and strong
L:1/8
M:6/8
Q:3/8=60
K:C
!pp!C2 !accent!D2 !f!^F2-|F2 z !sfz!A z2 | Z2 | !mp!(3CDE !f!F2 !pp!G2 |
"""
XML=b"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0">
<work><work-title>Breathing</work-title></work>
<part-list><score-part id="P1"><part-name>Harmonica</part-name></score-part></part-list>
<part id="P1">
<measure number="1">
  <attributes><divisions>12</divisions><time><beats>6</beats><beat-type>8</beat-type></time></attributes>
  <direction><direction-type><metronome><beat-unit>quarter</beat-unit><beat-unit-dot/><per-minute>60</per-minute></metronome></direction-type></direction>
  <direction><direction-type><dynamics><pp/></dynamics></direction-type><voice>1</voice></direction>
  <direction><direction-type><dynamics><f/></dynamics></direction-type><offset>12</offset><voice>1</voice></direction>
  <note><pitch><step>C</step><octave>4</octave></pitch><duration>12</duration><voice>1</voice></note>
  <note><pitch><step>D</step><octave>4</octave></pitch><duration>12</duration><voice>1</voice><notations><articulations><accent/></articulations></notations></note>
  <note><pitch><step>F</step><alter>1</alter><octave>4</octave></pitch><duration>12</duration><tie type="start"/><voice>1</voice></note>
</measure>
<measure number="2">
  <note><pitch><step>F</step><alter>1</alter><octave>4</octave></pitch><duration>12</duration><tie type="stop"/><voice>1</voice></note>
  <note><rest/><duration>6</duration><voice>1</voice></note>
  <note dynamics="50"><pitch><step>A</step><octave>4</octave></pitch><duration>6</duration><voice>1</voice></note>
  <note><rest/><duration>12</duration><voice>1</voice></note>
  <backup><duration>36</duration></backup>
  <direction><voice>2</voice><sound dynamics="70"/></direction>
  <note><pitch><step>B</step><octave>4</octave></pitch><duration>12</duration><voice>2</voice><notations><articulations><strong-accent/></articulations></notations></note>
  <note><chord/><pitch><step>C</step><octave>5</octave></pitch><duration>12</duration><voice>2</voice></note>
  <note><pitch><step>D</step><octave>5</octave></pitch><duration>24</duration><voice>2</voice></note>
</measure>
</part></score-partwise>"""

def compressed():
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        z.writestr('META-INF/container.xml','<container><rootfiles><rootfile full-path="music/score.xml"/></rootfiles></container>')
        z.writestr('music/score.xml',XML)
    return out.getvalue()

def vlq(n):
    b=bytes([n&127])
    n>>=7
    while n:
        b=bytes([128|(n&127)])+b
        n>>=7
    return b

def foreign_midi():
    def track(b):return b'MTrk'+len(b).to_bytes(4,'big')+b
    # 480 ticks per quarter, tempo 120. Running status, one chord and an
    # independent drum hit. End with a written rest after the last note-off.
    tempo=track(bytes.fromhex('00 ff 51 03 07 a1 20 00 ff 58 04 04 02 18 08 00 ff 2f 00'))
    tune=bytearray()
    for delta,notes in [(0,[153,38,127]),(0,[144,60,29]),(0,[64,40]),(480,[60,0]),(0,[64,0]),
                        (60,[62,111]),(180,[62,0]),(0,[64,80]),(1440,[64,51]),(0,[64,0]),(480,[64,0]),
                        (480,[65,72]),(240,[65,0]),(480,[255,47,0])]:
        tune+=vlq(delta)+bytes(notes)
    return b'MThd'+bytes.fromhex('00 00 00 06 00 01 00 02 01 e0')+tempo+track(bytes(tune))

def external_reader(midi):
    """Count note-on/off ticks without using any embedded notation data."""
    assert midi[:4]==b'MThd' and midi[14:18]==b'MTrk'
    assert int.from_bytes(midi[18:22],'big')==len(midi)-22
    ppq=int.from_bytes(midi[12:14],'big')
    f=BytesIO(midi[22:])
    def variable():
        n=0
        while True:
            b=f.read(1)[0];n=n*128+(b&127)
            if b<128:return n
    t=0
    attacks=[]
    active=None
    while True:
        t+=variable(); status=f.read(1)[0]
        if status==255:
            kind=f.read(1)[0]
            f.read(variable())
            if kind==47:break
        elif status==192:f.read(1)
        elif status==144:
            note,vel=f.read(2)
            assert active is None and 0<vel<128
            active=(note,vel,t)
        else:
            assert status==128 and f.read(2)==bytes([active[0],0])
            attacks.append([active[0],active[1],round(active[2]/ppq,5),round((t-active[2])/ppq,5)])
            active=None
    assert active is None
    return attacks,round(t/ppq,5)

def acquire(p,name,b,index=0):
    p.click('#add');p.click('[data-tab="file"]')
    p.set_input_files('#file',{'name':name,'mimeType':'application/octet-stream','buffer':b})
    p.wait_for_function("src.value.length>0 || importStatus.classList.contains('bad')")
    assert p.input_value('#src'),p.inner_text('#importStatus')
    if index:p.select_option('#track',index=index)
    assert not p.inner_text('#err')
    p.click('#audition');p.wait_for_timeout(90);p.click('#audition')
    p.click('#save');p.wait_for_function("!importer.open&&Wind.app.song.user")
    def view():
        return p.evaluate("""()=>{
          const a=Wind.app,round=n=>+n.toFixed(5);
          return {
            shape:a.notes.map(n=>[n.m,round(n.len),n.bar,!!n.hold,n.tie]),
            notes:a.player.plan.sequence.filter(s=>s.n.m!==null&&!s.continued)
              .map(s=>[s.n.m,s.emphasis.raw,round(s.beat),round(s.dur)]),
            bpm:a.session.bpm,meter:a.song.meter,beats:round(a.player.plan.end),
            pickup:a.song.pickup,velocities:a.song.velocities
          };
        }""")
    first=view();p.reload();p.wait_for_function('Wind.ready')
    assert view()==first
    return first

def download(p):
    p.click('#output')
    with p.expect_download() as d:p.click('#downloadMidi')
    result=d.value.path().read_bytes()
    p.keyboard.press('Escape')
    return result

with lab() as p:
    for name,b,index,bpm,meter,total,vel in [
        ('example.musicxml',XML,0,90,'6/8',6,[44,117,96,45]),
        ('entry.mxl',compressed(),1,90,'6/8',6,[94,63]),
        ('strength.abc',ABC,0,90,'6/8',15,[44,65,96,127,66,66,66,96,44]),
        ('example.mid',foreign_midi(),0,120,'4/4',8,[40,111,80,51,72])
    ]:
        original=acquire(p,name,b,index)
        print(name,original['notes'],original['bpm'],original['beats'],flush=True)
        assert (original['bpm'],original['meter'],original['beats'])==(bpm,meter,total),original
        assert original['velocities']==vel and [n[1] for n in original['notes']]==vel
        if name.endswith('.abc'):
            assert [66,96,2,2] in original['notes']  # carried accidental
            assert sum(1 for m,d,bar,_,_ in original['shape'] if m is None and d==3 and bar)==2
        if name.endswith('.mxl'):assert original['notes'][0]==[72,94,3,1]
        if name.endswith('.mid'):assert original['notes']==[[64,40,0,1],[62,111,1.125,.375],[64,80,1.5,3],[64,51,4.5,1],[65,72,6.5,.5]]
        midi=download(p)
        assert external_reader(midi)==(original['notes'],original['beats'])
        assert acquire(p,'reopened.mid',midi)==original
    p.evaluate("""Wind.app.commit({name:'Pickup',root:60,bpm:69,meter:'4/4',
      src:'1/ 2/ | 3~ 3 4 5~ | 5:2 4 0 |',velocities:[41,66,109,58,102,44]})""")
    midi=download(p)
    pickup=acquire(p,'pickup.mid',midi)
    assert pickup['pickup'] and sum(n[3] for n in pickup['shape'])==2
    assert external_reader(midi)==(pickup['notes'],9)
    # If a third-party program modified note timing, or optional metadata was
    # damaged, it cannot replace any actual MIDI event during import.
    for broken in [midi.replace(b'n0.5',b'n1.5',1),midi.replace(b'n0.5',b'Xabc',1)]:
        assert broken!=midi
        plain=acquire(p,'changed.mid',broken)
        assert not plain['pickup'] and plain['notes']==pickup['notes'] and plain['beats']==9
    print('Original MIDI note times, velocities, rests and written ties survived browser save and reload.')
    if 'catalog' in sys.argv:
        report=p.evaluate("""()=>{
          const w=Wind,totals={songs:0,events:0,attacks:0,pickups:0,maxDurationError:0,maxTimeError:0};
          for(const song of w.library){
            const raw=w.parse(song.src,song.root,song.meter);
            const plan=w.sound.timeline(raw,{song,bpm:song.bpm,meter:song.meter,pickup:song.pickup,repeat:song.repeat});
            const notes=plan.sequence.map(s=>({...s.n,velocity:s.emphasis?.raw??Math.min(127,
              Math.round(82*10**(((s.emphasis?.db||0)+(s.phrase?.db||0))/20)))}));
            const midi=w.files.midiFile(notes,song.bpm,song.meter,plan.clock.points);
            const out=w.files.readMIDI(midi).tracks[0];
            const back=w.parse(out.text,out.root,out.meter);
            const attacks=notes.filter(n=>n.m!==null&&!n.hold);
            if(back.length!==notes.length||out.velocities.length!==attacks.length||
                out.velocities.some((v,i)=>v!==attacks[i].velocity))throw Error(song.id+' velocity mismatch');
            if(back.some((n,i)=>n.m!==notes[i].m||n.bar!==notes[i].bar||!!n.hold!==!!notes[i].hold||
                Math.abs(n.len-notes[i].len)>.00005))throw Error(song.id+' notation mismatch');
            const base=w.clamp(60*plan.end/plan.clock.total,30,240);
            if(song.meter!==out.meter||Math.abs(out.bpm-base)>.5006)throw Error(song.id+' tempo or meter mismatch');
            if(out.timing&&!w.timing.validate(out.timing,back))throw Error(song.id+' invalid timing');
            const reopened=w.sound.timeline(back,{song:out,bpm:out.bpm,meter:out.meter});
            for(const [beat,time] of plan.clock.points){
              const timeError=Math.abs(reopened.clock.at(beat)-time);
              totals.maxTimeError=Math.max(totals.maxTimeError,timeError);
              if(timeError>.002)throw Error(song.id+' cumulative time mismatch '+timeError+' s at '+beat);
            }
            const error=Math.abs(back.reduce((t,n)=>t+n.len,0)-plan.end);
            totals.maxDurationError=Math.max(totals.maxDurationError,error);
            totals.songs++;totals.events+=raw.length;totals.attacks+=attacks.length;
            if(song.pickup)totals.pickups++;
          }
          return totals;
        }""")
        print('Catalog MIDI round trips',report)
        assert report['maxDurationError']<.0001
