"""Check meter, tied attacks and count-in pulses across actual offline downloads."""
from browser_lab import lab, OUT
from xml.etree import ElementTree as ET
from io import BytesIO
import json, sys
sys.path.insert(0,str(OUT/'musicdeps'))
import mido

exercise = dict(name='换拍练习',root=60,bpm=96,meter='4/4',
                src='1:4~ | [2/4] 1 #4~ | [4/4] #4 0 1:2 | [6/8] 1. 3. | [4/4] 1:4 |')
expected_marks=[[0,'4/4'],[4,'2/4'],[6,'4/4'],[10,'6/8'],[13,'4/4']]
def midi_marks(data):
    doc=mido.MidiFile(file=BytesIO(data))
    t=0
    marks=[]
    for e in doc.tracks[0]:
        t+=e.time
        if e.type=='time_signature':
            marks.append([t/doc.ticks_per_beat,f'{e.numerator}/{e.denominator}'])
    # Remove the private layout tag. A standard sequencer will only use
    # meter events, note events and tempo marks. Preserve all delta times.
    for i,e in enumerate(doc.tracks[0]):
        if e.type=='sequencer_specific':
            doc.tracks[0][i]=mido.MetaMessage('text',text='',time=e.time)
    buf=BytesIO()
    doc.save(file=buf)
    return marks,buf.getvalue()

def xml_marks(data):
    part=ET.fromstring(data).find('part')
    div=int(part.findtext('measure/attributes/divisions'))
    t=0
    marks=[]
    for bar in part.findall('measure'):
        sig=bar.find('attributes/time')
        if sig is not None:
            marks.append([t/div,sig.findtext('beats')+'/'+sig.findtext('beat-type')])
        t+=sum(int(x.text) for x in bar.findall('note/duration'))
    return marks

with lab(width=1200,height=740) as p:
    p.set_default_timeout(8500)
    run=p.evaluate
    run('s=>{Wind.app.commit(s)}',exercise)
    p.click('#tempo')
    p.click('[data-rate="0.75"]')
    p.keyboard.press('Escape')
    def snapshot():
        return run("""() => {
          const a=Wind.app,plan=a.player.plan;
          const attacks=plan.sequence.filter(n=>n.n.m!=null&&!n.continued);
          const bars=a.notes.filter(n=>n.bar).map(n=>[n.meter||a.song.meter,n.local+n.len]);
          return {bars, attacks:attacks.map(s=>[s.beat,s.dur,s.n.m]), bpm:a.session.bpm,
                  pulses:plan.pulses.map(p=>[p.beat,p.accent]),issues:Wind.report(a.notes,a.song.meter),
                  seconds:+plan.clock.total.toFixed(4)};
        }""")
    original=snapshot()
    assert [b[0] for b in original['bars']]==[b[1] for b in expected_marks],original
    assert [b[1] for b in original['bars']]==[4,2,4,3,4]
    assert len(original['attacks'])==6 and original['attacks'][0][1]==5 and original['attacks'][1][1]==2
    assert [v for v,accent in original['pulses'] if accent]==[0,4,6,10,13]
    assert [v for v,_ in original['pulses'] if 10<=v<13]==[10,11.5]
    assert not original['issues'] and original['bpm']==72
    # Automatic checking must distinguish a real transcription error from
    # a declared change, including missing notes inside a two-beat bar.
    assert run("""()=>Wind.report(Wind.parse('1:4 | 1:2 | 1:4 |'),'4/4')""")==[[2,2]]
    assert run("""()=>{const n=Wind.parse('1:4 | [2/4] 1 | [4/4] 1:4 |');
      return Wind.rhythm.correction(n,'4/4',2).detail}""")=='末尾补 1 拍休止'
    p.click('#output')
    files={}
    for key in ['saveImage','downloadTab','downloadABC','downloadMidi','downloadXML']:
        with p.expect_download() as dl:p.click('#'+key)
        files[key]=(dl.value.suggested_filename,dl.value.path().read_bytes())
    p.keyboard.press('Escape')
    m,vanilla=midi_marks(files['downloadMidi'][1])
    assert m==expected_marks,m
    x=xml_marks(files['downloadXML'][1])
    assert x==expected_marks,x
    files['standardMidi']=('test.mid',vanilla)
    for kind,(name,buf) in files.items():
        p.click('#add')
        png=kind=='saveImage'
        if not png:p.click('[data-tab="file"]')
        p.set_input_files('#imageFile' if png else '#file',
                          dict(name=name,buffer=buf,mimeType='image/png' if png else 'application/octet-stream'))
        p.wait_for_function("src.value||importStatus.classList.contains('bad')")
        assert p.input_value('#src') and not p.inner_text('#err'),(kind,p.inner_text('#importStatus'))
        p.click('#save')
        p.wait_for_function("!importer.open&&Wind.app.song.user")
        state=snapshot()
        assert original==state,(kind,original,state)
        p.reload()
        p.wait_for_function('Wind.ready')
        assert snapshot()==original,kind
        print('Reopened',kind,flush=True)
    (OUT/'meter-formats.json').write_text(json.dumps(dict(
        formats=list(files),marks=m,pulses=len(original['pulses']),attacks=len(original['attacks']),
        bpm=original['bpm'],seconds=original['seconds']),indent=2),'utf8')
