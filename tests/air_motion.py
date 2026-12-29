"""Measure changes across adjacent reed attacks without accompaniment or reverb."""
import json, sys
from browser_lab import lab, OUT

with lab() as p:
    rows=p.evaluate("""async()=>{
      const w=Wind;
      await w.instruments.prepare();
      const rows=[];
      for(const sound of ['reed','bright'])for(const bpm of [88,126,160]){
        const src=['1/ 3/ 5/ 3/ 1/ 3/ 1/ 3/ |','2/ 4/ 6/ 7/ 6/ 4/ 2/ 4/ |',
          '1/ 2/ 3/ 4/ 5/ 6/ 7/ 6/ |','5/ 4/ 3/ 2/ 1/ 2/ 3/ 4/ |',
          '1/ 1/ 1/ 1/ 3/ 3/ 3/ 3/ |','2/ 2/ 2/ 2/ 4/ 4/ 4/ 4/ |'].join(' ');
        const n=w.arrange(w.parse(src,60),0), plan=w.sound.timeline(n,{bpm,meter:'4/4',song:{}});
        const rate=24000,ctx=new OfflineAudioContext(1,Math.ceil((plan.clock.total+.2)*rate),rate);
        const styles=plan.sequence.map((x,i)=>{
          const s=w.instruments.expression(plan.sequence,i);
          w.instruments.reed(ctx.destination,x.n.m,x.time+.1,w.instruments.durationFor(x.seconds,s),true,s,null,sound);
          return s;
        });
        const pcm=(await ctx.startRendering()).getChannelData(0);
        const level=(t,a,b)=>{
          const at=Math.round(t*rate),k=rate/1000;
          let power=0;
          for(let i=at+a*k;i<at+b*k;i++)power+=pcm[i]*pcm[i];
          return 10*Math.log10(1e-12+power/((b-a)*k));
        };
        for(let i=1;i<plan.sequence.length;i++){
          const t=plan.sequence[i].time+.1;
          const jump=Math.abs(level(t,22,57)-level(t,-57,-22));
          rows.push({sound,bpm,jump,entry:styles[i].entry});
        }
      }
      return rows;
    }""")
    assert len(rows)==282
    result={}
    for name in ['link','breath','tongue','all']:
        a=sorted(r['jump'] for r in rows if name=='all' or r['entry']==name)
        result[name]=dict(count=len(a),mean=round(sum(a)/len(a),3),p90=round(a[int(.9*len(a))],3))
    print(result)
    if 'old' not in sys.argv:
        assert 1<result['all']['mean']<2 and result['all']['p90']<4
    (OUT/('air-motion'+('-old' if 'old' in sys.argv else '')+'.json')).write_text(json.dumps(result,indent=2),'utf8')
