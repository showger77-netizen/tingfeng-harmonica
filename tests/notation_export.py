"""Check MusicXML in an offline browser and independently with ElementTree.

Pass catalog to check all songs, pack to verify the bundled file, ui to
download and reopen a score using the on-page controls, and schema
to additionally validate with the official MusicXML 4.0 XSD. Only the optional
schema check needs a network connection. It fetches three public schema files,
never sends any score or local data, and resolves all imports in memory.
"""
from browser_lab import lab
from xml.etree import ElementTree as ET
import sys

def official_validator():
    from concurrent.futures import ThreadPoolExecutor
    from urllib.request import urlopen
    from lxml import etree
    base='https://raw.githubusercontent.com/w3c/musicxml/v4.0/schema/'
    def read(name):
        with urlopen(base+name,timeout=35) as f:
            return name,f.read(2_000_000)
    with ThreadPoolExecutor(3) as pool:
        files=dict(pool.map(read,['musicxml.xsd','xml.xsd','xlink.xsd']))
    class Embedded(etree.Resolver):
        def resolve(self,url,public_id,context):
            return self.resolve_string(files[url.split('/')[-1]],context)
    parser=etree.XMLParser(no_network=True,resolve_entities=False)
    parser.resolvers.add(Embedded())
    schema=etree.XMLSchema(etree.fromstring(files['musicxml.xsd'],parser))
    return lambda data:schema.assertValid(etree.fromstring(data,parser))

validate=official_validator() if 'schema' in sys.argv else None
types='maxima long breve whole half quarter eighth 16th 32nd 64th 128th 256th 512th 1024th'.split()
coverage=dict(scores=0,notes=0,attacks=0,pickups=0,arrows=0,ties=0,tuplets=0,velocities=0)

def tab(f):
    if not f:return ('×',None)
    h,draw,press=f
    return (chr(0x245f+h) if draw else str(h),'↑' if press else None)

