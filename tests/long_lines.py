"""Cross-phrase envelope verification using the browser and uncompressed PCM."""
import json
from catalog_manifest import verify_catalog
from browser_lab import lab,OUT

with lab() as p:
    totals=p.evaluate("""async ()=>{
      const w=Wind,stats={songs:0,lines:0,moving:0,shaped:0,peak:0,step:0,examples:{}};
      for(const song of w.library){
        const ns=w.arrange(w.parse(song.src,song.root,song.meter),0);
        const opts={song,meter:song.meter,root:song.root,bpm:song.bpm,pickup:song.pickup,repeat:song.repeat};
        const plan=w.sound.timeline(ns,opts),a=plan.sequence.filter(s=>s.n.m!=null&&!s.continued);
        const values=a.filter(s=>s.phrase.begin).map(s=>s.phrase.lineDb??0);
        const high=Math.max(...values),low=Math.min(...values);
        if(!Number.isFinite(high+low))throw Error(song.id);
        stats.songs++;stats.lines+=values.length;
        stats.peak=Math.max(stats.peak,Math.abs(high),Math.abs(low));
        stats.step=Math.max(stats.step,...values.map((v,j)=>Math.abs(v-(values[j-1]??v))));
        if(high-low>.00001)stats.moving++;
        stats.shaped+=values.filter(x=>Math.abs(x)>.00001).length;
        for(const item of a){
          const f=item.phrase;
          if(Math.abs(plan.clock.at(item.beat)-item.time)>1e-7||f.opening<0||f.opening>1)throw Error('time or colour '+song.id);
          if(song.category==='练习'&&f.lineDb)throw Error('exercise changed');
        }
        if(['sky','pop-516','always','free','jay-daoxiang'].includes(song.id))
          stats.examples[song.id]=[+low.toFixed(3),+high.toFixed(3),values.length];
      }
      const s={root:60,meter:'4/4',src:'1 2 1 0 | 2 3 2 0 | 3 4 3 0 | 6 7 6 0 | 4 5 4 0 | 1 2 1 0 |',bpm:106};
      const ns=w.arrange(w.parse(s.src,s.root,s.meter),0);
      const opts={...s,song:s,sound:'reed',lead:88,backing:0,volume:62,expressive:true};
      const plan=w.sound.timeline(ns,opts);
      const written={...s,user:true,velocities:Array(18).fill(77)};
      if(w.sound.timeline(ns,{...opts,song:written}).sequence.some(a=>a.phrase?.lineDb))throw Error('explicit user dynamics changed');
      const controls=plan.sequence.filter(s=>s.phrase?.begin).map(s=>s.phrase.lineDb);
      const render=async()=>{
        const buf=await w.bounce.render(plan,[],opts);
        const l=buf.getChannelData(0),r=buf.getChannelData(1);
        return controls.map((_,i)=>{
          let sum=0;
          const a=Math.floor(plan.clock.at(i*4)*24000),b=Math.floor(plan.clock.at(i*4+3)*24000);
          for(let j=a;j<b;j++)sum+=(l[j]*l[j]+r[j]*r[j])/2;
          return 10*Math.log10(sum/(b-a)+1e-12);
        });
      };
      const shaped=await render();
      for(const s of plan.sequence)if(s.phrase){
        s.phrase.db-=s.phrase.lineDb;
        s.phrase.opening=w.clamp(s.phrase.opening-.093*s.phrase.lineDb,0,1);
      }
      const baseline=await render();
      return {...stats,controls,difference:shaped.map((v,j)=>+(v-baseline[j]).toFixed(3))};
    }""")
    print(totals)
    (OUT/'long-lines.json').write_text(json.dumps(totals,indent=2),'utf8')
    assert totals['songs']==verify_catalog(p) and totals['moving']>80
    assert totals['peak']<=1.35 and totals['step']<=1.15
    d=totals['difference']
    assert max(d)==d[3] and d[3]-d[0]>.65 and d[-1]<d[3]-.5
    assert max(abs(x-y)for x,y in zip(totals['controls'],d))<.35
