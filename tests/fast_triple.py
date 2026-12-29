"""Check score timing and audibility when the rhythm section plays a fast triple meter in one."""
from browser_lab import lab,OUT
import json,sys

js = """async () => {
    const W=Wind,rows=[];
    const candidates=W.library.filter(s=>{
      const [n,d]=s.meter.split('/').map(Number);
      return n===3&&s.bpm*d/4>=156&&s.category!=='练习'&&s.category!=='古典';
    });
    const fixtures=[
      {id:'synth-fast-34',name:'合成快速三拍',root:60,meter:'3/4',bpm:172,pickup:false,category:'流行',
       src:"1:3 | 0:3 | 3 5 1' | 7 6 5 | 4:3 | 0:3 | 3 2 1 | 2:3 | 5 3 1 | 2 4 2 | 1:3 | 0:3"},
      {id:'synth-fast-38',name:'合成快速3/8',root:60,meter:'3/8',bpm:100,pickup:false,category:'流行',
       src:"1/ 2/ 3/ | 5/ 4/ 3/ | 2/ 3/ 4/ | 3.:2 | 5/ 6/ 5/ | 4/ 3/ 2/ | 1/ 2/ 3/ | 1.:2"}
    ];
    for(const s of [...candidates,...fixtures]){
        const [n,d]=s.meter.split('/').map(Number);
        if(n!==3||s.bpm*d/4<156)continue;
        const ns=W.arrange(W.parse(s.src,s.root,s.meter),0);
        const player=new W.sound.Player();
        player.set(ns,{song:s,bpm:s.bpm,meter:s.meter,root:s.root,pickup:s.pickup,repeat:s.repeat,
          sound:'reed',lead:88,backing:55,volume:62,expressive:true});
        const {part,plan,opts}=player;
        const seconds=plan.clock.total;
        const events=voice=>part.filter(e=>e.voice===voice);
        const drums=events('drums');
        const perBar=ns.filter(n=>n.bar).length;
        const full=part.filter(e=>e.voice!=='drums'&&e.voice!=='guitar').map(e=>[e.voice,e.m,e.beat,e.len,e.v]);
        const signature=async value=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(value)))),n=>n.toString(16).padStart(2,'0')).join('');
        const lead=plan.sequence.map(e=>[e.n.m,e.playTime??e.time,e.playSeconds??e.seconds,e.beat,e.continued]);
        const row={id:s.id,title:s.name,seconds,score:await signature(lead),otherVoices:await signature(full),
            drumNotes:drums.length,guitarNotes:events('guitar').length,perBar,
            fastestDrumGap:Math.min(...drums.slice(1).map((e,i)=>plan.clock.at(e.beat)-plan.clock.at(drums[i].beat))),
            drumsPerSecond:+(drums.length/seconds).toFixed(2)};
        for(const mode of ['back','lead']){
            const buffer=await W.bounce.render(plan,part,{...opts,includeIntro:false,
              lead:mode==='lead'?opts.lead:0,backing:mode==='back'?opts.backing:0},12);
            const x=buffer.getChannelData(0),y=buffer.getChannelData(1);
            let energy=0,min=0;
            const end=Math.min(x.length,Math.round(seconds*buffer.sampleRate));
            for(let i=0;i<end;i+=12000){
              let sum=0;
              for(let j=i;j<Math.min(end,i+12000);j++)sum+=(x[j]*x[j]+y[j]*y[j])/2;
              energy+=sum;
              if(i+12000<=end)min=Math.min(min,10*Math.log10(sum/12000));
            }
            row[mode]=+(10*Math.log10(energy/end)).toFixed(3);
            if(mode==='back')row.minBacking=+min.toFixed(2);
            // Nice Dream has seven beats of rest in each twelve. Compare the
            // two buses at identical samples when a melody note is sounding,
            // and check continuity above separately, including every rest.
            let active=0,frames=0;
            for(const n of plan.sequence){
              if(n.continued||n.n.m==null)continue;
              const pt=n.playTime??n.time,ps=n.playSeconds??n.seconds;
              const a=Math.round(buffer.sampleRate*pt);
              const b=Math.min(end,Math.round(buffer.sampleRate*(pt+ps)));
              for(let j=a;j<b;j++)active+=(x[j]*x[j]+y[j]*y[j])/2;
              frames+=Math.max(0,b-a);
            }
            row[mode+'Active']=+(10*Math.log10(active/frames)).toFixed(3);
            row.coverage=+(frames/end).toFixed(3);
        }
        rows.push(row);
    }
    return rows;
}"""
with lab() as p:
    rows=p.evaluate(js)
before='before' in sys.argv
path=OUT/'fast-triple-before.json'
previous={x['id']:x for x in json.loads(path.read_text('utf8'))} if not before and path.exists() else {}
(OUT/('fast-triple-before.json' if before else 'fast-triple.json')).write_text(json.dumps(rows,indent=1,ensure_ascii=False),'utf8')
assert {r['id'] for r in rows} >= {'synth-fast-34','synth-fast-38'}
for r in rows:
    print(r['title'],r['drumsPerSecond'],r['drumNotes'],r['guitarNotes'],round(r['backActive']-r['leadActive'],2),r['minBacking'],r['coverage'])
    if before:continue
    assert r['drumNotes']>0 and r['drumsPerSecond']<2.5 and r['fastestDrumGap']>.22,r
    assert r['minBacking']>-48 and -15<r['backActive']-r['leadActive']<-3,r
    if r['id'] in previous:
        old=previous[r['id']]
        assert r['drumNotes']<old['drumNotes'] and r['guitarNotes']<=old['guitarNotes'],r
        assert all(old[key]==r[key] for key in ('score','otherVoices','seconds')),(old,r)
print('checked',len(rows))
