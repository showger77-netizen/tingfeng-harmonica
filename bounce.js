/* Export the same ordered performance, including repeats or a selected A-B passage. */
(() => {
  'use strict';
  const W=window.Wind;
  async function render(plan,part,options,secondsLimit=Infinity){
    const {signal,onProgress}=options;
    const check=()=>{if(signal?.aborted)throw new DOMException('音频导出已取消。','AbortError');};
    const progress=ratio=>{check();onProgress?.(ratio);check();};
    check();
    await W.instruments.prepare();
    const rate=24000,clock=plan.clock||W.timing.fromPoints([[0,0],[plan.end,plan.end*60/options.bpm]]);
    const intro=options.includeIntro!==false&&options.backing>0&&plan.intro;
    const offset=-clock.at(-(intro?.beats||0)),end=offset+clock.total;
    const duration=Math.min(secondsLimit,end+.8);
    if(duration>750)throw Error('这一段超过 12 分半，请用 A–B 选一段后导出。');
    progress(0);
    const context=new OfflineAudioContext(2,Math.ceil(rate*duration),rate);
    const out=W.instruments.output(context,context.destination);
    out.gain.value=(options.volume??62)/100;
    const mix=W.instruments.mixer(out,options),main=mix.leadGain;
    if(intro)for(const e of intro.events){
      const when=Math.max(0,offset+clock.at(e.beat));
      if(when<duration)W.instruments.accompaniment(mix,e,when,clock.span(e.beat,e.len));
    }
    const synth=options.lead>0?context.createPeriodicWave(new Float32Array(10),new Float32Array([0,1,.31,.17,.12,.08,.03,.015,.02,.008])):null;
    let leadAt=0,bandAt=0;
    function schedule(until){
      if(options.lead>0)while(leadAt<plan.sequence.length){
        const i=leadAt;
        const s=plan.sequence[i],m=s.n.m,a=offset+(s.playTime??clock.at(s.beat));
        if(a>=until)break;
        leadAt++;
        if(s.continued||m===null)continue;
        const dur=s.playSeconds??clock.span(s.beat,s.dur),harp=W.instruments.isHarp(options.sound),expressive=options.expressive!==false&&harp;
        const style=expressive?W.instruments.expression(plan.sequence,i,options.gentle):{};
        const length=W.instruments.durationFor(dur,style);
        if(harp)W.instruments.reed(main,m,a,length,expressive,style,synth,options.sound);
        else{
          const src=context.createOscillator(),gain=context.createGain();
          src.frequency.value=440*2**((m-69)/12);
          if(options.sound==='synth')src.setPeriodicWave(synth);else src.type=options.sound;
          gain.gain.setValueAtTime(0,a);gain.gain.linearRampToValueAtTime(.34,a+Math.min(.024,length*.17));
          gain.gain.linearRampToValueAtTime(.3,a+length-Math.min(.055,length*.32));gain.gain.linearRampToValueAtTime(0,a+length);
          src.connect(gain);gain.connect(main);src.start(a);src.stop(a+length+.004);
        }
      }
      if(options.backing>0)while(bandAt<part.length){
        const event=part[bandAt],beat=offset+clock.at(event.beat);
        if(beat>=until)break;
        bandAt++;
        W.instruments.accompaniment(mix,event,beat,clock.span(event.beat,Math.min(event.len,plan.end-event.beat)));
      }
    }
    if(duration>end+.29)out.gain.setTargetAtTime(0,end+.29,.092);
    // A large graph otherwise contains thousands of filters and sources that
    // spend most of the export waiting for their start time. Schedule ahead
    // on a single clock so long notes, room tails and limiter state carry over.
    // Two seconds at 24 kHz is exactly 375 render quanta of 128 frames.
    const step=2,ahead=.25;
    if(duration<step*2||!context.suspend||!context.resume){
      schedule(duration);
      const buffer=await context.startRendering();
      progress(1);
      return buffer;
    }
    schedule(step+ahead);
    let wait=context.suspend(step);
    const finished=context.startRendering();
    for(let at=step;wait;at+=step){
      const done=await Promise.race([wait,finished]);
      if(done){progress(1);return done;}
      const until=Math.min(duration,at+step+ahead);
      try{
        progress(at/duration);
        schedule(until);
      }catch(error){
        // OfflineAudioContext has no close(). Release the suspended graph
        // without scheduling any more voices or retaining its result.
        out.disconnect();
        finished.catch(()=>{});
        await context.resume().catch(()=>{});
        throw error;
      }
      wait=until<duration?context.suspend(at+step):null;
      await context.resume();
    }
    const buffer=await finished;
    progress(1);
    return buffer;
  }
  function wave(buf,fade=false){
    const sr=buf.sampleRate,l=buf.getChannelData(0),r=buf.getChannelData(1),bytes=l.length*4;
    const data=new Uint8Array(44+bytes),h=new DataView(data.buffer);
    const str=(i,s)=>[...s].forEach((c,j)=>data[i+j]=c.charCodeAt(0));
    str(0,'RIFF');h.setUint32(4,36+bytes,true);str(8,'WAVEfmt ');h.setUint32(16,16,true);
    h.setUint16(20,1,true);h.setUint16(22,2,true);h.setUint32(24,sr,true);h.setUint32(28,sr*4,true);
    h.setUint16(32,4,true);h.setUint16(34,16,true);str(36,'data');h.setUint32(40,bytes,true);
    let peak=.94;
    for(let i=0;i<l.length;i++)peak=Math.max(peak,Math.abs(l[i]),Math.abs(r[i]));
    for(let i=0;i<l.length;i++){
      const f=Math.min(1,(l.length-1-i)/((fade?.73:.024)*sr))*.94/peak;
      h.setInt16(44+i*4,Math.round(f*l[i]*32767),true);h.setInt16(46+i*4,Math.round(f*r[i]*32767),true);
    }
    return data;
  }
  W.bounce={render,wave};
})();
