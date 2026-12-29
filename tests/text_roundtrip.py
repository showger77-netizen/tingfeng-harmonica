"""Read both TXT layouts through the offline importer and compare the entire song."""
from browser_lab import lab, OUT
import sys,json

with lab() as p:
    js=p.evaluate
    def snapshot():
        return js("""()=>{
          const a=Wind.app;
          return {name:a.song.name,author:a.song.author,meter:a.song.meter,bpm:a.session.bpm,
            key:a.song.root+a.session.shift,
            notes:a.notes.map(n=>[n.m,n.len,n.bar,!!n.hold,n.tie,n.f?.h,n.f?.d,n.f?.p]),
            attacks:a.player.plan.sequence.map(s=>[s.beat,s.dur,s.emphasis?.raw,s.time,s.seconds]),
            timing:a.player.plan.clock.points,
            backing:a.player.part.map(s=>[s.voice,s.m,s.beat,s.len,s.v])};
        }""")
    def upload(filename,data):
        p.click('#add');p.click('[data-tab="file"]')
        p.set_input_files('#file',{'name':filename,'buffer':data,'mimeType':'text/plain'})
        p.wait_for_function("src.value||importStatus.classList.contains('bad')",timeout=5000)
        assert p.input_value('#src') and not p.inner_text('#err'),p.inner_text('#importStatus')
        p.click('#save')
        p.wait_for_function("!importer.open&&Wind.app.song.user")
        p.reload();p.wait_for_function("Wind.ready")
        return snapshot()
    def save(button):
        before=snapshot()
        p.click('#output')
        with p.expect_download() as d:p.click('#'+button)
        p.keyboard.press('Escape')
        buf=d.value.path().read_bytes()
        assert buf.startswith(b'\xef\xbb\xbf')
        after=upload('renamed.txt',buf)
        assert before==after,[k for k in before if before[k]!=after[k]]
        return buf.decode('utf-8-sig')
    for button in ['downloadTab','downloadABC']:
        for id in ['sky','always','free','pop-412']:
            js("v=>Wind.app.selectSong(v)",id)
            if id=='sky':
                p.click('#settings');p.select_option('#preference','high');p.keyboard.press('Escape')
                p.click('#tempo');p.click('[data-rate="0.75"]');p.keyboard.press('Escape')
                p.click('#transpose');p.click('#raise');p.click('#pitchDone')
            text=save(button)
            assert ('孔位　' in text)==(button=='downloadTab')
            if button=='downloadTab' and id=='sky':assert '↑' in text and '③' in text
            if id=='free':
                assert '反复　' in text and snapshot()['attacks'][-1][0]==193
            print(button,id,'OK',flush=True)
        js("""Wind.app.commit({name:'行板 <练习>',author:'A & B',root:65,meter:'6/8',bpm:84,
               src:'1/ | #4/ 3/ 2~ 2 | 0 1:2 |',velocities:[34,117,96,61,84]})""")
        assert '逐音力度　34 117 96 61 84' in save(button)
    legacy="""旧版　演奏者
1 = G4　3/4　♩ = 77
12 孔 C 调 · 数字吹，带圈吸，↑ 按键，~ 保持

弱起　1/
孔位　3
第 1 小节　2 3 1
孔位　③ ④ 3
"""
    previous=upload('old.txt',legacy.encode('utf8'))
    assert (previous['name'],previous['author'],previous['key'],previous['bpm'],previous['meter'])==('旧版','演奏者',67,77,'3/4')
    assert [n[0] for n in previous['notes']]==[67,69,71,67]
    for v,k in [('1=G\n1 2 3 4',67),('1=G 2 3 4 5',67),('1 = F♯5\n1 2 3 4',78),('1 2 3 4',60)]:
        result=upload('example.txt',v.encode('utf8'))
        assert result['key']==k and len(result['notes'])==4
    if 'catalog' in sys.argv:
        totals=js("""()=>{
          const W=Wind,stats={songs:0,files:0,events:0,repeats:0,velocities:0};
          for(const song of W.library){
            const ns=W.arrange(W.parse(song.src,song.root,song.meter),0);
            for(const pair of [true,false]){
              const body=W.textScore.write(song,ns,{...song,pref:'low'},pair);
              const data=W.textScore.read(body),t=data.tracks[0],back=W.parse(t.text,t.root,t.meter);
              if(t.reference!==song.id||data.title!==song.name||data.author!==song.author||
                 t.root!==song.root||t.bpm!==song.bpm||t.meter!==song.meter||
                 JSON.stringify(t.repeat)!==JSON.stringify(song.repeat)||
                 JSON.stringify(W.timing.record(t))!==JSON.stringify(W.timing.record(song))||
                 JSON.stringify(t.velocities)!==JSON.stringify(W.rhythm.velocities(song,ns))||
                 W.serialize(ns)!==W.serialize(back))
                throw Error(song.id+' failed '+(pair?'tab':'plain')+' '+[data.title,data.author,song.name,song.author,t.reference]);
              stats.files++;if(t.repeat)stats.repeats++;if(t.velocities)stats.velocities++;
            }
            stats.songs++;stats.events+=ns.length;
          }
          return stats;
        }""")
        print('Catalog',totals)
        (OUT/'text-roundtrip.json').write_text(json.dumps(totals,indent=2),encoding='utf-8')
