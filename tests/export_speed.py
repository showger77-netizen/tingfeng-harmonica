"""Compare normal and bounded scheduling on one continuous Web Audio output graph."""
from browser_lab import lab, OUT,ROOT
import json,sys
probe="""async ([id,mode,limit])=>{
    const w=Wind;
    w.app.selectSong(id,false);
    const {plan,part,opts}=w.app.player;
    const config={...opts,volume:62};
    if(mode==='band')config.lead=0;
    if(mode==='solo')config.backing=0;
    if(mode==='wave')config.sound='synth';
    const proto=OfflineAudioContext.prototype;
    const create=proto.startRendering,pause=proto.suspend;
    const run=async optimized=>{
        let scheduled=0,started=0,pauses=0;
        const inst=w.instruments,lead=inst.reed,band=inst.accompaniment;
        const seen=[];
        inst.reed=(g,m,t,d,...rest)=>{seen.push(['lead',m,t,d]);return lead(g,m,t,d,...rest)};
        inst.accompaniment=(g,e,t,d,...rest)=>{seen.push([e.voice||'piano',e.m,t,d]);return band(g,e,t,d,...rest)};
        proto.startRendering=function(...args){started=performance.now();scheduled=seen.length;return create.apply(this,args)};
        proto.suspend=optimized?function(t){pauses++;return pause.call(this,t)}:undefined;
        let output;
        const start=performance.now();
        try{output=await w.bounce.render(plan,part,config,limit||Infinity)}
        finally{proto.startRendering=create;proto.suspend=pause;inst.reed=lead;inst.accompaniment=band}
        const stop=performance.now();
        const stamps=seen.map(x=>JSON.stringify(x)).sort();
        return {output,stamps,report:{ms:Math.round(stop-start),setup:Math.round(started-start),scheduled,total:seen.length,pauses}};
    };
    const prev=await run(false),fast=await run(true);
    const n=prev.output.length;
    if(n!==fast.output.length)throw Error('length changed');
    if(JSON.stringify(prev.stamps)!==JSON.stringify(fast.stamps))throw Error('different note schedule');
    let worst=0,offset=0,rms=0,peak=0;
    for(let i=0;i<prev.output.numberOfChannels;i++){
      const a=prev.output.getChannelData(i),b=fast.output.getChannelData(i);
      for(let j=0;j<n;j++){
        const err=Math.abs(a[j]-b[j]);rms+=err**2;
        if(err>worst){worst=err;offset=j}
        peak=Math.max(peak,Math.abs(a[j]));
      }
    }
    return {id,mode,duration:+prev.output.duration.toFixed(3),plain:prev.report,bounded:fast.report,
      ratio:+(prev.report.ms/fast.report.ms).toFixed(2),worst,offset:offset/24000,rms:Math.sqrt(rms/2/n),peak};
}"""
rows=[]
with lab() as page:
    checks=[('sky','mix',0),('free','mix',0),('song-love-story','band',0),
            ('always','solo',0),('sky','wave',31),('sky','mix',8.002),('pop-516','mix',0)]
    if 'quick' in sys.argv:checks=[('sky','mix',45),('song-love-story','band',0)]
    for opts in checks:
        row=page.evaluate(probe,opts)
        print(row,flush=True)
        rows.append(row)
        if row['duration']>20:
            assert row['bounded']['pauses']>0 and row['bounded']['scheduled']<row['bounded']['total'],row
        assert row['worst']<1/32768 and row['rms']<.000001 and row['peak']>.05,row
    (OUT/('export-speed-quick.json' if 'quick' in sys.argv else 'export-speed.json')).write_text(json.dumps(rows,indent=1),'utf8')
