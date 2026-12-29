/* Closed-set identification and unrelated controls. The inputs are simulated
   extracted note events, not waveforms. Run recognition_audio.py for audio. */
'use strict';
global.window=global;
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const f of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world','collections','assets/pop-timing','assets/world-timing','timing','playback','match-tempo','calibration','melody-search'])require('../'+f+'.js');
const W=Wind,noisy=process.argv.includes('noisy'),quick=process.argv.includes('quick');
let seed=noisy?214096:742744;
function rand(){return (seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296}
function fixture(song){
  const ns=W.parse(song.src,song.root,song.meter);
  const line=W.calibration.scoreLine(song,ns);
  const bpm=song.bpm*(song.bpm>185?.92:song.bpm<50?1.15:.84+rand()*.27);
  const shift=Math.floor(rand()*12)-6;
  const dur=(line.at(-1).beat-line[0].beat)*60/bpm;
  const start=line[0].beat + Math.max(0,dur-30)*(.1+rand()*.75)*bpm/60;
  const source=line.filter(n=>n.beat>=start&&n.beat<start+30*bpm/60);
  if(source.length<14||(source.at(-1).beat-source[0].beat)*60/bpm<8)return;
  const heard=[];
  if(noisy)for(let i=0;i<7;i++)heard.push({time:i*.38,m:Math.floor(48+rand()*20)});
  for(const [j,n] of source.entries()){
    const t=(n.beat-start)*60/bpm;
    if(noisy&&j%19===15)continue;
    const time=t+3+(noisy?(rand()-.5)*.048:0);
    if(noisy&&j%29===17)heard.push({time:(heard.at(-1).time+time)*.5,m:n.m-7});
    heard.push({m:n.m+shift+(j%5===1?12:0)+(noisy&&j%23===11?1:0),time});
  }
  return {ns,bpm,heard,first:source[0].index};
}
async function run(){
  const stats={queries:0,skipped:0,hit:0,exactStart:0,unknown:[],wrong:[],falsePositives:[],unrelated:0,languages:{},elapsed:0,slowestMs:0};
  const start=performance.now();
  for(const [i,song] of W.library.entries()){
    if(song.category==='练习'||quick&&i>=8&&i%31!==0)continue;
    const f=fixture(song);
    if(!f){stats.skipped++;continue;}
    const t=performance.now(),r=await W.melodySearch.find(f.heard);
    stats.slowestMs=Math.max(stats.slowestMs,performance.now()-t);
    stats.queries++;
    const x=stats.languages[song.lang]??={queries:0,hits:0};
    x.queries++;
    if(!r)stats.unknown.push(song.id);
    else if(r.id!==song.id||Math.abs(r.bpm/f.bpm-1)>.015||!f.ns[r.index]?.m||f.ns[r.index].hold){
      stats.wrong.push({id:song.id,name:song.name,bpm:f.bpm,result:r});
    }else{
      stats.hit++;x.hits++;
      if(r.index===f.first)stats.exactStart++;
    }
    if(i%4===0){
      // Constrain random pitches to a scale so common melodic turns are likely.
      const unrelated=Array.from({length:42},(_,j)=>({time:j*.45+.017*rand(),m:60+[0,2,4,5,7,9,11][Math.floor(rand()*7)]}));
      const hit=await W.melodySearch.find(unrelated);
      if(hit)stats.falsePositives.push({i,hit});
      stats.unrelated++;
    }
    if(i%400===0)console.log(i,stats.hit,stats.queries,stats.wrong.length);
  }
  stats.elapsed=Math.round((performance.now()-start)/1000);
  const tag=(quick?'quick-':'')+(noisy?'noisy':'clean');
  fs.writeFileSync(__dirname+'/results/retrieve-'+tag+'.json',JSON.stringify(stats,null,2));
  console.log({...stats,unknown:stats.unknown.length,wrong:stats.wrong.slice(0,3),falsePositives:stats.falsePositives.slice(0,3)});
  assert.equal(stats.falsePositives.length,0);
  assert.equal(stats.wrong.length,0);
  assert.ok(stats.hit/stats.queries>(noisy?.75:.88));
}
run().catch(err=>{console.error(err);process.exitCode=1});