def check(rec):
    data=rec['xml'].encode('utf-8')
    if validate:validate(data)
    root=ET.fromstring(data)
    assert root.tag=='score-partwise' and root.get('version')=='4.0'
    assert root.findtext('work/work-title')==rec['name']
    assert (root.findtext('identification/creator') or '')==rec['author']
    base=root.findtext('identification/miscellaneous/miscellaneous-field[@name="wind12-root-midi"]')
    assert int(base)==rec['root']
    assert root.findtext('part-list/score-part/midi-instrument/midi-program')=='23'
    assert len(root.findall('part'))==1
    a=root.find('part/measure/attributes')
    assert a.findtext('time/beats')+'/'+a.findtext('time/beat-type')==rec['meter']
    assert int(a.findtext('key/fifths'))==[0,-5,2,-3,4,-1,6,1,-4,3,-2,5][rec['root']%12]
    div=int(a.findtext('divisions'))
    # Reconstruct playback independently from standard MusicXML elements.
    # A tempo can take effect partway through a long note, even in a pickup.
    at=0
    changes=[]
    for el in root.findall('part/measure/*'):
        if el.tag=='note':at+=int(el.findtext('duration'))
        elif el.tag=='direction':
            rate=float(el.find('sound').get('tempo'))
            assert rate>0 and float(el.findtext('direction-type/metronome/per-minute'))==rate
            offset=el.find('offset')
            if offset is not None:assert offset.get('sound')=='yes'
            changes.append(((at+int(el.findtext('offset','0')))/div,rate))
    assert changes[0][0]==0
    assert all(b[0]>a[0] for a,b in zip(changes,changes[1:]))
    i=0
    mark,rate=changes[0]
    elapsed=0
    for beat,seconds in rec['points']:
        while i+1<len(changes) and changes[i+1][0]<=beat:
            i+=1
            switch,next_rate=changes[i]
            elapsed+=(switch-mark)*60/rate
            mark,rate=switch,next_rate
        error=abs(elapsed+(beat-mark)*60/rate-seconds)
        assert error<.0005,(rec['name'],beat,error)
    written=[[]]
    for i,(m,length,end,held,hole,vel) in enumerate(rec['cells']):
        written[-1].append((i,m,round(length*div),held,hole,vel))
        if end:written.append([])
    if not written[-1]:written.pop()
    if rec.get('repeat'):
        start,end=rec['repeat']
        offset=int(rec['pickup'])
        written[end+offset:end+offset]=written[start-1+offset:end-1+offset]
    seen=root.findall('part/measure')
    assert len(seen)==len(written)
    pickup=rec['pickup']
    assert (seen[0].get('implicit')=='yes')==pickup
    expected=[];actual=[];clock=0;t=0;previous=-2;tied=False
    for j,(bar,measure) in enumerate(zip(written,seen)):
        assert int(measure.get('number'))==j+1-int(pickup)
        for index,m,duration,hold,f,vel in bar:
            if m is not None:
                if hold and previous+1==index:
                    expected[-1][2]+=duration
                else:
                    expected.append([m,clock,duration,tab(f),vel])
            previous=index
            clock+=duration
        group=False
        for n in measure.findall('note'):
            coverage['notes']+=1
            duration=int(n.findtext('duration'))
            # The engraved type, augmentation dots and time modification must
            # describe precisely the sound duration in integer divisions.
            idx=types.index(n.findtext('type'))
            dots=2**len(n.findall('dot'))
            normal=int(n.findtext('time-modification/normal-notes','1'))
            count=int(n.findtext('time-modification/actual-notes','1'))
            assert duration*count*dots*2**idx==32*div*normal*(2*dots-1)
            for b in n.findall('notations/tuplet'):
                begin=b.get('type')=='start'
                assert group!=begin
                group=begin
                if begin:coverage['tuplets']+=1
            end_types=[k.get('type') for k in n.findall('tie')]
            assert end_types==[k.get('type') for k in n.findall('notations/tied')]
            assert ('stop' in end_types)==tied
            if n.find('rest') is None:
                val='CDEFGAB'.index(n.findtext('pitch/step'))
                m=(int(n.findtext('pitch/octave'))+1)*12+[0,2,4,5,7,9,11][val]+int(n.findtext('pitch/alter','0'))
                finger=(n.findtext('lyric[@number="1"]/text'),n.findtext('lyric[@number="2"]/text'))
                if finger[1]:coverage['arrows']+=1
                vel=round(float(n.get('dynamics'))*.9) if n.get('dynamics') else None
                if vel:coverage['velocities']+=1
                if tied:
                    coverage['ties']+=1
                    assert m==actual[-1][0] and t==actual[-1][1]+actual[-1][2] and finger==actual[-1][3] and vel is None
                    actual[-1][2]+=duration
                else:actual.append([m,t,duration,finger,vel])
            else:assert not end_types and not n.findall('lyric')
            tied='start' in end_types
            t+=duration
        assert t==clock and not group,(j,t,clock)
    assert not tied and expected==actual
    coverage['scores']+=1
    coverage['pickups']+=int(pickup)
    coverage['attacks']+=len(actual)

