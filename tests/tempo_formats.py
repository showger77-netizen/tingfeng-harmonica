"""Independent tempo-map tests for MIDI and MusicXML, offline. Pass ui for real downloads."""
import sys
from io import BytesIO
from xml.etree import ElementTree as ET
from browser_lab import lab

# The first change is inside a 4.5-beat tied note, the third inside a rest.
changes=[(0,120),(.75,80),(3,150),(4.75,60),(5,100)]
points=[[0,0],[.75,.375],[3,2.0625],[4.75,2.7625],[5,3.0125],[8,4.8125]]

def vlq(n):
    b=bytes([n&127])
    n>>=7
    while n:
        b=bytes([128|(n&127)])+b
        n>>=7
    return b

def midi_file(marks=changes[1:]):
    # Type 1: the conductor is separate. No event at 0 means 120 BPM.
    def track(items,end):
        buf=bytearray()
        prev=0
        for beat,data in items+[(end,b'\xff\x2f\x00')]:
            pos=round(beat*480)
            buf+=vlq(pos-prev)+data
            prev=pos
        return b'MTrk'+len(buf).to_bytes(4,'big')+buf
    conductor=track([(beat,b'\xff\x51\x03'+round(6e7/rate).to_bytes(3,'big')) for beat,rate in marks],8)
    lead=track([(0,bytes([144,60,77])),(4.5,bytes([128,60,0])),
        (5,bytes([144,64,115])),(7,bytes([128,64,0]))],8)
    short=track([(1,bytes([145,55,80])),(2,bytes([129,55,0]))],2)
    return b'MThd'+bytes.fromhex('00 00 00 06 00 01 00 03 01 e0')+conductor+lead+short

xml_file="""<score-partwise version="4.0">
<part-list><score-part id="P1"><part-name>Conductor</part-name></score-part>
<score-part id="P2"><part-name>Harmonica</part-name></score-part></part-list>
<part id="P1">
 <measure number="1">
  <attributes><divisions>12</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
  <sound tempo="120"/>
  <direction><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>81</per-minute></metronome></direction-type>
    <offset sound="yes">9</offset><sound tempo="80"/></direction>
  <note><rest/><duration>48</duration></note>
  <sound tempo="150"><offset>-12</offset></sound>
 </measure>
 <measure number="2">
  <attributes><divisions>24</divisions></attributes>
  <direction><direction-type><metronome><beat-unit>quarter</beat-unit><beat-unit-dot/><per-minute>40</per-minute></metronome></direction-type>
    <offset sound="yes">18</offset></direction>
  <note><rest/><duration>96</duration></note>
  <backup><duration>72</duration></backup>
  <sound tempo="100"/>
 </measure>
</part>
<part id="P2">
 <measure number="1">
  <attributes><divisions>8</divisions></attributes>
  <note dynamics="85.56"><pitch><step>C</step><octave>4</octave></pitch><duration>32</duration><tie type="start"/></note>
 </measure>
 <measure number="2">
  <note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><tie type="stop"/></note>
  <note><rest/><duration>4</duration></note>
  <note dynamics="127.78"><pitch><step>E</step><octave>4</octave></pitch><duration>16</duration></note>
  <note><rest/><duration>8</duration></note>
 </measure>
</part></score-partwise>"""

def midi_marks(data):
    """Read only standard MIDI events, independent of browser/notation metadata."""
    f=BytesIO(data)
    assert f.read(12)==b'MThd'+bytes.fromhex('00 00 00 06 00 00 00 01')
    div=int.from_bytes(f.read(2),'big')
    assert f.read(4)==b'MTrk'
    assert int.from_bytes(f.read(4),'big')==len(data)-22
    def vlq_read():
        n=0
        for _ in range(4):
            b=f.read(1)[0]
            n=n*128+(b&127)
            if b<128:return n
        raise AssertionError('Malformed MIDI delta')
    tick=0
    marks=[]
    while True:
        tick+=vlq_read()
        status=f.read(1)[0]
        if status==255:
            tag=f.read(1)[0]
            event=f.read(vlq_read())
            if tag==81:
                assert len(event)==3
                marks.append((tick/div,6e7/int.from_bytes(event,'big')))
            if tag==47:break
        else:
            assert status in (128,144,192)
            f.read(1 if status==192 else 2)
    assert not f.read()
    return marks,tick/div

def xml_marks(data):
    root=ET.fromstring(data)
    tick=0
    marks=[]
    for el in root.findall('part/measure/*'):
        if el.tag=='attributes':div=int(el.findtext('divisions'))
        if el.tag=='note':tick+=int(el.findtext('duration'))
        if el.tag=='direction':
            offset=el.find('offset')
            if offset is not None:assert offset.get('sound')=='yes'
            marks.append(((tick+int(el.findtext('offset','0')))/div,float(el.find('sound').get('tempo'))))
    return marks,tick/div

def verify(data,expected,kind):
    marks,end=(midi_marks if kind=='midi' else xml_marks)(data)
    assert abs(end-expected[-1][0])<.0001
    assert marks[0][0]==0
    assert all(a[0]<b[0] for a,b in zip(marks,marks[1:]))
    for beat,seconds in expected:
        result=0
        for (a,rate),(b,_) in zip(marks,marks[1:]+[(end,None)]):
            if a>=beat:break
            result+=(min(b,beat)-a)*60/rate
        assert abs(result-seconds)<.001,(kind,beat,result,seconds)

