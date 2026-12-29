"""Audit phrase boundaries and measure actual audio at selected long notes.
Run with 'before' to save the baseline, with 'pack' to test the offline file.
"""
from catalog_manifest import verify_catalog
from browser_lab import lab, OUT
import json,sys

with lab() as p:
    result=p.evaluate("""async()=>{
      const W=Wind,examples=[],affected=new Set(),targets=new Set(['sky','always','free']);
      const totals={scores:0,cadences:0,jumps:0,landing:0,repeats:0,lightTongue:0,turns:0,maxDb:-10};
      const db=x=>20*Math.log10(Math.max(.000001,x));
      const capture=async(song,options,plan,previous,note)=>{
        const offset=previous.beat;
        const seq=plan.sequence.slice(previous.k,note.k+1).map(e=>({...e,beat:e.beat-offset}));
        const end=note.s.beat-offset+note.s.dur;
        const clock=W.timing.fromPoints(W.timing.cut(plan.clock.points,offset,offset+end));
        const env=await W.bounce.render({sequence:seq,end,clock},[],
          {...options,lead:88,volume:62,expressive:true,sound:'reed',backing:0});
        const left=env.getChannelData(0),right=env.getChannelData(1);
        const rms=(from,to)=>{
          let sum=0;
          const a=Math.round(from*env.sampleRate),b=Math.round(to*env.sampleRate);
          for(let j=a;j<b;j++)sum+=(left[j]**2+right[j]**2)*.5;
          return db(Math.sqrt(sum/(b-a)));
        };
        const start=(note.s.playTime??note.s.time)-(previous.s.playTime??previous.s.time),len=note.s.playSeconds??note.s.seconds;
        return {song:song.id,bar:note.s.n.measure-Number(!!song.pickup),
          difference:+db(note.style.strength/previous.style.strength).toFixed(2),
          between:+(rms(start+.04,start+.24)-rms(start*.2,start*.82)).toFixed(2),
          decay:+(rms(start+len*.81,start+len*.92)-rms(start+len*.29,start+len*.45)).toFixed(2)};
      };
      for(const song of W.library){
        const notes=W.arrange(W.parse(song.src,song.root,song.meter),0);
        const options={song,bpm:song.bpm,meter:song.meter,pickup:song.pickup,repeat:song.repeat};
        const plan=W.sound.timeline(notes,options);
        let prev;
        for(const [k,s] of plan.sequence.entries()){
          if(s.n.m==null||s.continued)continue;
          const style=W.instruments.expression(plan.sequence,k);
          const item={s,k,style,beat:s.beat},ph=s.phrase;
          if(ph.turnBreath)totals.turns++;
          const adjacent=prev&&Math.abs(prev.beat+prev.s.dur-s.beat)<.0001&&prev.s.phrase.number===ph.number;
          const sec=s.playSeconds??s.seconds,prevSec=prev?(prev.s.playSeconds??prev.s.seconds):0;
          if(adjacent&&sec>=.85&&ph.trailing&&!ph.peak&&s.emphasis.raw==null&&!s.n.accent){
            const difference=db(style.strength/prev.style.strength);
            totals.cadences++;
            totals.maxDb=Math.max(totals.maxDb,difference);
            if(difference>3){totals.jumps++;affected.add(song.id);}
            if(ph.landing)totals.landing++;
            if(targets.has(song.id))examples.push(await capture(song,options,plan,prev,item));
          }
          if(adjacent&&prev.s.n.m===s.n.m&&Math.max(sec,prevSec)<.28&&
               s.emphasis.raw==null&&s.emphasis.rank<=1){
            totals.repeats++;if(ph.lightTongue)totals.lightTongue++;
          }
          if((ph.lightTongue||ph.landing)&&(s.emphasis.raw!=null||s.n.accent))throw Error(song.id+' changed written velocity');
          prev=item;
        }
        totals.scores++;
      }
      totals.songsWithJumps=affected.size;
      return {totals,examples,jumpIds:[...affected]};
    }""")
    before='before' in sys.argv
    name='cadence-before' if before else 'cadence'
    print(result,flush=True)
    (OUT/(name+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
    if not before:
        t=result['totals']
        assert t['scores']==verify_catalog(p) and not t['jumps'] and t['landing']>80 and t['lightTongue']>500 and t['turns']>5
        assert all(v['decay']<-2.5 for v in result['examples'])
