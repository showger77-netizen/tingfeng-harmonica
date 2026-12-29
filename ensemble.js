/* Keep a single accompaniment on the written beat grid, independent of the lead. */
(() => {
  'use strict';
  const W=window.Wind,{pc,clamp}=W;
  const fixed={
    free:'_ G Bm7 Em7 Cadd9 Am7 Dsus4 G G7 Cadd9 G/B Em7 Am7·D7 G D/F# Em7 D7 D7 G Bm7 Em7 D Cmaj7 Am7 Dsus4 D7 G Bm7 Em7 D Cmaj7 Am7·D7 G G',
    star:'C F·C F·G G7·C C·F C·G7 C·F C·G7 C F·C F·G G7·C',
    ode:'C G C G7 C G C G7·C Dm C Dm G7 C G C G7·C',
    birthday:'_ C G7 G7 C C F C·G7 C',
    tiger:'C C C C F·C F·C G·C G·C',
    canon:'D A Bm F#m G D G A D·A Bm·F#m G·D G·A D·A Bm·F#m G·D G·A',
    'book-mary':'C C G7 C C C G7 C',
    'book-row':'C C C C C C G7 C',
    'book-bee':'C G7 C·F C C G7 C C G G7 C C C G7 C C',
    'book-bridge':'C C G7 C C C G7 C',
    'book-paint':'C G7 C G7·C G7·C G7 C G7·C',
    'book-spring':'_ C C C·G7 C C C·G7 C·F C·F F·G7 C',
    'book-turkish':'_ Am Am Am Am Em D7·Em B7 Em',
    'book-minuet':'G G C G Am G D7 D7 G G C G Am G D7 G',
    'book-brahms':'_ C C C C Dm Dm G7 C F C F C F C G7 C',
    'book-largo':'C C G·C G C C G7 C F C F·C Am F C F·C Am·G C C G·C G C C G7 C',
    elise:'_ Am Am E7 Am Am Am E7 Am'
  };
  const noteNames={C:0,D:2,E:4,F:5,G:7,A:9,B:11};
  const decodeRoot=(name,shift)=>pc(noteNames[name[0]]+(name[1]==='#'?1:name[1]==='b'?-1:0)+shift);
  function parseChord(token,shift=0){
    const [head,bottom]=String(token||'').replaceAll('♭','b').replaceAll('♯','#').split('/');
    const m=/^([A-G][#b]?)(.*)$/.exec(head);
    if(!m)return null;
    const root=decodeRoot(m[1],shift),type=m[2];
    const minor=/^m(?!aj)/.test(type);
    let offsets=type.includes('dim')?[0,3,6]:type.includes('sus2')?[0,2,7]:type.includes('sus')?[0,5,7]:[0,minor?3:4,7];
    if(type.includes('maj7')||type.includes('maj9'))offsets.push(11);
    else if(/7|^m?9/.test(type))offsets.push(10);
    if(type.includes('6'))offsets.push(9);
    if(type.includes('9'))offsets.push(type.includes('b9')?13:14);
    return {root,bass:bottom&&/^[A-G]/.test(bottom)?decodeRoot(bottom,shift):root,tones:offsets.map(n=>pc(root+n))};
  }
  function fromPart(encoded,shift,chords=false){
    const bytes=atob(encoded);
    let i=0,t=0,events=[];
    function variable(){
      let x=0,p=1;
      while(i<bytes.length){const v=bytes.charCodeAt(i++);x+=(v&127)*p;if(v<128)return x;p*=128;}
      return 0;
    }
    const offset=pc(shift+6)-6;
    while(i<bytes.length){
      t+=variable();const len=variable(),key=bytes.charCodeAt(i++),vel=bytes.charCodeAt(i++);
      if(chords){
        const root=pc(Math.floor(key/12)+shift),bass=pc(root+key%12);
        events.push({beat:t/24,len:len/24,chord:{root,bass,tones:W.chordTypes[vel].map(n=>pc(root+n))}});
        continue;
      }
      const k=key+offset,m=k<25?k+12:k>95?k-12:k;
      events.push({beat:t/24,len:len/24,m,v:vel/83});
    }
    return events;
  }
  function measures(notes){
    const bars=[];
    for(const n of notes){
      let b=bars.at(-1);
      if(!b||b.num!==n.measure){
        b={num:n.measure,beat:n.beat,len:0,meter:n.meter,notes:[]};
        bars.push(b);
      }
      b.len+=n.len;b.notes.push(n);
    }
    return bars;
  }
  // Viterbi over a small set of diatonic chords. Accent long/strong melody notes.
  function suggest(bars,root){
    const reference=pc(root);
    const candidates=['C','Dm','Em','F','G','Am','G7','E7'].map(k=>parseChord(k,reference));
    const result=[];
    let last=[];
    for(const [idx,bar] of bars.entries()){
      const e=bar.notes.filter(n=>n.m!==null);
      const weight=e.map(n=>Math.min(2,n.len)*(n.local<.001?1.55:1));
      last=candidates.map((chord,i)=>{
        let score=(i===0||i===5?.18:0)-(i===6?.25:i===7?.8:0);
        if(idx===bars.length-1&&(i===0||i===5))score+=.85;
        for(let j=0;j<e.length;j++){
          const m=pc(e[j].m),near=chord.tones.some(x=>pc(m-x)===1);
          score+=weight[j]*(chord.tones.includes(m)?1:near?-.52:-.04);
        }
        if(!idx)return {chord,i,score};
        let best=-Infinity,prev;
        for(const s of last){
          const step=pc(chord.root-s.chord.root);
          const change=(s.i===i?(e.length?.04:.65):step===5?.37:step===7?.22:step===2?.14:0);
          const val=s.score+change;
          if(val>best){best=val;prev=s;}
        }
        return {chord,i,prev,score:score+best};
      });
    }
    let p=last.reduce((a,b)=>a.score>b.score?a:b);
    while(p){result.push(p.chord);p=p.prev;}
    return result.reverse();
  }
  const EPS=1e-5;
  function rests(notes){
    const list=[];
    for(const n of notes){
      if(n.m!==null)continue;
      const prev=list.at(-1);
      if(prev&&Math.abs(prev.end-n.beat)<EPS)prev.end=n.beat+n.len;
      else list.push({start:n.beat,end:n.beat+n.len});
    }
    return list.filter(r=>r.end-r.start>=1.5-EPS);
  }
  function chart(song,bars,shift){
    const extra=W.interludes?.[song.id];
    if(extra?.[0])return fromPart(extra[0],shift,true);
    if(song.changes?.length){
      return song.changes.map(([beat,len,root,bass,tones])=>({beat,len,chord:{
        root:pc(root+shift),bass:pc(bass+shift),tones:tones.map(t=>pc(t+shift))}}));
    }
    const changes=song.chords||fixed[song.id]?.split(' '),items=[];
    if(changes)for(const [i,b]of bars.entries()){
      const group=(changes[i]||'_').split('·'),len=b.len/group.length;
      group.forEach((token,j)=>{
        const chord=parseChord(token,shift);
        if(chord)items.push({beat:b.beat+j*len,len,chord});
      });
    }
    return items;
  }
  function progression(notes,opts,song,part=[]){
    const bars=measures(notes),shift=opts.shift||0,root=opts.root??((song.root??60)+shift);
    const written=chart(song,bars,shift).filter(c=>c.len>EPS&&c.chord.tones.length).sort((a,b)=>a.beat-b.beat);
    // A dash or a missing chord in a lead sheet does not mean "mute the band".
    // Retain the exact boundaries of written changes, including pickups.
    const spans=[];
    let cursor=0;
    for(const [i,b]of bars.entries()){
      let t=b.beat;
      const stop=b.beat+b.len;
      while(t<stop-EPS){
        while(written[cursor]&&written[cursor].beat+written[cursor].len<=t+EPS)cursor++;
        const c=written[cursor],active=c&&c.beat<=t+EPS;
        const end=Math.min(stop,active?c.beat+c.len:c?.beat??stop);
        spans.push({beat:t,len:end-t,bar:i,meter:b.meter,pickup:i===0&&(opts.pickup??song.pickup),chord:active?c.chord:null});
        t=end;
      }
    }
    if(spans.every(s=>s.chord))return spans;
    // Use supporting piano pitches as evidence in the absence of chord symbols.
    const evidence=bars.map(b=>({...b,notes:b.notes.slice()}));
    let k=0;
    for(const e of part){
      while(k+1<bars.length&&bars[k+1].beat<=e.beat+EPS)k++;
      const local=e.beat-bars[k].beat;
      evidence[k].notes.push({m:e.m,local,len:clamp(e.len,.18,1)*(e.m<53?1.25:.65)});
    }
    const guesses=suggest(evidence,root);
    let gap=0,after=null;
    for(let i=spans.length-1;i>=0;i--){
      const s=spans[i];
      if(s.chord)after=s.chord;else s.after=after;
    }
    for(const [i,s]of spans.entries()){
      if(s.chord){gap=0;continue;}
      const prev=spans[i-1]?.chord,next=s.after;
      const b=evidence[s.bar],sounded=b.notes.some(n=>n.m!=null);
      let chord=guesses[s.bar];
      if(s.pickup&&next)chord=next;
      else if(s.len<1.3&&(prev||next))chord=prev||next;
      else if(!sounded){
        // Resolve a dominant into the next silent bar. For longer, unmarked rests
        // recall the most recent harmonic phrase instead of droning on one chord.
        const prior=spans[i-4];
        if(prev&&pc(prev.root-root)===4)chord=parseChord('Am',root);
        else if(prev&&pc(prev.root-root)===7)chord=parseChord('C',root);
        else if(gap>0&&prior&&prior.bar===s.bar-4)chord=prior.chord;
        else if(!prev&&next)chord=next;
        else if(gap>0)chord=parseChord(['C','Am','F','G'][gap%4],root);
        else if(prev)chord=prev;
        gap++;
      }else gap=0;
      s.chord=chord;s.inferred=true;delete s.after;
    }
    return spans;
  }
  function nearestTone(tones,target){
    return tones.map(p=>p+12*Math.round((target-p)/12)).reduce((a,b)=>Math.abs(a-target)<=Math.abs(b-target)?a:b);
  }
  // Revoice each chord around its predecessor. Keep the left hand below the lead.
  function voicings(changes){
    let last=[51,56,61];
    for(const c of changes){
      const a=c.chord.tones,options=[];
      const pitches=[];
      for(let m=45;m<=69;m++)if(a.includes(pc(m)))pitches.push(m);
      for(let i=0;i<=pitches.length-3;i++){
        const v=pitches.slice(i,i+3);
        let cost=v.reduce((sum,m,k)=>sum+Math.abs(m-last[k])+.55*Math.abs(m-[51,56,61][k]),0);
        if(v[2]-v[0]<6)cost+=4;
        if(!v.some(m=>pc(m)===a[1]))cost+=1.3;
        options.push({v,cost});
      }
      options.sort((a,b)=>a.cost-b.cost);
      c.tones=last=options[0]?.v||[48,55,60].map(t=>nearestTone(a,t));
      c.bass=34+pc(c.chord.bass-34);
    }
  }
  function pianoPattern(changes,opts,exercise,breaks){
    const events=[];
    let rest=0;
    for(const [i,c] of changes.entries()){
      const [num,den]=(c.meter||opts.meter).split('/').map(Number);
      const triple=num===3,compound=den===8&&num>3&&num%3===0;
      const {beat,len,bass,pickup,tones}=c;
      while(breaks[rest]?.end<=beat+EPS)rest++;
      const r=breaks[rest],silent=r&&r.start<beat+len*.55&&r.end>beat+len*.45;
      const final=i===changes.length-1,slow=opts.gentle||opts.bpm<=82;
      const [low,mid,high]=tones;
      const shade=(.96+.06*Math.sin(i*1.63))*(silent?1.19:final?.91:1);
      const add=(off,m,dur,v)=>{
        const clipped=Math.min(len-off,dur);
        if(clipped>.009)events.push({beat:beat+off,m,len:clipped,v:v*shade});
      };
      if(pickup&&len<=1.51){
        add(0,mid,len,.76);add(.023,high,len,.59);
        if(len>.8)add(len*.5,low,len,.48);
        continue;
      }
      add(0,bass,len,exercise?.6:pickup?.63:.86);
      if(exercise){
        for(let t=1;t<len-.04;t++)add(t,t%2?low:mid,.84,.42);
        continue;
      }
      const step=triple?len/3:compound?.5:len<1.8?len/2:opts.bpm>135?1:.5;
      add(.016,mid,Math.min(1.8,len),.58);
      if(final||len<1.5||i%3===0)add(.039,high,len,.55);
      // Leave space for the tune and answer longer breaths in the upper register.
      const notes=silent?[mid,high,low+12,high,mid,high+12,mid+12,high]:
        triple?[low,high,mid,low]:compound?[low,high,mid,high,low,low+12]:
        i%3===1?[low,high,mid,low+12,high,low,mid,high]:
        i%3===2?[mid,high,low+12,low,mid,high,mid,low]:
        [low,mid,high,low+12,high,mid,low,high];
      for(let j=1;j*step<len-.055;j++){
        if(!silent&&!triple&&!compound&&slow&&j%2&&j%8===(i%2?3:5))continue;
        if(final&&len<=4&&j*step>len*.61&&!silent)break;
        const t=step*j;
        const m=notes[(j-1)%notes.length];
        add(t,m,Math.max(.68,step*2.65),[.56,.69,.5,.74,.53,.61,.48,.66][(j-1)%8]);
        if((triple||t===2||compound&&t===1.5)&&!final)add(t+.022,m===low?high:low,step*1.78,.43);
      }
    }
    return events;
  }
  function fillPiano(original,pattern,changes,end,bpm){
    if(!original.length)return pattern;
    // Long pedal markings can outlast the audible sample by several beats.
    // Use an acoustic decay window for finding holes; keep original note lengths.
    const filled=original.slice();
    const decay=clamp((bpm||90)/38,1.25,3.1);
    let until=0,j=0,h=0;
    for(const e of [...original,{beat:end,len:0}]){
      const start=until,stop=e.beat,space=stop-start;
      if(space>.35||start===0&&space>.008){
        let cursor=start;
        const put=(t,m,len,v)=>{
          if(len<=.009)return;
          filled.push({beat:t,m,len,v,fill:true});cursor=Math.max(cursor,t+len);
        };
        while(j<pattern.length&&pattern[j].beat<start-EPS)j++;
        const gap=(a,b)=>{
          while(a<b-.009){
            while(h+1<changes.length&&changes[h+1].beat<=a+EPS)h++;
            const ch=changes[h],dur=Math.min(b-a,ch.beat+ch.len-a);
            if(dur<=EPS)break;
            put(a,ch.tones[h%2],dur,space>.85?.66:.48);
            a+=dur;
          }
        };
        for(;j<pattern.length&&pattern[j].beat<stop-.08;j++){
          const p=pattern[j],t=Math.max(start,p.beat);
          if((cursor===0||t-cursor>.26)&&t>cursor+EPS)gap(cursor,t);
          put(t,p.m,Math.min(p.len,stop-t),p.v*(space>1.15?1:.76));
        }
        if(cursor<stop-.24||cursor===start)gap(cursor,stop);
      }
      until=Math.max(until,e.beat+Math.min(decay,e.len));
    }
    return filled;
  }
  function addStrings(events,changes,breaks){
    // Common tones are tied through chord changes, so sustained strings never
    // restart just because an empty bar or a new phrase is encountered.
    const last=new Map();let j=0;
    for(const [i,c]of changes.entries()){
      if(c.len<.18)continue;
      while(breaks[j]?.end<=c.beat+EPS)j++;
      const r=breaks[j],interlude=r&&r.start<c.beat+c.len*.65&&r.end>c.beat+c.len*.35;
      const a=nearestTone([c.chord.root],51);
      const b=nearestTone([c.chord.tones[1]??c.chord.root],61);
      for(const [m,v]of [[a,.63],[b,.52]]){
        const prior=last.get(m),level=v*(interlude?1.24:1)*(.98+.06*Math.sin(i*.71));
        if(prior&&prior.len<7&&Math.abs(prior.beat+prior.len-c.beat)<EPS&&Math.abs(prior.v-level)<.12){
          prior.len+=c.len;continue;
        }
        const e={beat:c.beat,m,len:c.len,v:level,voice:'strings'};
        events.push(e);last.set(m,e);
      }
    }
  }
  // Write a single arrangement on the score grid. The keyboard and guitar
  // trade space. The bass follows inversions, and percussion follows the bar
  // instead of restarting whenever a chord changes.
  function rhythmSection(events,changes,notes,opts,song,breaks){
    const folk=['民谣','民歌','童谣'].includes(song.category);
    const chamber=song.category==='古典',film=song.category==='影视';
    const tempo=opts.bpm;
    // Fast triple meters are often felt in one. At 96 written quarter
    // notes/minute, 3/8 has 64 such pulses, not 192 separate backbeats.
    // The score, piano and metronome keep all three written subdivisions.
    function feel(meter){
      const [n,d]=meter.split('/').map(Number),pulse=W.rhythm.grid(meter).pulse;
      const inOne=n===3&&tempo/pulse>=156;
      return {n,d,pulse,inOne,lyrical:film||folk||chamber||tempo<77||inOne};
    }
    const base=feel(opts.meter);
    const bars=measures(notes);
    const written=!!W.pianoParts?.[song.id],bridge=new Set();
    const tpb=tempo/60;
    const startOf=i=>Math.max(0,i-(song.pickup?1:0));
    const add=(voice,beat,len,m,v)=>{
      if(len>.009&&v>.005)events.push({voice,beat,len,m,v});
    };
    let key=0;
    for(const e of events){
      if(e.voice)continue;
      while(key+1<bars.length&&bars[key+1].beat<=e.beat+EPS)key++;
      if(e.bridge){bridge.add(key);continue;}
      // Leave room below middle C for the bass, particularly on recorded tracks.
      if(e.m<47&&(!changes[0].pickup||key!==0))e.v*=chamber?.88:.61;
      else if(!chamber)e.v*=folk?.74:written?.88:.84;
    }
    let rest=0;
    for(const [i,c]of changes.entries()){
      const {beat,len,pickup,bar,chord,tones}=c;
      const {d,pulse,inOne,lyrical}=c.meter?feel(c.meter):base;
      while(breaks[rest]?.end<=beat+EPS)rest++;
      const r=breaks[rest],inBreak=r&&r.start<beat+len*.7&&r.end>beat+len*.3;
      const melody=bars[bar].notes.filter(x=>x.m!=null&&!x.hold);
      const open=inBreak||melody.length<=2;
      const answer=inBreak&&!bridge.has(bar);
      const last=i===changes.length-1;
      const phase=startOf(bar)%8;
      const density=bridge.has(bar)?.52:open?1:written?.74:.86;
      const power=(.9+.115*Math.sin(Math.PI*phase/7))*(last?.83:1);
      if(!pickup&&len>=.32){
        const root=29+pc(chord.bass-29),fifth=nearestTone([chord.tones[2]??chord.root],root+4);
        const lift=pulse*2;
        const split=len>lift+.51&&!last&&!chamber;
        const strong=written?.62:chamber?.48:.70;
        add('bass',beat,Math.min(split?lift*.93:len*.88,2.6*tpb),root,strong*power);
        if(split){
          const passing=phase%2&&chord.root===chord.bass?fifth:root;
          add('bass',beat+lift,Math.min((len-lift)*.87,2.4*tpb),passing,strong*power*.79);
        }
      }
      if(chamber&&!answer||len<.24)continue;
      const [lo,mid,top]=tones;
      const guitar=(offset,m,hold,v)=>{
        add('guitar',beat+offset,Math.min(len-offset,hold),m,v*power*density*(folk?1.09:1));
      };
      if(pickup){
        if(len>.7)guitar(len*.5,top,len,.43);
        continue;
      }
      if(answer){
        // A short answering phrase stays inside the breath and resolves before
        // the next harmonica entry. Do not double a written BRIDGE melody.
        const start=Math.max(0,r.start-beat),stop=Math.min(len,r.end-beat);
        const order=phase%2?[mid+12,lo+12,top,mid,lo+12]:[top,lo+12,mid+12,top,lo+12];
        const step=tempo>128?1:d===8?.5:.5;
        for(let j=0,t=start+.035;t<stop-.12;t+=step,j++){
          if(j%6===3)continue;
          guitar(t,order[j%5],Math.min(stop-t,step*(j%3===2?2:1.3)),j%3===0?.8:.68);
        }
      }else if(inOne){
        // One soft pluck after the bass. Open phrases may answer on the
        // third subdivision. Anchor both to the bar even on a chord change.
        const origin=bars[bar].beat-beat;
        const t=origin+pulse;
        if(t>=-EPS&&t<len-.08&&!last&&(!written||open||phase%2))
          guitar(Math.max(0,t),phase%2?mid:top,pulse*1.55,.61);
        const reply=origin+pulse*2;
        if(reply>=-EPS&&reply<len-.08&&open&&phase%4===2&&!last)
          guitar(Math.max(0,reply),mid,pulse*.88,.47);
      }else if(!lyrical&&len>=1.25){
        // Soft upstrokes, rolled a string at a time, away from the downbeat.
        for(let t=pulse*.5,j=0;t<len-.12;t+=pulse,j++){
          if(tempo>125&&j%2===1||last&&j>0||written&&!open&&(j+phase)%2)continue;
          const strum=(j+phase)%2?[top,mid]:[mid,lo+12,top];
          for(const [k,m]of strum.entries())guitar(t+k*.014*tpb,m,.56*Math.min(1.5,pulse),.54-k*.055);
        }
      }else{
        const contour=phase%2?[mid,top,lo+12,mid]:[top,lo+12,mid,top];
        const step=folk?.5:d===8?.5:1;
        for(let t=step*.5,j=0;t<len-.08;t+=step,j++){
          if((!open||written)&&j%3===1||last&&j>=2)continue;
          guitar(t,contour[j%4],Math.min(1.2,step*1.72),j%2?.48:.59);
        }
      }
    }
    if(chamber)return;
    // Restrained kick, brushed backbeat and shakers. Leave the pickup, first
    // phrase of a ballad and final cadence unaccented.
    for(const [i,bar]of bars.entries()){
      const {n,pulse,inOne,lyrical}=bar.meter?feel(bar.meter):base;
      const barNo=startOf(i);
      if((!i&&changes[0].pickup)||i===bars.length-1||lyrical&&barNo<2)continue;
      const lift=(barNo%8<=1?.78:barNo%8>=6?1.02:.95)*(film?.56:folk?.67:lyrical?.77:1);
      const drum=(m,t,v,len)=>add('drums',bar.beat+t,Math.min(bar.len-t,len*tpb),m,v*lift);
      if(inOne){
        // A two-bar rocking pulse leaves the inner beats to the piano.
        // Keep the end of each four-bar group clear for a breath.
        const answer=barNo%2;
        drum(answer?38:36,0,answer?.62:.79,answer?.2:.29);
        if(barNo%4!==3&&(!film||barNo%4===2)&&bar.len>2*pulse+.04)
          drum(42,2*pulse,.36,.113);
        continue;
      }
      for(let j=0;j*pulse<bar.len-.04;j++){
        const t=j*pulse;
        if(j===0||j===2&&n!==3&&!lyrical)drum(36,t,j?.55:.78,.29);
        if(j%2===1||n===3&&j===2)drum(38,t,j===1?.72:.57,.2);
        if(!film||barNo%8>3){
          const up=t+(pulse===1.5?1:pulse*.5);
          if(up<bar.len-.04)drum(42,up,.4+.12*Math.cos(j*3.05+i*.7),.113);
          if(!lyrical&&tempo<124)drum(42,t,.23+.04*(j%2),.074);
        }
      }
    }
  }
  function introduction(changes,notes,opts,clock){
    if(opts.a!=null||opts.b!=null||!changes.length)return null;
    const first=notes.find(n=>n.m!==null);
    if(!first)return null;
    const grid=W.rhythm.grid(notes[0].meter||opts.meter),beatSec=clock.lead;
    // A written lead-in is already accompanied. Complete a short pickup to a
    // bar, never moving it onto a downbeat or adding a second long introduction.
    if(clock.at(first.beat)>=1.3-EPS)return null;
    const barEnd=notes.find(n=>n.bar);
    const pickup=opts.pickup?barEnd.beat+barEnd.len:0;
    let length=grid.length-pickup;
    while(length*beatSec<1.3)length+=grid.length;
    while(length*beatSec>4.75&&length>grid.pulse+EPS)length-=grid.pulse;
    if(length<.05)return null;
    const c=changes[0],events=[];
    const {tones:[low,mid,top],bass,chord}=c;
    const add=(t,m,len,v,voice)=>{
      if(t>=length-.014)return;
      events.push({beat:t-length,m,len:Math.min(length-t,len),v,voice});
    };
    // Anchor every subdivision to the meter. A 1/4-beat pickup shortens the
    // final gesture instead of speeding up every preceding eighth note.
    let step=grid.compound?grid.unit:grid.pulse/2;
    if(step*beatSec<.17||length/step>12)step=grid.pulse;
    while(step*beatSec<.14||length/step>12)step*=2;
    const times=[];
    for(let t=step;t<length-.0001;t+=step)if((length-t)*beatSec>=.105)times.push(t);
    add(0,bass,length,.8);
    add(Math.min(.04,step*.1),mid,length,.61);
    add(.08,top,length*.72,.53);
    if(opts.song?.category!=='练习'){
      add(0,nearestTone([chord.root],49),length,.58,'strings');
      add(0,nearestTone([chord.tones[1]??chord.root],57),length,.51,'strings');
      add(0,29+pc(chord.bass-29),length*.86,.54,'bass');
    }
    // Echo the contour of the first few notes on tones of the opening chord.
    // Let the last note settle below the lead, with room for its onset.
    const motif=[];
    for(const n of notes){
      if(n.m!==null&&!n.hold)motif.push(n.m);
      if(motif.length===5)break;
    }
    const upper=clamp(Math.max(top,first.m-6),59,73);
    const tones=[];
    for(let m=low;m<=upper+3;m++)if(chord.tones.includes(pc(m)))tones.push(m);
    if(!tones.length)tones.push(low,mid,top);
    let last=first.m>69?low:mid;
    for(const [i,t]of times.entries()){
      const delta=motif[(i+1)%motif.length]-motif[i%motif.length];
      const direction=delta?Math.sign(delta):i%2?-1:1;
      const target=last+direction*clamp(Math.abs(delta)*.87+2,3,7);
      const pool=tones.filter(m=>m!==last),choice=pool.length?pool:tones;
      const final=i===times.length-1;
      const m=final?nearestTone(chord.tones,upper):choice.reduce((a,b)=>Math.abs(a-target)<Math.abs(b-target)?a:b);
      const onPulse=Math.abs(t/grid.pulse-Math.round(t/grid.pulse))<EPS;
      const guitar=!onPulse&&opts.song?.category!=='练习'&&opts.song?.category!=='古典'&&i%3!==2;
      const v=final?.46:onPulse?.72:.62;
      add(t,m,step*(onPulse?1.8:1.45),v*(.94+.095*Math.sin(Math.PI*t/length)),guitar?'guitar':undefined);
      last=m;
    }
    return {beats:length,events:events.sort((a,b)=>a.beat-b.beat)};
  }
  function arrangePart(notes,opts,song,plan){
    const data=W.pianoParts?.[song.id],extra=W.interludes?.[song.id],breaks=rests(notes);
    const original=data?fromPart(data,opts.shift||0):[];
    // A written instrumental interlude belongs to the accompaniment.
    // Its pitches also guide voicing when the lead has multi-bar rests.
    const bridge=(!song.user&&Array.isArray(song.pianoBridge)?song.pianoBridge:[]).map(([beat,len,pitch])=>({
      beat,len,m:pitch+(opts.shift||0),v:len>=1 ? .78 : .68,bridge:true
    }));
    const changes=progression(notes,opts,song,bridge.length?
      [...original,...bridge].sort((a,b)=>a.beat-b.beat):original);
    voicings(changes);
    plan.intro=introduction(changes,notes,opts,plan.clock);
    const exercise=song.category==='练习';
    const pattern=pianoPattern(changes,opts,exercise,breaks);
    const events=fillPiano(original,pattern,changes,notes.at(-1).beat+notes.at(-1).len,opts.bpm||song.bpm);
    for(const note of bridge){
      const same=events.find(e=>Math.abs(e.beat-note.beat)<.04&&e.m===note.m);
      if(same)Object.assign(same,note);else events.push(note);
    }
    if(extra?.[1]){
      const present=new Set(events.filter(e=>!e.fill).map(e=>Math.round(8*e.beat)*128+e.m));
      for(const e of fromPart(extra[1],opts.shift||0)){
        if(present.has(Math.round(8*e.beat)*128+e.m))continue;
        events.push({...e,bridge:true,v:e.v*.83});
      }
    }
    // Bring the piano out in rests, and soften dense writing under the lead.
    events.sort((a,b)=>a.beat-b.beat);
    let first=0,last=0,j=0;
    for(const e of events){
      while(breaks[j]?.end<=e.beat+EPS)j++;
      const r=breaks[j],interlude=r&&r.start<=e.beat+EPS;
      while(events[first]?.beat<e.beat-.72)first++;
      while(events[last]?.beat<e.beat+.72)last++;
      const balance=clamp(Math.sqrt(5/Math.max(1,last-first)),.58,1.16)*(opts.bpm>=125?.94:1);
      const velocity=e.v;
      e.v=clamp(velocity**.8*balance*(interlude?1.17:1)*(e.m<42?.9:1),.23,1.24);
    }
    if(!exercise){
      addStrings(events,changes,breaks);
      rhythmSection(events,changes,notes,opts,song,breaks);
    }
    return events.sort((a,b)=>a.beat-b.beat);
  }
  const sourceFor=song=>song.reference&&W.scoreReference(song.reference)||song;
  function info(song={}){
    song=sourceFor(song);
    if(song.pianoBridge?.length)return '按原谱接奏钢琴间奏 · 其余自动配奏';
    if(W.interludes?.[song.id]?.[1])return '原谱钢琴与间奏声部 · 缺拍处补配';
    if(W.pianoParts?.[song.id])return '原谱钢琴声部 · 缺拍处补配';
    if(song.changes?.length)return '按谱面和弦配奏 · 空段自动补配';
    if(song.chords?.length)return '按谱面和弦配奏 · 空段自动补配';
    if(fixed[song.id])return '听风编配的钢琴和弦';
    if(song.category==='练习')return '轻钢琴节拍';
    return '根据旋律推测和弦与间奏';
  }
  function arrange(notes,opts,plan){
    if(!notes.length||!plan.sequence.length)return [];
    const source=sourceFor(opts.song||{});
    // Decide the accompaniment at the score's own pace. Slowing practice must
    // stretch the same written parts, never trigger a denser piano pattern,
    // an extra fill, or a change in the balance of the players. The count-in
    // still uses plan.clock, so it leaves a comfortable preparation interval.
    const bpm=W.timing?.base(source)||source.bpm||opts.arrangementBpm||opts.bpm||90;
    const settings={...opts,bpm,song:source,shift:opts.song?.reference?opts.root-source.root:opts.shift};
    const events=arrangePart(notes,settings,source,plan);
    // Form contiguous intervals in the written score. A-B and first / second endings
    // can start or stop mid-chord. Re-strike just the portion still sounding.
    const segments=[];
    let prev=-2;
    for(const s of plan.sequence){
      if(s.i!==prev+1)segments.push({start:s.n.beat,offset:s.beat});
      segments.at(-1).end=s.n.beat+s.n.len;
      prev=s.i;
    }
    const out=[];
    for(const {start,offset,end} of segments)for(const e of events){
      if(e.beat>=end-.0001)break;
      const a=Math.max(start,e.beat),b=Math.min(end,e.beat+e.len);
      if(e.voice==='drums'&&e.beat<start-EPS)continue;
      if(b-a>.009)out.push({...e,beat:offset+a-start,len:b-a});
    }
    // A seek into a held chord may move several formerly separate attacks to beat 0.
    return out.sort((a,b)=>a.beat-b.beat);
  }
  W.ensemble={arrange,info,parseChord,progression,rests};
})();
