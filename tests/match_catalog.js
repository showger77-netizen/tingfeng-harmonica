/* Blinded comparison of extracted note events. This evaluates alignment,
   not pitch extraction, which is independently exercised by calibration.py. */
'use strict';
global.window=global;
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const f of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world','collections','assets/pop-timing','assets/world-timing','timing','playback','match-tempo','calibration'])require('../'+f+'.js');
const hold=process.argv.includes('holdout');
const W=Wind,run=hold?'holdout':process.argv.includes('baseline')?'baseline':'current';
let seed=hold?1284157:92117;
function rand(){return ((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);}
function sampleClip(song,hold){
  const ns=W.parse(song.src,song.root,song.meter),bpm=song.bpm;
  const line=W.calibration.scoreLine(song,ns);
  const i=Math.floor(line.length*(hold?.09+rand()*.47:.29)),origin=line[i].beat;
  const speed=bpm*(bpm>180?.86:bpm<65?1.17:.83+rand()*.31);
  const start=origin*60/speed;
  const source=line.slice(i).filter(n=>n.beat*60/speed-start<53);
  const exact=source.map((n,j)=>({time:n.beat*60/speed-start+4,m:n.m+5+(j%6===0?12:0)}));
  const dirty=Array.from({length:7},(_,k)=>({time:.5*k+.05,m:Math.floor(45+rand()*18)}));
  for(const [j,x] of exact.entries()){
    if(j%17===5)continue;
    const now={time:x.time+(rand()-.5)*(hold?.062:.04),m:x.m+(j%21===13?1:0)};
    if(j%19===15)dirty.push({time:(dirty.at(-1).time+now.time)*.5,m:x.m-7});
    dirty.push(now);
  }
  return {id:song.id,song:song.name,line,speed,exact,dirty};
}
const clips=W.library.map(song=>sampleClip(song,hold));
const stats={scores:clips.length,exact:0,dirty:0,eligible:0,modulations:0,wrong:[],negative:0,unexpected:[],slowest:0};
const start=performance.now();
function check(a,v){
  const t=performance.now();
  const result=W.matchTempo(a.line,v);
  stats.slowest=Math.max(stats.slowest,performance.now()-t);
  return W.calibration.valid(result)&&result;
}
for(const [i,clip] of clips.entries()){
  const {exact,line,id,speed}=clip;
  if(exact.length>=10&&exact.at(-1).time-exact[0].time>=6){
    stats.eligible++;
    for(const kind of ['exact','dirty']){
      const result=check(clip,clip[kind]);
      if(result){
        const e=Math.abs(result.bpm/speed-1);
        stats[kind]++;
        if(result.possibleShifts)stats.modulations++;
        const pitches=result.possibleShifts??[result.shift];
        if(e>.015||!pitches.includes(5))stats.wrong.push({id,kind,speed,...result});
      }
    }
  }
  for(const j of (hold?[1,3,43,179,263,360,661,1301,1574,1888]:[17,131,883])){
    const stranger=clips[(i+j)%clips.length];
    stats.negative++;
    const result=check(clip,stranger.dirty);
    if(result)stats.unexpected.push({id,against:stranger.id,source:clip.song,heard:stranger.song,...result});
  }
}
stats.seconds=(performance.now()-start)/1000;
fs.writeFileSync(__dirname+'/results/match-'+run+'.json',JSON.stringify(stats,null,2));
console.log({...stats,wrong:stats.wrong.length,unexpected:stats.unexpected.length});
console.log(stats.wrong.slice(0,3),stats.unexpected.slice(0,3));
if(run!=='baseline'){
  // Pin this old holdout independently of library size and sorting. A shared
  // six-second figure previously caused a 75.12 BPM suggestion for 认错 when
  // the user actually supplied 逍遥叹. The rest of the recording contradicts it.
  seed=2442405704;
  const legacySong=num=>{
    const hit=W.library.find(s=>s.id==='pop-'+num);
    if(hit)return hit;
    const line=fs.readFileSync(__dirname+'/results/before-full/pop.js','utf8').split(/\r?\n/).find(s=>s.startsWith('["'+num+'",'));
    assert.ok(line,'missing legacy pop-'+num);
    const [id,name,author,root,bpm,meter,src]=JSON.parse(line.replace(/,\s*$/,''));
    return {id:'pop-'+id,name,author,root,bpm,meter,src};
  };
  const stranger=sampleClip(legacySong('815'),true);
  const target=clips.find(c=>c.id==='pop-769')||sampleClip(legacySong('769'),hold);
  assert.ok(Math.abs(stranger.dirty[22].time-stranger.dirty[9].time-6.000370096307286)<1e-6);
  assert.ok(!check(target,stranger.dirty));
  const match=check(stranger,stranger.dirty);
  assert.ok(match&&Math.abs(match.bpm-stranger.speed)<.5);
  assert.equal(match.shift,null);
  assert.deepEqual([...match.possibleShifts].sort(),[4,5]);
  assert.equal(stats.unexpected.length,0);assert.equal(stats.wrong.length,0);
  assert.ok(stats.exact/stats.eligible>.90&&stats.dirty/stats.eligible>.80);
}
