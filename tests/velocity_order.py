"""Compare accent direction to source velocity on adjacent attacks. No song render."""
import json
import sys
from browser_lab import lab,OUT

with lab() as p:
    data=p.evaluate("""async () => {
        const W=Wind, stats={};
        const add=(k,a,b)=>{
          const row=stats[k]??={pairs:0,opposite:0,significant:0,unchanged:0,wide:0};
          row.pairs++;
          const intended=19*Math.log10(b.raw/a.raw), diff=b.db-a.db;
          if(Math.abs(intended)>2){
            row.significant++;
            if(intended*diff<0)row.opposite++;
          }
          if(Math.abs(intended)<.25){
            row.unchanged++;
            if(Math.abs(diff)>3)row.wide++;
          }
        };
        for(const s of W.library){
          const ns=W.arrange(W.parse(s.src,s.root,s.meter),0);
          const line=W.sound.timeline(ns,{...s,song:s}).sequence;
          let last=null;
          for(const [i,x]of line.entries()){
            if(x.continued)continue;
            if(x.n.m==null || !x.emphasis?.raw || x.n.accent){last=null;continue;}
            const cur={raw:x.emphasis.raw,db:20*Math.log10(W.instruments.expression(line,i).strength)};
            if(last){
              add('all',last,cur);
              if(W.featured.some(e=>e.id===s.id))add('featured',last,cur);
              if(s.id==='pop-330')add('littleLuck',last,cur);
            }
            last=cur;
          }
        }
        return stats;
    }""")
    print(data)
    name='velocity-order'+('-before' if 'before' in sys.argv else '')+'.json'
    (OUT/name).write_text(json.dumps(data,indent=2),encoding='utf8')
    if 'before' not in sys.argv:
        assert data['all']['significant']>2500
        assert data['all']['opposite'] < .01*data['all']['significant']
        assert data['all']['wide'] < .03*data['all']['unchanged']
