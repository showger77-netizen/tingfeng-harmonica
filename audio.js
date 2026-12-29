/* Monophonic pitch tracking, local Basic Pitch inference, melody decoding and quantization. */
(() => {
  'use strict';
  const W=window.Wind, {clamp}=W;
  function fundamental(samples, rate, min=72, max=1400, offset=0, size=samples.length) {
    const half=Math.min(Math.floor(rate/min), Math.floor(size*.49));
    const count=Math.min(size-half,Math.ceil(rate*.03));
    if(half<3||count<4)return null;
    let energy=0;
    for(let t=0;t<count;t++)energy+=samples[t+offset]**2;
    const rms=Math.sqrt(energy/count);
    if(rms<.002)return null;
    let sum=0;
    const cmnd=new Float32Array(half+1);
    cmnd[0]=1;
    let best=1,period=0;
    for(let lag=1;lag<=half;lag++) {
      let d=0;
      for(let t=offset;t<offset+count;t++) {
        const v=samples[t]-samples[t+lag];d+=v*v;
      }
      sum+=d;
      cmnd[lag]=d*lag/(sum||1);
      if(lag<rate/max)continue;
      if(cmnd[lag]<best){best=cmnd[lag];period=lag;}
      if(best<.14 && lag>period)break;
    }
    if(!period || best>.36)return null;
    let correction=0;
    if(period>0&&period<half) {
      const l=cmnd[period-1],r=cmnd[period+1];
      correction=(l-r)/(2*(l+r-2*best)||1);
    }
    const hz=rate/(period+Math.max(-.5,Math.min(.5,correction)));
    return {rms,hz,midi:69+12*Math.log2(hz/440),confidence:1-best};
  }
  // Work on the worker's private copy. Apply one gain to the selected
  // passage, never individual notes, so recorded dynamics remain intact.
  function condition(audio){
    const rate=22050, size=441, levels=new Float32Array(Math.ceil(audio.length/size));
    let sum=0;
    for(let i=0;i<audio.length;i++)sum+=audio[i];
    const offset=sum/audio.length;
    if(Math.abs(offset)>.0001)for(let i=0;i<audio.length;i++)audio[i]-=offset;
    // Remove a stable electrical tone only when its phase and amplitude
    // agree across the recording. A second harmonic left behind in a rest
    // can otherwise become a false low note. Leave changing bass alone.
    const len=rate/5, frames=Math.floor(audio.length/len), windows=Math.min(19,frames);
    function mains(hz){
      if(windows<4)return false;
      const c=new Float32Array(len),s=new Float32Array(len),re=[],im=[];
      for(let i=0;i<len;i++){
        const a=i*2*Math.PI*hz/rate;
        c[i]=Math.cos(a);s[i]=Math.sin(a);
      }
      for(let j=0;j<windows;j++){
        const pos=Math.floor(j*(frames-1)/(windows-1))*len;
        let x=0,y=0;
        for(let k=0;k<len;k++){
          const v=audio[pos+k];x+=v*c[k];y+=v*s[k];
        }
        re.push(x*2/len);im.push(y*2/len);
      }
      const median=v=>v.slice().sort((a,b)=>a-b)[v.length>>1];
      const x=median(re),y=median(im),peak=Math.hypot(x,y);
      if(peak<.00045||re.filter((v,i)=>Math.hypot(v-x,im[i]-y)<.25*peak).length<windows*.75)return false;
      for(let k=0;k<len;k++)c[k]=x*c[k]+y*s[k];
      for(let i=0;i<audio.length;i++)audio[i]-=c[i%len];
      return true;
    }
    for(const hz of [50,60])if(mains(hz))mains(2*hz);
    for(let j=0;j<levels.length;j++){
      let p=0;
      const end=Math.min((j+1)*size,audio.length);
      for(let i=j*size;i<end;i++)p+=audio[i]*audio[i];
      levels[j]=Math.sqrt(p/size);
    }
    levels.sort();
    const body=levels[Math.floor(levels.length*.93)];
    if(body>=.00012&&body<.012){
      const gain=Math.min(56,.035/body);
      for(let i=0;i<audio.length;i++)audio[i]=Math.max(-1,Math.min(1,audio[i]*gain));
    }
  }
  function workerMain(){
    self.onmessage=async ({data})=>{
      try {
        const {audio,mode,graph,weights,minimum}=data;
        const rate=22050;
        condition(audio);
        const done=notes=>{
          if(data.dynamics){
            const v=measure(audio,notes,mode,partials);
            if(v)for(let i=0;i<notes.length;i++)notes[i].velocity=v[i];
          }
          postMessage({progress:1});postMessage({notes});
        };
        if(mode==='solo'){
          const raw=[];
          // Keep the full 22.05 kHz signal. Downsampling folds the top holes
          // (up to D7) down by one or two octaves, especially on bright reeds.
          for(let j=0;j<audio.length;j+=256) {
            const offset=Math.max(0,j-330);
            const note=fundamental(audio,rate,70,2450,offset,Math.min(1280,audio.length-offset));
            raw.push(note);
            if(!(raw.length%64))postMessage({progress:j/audio.length*.96});
          }
          const dt=256/rate;
          const levels=envelope(audio,dt,raw.length);
          const fineDt=.005;
          const fineLevels=envelope(audio,fineDt,Math.ceil(audio.length/rate/fineDt));
          // A click must not set the noise floor for an entire quiet take.
          // A decaying room echo at the previous pitch is not a new stroke.
          const pitches=[];
          let tailUntil=0,prior=null;
          for(let i=0;i<raw.length;i+=16){
            const win=levels.slice(Math.max(0,i-64),i+80).sort();
            const ref=win[Math.floor(win.length*.85)];
            for(let j=i;j<Math.min(raw.length,i+16);j++){
              const note=raw[j];
              if(note&&note.rms>=ref*.075){prior=note.midi;tailUntil=j+32;}
              const echo=note&&j<tailUntil&&Math.abs(note.midi-prior)<.7;
              pitches.push(note&&note.rms>=ref*(echo?.075:.015)?[note.midi,note.confidence]:null);
            }
          }
          const path=soloPath(pitches,fineLevels,dt,fineDt);
          const notes=segments(path,dt,minimum).filter(n=>{
            // The pitch window plus a short echo can stretch one click
            // past the minimum duration. Require an audible core.
            if(n.end-n.start>.13)return true;
            const part=fineLevels.subarray(Math.floor(n.start/fineDt),Math.ceil(n.end/fineDt));
            const threshold=Math.max(...part)*.28;
            return part.reduce((count,v)=>count+(v>threshold),0)*fineDt>=Math.min(.046,minimum*.55);
          });
          if(!notes.length)throw Error('没有检测到持续的音，请选择旋律更清楚的部分。');
          done(notes);return;
        }
        let ready=false;
        if(data.wasm && tf.wasm) {
          const asURL=b=>URL.createObjectURL(new Blob([Uint8Array.from(atob(b),x=>x.charCodeAt(0))],{type:'application/wasm'}));
          const plain=asURL(data.wasm),simd=asURL(data.simd);
          try{
            tf.env().set('WASM_HAS_MULTITHREAD_SUPPORT',false);
            tf.wasm.setWasmPaths({'tfjs-backend-wasm.wasm':plain,'tfjs-backend-wasm-simd.wasm':simd,'tfjs-backend-wasm-threaded-simd.wasm':simd});
            ready=await tf.setBackend('wasm');
          }catch{}
          URL.revokeObjectURL(plain);URL.revokeObjectURL(simd);
        }
        if(!ready)await tf.setBackend('cpu');
        await tf.ready();
        const bytes=Uint8Array.from(atob(weights),x=>x.charCodeAt(0));
        const model=await tf.loadGraphModel(tf.io.fromMemory({
          modelTopology:graph.modelTopology,weightSpecs:graph.weightsManifest.flatMap(a=>a.weights),
          weightData:bytes.buffer,signature:graph.signature,userDefinedMetadata:graph.userDefinedMetadata
        }));
        const len=43844, trim=15, hop=len-2*trim*256, need=Math.ceil(audio.length/hop);
        let dt,frames=[],onsets=[];
        for(let i=0;i<need;i++){
          const buf=new Float32Array(len);
          const start=i*hop-trim*256;
          buf.set(audio.subarray(Math.max(0,start),Math.min(start+len,audio.length)),Math.max(-start,0));
          const data=tf.tidy(()=>{
            const x=tf.tensor3d(buf,[1,len,1]);
            const out=model.execute(x,['Identity_1','Identity_2']);
            const keep=out[0].shape[1]-2*trim;
            dt=hop/rate/keep;
            return out.map(v=>v.dataSync().slice(trim*88,(trim+keep)*88));
          });
          const count=Math.min(data[0].length/88,Math.ceil(audio.length/rate/dt)-frames.length);
          for(let j=0;j<count;j++){
            frames.push(data[0].slice(j*88,(j+1)*88));
            onsets.push(data[1].slice(j*88,(j+1)*88));
          }
          postMessage({progress:.93*(i+1)/need});
        }
        model.dispose();
        // Keep the frame matrix and the dynamic-programming pass off the UI
        // thread. Only the resulting monophonic events need to be transferred.
        const path=lead({frames,onsets,dt},mode,envelope(audio,dt,frames.length),audio);
        const notes=foreground(segments(path,dt,minimum),audio);
        done(notes);
      }catch(e){postMessage({error:e.message||String(e)});}
    };
  }
  let pending=null,lastWorker=0;
  async function infer(audio,mode,progress,signal,minimum,dynamics) {
    const solo=mode==='solo', id=++lastWorker;
    if(!solo&&!window.pitchKit&&W.getPitchKit)await W.getPitchKit();
    if(!solo&&!window.pitchKit) {
      pending??=new Promise((resolve,reject)=>{
        let script=document.createElement('script');script.src='assets/pitch-kit.js';
        script.onload=resolve;script.onerror=()=>{pending=null;reject(Error('缺少本地识别模型，可改用独奏模式。'));};
        document.head.append(script);
      });
      await pending;
    }
    if(signal?.aborted)throw Error('已停止识别。');
    const kit=solo?{}:window.pitchKit;
    let code=solo?new Uint8Array():Uint8Array.from(atob(kit.engine),ch=>ch.charCodeAt(0));
    const wasmCode=kit.wasmJS?Uint8Array.from(atob(kit.wasmJS),ch=>ch.charCodeAt(0)):new Uint8Array();
    const support=[condition,fundamental,envelope,partials,spectrum,lead,foreground,soloPath,segments,dynamics&&W.audioDynamics?.measure]
      .filter(Boolean).map(fn=>fn.toString()).join('\n');
    const url=URL.createObjectURL(new Blob([code,'\n;',wasmCode,'\n;',support,'\n(',workerMain.toString(),')();'],{type:'text/javascript'}));
    const worker=new Worker(url);URL.revokeObjectURL(url);
    return new Promise((resolve,reject)=>{
      const finish=(fn,val)=>{worker.terminate();signal?.removeEventListener('abort',cancel);fn(val);};
      const cancel=()=>finish(reject,Error('已停止识别。'));
      signal?.addEventListener('abort',cancel,{once:true});
      worker.onmessage=({data})=>{
        if(signal?.aborted || id!==lastWorker)return cancel();
        if(data.progress!==undefined){progress?.(data.progress);return;}
        if(data.error)finish(reject,Error('本机音频分析失败。'+data.error));
        else finish(resolve,data);
      };
      worker.onerror=e=>finish(reject,Error('识别引擎未能启动。'+(e.message||'')));
      worker.postMessage({audio,mode,minimum,dynamics:!!(dynamics&&W.audioDynamics),graph:kit.graph,weights:kit.weights,wasm:kit.wasm,simd:kit.simd});
    });
  }
  function envelope(audio,dt,count){
    const levels=new Float32Array(count);
    for(let i=0;i<count;i++){
      const center=Math.round(i*dt*22050),start=Math.max(0,center-176),end=Math.min(center+176,audio.length);
      let energy=0;
      for(let j=start;j<end;j++)energy+=audio[j]**2;
      levels[i]=Math.sqrt(energy/Math.max(1,end-start));
    }
    return levels;
  }
  // Basic Pitch estimates whether a note is present, not whether it is in the
  // foreground. Measure a candidate's energy in a tapered window at the
  // fundamental and its first overtones. This is independent of song identity.
  function partials(audio){
    const kernels=new Map();
    return function energy(center,n){
      let kernel=kernels.get(n);
      if(!kernel){
        const f=440*2**((n-69)/12),samples=2*Math.round(22050*Math.max(.013,Math.min(.034,10/f)));
        const window=Float32Array.from({length:samples},(_,j)=>(1-Math.cos(2*Math.PI*j/samples))/samples);
        const c=[1,2,3].map(v=>2*Math.cos(2*Math.PI*v*f/22050));
        kernel={window,c};kernels.set(n,kernel);
      }
      const {window,c}=kernel,len=window.length,offset=center-len/2;
      let a=0,b=0,d=0,e=0,g=0,h=0;
      for(let j=Math.max(0,-offset),end=Math.min(len,audio.length-offset);j<end;j++){
        const x=audio[offset+j]*window[j];
        const y=x+c[0]*a-b,z=x+c[1]*d-e,t=x+c[2]*g-h;
        b=a;a=y;e=d;d=z;h=g;g=t;
      }
      return Math.sqrt(Math.max(0,2*(a*a+b*b-c[0]*a*b)+1.45*(d*d+e*e-c[1]*d*e)+
        .85*(g*g+h*h-c[2]*g*h)));
    };
  }
  function spectrum(audio,dt,levels){
    const energy=partials(audio),reference=new Float32Array(levels.length);
    for(let i=0;i<levels.length;i+=12){
      const local=levels.slice(Math.max(0,i-103),i+115).sort();
      reference.fill(Math.max(.001,local[Math.floor(.63*local.length)]),i,i+12);
    }
    const power=(index,n)=>energy(Math.round(index*dt*22050),n)/reference[index];
    return {power,reference};
  }
  // Viterbi tracking: favor sustained confident pitches and avoid jumps into accompaniment.
  function lead({frames,onsets,dt},mode,levels,audio) {
    const lo=mode==='high'?55:38,hi=mode==='low'?77:98;
    const k=hi-lo+1;
    const back = new Uint8Array(frames.length*(k+1));
    const {power,reference}=spectrum(audio,dt,levels);
    const amplitude=new Float32Array(frames.length*k);
    // Track the local foreground register from the strongest pitched energy.
    // A bass note may have very high model confidence underneath a softer lead.
    const anchors=new Uint8Array(frames.length),register=new Uint8Array(frames.length);
    const layered=new Uint8Array(frames.length),background=new Float32Array(frames.length);
    for(let i=0;i<frames.length;i++){
      let best=.26,first=0;
      for(let j=0;j<k;j++){
        const m=lo+j,p=frames[i][m-21];
        if(p<=.15)continue;
        const amp=power(i,m);
        amplitude[i*k+j]=amp;
        if(p>.38&&amp>.19){
          if(!first)first=m;
          else if(m-first>=4)layered[i]=1;
        }
        const weight=amp*Math.sqrt(p);
        if(weight>best&&levels[i]>.75*reference[i]){best=weight;anchors[i]=m;}
      }
    }
    if(mode!=='low'){
      const radius=Math.round(1.65/dt);
      for(let i=0;i<frames.length;i+=12){
        const active=anchors.slice(Math.max(0,i-radius),i+radius+12).filter(Boolean).sort();
        if(active.length*dt>=.52)register.fill(active[Math.floor(active.length*.6)],i,i+12);
      }
    }
    // A short normalisation window alone promotes a quiet instrumental
    // break to full volume. Compare with the surrounding phrase, but only
    // flag a bed of simultaneous pitches, never a quiet solo on level alone.
    const wide=Math.round(6/dt),near=Math.round(.55/dt);
    for(let i=0;i<frames.length;i+=16){
      const local=layered.subarray(Math.max(0,i-near),i+16+near);
      if(local.reduce((s,v)=>s+v,0)<local.length*.24)continue;
      const section=levels.slice(Math.max(0,i-wide),i+16+wide).sort();
      const typical=section[Math.floor(section.length*.64)];
      if(typical>.002)background.fill(typical,i,i+16);
    }
    let prev=new Float32Array(k+1),next=prev.slice();
    for(let i=0;i<frames.length;i++){
      const f=frames[i],o=onsets[i];
      let mx=0;
      for(let j=0;j<k;j++)mx=Math.max(mx,f[lo+j-21]);
      for(let j=0;j<=k;j++){
        const m=j+lo,p=f[m-21]||0,on=o[m-21]||0;
        const amp=j<k?amplitude[i*k+j]:0;
        const low=Math.min(1,Math.max(0,(register[i]-m-7)/9));
        const emission=j===k?0:
          1.55*(p-.20)+.13*Math.max(0,on-.3) - (mx-p)*.16 +
          (mode==='high'?.0048:mode==='low'?.0004:.0023)*(m-66) - Math.max(0,51-m)*.008+
          .71*(Math.min(1,amp)-.42) - low*(.32+.30*Math.max(0,1-amp));
        let val=-Infinity,which=0;
        for(let b=0;b<=k;b++) {
          let cost=0;
          if(j!==b){
            if(j===k||b===k)cost=.95;
            else cost=1.25+.06*Math.min(Math.abs(j-b),12) - .71*on;
          }
          const v=prev[b]-cost;
          if(v>val){val=v;which=b;}
        }
        back[i*(k+1)+j]=which;next[j]=val+emission;
      }
      [prev,next]=[next,prev];
    }
    const path=[];
    let j=prev.indexOf(Math.max(...prev));
    for(let i=frames.length-1;i>=0;i--){
      if(j===k)path[i]=null;
      else {
        const m=lo+j, t=m-21;
        const hit=onsets[i][t]>.54 && i>=3 && onsets[i][t]>(onsets[i-1]?.[t]??0) && onsets[i][t]>=(onsets[i+1]?.[t]??0) && onsets[i][t]-onsets[i-3][t]>.2;
        let attack=false;
        if(hit&&i>5&&i+6<frames.length){
          // Ignore a drum or piano onset while the chosen note is sustained.
          const at=offset=>amplitude[(i+offset)*k+j];
          const dip=Math.min(at(-3),at(-2),at(-1),at(0),at(1));
          const flank=Math.min(Math.max(at(-6),at(-5)),Math.max(at(3),at(4),at(5)));
          attack=dip<.69*flank||at(4)>1.75*at(-5);
        }
        path[i]={m,q:frames[i][t],attack,amp:amplitude[i*k+j],relative:levels[i]/reference[i]};
      }
      j=back[i*(k+1)+j];
    }
    // Recover a soft re-attack only when the same pitch dips and returns
    // rapidly, with an independent onset and a dip in the waveform too.
    for(let i=7;i+7<path.length;i++){
      const p=path[i];
      if(!p||p.attack||p.amp>path[i+1]?.amp||p.amp>=path[i-1]?.amp)continue;
      let peak=0,valid=true;
      for(let t=i-6;t<=i+6;t++){
        if(path[t]?.m!==p.m||path[t].attack){valid=false;break;}
        peak=Math.max(peak,onsets[t][p.m-21]);
      }
      if(!valid||peak<.35)continue;
      const side=d=>(path[i+4*d].amp+path[i+5*d].amp+path[i+6*d].amp)/3;
      const flank=Math.min(side(-1),side(1));
      const clear=peak>.6&&onsets[i][p.m-21]>.48;
      if(flank>.33&&p.amp<(clear?.75:.66)*flank&&levels[i]<.72*Math.min(levels[i-4],levels[i+4]))p.attack=true;
    }
    // Only gate whole events. Fading a note must not turn a legato tail into
    // several tiny rests, and a clearly audible quiet phrase stays intact.
    for(let i=0;i<path.length;){
      const p=path[i];
      if(!p){i++;continue;}
      let j=i+1;
      while(j<path.length&&path[j]?.m===p.m&&!path[j].attack)j++;
      const span=path.slice(i,j);
      const quantile=(field,v)=>span.map(f=>f[field]).sort((a,b)=>a-b)[Math.floor(v*span.length)];
      const strength=quantile('amp',.62),volume=quantile('relative',.62);
      const weak=(strength<.46&&volume<.66)||(strength<.175&&volume<.78);
      // A quieter step between nearby pitches often belongs to the melody.
      // Require energy as well as pitch evidence on both sides, so a bass
      // line or arpeggio in a rest cannot pass just by being in tune.
      const nearby=f=>f&&f.amp>.32&&Math.abs(f.m-p.m)<=5;
      const bridge=weak&&strength>.32&&volume>.43&&quantile('q',.62)>.54&&
        path.slice(Math.max(0,i-8),i).some(nearby)&&path.slice(j,j+8).some(nearby);
      const mid=(i+j)>>1,below=register[mid]-p.m;
      const relative=background[mid]?reference[mid]/background[mid]:1;
      const interlude=relative<.57&&volume*relative<.74&&
        (strength<.8*volume||quantile('q',.62)<.69);
      // Require simultaneous support from another instrument. Register
      // alone would erase a real, softly played octave jump. A short broken
      // chord is often less prominent than its own sustained bass.
      let masked=0;
      const recessed=below>=9&&strength<.7&&volume<.9;
      const quiet=mode!=='low'&&strength<.57&&volume<.84&&strength<volume*.73;
      if((recessed||quiet)&&span.length*dt<.95){
        for(let t=i;t<j;t++){
          // In high-voice mode the competing bass is outside the search
          // range. It can still be heard underneath a broken chord.
          for(let m=38;m<=hi;m++){
            if(Math.abs(m-p.m)<5||frames[t][m-21]<.38)continue;
            const amp=m<lo?power(t,m):amplitude[t*k+m-lo];
            if(amp>Math.max(.28,path[t].amp*(recessed?.46:.94))){masked++;break;}
          }
        }
      }
      const backing=masked>span.length*.52||recessed&&below>=15&&volume<.8&&span.length*dt<.7&&
        (masked>0||layered.subarray(i,j).some(Boolean));
      if(interlude||backing||weak&&!bridge)path.fill(null,i,j);
      else{
        // A supporting octave may still be ringing when the model changes
        // pitch. If both the waveform and this pitch are quiet at the
        // boundary, start at the actual rise, not the previous release.
        if(j-i>=14&&i&&path[i-1]&&path[i-1].m!==p.m){
          const rise=Math.max(...span.slice(3,11).map(f=>f.amp));
          let first=i;
          while(first<i+7&&path[first].amp<.30*rise&&path[first].relative<.47*volume)first++;
          if(first-i>=2&&rise>.36&&path[first].amp>=.30*rise)path.fill(null,i,first);
        }
        span.at(-1).strength=strength;
      }
      i=j;
    }
    // When the backing takes over, the model can leave a note too early or
    // follow a resonating chord long after the player has stopped. Follow
    // only this pitch's decay, without crossing the next audible attack.
    for(let j=1;j<=path.length;j++){
      const p=path[j-1];
      if(!p?.strength||path[j])continue;
      const threshold=p.strength*.15;
      let end=j;
      while(end>0&&path[end-1]?.m===p.m&&path[end-1].amp<threshold){
        if(path[end-1].attack)break;
        end--;
      }
      if((j-end)*dt>.09)path.fill(null,end+1,j);
      else if(end===j){
        const limit=Math.min(path.length,j+Math.round(.09/dt));
        while(end<limit&&!path[end]&&power(end,p.m)>threshold)end++;
        if(end>j){
          // Include the final half-window of a tapered release.
          for(let i=0;i<2&&end<limit&&!path[end];i++)end++;
          path.fill({m:p.m,q:p.q,attack:false},j,end);
          j=end;
        }
      }
    }
    return path;
  }
  // A note in the accompaniment can be the strongest candidate throughout
  // a gap. Compare whole attacks with nearby clear foreground notes. Leave
  // quiet solo lines alone: a quieter recording is not itself a chord.
  function foreground(notes,audio){
    if(notes.length<6)return notes;
    const energy=partials(audio);
    const quantile=(values,q=.5)=>values.sort((a,b)=>a-b)[Math.floor(q*values.length)];
    const profile=notes.map(n=>{
      const pitch=[],volume=[];
      for(let k=1;k<=5;k++){
        const center=Math.round((n.start+(n.end-n.start)*k/6)*22050);
        let p=0;
        const a=Math.max(0,center-350),b=Math.min(audio.length,center+350);
        for(let i=a;i<b;i++)p+=audio[i]*audio[i];
        volume.push(Math.sqrt(p/(b-a)));pitch.push(energy(center,n.m));
      }
      const body=quantile(pitch),level=quantile(volume);
      return {body,level,share:body/Math.max(level,1e-7)};
    });
    return notes.filter((n,i)=>{
      const isolated=(i===0||n.start-notes[i-1].end>.35)&&
        (i===notes.length-1||notes[i+1].start-n.end>.35);
      if((n.confidence>=.68&&!isolated)||n.end-n.start>.72)return true;
      const neighbors=[];
      for(let j=Math.max(0,i-22);j<=Math.min(notes.length-1,i+22);j++){
        if(j!==i&&notes[j].confidence>.72&&Math.abs(notes[j].start-n.start)<6)neighbors.push(profile[j]);
      }
      if(neighbors.length<5)return true;
      const bodies=neighbors.map(r=>r.body),body=quantile(bodies),x=profile[i];
      if(quantile(bodies,.25)<.65*body||x.body>.5*body)return true;
      const level=quantile(neighbors.map(r=>r.level)),share=quantile(neighbors.map(r=>r.share));
      // A clear, isolated soft pickup may actually belong to the player.
      // Keep it, but let the listener compare it with the original.
      if(n.confidence>=.68){
        if(x.level<.52*level)n.checkBacking=true;
        return true;
      }
      return x.level>.72*level||x.share>Math.min(.78,share*.84);
    });
  }
  function soloPath(pitches,levels,dt=256/22050,fineDt=dt) {
    const cont=pitches.map((p,i)=>{
      if(!p)return null;
      // An ordinary 5–6 Hz vibrato sometimes crosses a semitone boundary.
      // Smooth continuous pitch here, before rounding it to a hole.
      const vals=pitches.slice(Math.max(i-5,0),i+6).filter(Boolean).map(x=>x[0]).sort((a,b)=>a-b);
      return vals[Math.floor(vals.length/2)];
    });
    let cur=null;
    const path=cont.map((mid,i)=>{
      if(mid==null){cur=null;return null;}
      if(cur===null){
        const head=[];
        for(let k=i;k<Math.min(cont.length,i+10)&&cont[k]!=null;k++){
          if(Math.abs(cont[k]-mid)>.65)break;
          head.push(cont[k]);
        }
        head.sort((a,b)=>a-b);
        cur=Math.round(head[Math.floor(head.length/2)]);
      }else if(Math.abs(mid-cur)>.62){
        cur=Math.round(mid);
      }
      return {m:cur,q:pitches[i][1],attack:false};
    });
    // Fold brief (<6 frames, ~70ms) single-excursion vibrato blips flanked by the same pitch,
    // or a short (<10 frames) leading semitone prefix whose continuous pitch never settled on it.
    for(let i=0;i<path.length;){
      const p=path[i];
      if(!p){i++;continue;}
      let j=i+1;
      while(j<path.length&&path[j]?.m===p.m)j++;
      const prev=path[i-1],next=path[j];
      if(j-i<6&&prev&&next&&prev.m===next.m&&Math.abs(p.m-prev.m)===1){
        for(let k=i;k<j;k++)path[k].m=prev.m;
      }else if(!prev&&next&&j-i<10&&Math.abs(p.m-next.m)===1){
        const seg=cont.slice(i,j).sort((a,b)=>a-b);
        const segMed=seg[Math.floor(seg.length/2)];
        if(Math.abs(segMed-next.m)<.58)for(let k=i;k<j;k++)path[k].m=next.m;
      }
      i=j;
    }
    // Find steep troughs between two tongue strokes on a fine (~5ms) envelope.
    // Both sides must drop and recover sharply within ~35ms to avoid splitting slow vibrato AM.
    const ratio=fineDt/dt;
    let lastAttack=-10;
    for(let k=5;k<levels.length-5;k++){
      const trough=levels[k];
      if(trough>levels[k-1]||trough>=levels[k+1])continue;
      let before=0,after=0;
      for(let s=Math.max(0,k-7);s<=k-3;s++)if(levels[s]>before)before=levels[s];
      for(let s=k+3;s<=Math.min(levels.length-1,k+7);s++)if(levels[s]>after)after=levels[s];
      if(trough>.75*Math.min(before,after))continue;
      const i=Math.round(k*ratio);
      let left=null,right=null;
      for(let d=i-1;d>=Math.max(0,i-5);d--)if(path[d]){left=path[d];break;}
      for(let d=i+1;d<=Math.min(path.length-1,i+5);d++)if(path[d]){right=path[d];break;}
      if(!left||left.m!==right?.m)continue;
      for(let j=i;j<=Math.min(path.length-1,i+5);j++){
        if(path[j]?.m===left.m){
          if(j-lastAttack>=6){path[j].attack=true;path[j].tongued=true;lastAttack=j;}
          break;
        }
      }
    }
    return path;
  }
  function segments(path,dt,min) {
    let runs=[];
    for(let i=0;i<path.length;i++){
      const p=path[i],m=p?.m??null, last=runs.at(-1), time=i*dt;
      // A clean single-reed dip can separate sixteenths at 120 BPM.
      // Use the more conservative refractory interval for a mixed track.
      if(!last || last.m!==m || (p?.attack && time-last.start>=Math.max(p.tongued?.09:.135,min))) {
        runs.push({m,start:time,end:time+dt,confidence:p?.q||0,attack:!!p?.attack});
      }else{
        last.end=time+dt;
        last.confidence=Math.max(last.confidence,p?.q||0);
      }
    }
    let notes=[];
    for(const s of runs) {
      if(!s.m || s.end-s.start<min)continue;
      const last=notes.at(-1);
      if(last && last.m===s.m && !s.attack && s.start-last.end<.034 && s.start-last.end>.001)last.end=s.end;
      else notes.push(s);
    }
    if(!notes.length)throw Error('没有检测到稳定的音符。试试旋律更清楚的片段，或切换识别模式。');
    return notes;
  }
  function estimate(notes,division=4) {
    let score=-Infinity,bpm=96;
    const times=notes.map(n=>n.start);
    for(let t=56;t<=175;t++){
      let value=0;
      for(let i=0;i<times.length;i++){
        for(let j=i+1;j<Math.min(times.length,i+6);j++){
          const l=(times[j]-times[i])*t/60;
          const unit=division===3?3:2;
          const err=Math.abs(Math.round(l*unit)/unit-l);
          // An offbeat sixteenth can make half time look as plausible as
          // the actual pulse. Give the selected fine grid some credit,
          // while retaining the stronger prior for eighths and whole beats.
          const fine=Math.abs(Math.round(l*division)/division-l);
          const regular=Math.exp(-80*err*err);
          const fit=division===4?.70*regular+.30*Math.exp(-110*fine*fine):regular;
          value+=(fit*.90+.1*Math.cos(l*2*Math.PI))/(j-i);
          if(j===i+1)value-=l<(division===3?.265:.34)||l>2.4?.28:0;
        }
      }
      value-=.078*times.length*((t-105)/45)**2;
      if(value>score){score=value;bpm=t;}
    }
    return bpm;
  }
  function quantize(notes,bpm,meter='4/4',division=4) {
    if(!notes.length)throw Error('请先选择有旋律的片段。');
    const first=notes[0].start,u=bpm/60*division;
    const events=[];
    let now=0;
    notes.forEach((n,i)=>{
      const next=notes[i+1]?.start;
      const start=Math.max(now,Math.round((n.start-first)*u));
      const close=next!==undefined&&next-n.end<Math.min(.105,.7/u);
      const end=Math.max(start+1,Math.round(((close?next:n.end)-first)*u));
      if(start>now)events.push({m:null,len:(start-now)/division,from:notes[i-1].end,to:n.start});
      if(end>start)events.push({m:n.m,len:(end-start)/division,from:n.start,to:Math.min(next??Infinity,n.end)});
      now=end;
    });
    const shift=W.fit(events,false,true);
    const text=W.fromEvents(events.map(e=>({...e,m:e.m===null?null:e.m+shift})),60,meter);
    // Match the written cells, including rests and both halves of a tie, to
    // the original recording. Keep the unquantized source time when re-timing.
    let index=0,done=0;
    const written=W.parse(text,60,meter);
    const ranges=written.map(n=>{
      const e=events[index],span=e.to-e.from;
      const from=e.from+span*done/e.len;
      done+=n.len;
      if(done>=e.len-.0001){index++;done=0;return [from,e.to];}
      return [from,e.from+span*done/e.len];
    });
    // Keep the readable grid on paper. The transport follows the measured
    // onsets, including small gaps, even if the estimated BPM is ambiguous.
    const points=written.flatMap((n,i)=>n.hold?[]:[[n.beat,ranges[i][0]-first]]);
    points.push([written.at(-1).beat+written.at(-1).len,ranges.at(-1)[1]-first]);
    const timing=W.timing?.validate([bpm,'source',points],written);
    return {text,bpm,shift,ranges,timing};
  }
  async function decode(file) {
    if(file.size>100*1024*1024)throw Error('请选择 100 MB 以内的音频文件。');
    let buf;
    try{buf=await new OfflineAudioContext(1,1,22050).decodeAudioData(await file.arrayBuffer());}
    catch{throw Error('无法解码音频，请试试 MP3 或 WAV 文件。');}
    const a=buf.getChannelData(0).slice();
    if(buf.numberOfChannels>1){
      const other=buf.getChannelData(1);
      let left=0,right=0,cross=0;
      for(let i=0;i<a.length;i++){
        left+=a[i]*a[i];right+=other[i]*other[i];cross+=a[i]*other[i];
      }
      // Dual-mono exports with reversed polarity would cancel to silence.
      // Keep the clearer side for such files and single-channel captures.
      if(Math.min(left,right)<.001*Math.max(left,right)||cross<-.82*Math.sqrt(left*right)){
        if(right>left)a.set(other);
      }else for(let i=0;i<a.length;i++)a[i]=(a[i]+other[i])*.5;
    }
    return a;
  }
  async function extract(audio,opt={}) {
    if(audio.length<2205)throw Error('音频片段太短，请增加选区。');
    const {mode='solo',progress,signal}=opt;
    const {notes}=await infer(audio,mode,progress,signal,(opt.min||80)/1000,opt.dynamics);
    notes.at(-1).end=Math.min(notes.at(-1).end,audio.length/22050);
    return notes;
  }
  async function transcribe(audio,opt={}) {
    const notes=await extract(audio,{...opt,dynamics:true});
    const bpm=opt.bpm||estimate(notes,opt.division);
    return {notes,...quantize(notes,bpm,opt.meter,opt.division)};
  }
  // A regular run of eighths can fit two different pulses equally well.
  // A verified melody gives us the written beat unit. The fitted BPM is
  // measured on this take, including a cover or a slowed practice recording.
  function followPulse(draft,match,meter,division){
    const fit=W.calibration?.valid(match);
    if(!fit||fit.matches<18||fit.span<9)return draft;
    const notes=draft.notes,span=notes.at(-1).start-notes[0].start;
    if(fit.span<.6*Math.min(30,span))return draft;
    const bpm=+fit.bpm.toFixed(1);
    if(draft.bpm===bpm)return draft;
    // A local match may not represent an entire medley. Only reconcile a
    // close estimate or a common subdivision of its pulse.
    const ratio=draft.bpm/bpm;
    const pulses=[.5,2/3,1,1.5,2];
    // A half-speed ballad may place the quarter below the unaided
    // estimator's 56 BPM floor. Its sixteenths are then counted as beats.
    if(fit.matches>=24&&fit.span>=15&&fit.span>=.75*Math.min(30,span))
      pulses.push(.25,1/3,3,4);
    if(!pulses.some(v=>Math.abs(ratio/v-1)<.04))return draft;
    try{
      const revised=quantize(notes,bpm,meter,division);
      if(revised.timing&&revised.shift===draft.shift)
        return {...revised,notes,estimatedBpm:draft.bpm};
    }catch{
      // If the new grid is too large or invalid, keep the working draft.
    }
    return draft;
  }
  W.audio={fundamental,decode,extract,transcribe,quantize,estimate,followPulse,partials};
})();
