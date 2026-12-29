/* Web Audio scheduling, sustained ties and independent metronome. */
(() => {
  'use strict';
  const W=window.Wind;
  let ctx, master, bus, preview, waveform, lastVolume=.64;
  function init() {
    if(!ctx){
      ctx=new AudioContext();
      W.instruments.prepare(ctx);
      master=W.instruments.output(ctx,ctx.destination);
      master.gain.value=lastVolume;
      const re=new Float32Array(10),im=new Float32Array([0,1,.31,.17,.12,.08,.03,.015,.02,.008]);
      waveform=ctx.createPeriodicWave(re,im);
    }
    if(ctx.state==='suspended')ctx.resume();
    return ctx;
  }
  function volume(v) {
    lastVolume=v;
    if(master)master.gain.setTargetAtTime(v,ctx.currentTime,.015);
  }
  function silence(g,transition=0) {
    if(!g||!ctx)return;
    const now=ctx.currentTime;
    g.gain.cancelScheduledValues(now);
    if(transition){
      g.gain.setValueAtTime(g.gain.value,now);
      g.gain.linearRampToValueAtTime(0,now+transition);
    }else g.gain.setTargetAtTime(0,now,.004);
    setTimeout(()=>g.disconnect(),45);
  }
  function tone(output,m,when,duration,kind='reed',gain=.34) {
    if(m===null||m<21||m>110||duration<.003)return;
    if(W.instruments.isHarp(kind))return W.instruments.reed(output,m,when,duration,false,{},waveform,kind);
    const oscillator=ctx.createOscillator(),amp=ctx.createGain();
    if(kind==='reed'||kind==='synth')oscillator.setPeriodicWave(waveform);else oscillator.type=kind;
    const hz=440*2**((m-69)/12);
    oscillator.frequency.setValueAtTime(hz,when);
    const t=Math.min(.024,duration*.17);
    amp.gain.setValueAtTime(.00001,when);
    amp.gain.linearRampToValueAtTime(gain,when+t);
    amp.gain.linearRampToValueAtTime(gain*.88,when+duration-Math.min(duration*.32,.055));
    amp.gain.linearRampToValueAtTime(.00001,when+duration);
    oscillator.connect(amp);amp.connect(output);
    oscillator.start(when);oscillator.stop(when+duration+.004);
  }
  function click(output,when,accent=false) {
    tone(output,accent?91:84,when,.048,'sine',accent?.38:.21);
  }
  function testTone(m,kind='reed',duration=.54,style) {
    init();silence(preview);preview=ctx.createGain();preview.connect(master);
    if(style&&W.instruments.isHarp(kind)){
      preview.gain.value=.88;
      W.instruments.reed(preview,m,ctx.currentTime+.006,duration,true,style,waveform,kind);
    }else tone(preview,m,ctx.currentTime+.006,duration,kind);
  }
  function testClip(samples,start,end,rate=22050){
    const a=Math.max(0,Math.floor(start*rate)),b=Math.min(samples.length,Math.ceil(end*rate));
    if(!(b>a))return;
    init();silence(preview);
    const clip=ctx.createBuffer(1,b-a,rate);
    clip.copyToChannel(samples.subarray(a,b),0);
    const source=ctx.createBufferSource(),level=ctx.createGain(),t=ctx.currentTime+.007;
    source.buffer=clip;
    const fade=Math.min(.012,clip.duration*.2);
    level.gain.setValueAtTime(0,t);
    level.gain.linearRampToValueAtTime(1,t+fade);
    level.gain.setValueAtTime(1,t+clip.duration-fade);
    level.gain.linearRampToValueAtTime(0,t+clip.duration);
    source.connect(level);level.connect(master);
    preview=level;
    source.onended=()=>{source.disconnect();level.disconnect();};
    source.start(t);
  }
  // Only the solo follows consonant/vowel timing. Piano, click, printed
  // notation and A–B coordinates stay on the measured song clock.
  function timeSolo(sequence,notes,opts,clock){
    const song=opts.song,ref=song?.reference||song?.id;
    const data=W.voiceTiming?.[ref]||W.worldVoiceTiming?.[ref];
    if(!data||!sequence.length)return;
    const bytes=atob(data),ordinal=[];
    let count=0;
    for(const [i,n] of notes.entries())if(n.m!=null&&!n.hold)ordinal[i]=count++;
    if(bytes.length!==2*count)return;
    // Offsets were measured at the library tempo. A recording calibration
    // rescales the whole performance, including consonants and releases.
    const base=W.timing.record?.({id:ref})?.[0]??W.timing.base(song);
    const scale=.002*base/(opts.bpm||song.bpm||base);
    const delta=i=>((bytes.charCodeAt(i)+128)%256-128)*scale;
    const attacks=sequence.filter(x=>x.n.m!=null&&!x.continued);
    for(const [j,s] of attacks.entries()){
      const k=ordinal[s.i],prev=attacks[j-1],next=attacks[j+1];
      const d=k==null||!j?0:delta(k*2);
      s.playTime=s.time+W.clamp(d,-.31*(s.time-(prev?.time||0)),.31*((next?.time??clock.total)-s.time));
      s.playBeat=clock.beat(s.playTime);
    }
    for(const [j,s] of attacks.entries()){
      const next=attacks[j+1],k=ordinal[s.i];
      const end=s.time+s.seconds,until=next?.playTime??clock.total;
      const tied=next&&Math.abs(s.beat+s.dur-next.beat)<.0001;
      const clip=!next&&opts.b!=null;
      const release=tied?until:end+(clip||k==null?0:delta(k*2+1));
      const stop=W.clamp(release,s.playTime+Math.min(.048*scale/.002,(until-s.playTime)*.65),until);
      s.playSeconds=stop-s.playTime;
      s.playStop=clock.beat(stop);
    }
    let start;
    for(const s of sequence){
      if(!s.continued)start=s;
      else if(start?.playStop!=null)s.playStop=start.playStop;
    }
  }
  function timeline(notes,opts={}) {
    const {a=null,b=null,repeat,pickup=false,meter='4/4'}=opts;
    let sequence=[],end=0,second=false;
    const inside=a!=null&&b!=null;
    const from=inside?a:0,to=inside?b:notes.length-1;
    const offsets=pickup?1:0;
    const restart=repeat?notes.findIndex(n=>n.measure-offsets===repeat[0]):-1;
    for(let i=from;i<=to;i++){
      const n=notes[i];
      sequence.push({i,n,beat:end,len:n.len,dur:n.len,continued:false});
      end+=n.len;
      if(!inside&&restart>=0&&n.measure-offsets===repeat[1]&&n.bar&&!second){
        second=true;i=restart-1;
      }else if(!inside&&second&&repeat&&n.measure-offsets===repeat[1]-1&&n.bar){
        while(notes[i+1]&&notes[i+1].measure-offsets===repeat[1])i++;
      }
    }
    for(let j=sequence.length-2;j>=0;j--) {
      const current=sequence[j],next=sequence[j+1];
      if(current.n.tie && next.n.m===current.n.m && next.i===current.i+1) {
        next.continued=true;
        current.dur+=next.dur;
      }
    }
    const clock=W.timing.make(sequence,end,opts);
    for(const s of sequence){
      s.time=clock.at(s.beat);s.seconds=clock.span(s.beat,s.dur);
    }
    timeSolo(sequence,notes,opts,clock);
    W.rhythm.annotate(sequence,notes,opts);
    // Re-anchor clicks at each written bar, even after a pickup, an A-B cut,
    // or an irregular measure in a literal transcription.
    const normalGrid=W.rhythm.grid(meter);
    const {pulse:interval,length:measureLength}=sequence[0]?.n.meter?W.rhythm.grid(sequence[0].n.meter):normalGrid;
    const pickupEnd=pickup?notes.find(n=>n.bar):null;
    const pickupBeats=pickupEnd?pickupEnd.beat+pickupEnd.len:0;
    const pulses=[];
    for(const s of sequence){
      const n=s.n,local=n.local??s.beat;
      const weak=pickup&&n.measure===1,anchor=weak?pickupBeats:0;
      const pulse=(n.meter?W.rhythm.grid(n.meter):normalGrid).pulse;
      const start=anchor+Math.ceil((local-anchor-.00001)/pulse)*pulse;
      for(let t=start;t<local+s.len-.00001;t+=pulse){
        pulses.push({beat:s.beat+Math.max(0,t-local),accent:!weak&&Math.abs(t)<.00001});
      }
    }
    const breaks=W.ensemble?.rests(sequence.map(s=>({m:s.n.m,beat:s.beat,len:s.len})))||[];
    for(const r of breaks)r.kind=r.start<.001?'前奏':end-r.end<.001?'尾奏':'间奏';
    return {sequence,end,clock,pulses,interval,measureLength,pickupBeats,breaks};
  }
  function indexAt(seq,beat) {
    let lo=0,hi=seq.length-1;
    while(lo<hi){
      const mid=Math.ceil((lo+hi)/2);
      if(seq[mid].beat>beat+.00001)hi=mid-1;else lo=mid;
    }
    return lo;
  }
  function firstVoice(seq,beat,clock) {
    const after=clock.at(beat)+.002;
    for(let j=0;j<seq.length;j++){
      const s=seq[j];
      if(s.continued||s.n.m===null)continue;
      const stop=s.playStop??(s.beat+s.dur);
      if(stop>beat&&clock.at(stop)>after)return j;
    }
    return seq.length;
  }
  class Player{
    constructor(onTick=()=>{},onStop=()=>{}) {
      this.onTick=onTick;this.onStop=onStop;this.playing=false;
      this.pos=0;this.minBeat=0;this.leadMin=0;
      this.picked=-1;this.resumeVoice=null;this.floor=0;
      this.timer=0;this.plan={sequence:[],end:0};
    }
    set(notes,opts) {
      this.pause();
      this.pos=0;this.preLeft=0;this.paused=false;this.activeIntro=null;
      this.picked=0;this.resumeVoice=null;this.floor=0;
      this.notes=notes;this.opts=opts;
      this.arrangementBpm=opts.bpm;
      this.retime(opts.bpm);
    }
    retime(bpm){
      const {notes,opts}=this;
      if(this.playing&&opts.bpm===bpm)return;
      const pending={...opts,bpm,arrangementBpm:this.arrangementBpm};
      // Build the replacement while the old bus is still sounding. Anchor the
      // new clock to the position *after* this work, even on a long score.
      const next=timeline(notes,pending);
      const part=opts.meter&&W.ensemble?W.ensemble.arrange(notes,pending,next):[];
      if(this.playing&&ctx.currentTime-this.start>=this.plan.clock.total)this.update();
      const was=this.playing;
      let anchor;
      if(was){
        anchor=ctx.currentTime;
        const position=this.plan.clock.beat(anchor-this.start);
        this.pos=W.clamp(position,this.minBeat,this.plan.end);
        const voice=W.clamp(position,this.leadMin,this.plan.end);
        this.resumeVoice=voice<this.pos?{pos:this.pos,beat:voice}:null;
        this.preLeft=W.clamp(this.minBeat-position,0,this.preroll);
        // Retain any unspent startup lookahead, never insert another one.
        anchor=Math.max(anchor,this.start+this.plan.clock.at(Math.min(this.pos-this.preLeft,voice)));
        this.playing=false;this.paused=true;
        clearInterval(this.timer);
      }
      opts.bpm=bpm;
      this.plan=next;this.part=part;
      if(was)this.play(false,anchor);
    }
    mix(lead,backing,expressive=true){
      this.opts.lead=lead;this.opts.backing=backing;this.opts.expressive=expressive;
      if(this.playing){
        const t=ctx.currentTime;
        for(const [node,value]of [[this.leadGain,lead],[this.backGain,backing]]){
          const param=node.gain;
          if(param.cancelAndHoldAtTime)param.cancelAndHoldAtTime(t);
          else {const now=param.value;param.cancelScheduledValues(t);param.setValueAtTime(now,t);}
          param.linearRampToValueAtTime(value/100,t+.028);
        }
      }
    }
    get beat(){
      if(!this.playing)return this.pos;
      const val=this.plan.clock.beat(ctx.currentTime-this.start);
      return Math.min(this.plan.end,Math.max(this.minBeat,val));
    }
    get remainingPre(){
      if(!this.playing||!this.preroll)return 0;
      // The short scheduling lookahead is not an extra musical pulse.
      return W.clamp(this.minBeat-this.plan.clock.beat(ctx.currentTime-this.start),0,this.preroll);
    }
    get hasIntro(){return !!this.activeIntro;}
    get inIntro(){
      const left=this.remainingPre;
      return !!(this.activeIntro&&this.opts.backing>0&&left>0&&left<=this.activeIntro.beats+.00001);
    }
    get index(){return indexAt(this.plan.sequence,this.beat);}
    eventAt(beat){return this.plan.sequence[indexAt(this.plan.sequence,beat)];}
    pulsesLeft(beat,end){
      // Count actual metronome intervals, including a partial last beat.
      const p=this.plan.pulses;
      return !p.length?1:1+indexAt(p,end-.0001)-indexAt(p,beat);
    }
    get current(){return this.plan.sequence[this.index]?.i??0;}
    pause() {
      if(!this.playing)return;
      const raw=this.plan.clock.beat(ctx.currentTime-this.start);
      this.pos=Math.min(this.plan.end,Math.max(this.minBeat,raw));
      const voice=W.clamp(raw,this.leadMin,this.plan.end);
      this.resumeVoice=voice<this.pos?{pos:this.pos,beat:voice}:null;
      this.preLeft=this.remainingPre;this.paused=true;
      this.playing=false;clearInterval(this.timer);
      silence(this.bus);
      this.onStop(false);
    }
    seek(to,resume=this.playing) {
      this.pause();
      this.preLeft=0;this.paused=false;this.activeIntro=null;
      this.picked=-1;this.resumeVoice=null;this.floor=0;
      this.pos=W.clamp(to,0,Math.max(0,this.plan.end-.0001));
      this.onTick(this.current,this.pos,0);
      if(resume)this.play(false);
    }
    go(i,resume=this.playing) {
      const seq=this.plan.sequence;
      let j=seq.findIndex((v,z)=>v.i===i&&z>=this.index);
      if(j<0)j=seq.findIndex(v=>v.i===i);
      if(j>=0)this.goIndex(j,resume);
    }
    // Previous/next select a particular pass through a repeat. Unlike a
    // slider seek, these actions should include the chosen attack in full.
    goIndex(j,resume=this.playing) {
      const event=this.plan.sequence[j];if(!event)return;
      this.seek(event.beat,false);
      this.picked=j;
      if(resume)this.play(false);
    }
    play(countIn=true,anchorTime=null) {
      if(!this.plan.sequence.length||this.playing)return;
      init();silence(preview);
      const resync=anchorTime!=null;
      if(!resync&&this.pos>=this.plan.end-.001){
        this.pos=0;this.picked=0;this.resumeVoice=null;this.floor=0;
      }
      const previous=this.bus;
      const resume=this.paused;
      const count=resume?Math.min(this.count,this.opts.countIn||0):countIn?this.opts.countIn||0:0;
      // A tempo change can change the number of bars in the next introduction.
      // Keep the original events through the count already in progress, even
      // when muted, so turning the backing back on lands on the same beat.
      const intro=resume ? (this.preLeft>0&&this.activeIntro)
        : (this.pos<.0001&&countIn&&this.opts.backing>0&&this.plan.intro);
      const clock=this.plan.clock,seq=this.plan.sequence;
      this.bus=ctx.createGain();this.bus.connect(master);
      Object.assign(this,W.instruments.mixer(this.bus,this.opts,true));
      this.partCursor=0;
      while(this.partCursor<this.part.length&&this.part[this.partCursor].beat+this.part[this.partCursor].len<=this.pos+.0001)this.partCursor++;
      const first=seq[indexAt(seq,this.pos)];
      const grid=W.rhythm.grid(first.n.meter||this.opts.meter||'4/4');
      const period=this.prePeriod=grid.pulse;
      // Recover the voice whose real sounding span covers the resume point, or
      // include the full pre-beat onset of an explicitly selected attack.
      let leadMin=this.pos;
      if(resume||resync){
        if(this.resumeVoice&&Math.abs(this.resumeVoice.pos-this.pos)<1e-6)leadMin=this.resumeVoice.beat;
        const floor=this.floor>0&&seq[this.floor]?.beat<=this.pos+1e-6?this.floor:0;
        this.floor=floor;
        this.cursor=Math.max(floor,firstVoice(seq,leadMin,clock));
      }else if(this.picked>=0&&Math.abs(seq[this.picked]?.beat-this.pos)<1e-6){
        let start=this.picked;
        const target=seq[start];
        if(target.continued){while(start>0&&seq[start].continued)start--;}
        else if(target.n.m!==null)leadMin=Math.min(this.pos,target.playBeat??target.beat);
        this.cursor=this.floor=start;
      }else{
        this.floor=0;
        this.cursor=firstVoice(seq,leadMin,clock);
      }
      this.picked=-1;this.resumeVoice=null;
      const local=(first.n.local??first.beat)+this.pos-first.beat;
      const anchor=this.opts.pickup&&first.n.measure===1?this.plan.pickupBeats:0;
      // Count backwards from the next *written pulse*. For a half-beat pickup,
      // the last preparatory click is half a beat before the first note.
      const offset=((anchor-local)%period+period)%period;
      const phase=this.prePhase=offset<.00001||period-offset<.00001?0:offset;
      const planned=Math.max(count*period-phase,intro?.beats||0);
      const preroll=this.preroll=resume?Math.min(this.preLeft,planned):planned;
      this.paused=false;this.preLeft=0;this.count=count;this.activeIntro=intro||null;
      this.minBeat=this.pos;this.leadMin=leadMin;
      this.start=(anchorTime??ctx.currentTime+.045)-clock.at(Math.min(this.pos-preroll,leadMin));
      this.origin=this.start;this.laps=0;
      if(resync){
        // Let the old sustained tone meet its continuation. Finish the fade
        // before the next attack, including a very short note by the cut.
        const cur=seq[this.cursor];
        const next=!cur?this.plan.end:(cur.playBeat??cur.beat)<=leadMin?(cur.playStop??(cur.beat+cur.dur)):(cur.playBeat??cur.beat);
        silence(previous,Math.max(.001,Math.min(.014,clock.span(leadMin,Math.max(0,next-leadMin))*.6)));
      }else silence(previous);
      if(intro)for(const e of intro.events){
        const a=Math.max(-preroll,e.beat),dur=clock.at(e.beat+e.len)-clock.at(a);
        if(dur>.005)W.instruments.accompaniment(this,e,this.start+clock.at(a),dur,clock.at(a)-clock.at(e.beat));
      }
      this.prePulses=[];this.preCursor=0;
      const pulses=Math.floor((preroll+phase+.00001)/period);
      for(let k=pulses;k>0;k--){
        const before=k*period-phase,bars=(anchor-local+before)/grid.length;
        // A fast tune may have a two-bar lead-in. Keep every downbeat aligned,
        // including after a pause, while a standalone count accents its first click.
        const countAccent=k===count;
        const accent=intro&&before<=intro.beats+.00001?Math.abs(bars-Math.round(bars))<.00001:countAccent;
        this.prePulses.push({beat:this.pos-before,forced:k<=count,accent,countAccent});
      }
      this.cycle=0;this.nextClick=0;
      while(this.plan.pulses[this.nextClick]?.beat<this.pos-.00001)this.nextClick++;
      this.playing=true;
      this.update();this.timer=setInterval(()=>this.update(),24);
    }
    resetCursors(){
      this.cursor=this.floor=this.partCursor=this.nextClick=0;
      this.preCursor=this.prePulses.length;
    }
    schedule(origin,beat,until,minimum,leadMin=minimum){
      const {sequence,end,pulses,clock}=this.plan;
      while(this.cursor<sequence.length) {
        const note=sequence[this.cursor];
        if(note.continued||note.n.m===null){this.cursor++;continue;}
        const onset=note.playBeat??note.beat;
        if(onset>until)break;
        const from=Math.max(leadMin,onset,beat);
        const duration=clock.at(note.playStop??(note.beat+note.dur))-clock.at(from);
        if(duration>.002){
          const harp=W.instruments.isHarp(this.opts.sound),expressive=this.opts.expressive!==false&&harp;
          const style=expressive?W.instruments.expression(sequence,this.cursor,this.opts.gentle):{};
          const elapsed=clock.at(from)-(note.playTime??clock.at(onset));
          if(elapsed>.003)style.resumeSeconds=elapsed;
          const length=W.instruments.durationFor(duration,style);
          const when=origin+clock.at(from);
          if(harp)W.instruments.reed(this.leadGain,note.n.m,when,length,expressive,style,waveform,this.opts.sound);
          else tone(this.leadGain,note.n.m,when,length,this.opts.sound);
        }
        this.cursor++;
      }
      while(this.partCursor<this.part.length&&this.part[this.partCursor].beat<=until){
        const e=this.part[this.partCursor++],a=Math.max(minimum,e.beat,beat);
        const duration=clock.at(Math.min(end,e.beat+e.len))-clock.at(a);
        if(e.voice==='drums'&&a-e.beat>.04)continue;
        if(duration>.005)W.instruments.accompaniment(this,e,origin+clock.at(a),duration,clock.at(a)-clock.at(e.beat));
      }
      while(this.prePulses[this.preCursor]?.beat<=until+.00001){
        const p=this.prePulses[this.preCursor++];
        if((p.forced||this.opts.metro)&&p.beat>=beat-.04)
          click(this.bus,Math.max(ctx.currentTime,origin+clock.at(p.beat)),this.opts.metro?p.accent:p.countAccent);
      }
      while(this.nextClick<pulses.length&&pulses[this.nextClick].beat<=until+.00001){
        const p=pulses[this.nextClick++];
        if(this.opts.metro&&p.beat>=beat-.04){
          click(this.bus,Math.max(ctx.currentTime,origin+clock.at(p.beat)),p.accent);
        }
      }
    }
    update() {
      if(!this.playing)return;
      const current=ctx.currentTime;
      const {clock,sequence}=this.plan;
      if(current-this.start>=clock.total){
        if(!this.opts.loop){
          clearInterval(this.timer);
          this.playing=false;
          // Let the last piano release and room decay finish when the song ends.
          const tail=this.bus;
          tail.gain.setTargetAtTime(0,current+.29,.092);
          setTimeout(()=>tail.disconnect(),950);
          this.pos=0;this.picked=0;this.resumeVoice=null;this.floor=0;
          this.onStop(true);this.onTick(sequence[0].i,0,0);
          return;
        }
        // Advance relative to the audio clock. A UI timer must never lengthen a loop.
        const laps=Math.floor((current-this.start)/clock.total);
        this.laps+=laps;
        this.start=this.origin+this.laps*clock.total;this.minBeat=this.leadMin=0;
        this.cycle-=laps;
        if(this.cycle<0){this.cycle=0;this.resetCursors();}
        this.opts.onLap?.(this.laps);
        // A tempo change starts a new clock and schedules its own lookahead.
        if(!this.playing||clock!==this.plan.clock)return;
      }
      const now=current-this.start,horizon=now+(document.hidden?1.45:.32);
      while(!this.cycle||this.opts.loop&&horizon>=this.cycle*clock.total-.00001){
        const offset=this.cycle*clock.total;
        this.schedule(this.start+offset,clock.beat(now-offset),clock.beat(horizon-offset),this.cycle?0:this.minBeat,this.cycle?0:this.leadMin);
        if(!this.opts.loop||horizon<offset+clock.total-.00001)break;
        this.cycle++;this.resetCursors();
      }
      const left=this.remainingPre;
      this.onTick(this.current,this.beat,left>0?Math.max(1,Math.ceil((left+this.prePhase)/this.prePeriod-.00001)):0);
    }
  }
  W.sound={init,volume,testTone,testClip,stopPreview:()=>silence(preview),Player,timeline};
})();
