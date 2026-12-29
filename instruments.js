/* Local sample instruments. PCM is ready before the first play gesture, including
   offline file:// tabs and embedded browsers without a compressed audio decoder. */
(() => {
  'use strict';
  const W=window.Wind,{clamp}=W;
  const banks={reed:new Map(),bright:new Map(),piano:new Map(),strings:new Map(),guitar:new Map(),bass:new Map()};
  const rate=24000,expected={reed:10,bright:10,piano:20,strings:11,guitar:13,bass:9};
  const isHarp=s=>s==='reed'||s==='bright';
  function bytes(s){
    if(s instanceof Uint8Array)return s;
    if(Uint8Array.fromBase64)return Uint8Array.fromBase64(s);
    const raw=atob(s),a=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++)a[i]=raw.charCodeAt(i);
    return a;
  }
  function loadBank(name,key,[channels,a,b,cents,rms,data],factory){
    const raw=bytes(data),view=new DataView(raw.buffer,raw.byteOffset,raw.length);
    const length=raw.length/(channels*2);
    if(!Number.isInteger(length)||!rms||length<100||b>=length||!Number.isFinite(cents))return;
    const buf=factory(channels,length);
    for(let i=0;i<channels;i++){
      const samples=buf.getChannelData(i);
      for(let j=0;j<length;j++)samples[j]=view.getInt16(2*(i*length+j),true)/32768;
    }
    const target=isHarp(name)?.144:({strings:.058,bass:.081,guitar:.074,piano:.096})[name];
    banks[name].set(key,{buf,key,cents,level:target/rms,loopStart:a/rate,loopEnd:b/rate});
  }
  function prepare(ctx){
    if(!W.pcmBanks)return;
    const factory=ctx?(n,k)=>ctx.createBuffer(n,k,rate):(n,k)=>new AudioBuffer({numberOfChannels:n,length:k,sampleRate:rate});
    for(const [name,samples]of Object.entries(W.pcmBanks)){
      for(const [key,item]of Object.entries(samples)){
        if(!banks[name]||banks[name].has(+key))continue;
        try{loadBank(name,+key,item,factory);}catch{/* Retry with a live context on older WebKit. */}
        if(banks[name].has(+key))delete samples[key];
      }
    }
  }
  function status(){
    const missing=Object.keys(banks).filter(k=>banks[k].size<expected[k]);
    return {ok:!missing.length,missing};
  }
  function nearest(name,m){
    let best,dist=Infinity;
    for(const s of banks[name].values()){
      const d=Math.abs(m-s.key);
      if(d<dist){best=s;dist=d;}
    }
    return dist<=12?best:null;
  }
  function sample(ctx,bank,m){
    const item=nearest(bank,m)||(isHarp(bank)&&nearest(bank==='reed'?'bright':'reed',m));
    if(!item)return null;
    const src=ctx.createBufferSource();
    src.buffer=item.buf;
    src.playbackRate.value=2**((m-item.key-item.cents/100)/12);
    if(item.loopEnd){
      src.loop=true;src.loopStart=item.loopStart;src.loopEnd=item.loopEnd;
    }
    return {src,level:item.level};
  }
  const fallback=(ctx,m,wave)=>{
    const src=ctx.createOscillator();
    if(wave)src.setPeriodicWave(wave);else src.type='triangle';
    src.frequency.value=440*2**((m-69)/12);return src;
  };
  function sliceStart(src,start,elapsed){
    if(!(elapsed>0))return start;
    const offset=start+elapsed*src.playbackRate.value;
    if(src.loop&&src.loopEnd>src.loopStart&&offset>=src.loopEnd)
      return src.loopStart+(offset-src.loopStart)%(src.loopEnd-src.loopStart);
    return Math.min(offset,Math.max(0,src.buffer.duration-.001));
  }
  function piano(out,e,when,dur,elapsed=0){
    if(!Number.isFinite(e.m)||!Number.isFinite(e.v)||dur<.005)return;
    const ctx=out.context,unit=sample(ctx,'piano',e.m);
    const src=unit?.src||fallback(ctx,e.m),gain=ctx.createGain(),g=gain.gain;
    const level=(unit?.level??.15)*clamp(e.v,.13,1.3);
    g.setValueAtTime(.00001,when);
    g.linearRampToValueAtTime(level,when+Math.min(elapsed>.005?.012:.004,dur*.23));
    g.exponentialRampToValueAtTime(unit?level*.96:level*.17,when+dur);
    const tail=unit?clamp(dur*.35,.14,.55):.17;
    g.setTargetAtTime(.00001,when+dur,tail/4.8);
    src.connect(gain);gain.connect(out);
    if(unit)src.start(when,sliceStart(src,0,elapsed));else src.start(when);
    src.stop(when+dur+tail+.025);
  }
  function strings(out,e,when,dur,elapsed=0){
    if(dur<.025)return;
    const ctx=out.context,unit=sample(ctx,'strings',e.m);
    if(!unit)return;
    const gain=ctx.createGain(),g=gain.gain,level=unit.level*e.v;
    const t=Math.min(elapsed>.08?.018:.25,dur*.37),tail=Math.min(.38,dur*.42);
    g.setValueAtTime(0,when);
    g.linearRampToValueAtTime(level*.82,when+t);
    g.linearRampToValueAtTime(level,when+dur*.63);
    g.linearRampToValueAtTime(level*.83,when+dur);
    g.linearRampToValueAtTime(0,when+dur+tail);
    unit.src.connect(gain);gain.connect(out);
    unit.src.start(when,sliceStart(unit.src,.085,elapsed));unit.src.stop(when+dur+tail+.01);
  }
  function pluck(out,e,when,dur,elapsed=0){
    const ctx=out.context,unit=sample(ctx,e.voice,e.m);
    if(!unit)return;
    const {src,level}=unit,bass=e.voice==='bass',g=ctx.createGain();
    const tail=bass?.093:.19;
    g.gain.setValueAtTime(0,when);
    g.gain.linearRampToValueAtTime(level*e.v,when+Math.min(dur*.4,elapsed>.005?.012:bass?.008:.003));
    g.gain.setTargetAtTime(0,when+dur,tail*.23);
    src.connect(g);g.connect(out);src.start(when,sliceStart(src,0,elapsed));src.stop(when+dur+tail+.01);
  }
  // Model a felt beater, a soft brush and a shaker. Cache three slight
  // variations of the transients for identical live playback and export.
  const kits=new WeakMap();
  function percussion(out,e,when,dur){
    const ctx=out.context;
    if(!kits.has(ctx))kits.set(ctx,new Map());
    const kit=kits.get(ctx),voice=e.m,variation=Math.round(e.beat*7)%3;
    const k=voice*3+variation;
    if(!kit.has(k)){
      const kick=voice===36,brush=voice===38,rate=24000;
      const buf=ctx.createBuffer(1,Math.round(rate*(kick?.37:brush?.26:.138)),rate);
      const a=buf.getChannelData(0);
      let seed=7919*k,low=0,high=0,phase=0;
      for(let j=0;j<a.length;j++){
        const x=j/rate;
        seed=(Math.imul(seed,1664525)+1013904223)>>>0;
        const noise=seed/2147483648-1;
        low+=.17*(noise-low);high+=.68*(noise-high);
        phase+=2*Math.PI*(55+variation+83*Math.exp(-x/.022))/rate;
        const sig=kick?(Math.sin(phase)+.22*Math.sin(2*phase)+low*.14)*.29*Math.exp(-x/.083):
          brush?((high-low)*.17+Math.sin(x*1250)*.044*Math.exp(-x/.04))*Math.exp(-x/.063):
          (noise-high)*.21*Math.exp(-x/.036);
        a[j]=sig*Math.min(1,x/(kick?.003:brush?.005:.011))*Math.min(1,(a.length-j)/210);
      }
      kit.set(k,buf);
    }
    const src=ctx.createBufferSource(),g=ctx.createGain();
    src.buffer=kit.get(k);g.gain.setValueAtTime(e.v,when);
    g.gain.setTargetAtTime(0,when+dur,.012);
    src.connect(g);g.connect(out);src.start(when);src.stop(when+dur+.07);
  }
  function accompaniment(mix,e,when,duration,elapsed=0){
    if(e.voice==='strings')return W.instruments.strings(mix.stringGain,e,when,duration,elapsed);
    if(e.voice==='bass'||e.voice==='guitar')return pluck(mix[e.voice+'Gain'],e,when,duration,elapsed);
    if(e.voice==='drums')return elapsed<.012?percussion(mix.drumGain,e,when,duration):undefined;
    return W.instruments.piano(mix.pianoGain,e,when,duration,elapsed);
  }
  // Determine the gesture from the actual slide, hole and breath changes.
  function expression(seq,index,gentle=false){
    const s=seq[index],prev=seq[index-1]?.n,n=s.n;
    let k=index+1;
    while(seq[k]?.continued)k++;
    const next=seq[k]?.n;
    const connect=(a,b)=>!!(a?.f&&b?.f&&a.f.d===b.f.d&&Math.abs(a.m-b.m)<=5&&a.m!==b.m);
    const join=connect(n,next),legato=connect(prev,n);
    const articulation=(a,b)=>{
      if(!a?.f||!b?.f)return 'open';
      if(a.m===b.m)return 'tongue';
      if(a.f.d!==b.f.d)return 'breath';
      if(a.f.h===b.f.h&&a.f.p!==b.f.p)return 'slide';
      return connect(a,b)?'link':'leap';
    };
    const entry=articulation(prev,n),exit=articulation(n,next),phrase=s.phrase||{};
    // A phrase peak, bar line or change in dynamics alone needs no new
    // breath. Save the long release for an actual space between lines.
    const finish=phrase.release??phrase.finish??(next?.m==null);
    const begin=!!((phrase.begin??true)&&prev?.m==null);
    const phase=s.beat*.937+index*1.267+(n.m||0)*.11+(phrase.number||0)*.357;
    const accent=s.emphasis?.db??0;
    const base=.998+(s.dur>1?.025:0)-(s.dur<=.26?.028:0)-(entry==='tongue'?.016:0);
    const strength=clamp(base*10**((accent+(phrase.db||0)+.12*Math.sin(phase*1.93))/20),.43,1.78);
    const attackAccent=phrase.landing?Math.min(accent,.3):accent;
    // A nearby blow/draw turn within one lyrical line only needs a small
    // pressure reversal. Keep the full breath for a phrase boundary or leap.
    const flowing=(a,b)=>a?.f&&b?.f&&a.f.d!==b.f.d&&Math.abs(a.f.h-b.f.h)<=2&&Math.abs(a.m-b.m)<=7;
    const turnIn=!!(!begin&&flowing(prev,n)),turnOut=!!(!finish&&flowing(n,next));
    return {join:join&&!finish&&!phrase.breath,legato:legato&&!begin,strength,phase,accent:attackAccent,phrase,finish,begin,entry,exit,gentle,turnIn,turnOut,
      draw:!!n.f?.d,rising:prev?.m!=null&&n.m>prev.m,falling:next?.m!=null&&n.m>next.m};
  }
  function durationFor(seconds,style={}){
    if(style.join)return seconds+Math.min(style.exit==='slide'?.018:.028,seconds*.12,(style.phrase?.nextSeconds??1)*.18);
    const space=style.phrase?.breath?.012:style.turnOut?(style.phrase?.run?.001:.002):
      style.exit==='tongue'?(style.phrase?.run?.002:.004):style.finish?.011:style.exit==='breath'?.006:style.exit==='leap'?.004:.014;
    return Math.max(.004,seconds-Math.min(space,seconds*.085));
  }
  const smooth=x=>{x=clamp(x,0,1);return x*x*(3-2*x);};
  function reed(out,m,when,duration,dynamic=true,style={},wave=null,bank='reed'){
    if(m==null||m<22||m>109||duration<.003)return;
    const ctx=out.context,unit=sample(ctx,bank,m);
    const src=unit?.src||fallback(ctx,m,wave);
    const gain=ctx.createGain(),amp=gain.gain;
    const shade=ctx.createBiquadFilter();shade.type='lowpass';shade.Q.value=.31;
    const phase=style.phase||0;
    const level=(unit?.level??.29)*(dynamic?style.strength??1:.94)*(m>=88?.91:1);
    // Repeated notes use different portions of the original breath. The first note
    // gets its recorded attack. A connected slide enters on the sounding reed.
    const elapsed=style.resumeSeconds||0,whole=duration+elapsed;
    const offset=!dynamic?.19:style.legato?.22+.09*Math.sin(phase):style.entry==='tongue'?.143+.056*Math.sin(phase):
      whole<.33?.115:style.begin?.018:.058+.027*Math.cos(phase);
    const push=dynamic?clamp((style.accent||0)/3,-1,1):0;
    const phrase=style.phrase||{};
    const aperture=phrase.opening??.45,breathTime=phrase.airTime??0;
    const attack=Math.min(duration*.2,elapsed?.014:(1-.2*push)*(!dynamic?.022:phrase.lightTongue?.011:style.entry==='slide'?.009:style.legato?.02:
      style.turnIn?(phrase.run?.008:.011):style.entry==='tongue'?.009:style.begin?(phrase.answer?.039:.033):style.entry==='breath'?.017:style.entry==='leap'?.014:.022+.004*Math.cos(phase)));
    const release=Math.min(duration*.28,!dynamic?.037:phrase.trailing?.129:style.join?(style.exit==='slide'?.026:.036):
      style.turnOut?(phrase.run?.01:.013):style.exit==='tongue'?(phrase.run?.011:.014):
      style.finish?.061:style.exit==='breath'?.019:style.exit==='leap'?.019:style.gentle?.039:.044);
    const points=Math.max(15,Math.ceil(duration*((style.turnIn||style.turnOut)&&duration<.8?320:150))+1);
    const air=new Float32Array(points),pitch=new Float32Array(points),color=new Float32Array(points);
    // The cupped hand closes on a soft answer, opens around the phrase peak
    // and slowly relaxes on long notes. Move a broad formant, not the note.
    const cup=dynamic&&!phrase.calm&&phrase.opening!=null?ctx.createBiquadFilter():null;
    const resonance=cup?new Float32Array(points):null;
    if(cup){
      cup.type='peaking';cup.Q.value=.83;
      cup.frequency.value=clamp(1230+(m-60)*29+(style.draw?140:0)+370*aperture,1250,3000);
    }
    const scoop=!dynamic?0:style.entry==='slide'?-1:style.legato?-2:style.entry==='tongue'?-2:
      style.begin?-9:style.rising&&phrase.peak?-17:style.rising?-8:-4;
    const vibrato=phrase.vibrato??clamp((whole-.55)*.89,0,1);
    const delay=Math.min(whole*.54,(phrase.peak?.25:.36)+.09*Math.sin(phase*.51)+whole*.115);
    const rate=4.54+.46*Math.sin(phase*.92)+(style.draw?.16:0);
    const warm=Math.max(.1,Math.min(.55,whole*.3));
    const end=whole-release;
    const leadIn=Math.min(.105,whole*.42),leadOut=Math.min(.13,whole*.44);
    const airIn=10**((phrase.airIn||0)/20)-1,airOut=10**((phrase.airOut||0)/20)-1;
    for(let i=0;i<points;i++){
      const local=i/(points-1),t=elapsed+local*duration,x=elapsed?t/whole:local;
      const envelope=smooth((t-elapsed)/attack)*smooth((whole-t)/release);
      // Let pitch settle before opening the vibrato. Breath, pitch and the
      // hand's acoustic opening respond to one another without a fixed LFO.
      const v=Math.max(0,t-delay);
      const vibr=vibrato*smooth(v/warm)*smooth((whole-t)/Math.min(.22,whole*.28));
      const flow=phase+2*Math.PI*(rate*v+.27*v*v/Math.max(1,whole)+.053*Math.sin(3.1*v)+.033*Math.sin(5.6*v+phase));
      const wave=Math.sin(flow);
      const connected=style.legato||style.entry==='breath'||style.entry==='slide';
      const front=phrase.landing?.115:style.begin?.13:connected?.022:.074;
      const build=1-front*(1-smooth(t/Math.min(.29,whole*.47)));
      const lift=phrase.forward?.098:phrase.peak?.115:.041;
      const releaseDepth=phrase.trailing?clamp(.18+.15*whole,.23,.58):style.finish?.18:style.join?.008:phrase.forward?.02:.068;
      const decay=releaseDepth*smooth((x-(phrase.trailing?.46:.61))/(phrase.trailing?.54:.39));
      const stroke=phrase.lightTongue?.036:phrase.landing?.045:.069+.021*Math.cos(phase);
      const tongue=style.entry==='tongue'?stroke*Math.exp(-((t-.024)**2)/.0011):0;
      const line=breathTime+t;
      const swell=.02*Math.sin(line*5.3)+.013*Math.sin(line*9.6+.85)+.009*Math.sin(t*15+phase);
      const pressure=1+airIn*smooth(1-t/leadIn)+airOut*smooth(1-(whole-t)/leadOut);
      const breath=dynamic?pressure*(build+lift*Math.sin(Math.PI*x**(phrase.forward?1.26:.87))+tongue-decay+
        swell+(.066+.044*aperture)*vibr*wave):1;
      air[i]=level*envelope*breath*(1+.091*push*Math.exp(-t/.146));
      const close=phrase.trailing?14:style.finish?8:style.falling?4:1;
      pitch[i]=dynamic?scoop*(1-smooth(t/Math.min(.091,whole*.34)))+1.67*Math.sin(line*5.1)+
        (phrase.turn?15:10)*vibr*Math.sin(flow+.28)-close*smooth((t-end)/release):0;
      const hand=phrase.turn?380*Math.sin(flow-.46)*vibr+320*Math.sin(Math.PI*x):0;
      if(cup)resonance[i]=clamp((aperture-.53)*2.55+1.9*(breath-1)+.54*vibr*Math.sin(flow-.64),-2.7,1.8);
      color[i]=dynamic?clamp(4410+1150*(aperture-.45)+405*push+(style.draw?335:0)+hand+3980*(breath-1)+
        Math.max(0,m-78)*105-920*(1-envelope),1950,8500):5600;
    }
    amp.setValueCurveAtTime(air,when,duration);
    src.detune.setValueCurveAtTime(pitch,when,duration);
    shade.frequency.setValueCurveAtTime(color,when,duration);
    src.connect(shade);
    if(cup){cup.gain.setValueCurveAtTime(resonance,when,duration);shade.connect(cup);cup.connect(gain);}
    else shade.connect(gain);
    gain.connect(out);
    if(unit)src.start(when,sliceStart(src,offset,elapsed));else src.start(when);
    src.stop(when+duration+.006);
  }
  // A deterministic short stereo room, shared by all voices.
  const rooms=new WeakMap();
  function impulse(ctx){
    if(rooms.has(ctx))return rooms.get(ctx);
    const f=ctx.sampleRate,ir=ctx.createBuffer(2,Math.ceil(f*.9),f);
    let seed=37415;
    for(let c=0;c<2;c++){
      const a=ir.getChannelData(c);
      let low=0,power=0;
      for(let i=Math.floor(f*.014);i<a.length;i++){
        seed=(Math.imul(seed,1664525)+1013904223)>>>0;
        low+=.54*(seed/2147483648-1-low);
        a[i]=low*Math.exp(-i/(f*.151))*Math.min(1,(i/f-.014)/.027);
        power+=a[i]*a[i];
      }
      const scale=.81/Math.sqrt(power);
      for(let i=0;i<a.length;i++)a[i]*=scale;
      a[Math.round((.021+c*.004)*f)]+=.41;
      a[Math.round((.037-c*.007)*f)]+=.21;
    }
    rooms.set(ctx,ir);return ir;
  }
  function output(ctx,dest){
    const master=ctx.createGain(),limiter=ctx.createDynamicsCompressor();
    limiter.threshold.value=-4;limiter.knee.value=4;limiter.ratio.value=10;
    limiter.attack.value=.003;limiter.release.value=.16;
    master.connect(limiter);limiter.connect(dest);
    return master;
  }
  function mixer(dest,opts,live=false){
    const ctx=dest.context;
    prepare(ctx);
    const gain=v=>{const g=ctx.createGain();g.gain.value=v;return g;};
    const leadGain=gain((opts.lead??100)/100),backGain=gain((opts.backing??0)/100);
    // The film theme has long sustained phrases. Keep the existing piano
    // and strings close in level so the piano attacks don't dominate.
    const film=opts.gentle&&(opts.song?.reference||opts.song?.id)==='sky';
    const pianoGain=gain(film?.83:1),stringGain=gain(film?1.34:1),bassGain=gain(1);
    const guitarGain=gain(film?.92:1),drumGain=gain(film?.8:1);
    const band=ctx.createBiquadFilter();
    band.type='lowpass';band.frequency.value=7300;band.Q.value=.32;
    for(const [input,pan]of [[pianoGain,-.13],[stringGain,.12],[bassGain,0],[guitarGain,.32],[drumGain,-.035]]){
      if(pan&&ctx.createStereoPanner){
        const p=ctx.createStereoPanner();p.pan.value=pan;input.connect(p);p.connect(band);
      }else input.connect(band);
    }
    band.connect(backGain);
    const room=ctx.createConvolver(),mellow=ctx.createBiquadFilter();
    room.normalize=false;room.buffer=impulse(ctx);
    mellow.frequency.value=4550;mellow.Q.value=.35;
    room.connect(mellow);mellow.connect(dest);
    const meters=[];
    for(const [node,send]of [[leadGain,.118],[backGain,.093]]){
      const feed=gain(send);
      node.connect(dest);node.connect(feed);feed.connect(room);
      if(live){
        const analyser=ctx.createAnalyser();
        analyser.fftSize=2048;node.connect(analyser);
        const a=new Float32Array(analyser.fftSize);
        meters.push(()=>{
          analyser.getFloatTimeDomainData(a);
          let sum=0;for(const x of a)sum+=x*x;
          return Math.sqrt(sum/a.length);
        });
      }
    }
    return {leadGain,backGain,pianoGain,stringGain,bassGain,guitarGain,drumGain,meters};
  }
  W.instruments={prepare,status,isHarp,piano,strings,accompaniment,reed,expression,durationFor,output,mixer,banks};
  prepare();
})();