def compare(found,expected):
    assert len(found)==len(expected),(found,expected)
    for (x,y),(a,b) in zip(found,expected):
        assert abs(x-a)<.0001 and abs(y-b)<.0001,(found,expected)

roundtrip="""([midi,xml,kind,bpm])=>{
  const w=Wind,source=kind==='midi'?w.files.readMIDI(new Uint8Array(midi)):w.files.readXML(xml);
  const track=source.tracks[0],notes=w.arrange(w.parse(track.text,track.root,track.meter),0);
  const opts={song:track,bpm,root:track.root,meter:track.meter};
  const plan=w.sound.timeline(notes,opts);
  if(!w.timing.validate(track.timing,notes))throw Error('invalid imported map');
  const melody=plan.sequence.map(s=>({...s.n,velocity:s.emphasis?.raw}));
  const mid=w.files.midiFile(melody,bpm,track.meter,plan.clock.points);
  const doc=w.notationExport.musicXML({...track,name:'Tempo study'},notes,opts);
  const reopened=[w.files.readMIDI(mid),w.files.readXML(doc)].map(({tracks:[part]})=>{
    const back=w.parse(part.text,part.root,part.meter);
    if(!w.timing.validate(part.timing,back))throw Error('invalid exported map');
    const out=w.sound.timeline(back,{song:part,bpm:part.bpm,meter:part.meter});
    const attacks=out.sequence.filter(s=>s.n.m!==null&&!s.continued).map(s=>[s.n.m,s.beat,s.dur,s.emphasis.raw]);
    return {points:out.clock.points,attacks};
  });
  return {map:track.timing,short:source.tracks[1]?.timing,mid:[...mid],doc,reopened};
}"""

with lab() as p:
    for kind in ['midi','xml']:
        for speed in [100,80,137]:
            result=p.evaluate(roundtrip,[list(midi_file()),xml_file,kind,speed])
            assert result['map'][:2]==[100,kind],result
            compare(result['map'][2],points)
            if kind=='midi':compare(result['short'][2],points[:2]+[[2,1.3125]])
            expected=[[x,y*100/speed] for x,y in points]
            verify(bytes(result['mid']),expected,'midi')
            verify(result['doc'],expected,'xml')
            for reopened in result['reopened']:
                compare(reopened['points'],expected)
                assert reopened['attacks']==[[60,0,4.5,77],[64,5,2,115]]
    for rate in [118,92.75,275,24]:
        track=p.evaluate("b=>Wind.files.readMIDI(new Uint8Array(b)).tracks[0]",list(midi_file([(0,rate)])))
        assert track['bpm']==round(min(240,max(30,rate)))
        if rate==118:assert 'timing' not in track
        else:compare(track['timing'][2],[[0,0],[8,8*round(6e7/rate)/1e6]])
    print('Tempo maps verified across formats, including tied notes, rests, separate conductor tracks and rescaling.')
    if 'ui' in sys.argv:
        p.evaluate("Wind.app.selectSong('always')")
        original=p.evaluate("Wind.app.player.plan.clock.points")
        assert len(original)>2
        p.click('#tempo');p.click('[data-rate="0.75"]');p.keyboard.press('Escape')
        bpm,base=p.evaluate('[Wind.app.session.bpm,Wind.app.song.bpm]')
        assert bpm<base
        expected=[[x,y*base/bpm] for x,y in original]
        compare(p.evaluate('Wind.app.player.plan.clock.points'),expected)
        p.click('#output')
        for kind,button in [('xml','#downloadXML'),('midi','#downloadMidi')]:
            with p.expect_download() as d:p.click(button)
            data=d.value.path().read_bytes()
            verify(data,expected,kind)
        print('Practice speed retained by both UI downloads.')
        p.keyboard.press('Escape')
        for name,source,kind in [('conductor.mid',midi_file(),'midi'),('conductor.musicxml',xml_file.encode(),'xml')]:
            p.click('#add');p.click('[data-tab="file"]')
            p.set_input_files('#file',{'name':name,'mimeType':'application/octet-stream','buffer':source})
            p.wait_for_function("src.value.length>0||importStatus.classList.contains('bad')")
            assert p.input_value('#src'),p.inner_text('#importStatus')
            p.click('#save');p.wait_for_function('!importer.open&&Wind.app.song.user')
            assert p.evaluate('Wind.app.song.timing?.[1]')==kind
            compare(p.evaluate('Wind.app.player.plan.clock.points'),points)
            p.reload();p.wait_for_function('Wind.ready')
            compare(p.evaluate('Wind.app.player.plan.clock.points'),points)
            p.click('#tempo');p.click('[data-rate="0.75"]');p.keyboard.press('Escape')
            scaled=[[x,y*100/75] for x,y in points]
            compare(p.evaluate('Wind.app.player.plan.clock.points'),scaled)
            p.click('#output')
            for target,button in [('xml','#downloadXML'),('midi','#downloadMidi')]:
                with p.expect_download() as d:p.click(button)
                verify(d.value.path().read_bytes(),scaled,target)
            p.keyboard.press('Escape')
        print('Imported tempo maps survived save, reload, practice-speed change and cross-format export.')