generate="""([ids,shift,reimport])=>{
    const w=Wind;
    return ids.map(id=>{
      const song=typeof id==='string'?w.library.find(s=>s.id===id):id;
      const notes=w.arrange(w.parse(song.src,song.root,song.meter),shift,!!song.highD,song.pref);
      const params={root:song.root+shift,meter:song.meter,bpm:song.bpm,pickup:!!song.pickup,repeat:song.repeat,song};
      const xml=w.notationExport.musicXML(song,notes,params);
      const velocities=w.rhythm.velocities(song,notes);
      let next=0;
      const cells=notes.map(n=>[n.m,n.len,n.bar,!!n.hold,n.f?[n.f.h,n.f.d,n.f.p]:null,
        n.hold||n.m===null?null:velocities?.[next++]??null]);
      const first=w.sound.timeline(notes,params);
      if(reimport){
        const read=w.files.readXML(xml);
        const part=read.tracks[0];
        const base=w.clamp(60*first.end/first.clock.total,30,240);
        if(read.title!==song.name||Math.abs(part.bpm-base)>.50001||part.meter!==song.meter)throw Error(song.name+' metadata');
        const back=w.parse(part.text,part.root,part.meter);
        if(part.timing&&!w.timing.validate(part.timing,back))throw Error(song.name+' invalid timing');
        const second=w.sound.timeline(back,{...params,song:part,bpm:part.bpm,repeat:null});
        if(first.clock.points.some(([x,t])=>Math.abs(second.clock.at(x)-t)>.0005))
          throw Error(song.name+' cumulative time');
        const pitches=p=>p.sequence.filter(s=>!s.continued&&s.n.m!=null).map(s=>
          [s.n.m,s.emphasis.raw,Math.round(s.beat*960),Math.round(s.dur*960)]);
        if(JSON.stringify(pitches(first))!==JSON.stringify(pitches(second))||Math.abs(first.end-second.end)>.0001)
          throw Error(song.name+' reimport');
      }
      const {root,bpm,meter,pickup,repeat}=params;
      return {name:song.name,author:song.author||'',root,bpm,meter,pickup,repeat,cells,xml,points:first.clock.points};
    });
}"""
with lab() as page:
    assert page.evaluate("typeof Wind.notationExport?.musicXML==='function'")
    ids=page.evaluate("Wind.library.map(s=>s.id)")
    examples=['sky','always','free','chromatic','slide','song-hey-jude','pop-412',
              'song-the-sounds-of-silence','pop-516','jay-daoxiang','song-perfect']
    for row in page.evaluate(generate,[examples,0,True]):check(row)
    print('Example round trips',coverage,flush=True)
    cases=[
        dict(name='A < B & “歌”',author='甲 & 乙 / Δ 🎵',root=60,bpm=77,meter='4/4',
             src="1/ #1/ | 1:1/3 2:1/3 3:1/3 #4~ #4 6~ | 6:2.5 0. |",pickup=True,velocities=[1,30,127,72,40,88,99]),
        dict(name='D7',root=60,bpm=63,meter='3/4',src="1' 1'' 2''' | #6'' 7'' 1''' |",highD=True,pref='high'),
        dict(name='拍组',root=62,bpm=98,meter='6/8',src='1:1/5 2:1/5 3:1/5 4:1/5 5:1/5 6:2 | 1:2/3 2:1/3 3~ 3 |'),
    ]
    for row in page.evaluate(generate,[cases,0,True]):check(row)
    for row in page.evaluate(generate,[['sky','free','chromatic'],6,True]):check(row)
    rejected=page.evaluate("""()=>{
        const w=Wind,s=w.library[0],raw=w.parse('1 2 3 4',60);
        return [[72.2,0],[60,-50],[60,68]].map(([root,shift])=>{
            try{w.notationExport.musicXML(s,w.arrange(raw,shift),{root});return false;}
            catch(e){return e.message.includes('音高')||e.message.includes('音域');}
        });
    }""")
    assert all(rejected)
    if 'ui' in sys.argv:
        page.evaluate("Wind.app.selectSong('sky')")
        page.click('#output')
        with page.expect_download() as dl:page.click('#downloadXML')
        assert dl.value.suggested_filename.endswith('.musicxml')
        data=dl.value.path().read_bytes()
        record=page.evaluate(generate,[['sky'],0,False])[0]
        check({**record,'xml':data.decode('utf-8-sig')})
        page.keyboard.press('Escape')
        page.click('#add')
        page.click('[data-tab="file"]')
        page.set_input_files('#file',dict(name='score.musicxml',mimeType='application/vnd.recordare.musicxml+xml',buffer=data))
        page.wait_for_function("src.value.length>0||importStatus.classList.contains('bad')")
        assert page.input_value('#src') and not page.inner_text('#err')
        page.click('#save')
        page.wait_for_function("!importer.open&&Wind.app.song.user")
        assert page.evaluate("Wind.app.song.root===72&&Wind.app.song.name==='天空之城'")
        print('Saved and reopened a downloaded MusicXML score in the editor.',flush=True)
    if 'catalog' in sys.argv:
        for k in coverage:coverage[k]=0
        for start in range(0,len(ids),18):
            for row in page.evaluate(generate,[ids[start:start+18],0,False]):
                try:check(row)
                except Exception:
                    print('Failed:',row['name'],flush=True);raise
        assert coverage['scores']==len(ids)
    print('Independent XML reading',coverage,flush=True)
    if validate:print('All generated scores validate against the official MusicXML 4.0 XML schema.')
