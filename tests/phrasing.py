"""Measure repeated phrases, articulation and breathing in actual rendered audio."""
import sys,json
from catalog_manifest import verify_catalog
from browser_lab import lab,OUT
baseline='before' in sys.argv
with lab() as p:
    content=p.evaluate("""async()=>{
      const w=Wind,db=x=>10*Math.log10(x+1e-13);
      function measure(left,right,start,stop){
        let power=0;
        const a=Math.round(start*24000),b=Math.round(stop*24000);
        for(let k=a;k<b;k++)power+=(left[k]*left[k]+right[k]*right[k])*.5;
        return db(power/(b-a));
      }
      const lines={};
      const tests=[
        ['answer','1/ 2/ 3 5 3 | 2 1:2 0 | ',84],
        ['fast','1// 2// 3// 4// 5// 6// 7// 6// 5// 4// 3// 2// 1 0 | ',114],
        ['same','1/ 1/ 1/ 1/ 1 1 | 1 1:2 0 | ',112],
        ['turns','1/ 2/ 3/ 4/ 5/ 6/ 7/ 6/ | 5/ 4/ 3/ 2/ 1 0 | ',95],
        ['legato','1/ 3/ 5/ 3/ 1/ 3/ 1/ 3/ | 5/ 3/ 1/ 3/ 1 0 | ',100],
        ['swing','1:2/3 2:1/3 3:2/3 4:1/3 5:2/3 6:1/3 5  | 3 1:2 0 | ',109],
        ['slide','1/ #1/ 1/ #1/ 3/ 4/ 3/ 4/ | 5/ #5/ 5/ #5/ 1 0 | ',100]
      ];
      for(const [kind,src,bpm]of tests){
        const notes=w.arrange(w.parse(src.repeat(4),60),0);
        const opts={root:60,bpm,song:{category:'流行'},sound:'reed',lead:88,backing:0,volume:62,expressive:true,meter:'4/4'};
        const plan=w.sound.timeline(notes,opts),seq=plan.sequence;
        const out=await w.bounce.render(plan,[],opts),l=out.getChannelData(0),r=out.getChannelData(1);
        const levels=[],starts=[],dips=[],pitch=[],pass=notes.length/4;
        for(let k=0;k<4;k++)levels.push(measure(l,r,seq[k*pass].playTime??seq[k*pass].time,k===3?plan.clock.total:(seq[(k+1)*pass].playTime??seq[(k+1)*pass].time)));
        for(const [j,a]of seq.entries()){
          if(a.n.m==null||a.continued)continue;
          const prev=seq[j-1],style=w.instruments.expression(seq,j);
          const b=a.playTime??a.time,d=a.playSeconds??a.seconds;
          const power=measure(l,r,b+d*.2,b+d*.74);
          if(j%pass===0)starts.push(power);
          if(prev&&prev.n.m!==null&&prev.phrase.number===a.phrase.number){
            const pb=prev.playTime??prev.time,pd=prev.playSeconds??prev.seconds;
            const former=measure(l,r,pb+.22*pd,pb+.68*pd);
            const valley=measure(l,r,b-.012,b+.012);
            dips.push(valley-(power+former)/2);
          }
          if(Math.abs(a.time-a.beat*60/bpm)>.0001)throw Error('early or late onset '+kind);
          if(!Number.isFinite(style.strength)||style.strength<.43||style.strength>1.78)throw Error('gain');
        }
        dips.sort((a,b)=>a-b);
        const fix=v=>+v.toFixed(2);
        lines[kind]={phraseDb:levels.map(fix),startingDb:starts.map(fix),span:fix(Math.max(...levels)-Math.min(...levels)),
          medianGap:fix(dips[Math.floor(dips.length/2)]),lowestGap:fix(dips[0]),
          seconds:plan.clock.total,peak:fix(l.reduce((a,b)=>Math.max(a,Math.abs(b)),0))};
      }
      const summary={songs:0,attacks:0,authored:0,breaths:0,answers:0,
        connected:0,runs:0,strongJumps:0,unmarked:0,unaligned:0,swells:0};
      const worst=[],failed=new Set();
      for(const s of w.library){
        const notes=w.arrange(w.parse(s.src,s.root,s.meter),0);
        const plan=w.sound.timeline(notes,{...s,song:s}),seq=plan.sequence;
        let prev,peak=0;
        for(const [i,e]of seq.entries()){
          if(e.n.m==null){prev=null;continue}
          if(e.continued)continue;
          const style=w.instruments.expression(seq,i);
          const a=e.phrase,known=e.emphasis.raw!=null||e.n.accent;
          summary.attacks++;
          if(known)summary.authored++;
          if(a.answer&&a.begin)summary.answers++;
          if(a.breath)summary.breaths++;
          if(style.join)summary.connected++;
          if(a.run)summary.runs++;
          if(a.opening>.45)summary.swells++;
          if(!Number.isFinite(style.strength+a.db))throw Error(s.id+' '+i);
          if(Math.abs(plan.clock.beat(e.time)-e.beat)>.00001){summary.unaligned++;failed.add(s.id);}
          const d=e.playSeconds??e.seconds;
          if(!known&&prev&&!prev.known&&a.number===prev.n&&d<=.29&&prev.d<=.29){
            const step=Math.abs(20*Math.log10(style.strength/prev.gain));
            if(step>5.75){summary.strongJumps++;failed.add(s.id);}
            peak=Math.max(peak,step);summary.unmarked++;
          }
          prev={gain:style.strength,n:a.number,d,known};
        }
        if(peak>0)worst.push([s.name,+peak.toFixed(2)]);
        summary.songs++;
      }
      return {summary,lines,failed:[...failed],worst:worst.sort((a,b)=>b[1]-a[1]).slice(0,12)};
    }""")
    path=OUT/('phrase-audio-before.json' if baseline else 'phrase-audio.json')
    path.write_text(json.dumps(content,ensure_ascii=False,indent=2),encoding='utf8')
    print(content,flush=True)
    if not baseline:
        s=content['summary']
        assert s['songs']==verify_catalog(p) and not s['unaligned']
        assert s['answers']>800 and s['connected']>10000 and s['strongJumps']==0
        assert content['lines']['answer']['span']>1.4 and content['lines']['turns']['span']>1.4
        assert content['lines']['fast']['medianGap']>-6 and content['lines']['legato']['medianGap']>-4
        for k,line in content['lines'].items():
            assert line['peak']<.84 and line['span']<4,(k,line)
