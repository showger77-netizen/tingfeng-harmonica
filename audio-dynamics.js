/* Estimate per-attack MIDI velocities from recorded solo or accompanied audio.
   Sent as one function to the same worker as the pitch tracker. */
(() => {
  'use strict';
  function measure(pcm,notes,mode='solo',getPartials=window.Wind.audio.partials){
    const SR=22050,clamp=(x,a,b)=>Math.max(a,Math.min(x,b));
    function rmsWindow(pcm,center,half){
      const a=Math.max(0,center-half),b=Math.min(pcm.length,center+half);
      if(b<=a)return 0;
      let sum=0;
      for(let i=a;i<b;i++){const x=pcm[i];sum+=x*x;}
      return Math.sqrt(sum/(b-a));
    }
    const percentile=(sorted,p)=>sorted[Math.min(sorted.length-1,Math.floor(p*sorted.length))];
    // Measure the body of each reed or sung vowel. Isolated clicks and
    // tails should not determine the pressure of the whole note.
    if(!pcm||!pcm.length||!Array.isArray(notes)||notes.length<2)return;
    const solo=mode==='solo',energy=solo?null:getPartials(pcm);
    const levels=[];
    for(const n of notes){
      if(!n||n.m==null||!Number.isFinite(n.start)||!Number.isFinite(n.end)||n.end<=n.start)return;
      const dur=n.end-n.start;
      const trimA=Math.min(.035,dur*.22),trimB=Math.min(.04,dur*.22);
      const t0=n.start+trimA,t1=Math.min(t0+.65,n.end-trimB);
      const a=t1>t0+.01?t0:n.start+dur*.2,b=t1>t0+.01?t1:n.end-dur*.2;
      const span=Math.max(.005,b-a);
      const count=solo?clamp(Math.round(span/.045),3,11):clamp(Math.round(span/.055),3,9);
      const vals=[];
      for(let j=0;j<count;j++){
        const t=a+span*(j+.5)/count;
        const center=Math.round(t*SR);
        vals.push(solo?rmsWindow(pcm,center,264):energy(center,n.m));
      }
      vals.sort((x,y)=>x-y);
      levels.push(percentile(vals,.5));
    }
    const peak=Math.max(...levels);
    if(!Number.isFinite(peak)||peak<.0025)return;
    const floor=Math.max(.0015,peak*.04);
    const audible=levels.filter(v=>v>=floor);
    if(audible.length<2)return;
    const dbs=levels.map(v=>20*Math.log10(Math.max(v,floor)));
    const sortedAudible=audible.map(v=>20*Math.log10(v)).sort((a,b)=>a-b);
    const medDb=(sortedAudible[(audible.length-1)>>1]+sortedAudible[audible.length>>1])*.5;
    const clamped=dbs.map(d=>clamp(d-medDb,-12,10));
    const sortedDelta=[...clamped].sort((a,b)=>a-b);
    const spread=percentile(sortedDelta,.9)-percentile(sortedDelta,.1);
    if(spread<1.2)return;
    const scale=Math.max(6,spread*.75);
    return clamped.map(delta=>Math.round(clamp(78+clamp(delta/scale,-1.35,1.35)*24,44,112)));
  }
  window.Wind.audioDynamics={measure};
})();
