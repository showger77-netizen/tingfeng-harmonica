'use strict';
const fs=require('node:fs'),zlib=require('node:zlib'),readline=require('node:readline');
globalThis.window=globalThis;
for(const name of ['core','octave-fit','timing','formats','assets/recordings','midi-catalog'])require('../'+name+'.js');
const W=Wind,summary=[],results={},fail=[];
const rows=new Map(W.recordingIndex.tracks.map(([title,artist,mid,bpm,meter,duration,size])=>[mid,{title,artist,mid,bpm,meter,duration,size}]));
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
rl.on('line',line=>{
  const [mid,bytes]=JSON.parse(line),rec=rows.get(mid),buf=Buffer.from(bytes,'base64');
  try{
    if(!rec||buf.length!==rec.size)throw Error('size');
    const track=W.midiCatalog.read(buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.length),rec);
    const ns=W.parse(track.text,track.root,track.meter);
    const vox=W.arrange(ns,0,false).filter(n=>n.m!=null&&!n.hold);
    const dur=track.timing[2].at(-1)[1];
    const bad=vox.filter(n=>!n.f||n.f.h<1||n.f.h>12);
    if(bad.length||!W.timing.validate(track.timing,ns))throw Error('pitch/clock');
    if(dur<75||dur>660||vox.length<60)throw Error('short/long');
    if(rec.duration&&Math.abs(dur-rec.duration)>Math.max(1.8,.01*dur))throw Error('time '+dur+' vs '+rec.duration);
    if(track.velocities && track.velocities.length!==vox.length)throw Error('velocity');
    summary.push([mid,rec.title,rec.artist,vox.length,Math.round(dur*1000)/1000,track.bpm,track.meter,track.timing[2].length]);
    delete track.source;
    results[mid]=zlib.gzipSync(Buffer.from(JSON.stringify(track)),{level:9}).toString('base64');
  }catch(e){fail.push([mid,e.message,rec?.title]);}
});
rl.on('close',()=>{
  if(summary.length+fail.length!==rows.size)throw Error('incomplete audit');
  fs.writeFileSync('tests/results/midi-audit.json',JSON.stringify({summary,fail}));
  const js='window.Wind.cachedTracks='+JSON.stringify(results)+';\n';
  console.log('read',summary.length,'failed',fail.length,fail.slice(0,12),'offline bytes',js.length);
  if(!fail.length)fs.writeFileSync('assets/cached-tracks.js',js);
  if(fail.length)process.exitCode=1;
});
