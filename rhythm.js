/* Meter and articulation are computed in written beats, before any playback
   offsets. Keep a pickup weak, and never re-attack an already sounding tie. */
(() => {
  'use strict';
  const W=window.Wind,{clamp}=W;
  const EPS=.0002,near=(x,y)=>Math.abs(x-y)<EPS;
  function grid(meter){
    const [n,d]=meter.split('/').map(Number);
    const unit=4/d,compound=d===8&&n>3&&n%3===0;
    const count=compound?n/3:n,pulse=compound?unit*3:unit;
    const secondary=count===4?2:count===2&&compound?1:count===5?3:count===7?4:count>=6?Math.ceil(count/2):-1;
    return {unit,pulse,count,length:unit*n,secondary,compound};
  }
  function weight(local,g,pickup=false){
    const p=local/g.pulse;
    if(pickup)return {name:'弱起',db:-2.25,rank:0};
    if(near(p,0))return {name:'强拍',db:2.16,rank:3};
    if(near(p,g.secondary))return {name:'次强拍',db:.67,rank:2};
    if(near(p,Math.round(p)))return {name:'弱拍',db:g.compound?-.74:-1.68,rank:1};
    return {name:g.compound?'弱拍':'弱位',db:g.compound?-2.05:-2.48,rank:0};
  }
  // A velocity list corresponds to successive attacks, not glyphs. Rests and
  // the second half of a tie cannot have a separate breath or velocity.
  function velocities(song,notes){
    const data=W.interludes?.[song?.id]?.[2];
    const v=data?Array.from(atob(data),c=>c.charCodeAt(0)):song?.velocities;
    if(!Array.isArray(v)||!v.length||v.length>5000||v.some(x=>!Number.isInteger(x)||x<1||x>127))return;
    if(notes.filter(n=>n.m!==null&&!n.hold).length!==v.length)return;
    return v;
  }
  // Across phrases, follow sustained melodic motion, not a single high note
  // or a sudden burst of short notes. Developed with Antigravity. Keep the
  // median window inside its own section and center each arc independently.
  function lineContour(lines){
    if(!Array.isArray(lines))return [];
    const n=lines.length,out=Array(n).fill(0);
    if(n<4)return out;
    const valid=p=>p&&p.end>p.start&&p.count>0&&[p.start,p.end,p.count,p.mean,p.high,p.last].every(Number.isFinite);
    const level=lines.map(p=>valid(p)?p.mean+.2*clamp(p.last-p.mean,-3,3):null);
    const base=[],clean=[];
    let gaps=0,pairs=0;
    for(let k=1;k<n;k++)if(level[k-1]!=null&&level[k]!=null){
      gaps+=clamp(lines[k].start-lines[k-1].end,0,4);pairs++;
    }
    const cut=clamp(2.1*gaps/Math.max(1,pairs),.9,2.4);
    function shape(s,e){
      if(e-s<2)return;
      let lo=Infinity,hi=-Infinity,min=Infinity,max=-Infinity,peak=s;
      const target=s+(e-s)*.65;
      for(let k=s;k<=e;k++){
        lo=Math.min(lo,base[k]);hi=Math.max(hi,base[k]);
        min=Math.min(min,clean[k]);max=Math.max(max,clean[k]);
        if(clean[k]>clean[peak]+1e-6||Math.abs(clean[k]-clean[peak])<=1e-6&&Math.abs(k-target)<Math.abs(peak-target))peak=k;
      }
      const strength=clamp((hi-lo-1.5)/6.5,0,1);
      if(!strength||max<=min)return;
      let mean=0;
      for(let k=s;k<=e;k++){
        const t=k===peak?1:k<peak?(k-s)/(peak-s):(e-k)/(e-peak);
        out[k]=.55*(clean[k]-min)/(max-min)+.45*t*t*(3-2*t);
        mean+=out[k];
      }
      mean/=e-s+1;
      for(let k=s;k<=e;k++)out[k]=clamp((out[k]-mean)*2.2*strength,-1.35,1.35);
    }
    for(let i=0;i<n;){
      if(level[i]==null){i++;continue;}
      let j=i;
      while(j+1<n&&level[j+1]!=null&&lines[j+1].start-lines[j].end<cut)j++;
      let start=i,high=-Infinity;
      for(let k=i;k<=j;k++){
        const x=level[k],a=k===i?x:level[k-1],b=k===j?x:level[k+1];
        base[k]=k===i||k===j?Math.min(a,x,b):clamp(x,Math.min(a,b),Math.max(a,b));
        clean[k]=base[k]+.35*clamp(x-base[k],-3,3);
        if(k-start>=3&&k<j&&high-clean[k-1]>=2&&clean[k-1]<=clean[k-2]&&
           clean[k-1]<clean[k]&&lines[k-1].last<=lines[k-1].mean+.5){
          shape(start,k-1);start=k;high=-Infinity;
        }
        high=Math.max(high,clean[k]);
      }
      shape(start,j);i=j+1;
    }
    // Zeroes (silence and neutral fragments) are anchors. Limit the other
    // side of a jump rather than bleeding dynamics into the new section.
    const step=1.149999;
    for(let k=1;k<n;k++)if(out[k])out[k]=clamp(out[k],out[k-1]-step,out[k-1]+step);
    for(let k=n-2;k>=0;k--)if(out[k])out[k]=clamp(out[k],out[k+1]-step,out[k+1]+step);
    return out;
  }
  // Shape a line across bar lines. Use a written rest, the end of a sustained
  // arrival or a return to a repeated passage to find a place to breathe.
  function phrases(sequence,g,opts){
    const sec=60/(opts.bpm||90),pulse=g.pulse;
    const attacks=sequence.filter(s=>s.n.m!=null&&!s.continued);
    const end=sequence.length?sequence.at(-1).beat+sequence.at(-1).len:0;
    const original=opts.song?.reference&&W.scoreReference(opts.song.reference);
    const song=original||opts.song;
    const intensity=song?.category==='练习' ? .35 : song?.velocities?.length ? .66 : 1;
    const time=a=>a.playTime??a.time??a.beat*sec,length=a=>a.playSeconds??a.seconds??a.dur*sec;
    const heard=new Map(),lines=[];
    const practice=song?.category==='练习',performed=!!original||!opts.song?.user&&!opts.song?.velocities;
    let start=0,number=0,airStart=0;
    for(let i=0;i<attacks.length;i++){
      const first=attacks[start],s=attacks[i],next=attacks[i+1];
      const tail=s.beat+s.dur,span=tail-first.beat;
      const gap=Math.max(0,(next?.beat??end)-tail);
      const elapsed=time(s)+length(s)-time(first),gapSeconds=next?time(next)-time(s)-length(s):gap*sec;
      const before=attacks[i-1];
      if(i===start||!s.n.f||before?.n.f?.d!==s.n.f.d||s.beat>before.beat+before.dur+.08)airStart=time(s);
      const long=s.dur>=pulse*1.48,barEnd=next&&near(next.n.local,0);
      const leap=next&&Math.abs(next.n.m-s.n.m)>=5;
      const room=span>=1.35*g.length||elapsed>=4.5;
      const naturalEnd=!next||next.i<=s.i||gap>=pulse*.72-EPS||gapSeconds>=.37-EPS;
      const follows=attacks[i+2];
      const resolution=next&&next.dur>=pulse*1.45&&gap<EPS&&
        (!follows||follows.beat>next.beat+next.dur+.05||next.dur>=pulse*2);
      const cadence=room&&!resolution&&(long&&(leap||barEnd||s.dur>=pulse*2)||gap>.1||barEnd&&span>g.length*1.9-EPS);
      const full=elapsed>=7.7&&barEnd||span>=g.length*4-EPS||elapsed>=10.5;
      // End one breath at an existing change of direction after a sustained
      // blow/draw. The next attack stays on its written beat, including pickups.
      const turnBreath=!!(room&&!resolution&&next?.n.f&&s.n.f&&s.n.f.d!==next.n.f.d&&
        time(s)+length(s)-airStart>=3.7&&length(s)>=.27&&gapSeconds<.09);
      if(!naturalEnd&&!cadence&&!full&&!turnBreath)continue;
      let high=-Infinity,low=Infinity,best=-Infinity,apex=start;
      const total=Math.max(.01,s.beat-first.beat);
      let tongueCount=0,sum=0,weight=0;
      for(let j=start;j<=i;j++){
        const m=attacks[j].n.m,d=length(attacks[j]);
        sum+=d*m;weight+=d;
        high=Math.max(high,m);low=Math.min(low,m);
      }
      // Shape each approach to its own melodic high point or sustained goal.
      // Two passes through a repeat can differ in color while keeping the beat.
      const center=.56+.105*Math.sin(first.n.m*.29+number*2.38);
      for(let j=start;j<=i;j++){
        const a=attacks[j],at=(a.beat-first.beat)/total;
        const climb=(a.n.m-low)/Math.max(5,high-low);
        const turning=j>start&&j<i&&a.n.m>attacks[j-1].n.m&&a.n.m>=attacks[j+1].n.m;
        const score=climb*1.28+(turning?.26:0)+Math.min(.6,a.dur/pulse*.31)+
          .12*(a.emphasis?.rank||0)-Math.abs(at-center)*1.55;
        if(score>best){best=score;apex=j;}
      }
      const focus=clamp((attacks[apex].beat-first.beat)/total,.22,.78);
      const motion=clamp((high-low)/6,.21,1)*clamp((i-start)/4,.2,1);
      // Recognize a returned musical idea by intervals and note spacing. A
      // raised answer, a changed ending and a literal repeat can all share it.
      const motive=attacks.slice(start,Math.min(start+6,i+1));
      const key=motive.map(a=>[a.n.m-first.n.m,Math.round((a.beat-first.beat)*24)]).join('/');
      const beforeCount=heard.get(key)||0;
      if(!practice&&motive.length>=4)heard.set(key,beforeCount+1);
      const answer=!!(beforeCount%2),returning=beforeCount>0&&!answer;
      const inflection=answer?-1.62:returning?.52:0;
      const phraseStart=time(first),phraseSpan=Math.max(.1,elapsed);
      lines.push({start:phraseStart,end:phraseStart+elapsed,count:i-start+1,high,mean:sum/weight,last:s.n.m,answer});
      const reEntry=start>0&&phraseStart-time(attacks[start-1])-length(attacks[start-1])>1.25;
      for(let j=start;j<=i;j++){
        const a=attacks[j],p=(a.beat-first.beat)/total;
        const rise=p<=focus,arc=rise?p/focus:(1-p)/(1-focus);
        const from=attacks[j-1],to=attacks[j+1];
        const begin=j===start,finish=j===i,peak=apex===j&&motion>.4;
        const forward=rise&&!peak&&!finish;
        const repeat=from&&from.n.m===a.n.m&&near(from.beat+from.dur,a.beat);
        const curve=(arc*arc*(3-2*arc)*2.92-1.27+(peak?.44:0)-(finish?.36:0))*motion;
        let db=(curve+(repeat&&!peak&&a.emphasis?.rank<=1?-.24:0))*intensity;
        // A recorded line already contains its own rise and fall. Keep a
        // little shape between repeated syllables without imposing two arcs.
        if(a.emphasis?.raw!=null)db*=performed?.74:.32;
        const seconds=length(a);
        const trailing=finish&&(!next||gapSeconds>.1);
        const automatic=a.emphasis?.raw==null&&!a.n.accent&&!a.n.performance&&!a.n.shaping;
        const written=a.n.accent||a.n.performance||a.n.shaping||(!performed&&a.emphasis?.raw!=null);
        const scale=written?0:automatic?intensity:.5*intensity;
        const run=!!(seconds<=.29&&((!begin&&length(from)<=.29&&near(from.beat+from.dur,a.beat))||
          (!finish&&length(to)<=.29&&near(a.beat+a.dur,to.beat))));
        // The pressure change lasts over the complete phrase, through short
        // notes and slides. Do not restart the crescendo at each downbeat.
        const pos=(time(a)-phraseStart)/phraseSpan;
        const opening=clamp(.14+.47*arc+.22*(a.n.m-low)/Math.max(4,high-low)+
          (peak?.16:0)+(answer?-.14:returning?.08:0)-(trailing?.12:0),0,1);
        db+=scale*(inflection*(.95+.14*Math.cos(Math.PI*pos))+(reEntry?.7*(arc-.6):0));
        // In a fast repeated figure alternate clear and light tongue strokes.
        // Leave downbeats, explicit accents and performed velocities alone.
        tongueCount=!begin&&repeat&&Math.max(seconds,length(from))<.28?tongueCount+1:0;
        const lightTongue=!!(automatic&&tongueCount%2&&a.emphasis?.rank<=1&&!peak);
        if(lightTongue)db-=.74*intensity;
        if(automatic&&run&&!begin&&length(from)<=.29&&from.emphasis?.raw==null&&!from.n.accent){
          const delta=db+(a.emphasis?.db||0)-(from.phrase?.db||0)-(from.emphasis?.db||0);
          const amount=Math.abs(delta);
          if(amount>3.15)db+=Math.sign(delta)*(3.15+1.02*Math.tanh((amount-3.15)/1.02)-amount);
        }
        // Approach an unmarked sustained ending at the previous breath level.
        // Use a soft knee so the downbeat can still have a small lift.
        let landing=false;
        if(automatic&&!begin&&trailing&&seconds>=.85&&!peak&&near(from.beat+from.dur,a.beat)){
          const jump=db+(a.emphasis?.db||0)-(from.phrase?.db||0)-(from.emphasis?.db||0);
          if(jump>.62){
            const rise=.62+.47*Math.tanh((jump-.62)/.47);
            db-=jump-rise;
            landing=jump-rise>.12;
          }
        }
        const vibrato=seconds<.58?0:clamp((seconds-.48)*1.28,0,1)*
          (trailing?1:peak?.95:finish?.81:seconds>1.21?.64:!to||to.dur<.49?.21:0);
        const role=finish?'收音':peak?'旋律高点':begin?'轻起':forward?'渐强':'渐弱';
        a.phrase=a.n.shaping||{number,begin,finish,peak,forward,role,db,trailing,vibrato,answer,returning,
          run,opening,airTime:time(a)-phraseStart,calm:practice,
          lightTongue,landing,turnBreath:finish&&turnBreath,
          release:trailing||!!(finish&&next&&next.i<=s.i),
          breath:finish&&!!next&&naturalEnd,turn:peak&&seconds>.68||finish&&seconds>.83};
      }
      start=i+1;number++;
    }
    if(practice)return;
    const contour=lineContour(lines);
    for(const a of attacks){
      // An imported part's written dynamics and a lesson copied from the
      // main player are already complete. Never shape the same note twice.
      if(a.n.shaping||a.n.performance||a.n.accent||!performed&&a.emphasis?.raw!=null)continue;
      const p=a.phrase,delta=contour[p.number]*(a.emphasis?.raw!=null?.55:1);
      p.lineDb=delta;p.db+=delta;
      p.opening=clamp(p.opening+.093*delta,0,1);
    }
    // Air pressure changes before the next reed speaks. Carry some of the
    // change over a connected pair instead of stepping at the bar line.
    // Keep the centre of each note and all written accents intact.
    const fixed=a=>a.n.accent||a.n.performance||a.n.shaping||!performed&&a.emphasis?.raw!=null;
    const level=a=>a.phrase.db+a.emphasis.db;
    for(let i=1;i<attacks.length;i++){
      const a=attacks[i-1],b=attacks[i],p=a.phrase,q=b.phrase;
      if(!a.n.f||!b.n.f||p.release||p.breath||
         !near(a.beat+a.dur,b.beat)||Math.abs(a.n.m-b.n.m)>7)continue;
      // Limit the join even with authored dynamics, especially when the
      // next attack is much shorter. Do not rewrite its pressure envelope.
      if(!a.n.shaping)p.nextSeconds=length(b);
      if(fixed(a)||fixed(b))continue;
      const same=a.n.m===b.n.m,turn=a.n.f.d!==b.n.f.d;
      // Fast unmarked runs can otherwise alternate between a very loud
      // downbeat and a very quiet weak syllable even on a single breath.
      const speed=clamp((.42-Math.max(length(a),length(b)))/.18,0,1);
      const delta=level(b)-level(a);
      if(speed&&a.emphasis.raw==null&&b.emphasis.raw==null&&Math.abs(delta)>3.1){
        const excess=Math.abs(delta)-3.1;
        q.db-=Math.sign(delta)*speed*(excess-.9*Math.tanh(excess/.9));
      }
      const carry=clamp(level(b)-level(a),-4,4)*(same?.17:turn?.24:.38);
      p.airOut=carry;q.airIn=-carry;
    }
  }
  function annotate(sequence,notes,opts){
    const baseGrid=grid(opts.meter||'4/4'),v=velocities(opts.song,notes);
    const values=[];
    let center=78,metricShare=1;
    const written=!opts.song?.reference&&(opts.song?.user||opts.song?.velocities);
    if(v){
      const sorted=v.slice().sort((a,b)=>a-b);
      // Preserve absolute p/ff dynamics of a supplied part, even when the whole
      // part is quiet. Dataset performances have different recording baselines.
      if(!written)center=sorted[Math.floor(v.length*.5)];
      const contrast=sorted[Math.floor(.9*v.length)]-sorted[Math.floor(.1*v.length)];
      // Performed dynamics take precedence over a synthetic downbeat.
      // For nearly flat MIDI tracks retain more metrical guidance.
      metricShare=written?(opts.song?.timing?.[1]==='source'?.10:.24):
        .58-.27*clamp((contrast-6)/23,0,1);
      let j=0;
      for(const [i,n]of notes.entries())if(n.m!==null&&!n.hold)values[i]=v[j++];
    }
    for(const s of sequence){
      const n=s.n;
      if(n.m===null)continue;
      const g=n.meter?grid(n.meter):baseGrid;
      const pickup=!!opts.pickup&&n.measure===1;
      const w=weight(n.local||0,g,pickup);
      let {name,db,rank}=w;
      const next=(Math.floor((n.local+EPS)/g.pulse)+1)*g.pulse;
      // A note tied over a stronger beat can carry the emphasis at its written onset.
      if(!pickup&&rank<=1&&n.local+s.dur>next+EPS){
        const into=weight(near(next,g.length)?0:next,g);
        if(into.rank>rank){
          db=into.rank===3?.98:into.rank===2?.35:-.45;name='切分';rank=2;
        }
      }
      const raw=values[s.i];
      if(!n.accent&&!written&&opts.song?.category!=='练习'){
        // Keep the bar audible without a separate attack accent on every syllable.
        const short=clamp((.67-s.seconds)/.43,0,1);
        db*=1-short*(raw==null?.19:.34);
      }
      // A moving line is carried by breath; heavy metric accents on each
      // eighth/sixteenth make fast runs sound like an independent click track.
      if(!n.accent&&!pickup&&s.seconds<.34){
        const light=clamp((.34-s.seconds)/.19,0,1);
        db*=1-(raw==null?.28:.45)*light;
      }
      if(raw!=null){
        const authored=clamp(19*Math.log10(raw/center),-5.3,4.7);
        db=db*metricShare*(1-Math.min(.68,Math.abs(authored)*.15))+authored*(written?1:.89);
        if(Math.abs(authored)>2.4)name=authored>0?'重音':'轻奏';
      }
      if(n.accent){db=Math.max(db,3.55);name='重音';rank=3;}
      if(s.continued){name='保持';db=0;rank=0;}
      s.emphasis=n.performance||{name,rank,db:clamp(db,-5.8,4.5),raw};
    }
    phrases(sequence,baseGrid,opts);
  }
  function analyze(ns,meter,bpm,timing){
    const issues=W.report(ns,meter);
    const attacks=ns.filter(n=>n.m!==null&&!n.hold);
    const pickup=W.hasPickup(ns,meter);
    const spans=[],dense=new Set();
    let start=0,fast=0,peak=0;
    for(let i=0;i<attacks.length;i++){
      const note=attacks[i];
      while(start<i&&note.beat-attacks[start].beat>=2-EPS)start++;
      peak=Math.max(peak,i-start+1);
      if(i){
        const delta=note.beat-attacks[i-1].beat;
        const dt=timing?(W.timing.lookup(timing[2],note.beat)-W.timing.lookup(timing[2],attacks[i-1].beat))*timing[0]/bpm:delta*60/bpm;
        if(dt<.145){fast++;dense.add(note.measure);}
        if(delta<=1.5)spans.push(dt*bpm/60);
      }
    }
    spans.sort((a,b)=>a-b);
    const step=spans[Math.floor(spans.length*.15)]??1;
    const maxBpm=Math.max(30,Math.min(60*step/.205,peak>=6?420/peak:240));
    const suggested=clamp(Math.round(Math.min(bpm*.86,Math.max(bpm*.52,maxBpm))),Math.min(30,bpm),bpm);
    return {issues,pickup,fast,dense:[...dense],peak,suggested};
  }
  function correction(ns,meter,bar,root=60){
    const group=ns.filter(n=>n.measure===bar),target=W.meterLength(group[0]?.meter||meter);
    if(!group.length)return;
    const len=group.reduce((sum,n)=>sum+n.len,0),delta=target-len;
    if(Math.abs(delta)<.001)return;
    const last=group.at(-1),copy=ns.map(n=>({...n}));
    let detail;
    if(delta>0&&!last.tie&&delta>=1/64){
      const at=ns.indexOf(last);copy[at].bar=false;
      copy.splice(at+1,0,{m:null,len:delta,degree:'0',bar:true});
      detail='末尾补 '+(+delta.toFixed(3))+' 拍休止';
    }else if(delta<0&&last.len+delta>=1/64&&!last.tie&&!last.hold){
      copy[ns.indexOf(last)].len+=delta;
      detail='末音缩短 '+(+(-delta).toFixed(3))+' 拍';
    }else{
      for(const n of copy)if(n.measure===bar){
        n.len*=target/len;
        if(n.len<1/64)return;
      }
      detail='按比例调整本小节时值';
    }
    const src=W.serialize(copy);
    try{
      const parsed=W.parse(src,root,meter);
      if(W.report(parsed,meter).some(([k])=>k===bar))return;
    }catch{return;}
    return {src,detail};
  }
  W.rhythm={grid,weight,annotate,velocities,analyze,correction,lineContour};
})();
