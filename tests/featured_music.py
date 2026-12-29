"""Measure all featured scores on the unmodified score clock in offline Chromium."""
from browser_lab import lab,OUT
import json,sys
measure="""async ([id,audio])=>{
  const w=Wind,app=w.app;
  app.selectSong(id,false);
  const s=app.song,p=app.player,{plan,part,opts}=p,{clock,sequence:seq}=plan;
  const info=w.timing.info(s),raw=w.timing.record(s);
  const notes=w.parse(s.src,s.root,s.meter);
  const melody=seq.filter(t=>t.n.m!==null&&!t.continued);
  const db=x=>+(10*Math.log10(Math.max(1e-14,x))).toFixed(2);
  const round=x=>+x.toFixed(4);
  const strengths=seq.flatMap((t,k)=>t.n.m===null||t.continued?[]:
     [w.instruments.expression(seq,k,opts.gentle).strength]);
  const intro=-clock.at(-plan.intro.beats);
  const out={id,name:s.name,lang:s.lang,edition:s.edition||'',source:info.type,bpm:s.bpm,
    seconds:round(clock.total),intro:round(intro),first:round(intro+melody[0].time),
    lastNote:round(melody.at(-1).seconds),lastRest:round(clock.total-melody.at(-1).time-melody.at(-1).seconds),
    correctBpm:opts.bpm===s.bpm&&s.bpm===raw[0],attacks:melody.length,unplayable:melody.filter(t=>!t.n.f).length,
    minNote:round(Math.min(...melody.map(t=>t.seconds))),events:part.length,
    tones:[...new Set(part.map(v=>v.voice||'piano'))],breaks:plan.breaks.length,
    quantizedJumps:w.tempoReview.inspect(notes,s.meter,raw,s.pickup),
    spread:db((Math.max(...strengths)/Math.min(...strengths))**2),
    phrases:new Set(melody.map(n=>n.phrase.number)).size};
  if(!audio)return out;
  const buf=await w.bounce.render(plan,part,{...opts,volume:62});
  const x=buf.getChannelData(0),y=buf.getChannelData(1),sr=buf.sampleRate;
  const power=(a,b)=>{
    const first=Math.max(0,Math.round(a*sr)),last=Math.min(x.length,Math.round(b*sr));
    let sum=0;
    for(let i=first;i<last;i++)sum+=(x[i]**2+y[i]**2)*.5;
    return db(sum/Math.max(1,last-first));
  };
  let peak=0;
  for(let i=0;i<x.length;i++)peak=Math.max(peak,Math.abs(x[i]),Math.abs(y[i]));
  const end=intro+clock.total;
  out.peak=round(peak);out.firstHalf=power(0,.5);out.introDb=power(0,intro);
  out.lastHalf=power(end-.5,end);out.tailDb=power(end+.73,end+.8);
  out.softest={time:0,db:0};
  for(let t=0;t+.5<=end;t+=.25){
    const db=power(t,t+.5);
    if(db<out.softest.db)out.softest={time:t,db};
  }
  out.interludes=plan.breaks.map(r=>{
    const a=intro+clock.at(r.start),b=intro+clock.at(r.end);
    return {kind:r.kind,from:round(a),to:round(b),db:power(a+.15*(b-a),b-.05*(b-a))};
  });
  return out
}"""
with lab() as p:
    p.set_default_timeout(120000)
    items=p.evaluate("Wind.featured.map(s=>s.id)")
    audio='audio' in sys.argv
    dest=OUT/('featured-music'+('-audio' if audio else '')+('-pack' if audio and 'pack' in sys.argv else '')+'.json')
    # Reuse only unchanged rows when updating catalog data with an unchanged
    # playback engine. A normal audio run always re-renders every piece.
    cached={r['id']:r for r in json.loads(dest.read_text('utf8'))} if audio and 'refresh' in sys.argv and dest.exists() else {}
    songs=[]
    for item in items:
        row=cached.get(item)
        if row:
            summary=p.evaluate(measure,[item,False])
            if any(row.get(k)!=v for k,v in summary.items()):row=None
        if not row:
            row=p.evaluate(measure,[item,audio])
            if audio:print('rendered',item)
        songs.append(row)
        if audio:
            dest.with_suffix('.partial.json').write_text(json.dumps(songs,ensure_ascii=False),'utf8')
        if audio:print(row['name'],row['firstHalf'],row['lastHalf'],row['softest'],row['tailDb'],flush=True)
    partial=dest.with_suffix('.partial.json')
    partial.write_text(json.dumps(songs,indent=1,ensure_ascii=False),'utf8')
    partial.replace(dest)
    print('scores',len(songs),'attacks',sum(r['attacks'] for r in songs),'seconds',round(sum(r['seconds'] for r in songs),1))
    for k in ['first','lastNote','lastRest','minNote','spread','breaks']:
        print(k,*(f"{v['name']} {v[k]}" for v in (min(songs,key=lambda v:v[k]),max(songs,key=lambda v:v[k]))))
    assert len(items)==len(set(items))==36
    for r in songs:
        assert not r['quantizedJumps'] and r['correctBpm'] and r['unplayable']==0,r
        assert r['first']>=1.29 and r['intro']<=4.76 and r['spread']>2 and r['events']>0,r
        if audio:
            assert r['firstHalf']>-48 and r['softest']['db']>-54 and r['peak']<.95 and r['tailDb']<-44,r
            assert all(x['db']>-49 for x in r['interludes']),r
