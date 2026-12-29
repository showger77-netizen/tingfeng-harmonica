/* Review the written score once, independent of repeats, practice speed,
   phrase dynamics or a currently selected loop. Never edit a source clock. */
(() => {
  'use strict';
  const W=window.Wind;
  // Local two-sided median test developed with Antigravity. A new tempo
  // plateau cannot trigger unless the previous pulse actually returns.
  function reviewTempo(bars){
    if(!Array.isArray(bars))return [];
    const valid=[];
    for(const b of bars){
      if(!b||b.full!==true||![b.beats,b.seconds,b.attacks].every(v=>Number.isFinite(v)&&v>0))continue;
      const bpm=b.beats*60/b.seconds;
      if(Number.isFinite(bpm)&&bpm>0)valid.push({index:b.index,number:b.number,bpm});
    }
    const alerts=[],n=valid.length;
    const median=a=>{
      a.sort((x,y)=>x-y);
      const m=a.length>>1;
      return a.length%2?a[m]:(a[m-1]+a[m])/2;
    };
    const bpms=(a,b)=>valid.slice(Math.max(0,a),b).map(v=>v.bpm);
    for(let s=1;s<n-1;s++){
      for(let e=s;e<=s+1&&e<n-1;e++){
        const left=bpms(s-3,s),right=bpms(e+1,e+4);
        const nearby=median(left.concat(right)),l=median(left),r=median(right);
        if(Math.max(l,r)>Math.min(l,r)*1.10)continue;
        const high=nearby*1.10;
        if(valid[s-1].bpm>=high||valid[e+1].bpm>=high)continue;
        if(Math.min(valid[s].bpm,valid[e].bpm)<high)continue;
        const peak=valid[e].bpm>valid[s].bpm?valid[e]:valid[s];
        const ratio=peak.bpm/nearby;
        if(ratio>=1.18-1e-12&&peak.bpm>=Math.max(l,r)*1.12){
          alerts.push({...peak,nearby,ratio});
          s=e;break;
        }
      }
    }
    return alerts;
  }
  function inspect(ns,meter,timing,pickup=false){
    if(!timing||timing[2].length<3)return [];
    const points=timing[2];
    const alerts=[],bars=[];
    const finish=()=>{
      if(bars.length>=3)alerts.push(...reviewTempo(bars));
      bars.length=0;
    };
    let attacks=0,index=0,start=0,activeMeter=meter;
    for(let i=0;i<ns.length;i++){
      const n=ns[i];
      if(n.m!=null&&!n.hold)attacks++;
      if(!n.bar)continue;
      const barMeter=n.meter||meter;
      if(barMeter!==activeMeter){
        finish();
        activeMeter=barMeter;
      }
      const length=W.meterLength(barMeter);
      const end=n.beat+n.len,beats=end-start,number=n.measure-Number(!!pickup);
      const seconds=W.timing.lookup(points,end)-W.timing.lookup(points,start);
      // Do not bridge a rest, a tied-through bar, a pickup or a meter change.
      if(attacks&&number>0&&Math.abs(beats-length)<.001&&Number.isFinite(seconds)&&seconds>0)
        bars.push({index,number,beats,seconds,full:true,attacks});
      else finish();
      index=i+1;start=end;attacks=0;
    }
    finish();
    return alerts;
  }
  W.tempoReview={reviewTempo,inspect};
})();
