"""Re-import anonymous performances through the same decoder and melody path.
The recordings here are synthetic browser performances, not commercial audio.
"""
import json, sys
from browser_lab import lab, OUT
examples=['sky','free','always','jay-qinghuaci','song-qinghuaci','song-love-story','pop-516','jay-daoxiang','pop-330','song-lemon']
wide='wide' in sys.argv
featured='featured' in sys.argv
rate=float(next((opt[5:] for opt in sys.argv if opt.startswith('rate=')),1))
tag=('featured' if featured else 'wide' if wide else 'sample')+(f'-{rate:g}x' if rate!=1 else '')
folder=OUT/(tag+'-retrieval' if featured or rate!=1 else 'audio-retrieval')
folder.mkdir(exist_ok=True)
with lab() as p:
    examples=p.evaluate("list => list.filter(id => Wind.library.some(s => s.id === id))", examples)
    if featured:
        examples=p.evaluate("Wind.featured.map(s=>s.id)")
    elif rate!=1:
        examples=['sky','always','free','pop-330','song-love-story','pop-279','pop-516','song-lemon']
    if wide:
        examples+=p.evaluate("""()=>Wind.library.filter((s,i)=>i%79===41&&s.category!=='练习').map(s=>s.id)""")
    records=[]
    for sid in dict.fromkeys(examples):
        record=p.evaluate("""async ([id,rate])=>{
            const W=Wind,a=W.app;
            a.selectSong(id,false);
            const p=a.player,s=a.song;
            if(rate!==1)p.retime(s.bpm*rate);
            const start=performance.now();
            const buf=await W.bounce.render(p.plan,p.part,{...p.opts,volume:62},30);
            const file=new Blob([W.bounce.wave(buf)],{type:'audio/wav'});
            const raw=await W.audio.decode(file);
            const duration=raw.length/22050;
            const truth=W.calibration.scoreLine(s,a.notes);
            const prep=-p.plan.clock.at(-p.plan.intro.beats);
            const expected=truth.filter(n=>n.beat*60/(s.bpm*rate)+prep<duration).length;
            const first=await W.audio.transcribe(raw,{mode:'mix',meter:'4/4',division:4});
            const notes=first.notes;
            const heard=notes.map(n=>({time:n.start,m:n.m}));
            const aligned=W.matchTempo(truth,heard);
            const elapsed=(performance.now()-start)/1000;
            const t=performance.now();
            const result=W.melodySearch?await W.melodySearch.find(heard):null;
            const searchMs=Math.round(performance.now()-t);
            const draft=W.audio.followPulse(first,result,'4/4',4),estimate=first.bpm;
            const ns=W.parse(draft.text,60,'4/4');
            const clock=W.timing.fromPoints(draft.timing[2]);
            const heads=ns.filter(n=>n.m!==null&&!n.hold);
            if(heads.length!==notes.length)throw Error('Different number of notes for '+id);
            const maxOffsetMs=Math.max(...heads.map((h,i)=>{
              if(h.m!==notes[i].m+first.shift)throw Error('Changed pitch for '+id);
              return 1000*Math.abs(clock.at(h.beat)-(notes[i].start-notes[0].start));
            }));
            return {id,name:s.name,expected,bpm:s.bpm*rate,duration,elapsed,searchMs,heard,aligned,result,estimate,
              revised:draft.bpm,maxOffsetMs,attacks:heads.length};
        }""",[sid,rate])
        records.append(record)
        path=folder/(sid+'.json')
        path.write_text(json.dumps(record,ensure_ascii=False,indent=1),'utf8')
        print(sid,record['name'],record['estimate'],record['revised'],record['bpm'],'heard',len(record['heard']),'of',record['expected'],
              'aligned', (record['aligned'] or {}).get('matches'), 'hit',record['result'],
              round(record['elapsed'],1),'s, search',record['searchMs'],'ms',flush=True)
    matches=[r for r in records if r['result']]
    mistakes=[r['id'] for r in matches if r['result']['id']!=r['id'] or abs(r['result']['bpm']/r['bpm']-1)>.02]
    print('trials',len(records),'identified',len(matches),'wrong',mistakes)
    rows=[{k:v for k,v in r.items() if k not in ('heard','aligned','elapsed','searchMs')} for r in records]
    (OUT/(tag+'-import-pulse.json')).write_text(json.dumps(rows,indent=1,ensure_ascii=False),'utf8')
    for item in ('estimate','revised'):
        delta=[r['name'] for r in records if abs(r[item]/r['bpm']-1)>.02]
        print(item,len(delta),'over 2%',delta)
    print('onsets',sum(r['attacks'] for r in records),'max onset change ms',max(r['maxOffsetMs'] for r in records))
    assert max(r['maxOffsetMs'] for r in records)<.001
    assert not mistakes
    if 'check' in sys.argv:
        assert {r['id'] for r in matches} >= {'sky','free','always'}
        if wide:
            assert len(matches)==len(records) and len(records)>=8, [r['id'] for r in records if not r['result']]
        if featured and rate==1:
            assert len(matches)==len(records)==36
            assert all(abs(r['revised']-r['bpm'])<.11 for r in records)
        if not featured and rate in (.5,.75,.9):
            assert len(matches)==len(records)==8
            assert all(abs(r['revised']-r['bpm'])<.11 for r in records)
