/* Silent event probe: early onsets, cross-tie late attacks, arbitrary seeks and pause/retime recovery. */
'use strict';
global.window=global;
global.document={hidden:false};
const assert=require('node:assert/strict');
for(const k of ['core','rhythm','timing','playback'])require('../'+k+'.js');

const W=Wind,log=[],backing=[],clicks=[];
const gainParam=()=>({
  value:1,
  cancelScheduledValues(){},
  setValueAtTime(v){this.value=v;},
  linearRampToValueAtTime(v){this.value=v;},
  setTargetAtTime(v){this.value=v;}
});
const node=()=>({gain:gainParam(),connect(){},disconnect(){}});
let audioCtx;
global.AudioContext=class{
  constructor(){this.currentTime=0;this.state='running';this.destination=node();audioCtx=this;}
  resume(){}
  createGain(){return node();}
  createPeriodicWave(){return {};}
  createOscillator(){
    const osc={
      type:'sine',
      frequency:{setValueAtTime(hz,when){osc.hz=hz;osc.when=when;}},
      setPeriodicWave(){},
      connect(){},
      start(when){clicks.push({hz:osc.hz,t:when});},
      stop(){}
    };
    return osc;
  }
};
global.setInterval=()=>1;
global.clearInterval=()=>{};
global.setTimeout=()=>{};

W.instruments={
  prepare(){},
  output:node,
  mixer(){return {leadGain:node(),backGain:node()};},
  isHarp:kind=>kind==='reed'||kind==='bright',
  expression:()=>({}),
  durationFor:d=>d,
  reed:(bus,m,t,d,expressive,style)=>log.push({m,t,d,expressive,resumeSeconds:style?.resumeSeconds}),
  accompaniment:(mix,e,t,d,elapsed)=>backing.push({m:e.m,voice:e.voice||'piano',t,d,elapsed})
};

function encodeDeltas(pairs){
  const bytes=new Uint8Array(pairs.length*2);
  for(let i=0;i<pairs.length;i++){
    // The player reads signed two's-complement bytes without a bias.
    bytes[i*2]=pairs[i][0]&255;
    bytes[i*2+1]=pairs[i][1]&255;
  }
  return Buffer.from(bytes).toString('base64');
}

const near=(a,b,eps=1e-5)=>assert(Math.abs(a-b)<=eps,`expected ${a} ≈ ${b}`);

function advance(player,seconds){
  const end=audioCtx.currentTime+seconds;
  while(audioCtx.currentTime+.2<end){
    audioCtx.currentTime+=.2;
    player.update();
  }
  audioCtx.currentTime=end;
  player.update();
}

W.voiceTiming={};
// Virtual ensemble stub: emits one chord attack per written bar so accompaniment
// beat alignment can be verified alongside solo voice shifts.
W.ensemble={
  rests:()=>[],
  arrange(notes,opts,plan){
    const bars=[];
    for(let b=0;b<plan.end-.0001;b+=plan.measureLength){
      bars.push({beat:b,len:Math.min(plan.measureLength,plan.end-b),m:48,v:.7,voice:'piano'});
    }
    return bars;
  }
};

// 1. Early onset: go(i), paused selection -> play(), count-in, pause/retime in pre-beat window, and progress-bar seek.
{
  const song={id:'v-early',name:'Virtual Early',src:'1 2 3 4 | 5 6 5 -',root:60,meter:'4/4',bpm:120,pickup:false};
  // At 120 BPM (0.5s/beat), scale = 0.002s/unit.
  // Attack 4 ('5' at beat 4.0, time 2.0s) gets -70 units = -0.14s (-0.28 beats -> playBeat 3.72, playTime 1.86s).
  W.voiceTiming[song.id]=encodeDeltas([[0,0],[10,0],[-15,0],[0,-10],[-70,0],[20,0],[-30,15]]);
  const notes=W.arrange(W.parse(song.src,song.root,song.meter),0);
  const ticks=[];
  const p=new W.sound.Player((i,beat,count)=>ticks.push({i,beat,count}),()=>{});
  p.set(notes,{song,meter:song.meter,bpm:song.bpm,sound:'reed',expressive:true,backing:50,metro:true,countIn:0});
  p.play(false);p.pause(); // ensure audioCtx is initialized

  const target=p.plan.sequence[4];
  assert.equal(target.beat,4);
  assert(target.playBeat<target.beat-.25);

  // 1a. Immediate jump with go(i, true): full voice, no resumeSeconds, UI & backing stay on beat 4.
  audioCtx.currentTime=10;
  log.length=backing.length=clicks.length=ticks.length=0;
  p.go(target.i,true);
  assert.equal(p.current,target.i);
  near(p.beat,4);
  assert(log.length>=1);
  assert.equal(log[0].m,target.n.m);
  near(log[0].t,10.045);
  near(log[0].d,target.playSeconds);
  assert.equal(log[0].resumeSeconds,undefined);
  // Accompaniment at bar 2 (beat 4) enters after the solo pre-beat lead-in, with 0 elapsed chop.
  const preLead=target.time-target.playTime;
  assert.equal(backing.length,1);
  near(backing[0].t,10.045+preLead);
  near(backing[0].elapsed,0);
  p.pause();

  // 1b. Paused selection via go(i, false) keeps the selected note, then play() plays full attack.
  audioCtx.currentTime=20;
  ticks.length=0;
  p.go(target.i,false);
  assert.equal(p.playing,false);
  assert.equal(p.current,target.i);
  assert.equal(p.index,4);
  near(p.beat,4);
  assert.equal(ticks.at(-1).i,target.i);
  near(ticks.at(-1).beat,4);

  log.length=backing.length=0;
  p.play(false);
  assert.equal(p.current,target.i);
  near(p.beat,4);
  assert.equal(log[0].m,target.n.m);
  near(log[0].t,20.045);
  near(log[0].d,target.playSeconds);
  assert.equal(log[0].resumeSeconds,undefined);

  // 1c. Pause halfway inside the pre-beat window [playTime, time) keeps selected note and resumes remainder.
  audioCtx.currentTime=20.045+preLead/2;
  p.pause();
  assert.equal(p.current,target.i);
  near(p.beat,4);
  log.length=backing.length=0;
  p.play(false);
  assert.equal(p.current,target.i);
  near(p.beat,4);
  assert.equal(log[0].m,target.n.m);
  near(log[0].t,audioCtx.currentTime+.045);
  near(log[0].d,target.playSeconds-preLead/2);
  near(log[0].resumeSeconds,preLead/2);
  near(backing[0].t,audioCtx.currentTime+.045+preLead/2);
  p.pause();

  // 1d. Live retime inside the pre-beat window [playTime, time) continues without dropping or re-attacking.
  audioCtx.currentTime=30;
  p.go(target.i,true);
  audioCtx.currentTime=30.045+preLead/2;
  log.length=backing.length=0;
  p.retime(60); // Half speed: remaining time doubles!
  const slowTarget=p.plan.sequence[4];
  assert.equal(log[0].m,slowTarget.n.m);
  near(log[0].t,audioCtx.currentTime);
  near(log[0].d,slowTarget.playSeconds-preLead);
  near(log[0].resumeSeconds,preLead);
  p.retime(120);
  p.pause();

  // 1e. go(i, false) with count-in (countIn = 2): early attack enters during the final count-in beat in full.
  p.opts.countIn=2;
  audioCtx.currentTime=40;
  log.length=0;
  p.go(target.i,false);
  p.play(true);
  advance(p,1.2);
  assert(log.length>=1);
  assert.equal(log[0].m,target.n.m);
  near(log[0].d,target.playSeconds);
  assert.equal(log[0].resumeSeconds,undefined);
  p.pause();
  p.opts.countIn=0;

  // 1f. Arbitrary-time progress-bar seek(to) never jumps backward and slices by real sounding span.
  for(const to of [3.6, target.playBeat+.06, 4.0, 4.25]){
    audioCtx.currentTime+=2;
    ticks.length=log.length=0;
    p.seek(to,true);
    near(p.pos,to);
    near(p.beat,to);
    assert(ticks.every(x=>x.beat>=to-1e-6));
    if(to>target.playBeat+.01&&to<target.playStop-.01){
      const elapsed=p.plan.clock.at(to)-target.playTime;
      assert.equal(log[0].m,target.n.m);
      near(log[0].t,audioCtx.currentTime+.045);
      near(log[0].d,target.playTime+target.playSeconds-p.plan.clock.at(to));
      near(log[0].resumeSeconds,elapsed);
    }
    p.pause();
  }
}

// 2. Cross-tie late onset & preceding sustained voice: no rushing ("不抢拍") and no missed prior voice ("不漏前音").
{
  // Cell 0: '1' [0, 1); Cell 1: '2//~' [1, 1.25); Cell 2: '2' [1.25, 2.25) continued; Cell 3: '3' [2.25, 3.25); Cell 4: '4' [3.25, 4).
  const song={id:'v-tie-late',name:'Virtual Cross Tie',src:'1 2//~ 2 3 4:3/4',root:60,meter:'4/4',bpm:120,pickup:false};
  // Push attack 1 ('2//~ 2') +95 units (+0.19s = +0.38 beats -> playBeat = 1.38 > cell 2's beat 1.25!).
  // Because cell 0 is adjacent to cell 1, timeSolo sustains cell 0 up to cell 1's playBeat (1.38).
  W.voiceTiming[song.id]=encodeDeltas([[0,0],[95,0],[-60,0],[0,0]]);
  const notes=W.arrange(W.parse(song.src,song.root,song.meter),0);
  const p=new W.sound.Player();
  p.set(notes,{song,meter:song.meter,bpm:song.bpm,sound:'reed',expressive:true,backing:0,countIn:0});

  const prev=p.plan.sequence[0],tieHead=p.plan.sequence[1],tieCont=p.plan.sequence[2],afterTie=p.plan.sequence[3];
  assert.equal(tieCont.continued,true);
  assert(tieHead.playBeat>tieCont.beat+.1,'tied attack onset crosses into continued cell');
  near(prev.playStop,tieHead.playBeat);

  // Resume point inside the continued cell [1.25, 1.38), while prev is still sounding and tieHead has not started.
  const cutBeat=1.30;
  const cutTime=p.plan.clock.at(cutBeat);
  const prevRemain=p.plan.clock.at(prev.playStop)-cutTime;

  // 2a. Pause & resume at cutBeat: recovers prev's tail AND schedules tieHead at playBeat (no duplicate from tieCont).
  audioCtx.currentTime=50;
  p.play(false);
  advance(p,cutTime+.045);
  near(p.beat,cutBeat,1e-4);
  p.pause();
  log.length=0;
  const restart=audioCtx.currentTime+.045;
  p.play(false);
  advance(p,.6);
  assert(log.length>=2);
  assert.equal(log[0].m,prev.n.m);
  near(log[0].t,restart);
  near(log[0].d,prevRemain,1e-4);
  assert(log[0].resumeSeconds>.6);
  assert.equal(log[1].m,tieHead.n.m);
  near(log[1].t,restart+prevRemain,1e-4);
  near(log[1].d,tieHead.playSeconds,1e-4);
  assert.equal(log[1].resumeSeconds,undefined);
  // Ensure tieCont did NOT emit a second D4 event; the next event is '3' (E4).
  if(log[2])assert.equal(log[2].m,afterTie.n.m);
  p.pause();

  // 2b. Live retime at cutBeat: recovers prev's scaled tail and delays tieHead to its scaled playBeat.
  audioCtx.currentTime=60;
  p.go(0,true);
  advance(p,cutTime+.045);
  log.length=0;
  const anchor=audioCtx.currentTime;
  p.retime(60); // 0.5x speed -> remaining durations double
  advance(p,1.2);
  const slowTie=p.plan.sequence[1];
  assert(log.length>=2);
  assert.equal(log[0].m,prev.n.m);
  near(log[0].t,anchor);
  near(log[0].d,prevRemain*2,1e-4);
  assert.equal(log[1].m,slowTie.n.m);
  near(log[1].t,anchor+prevRemain*2,1e-4);
  near(log[1].d,slowTie.playSeconds,1e-4);
  assert.equal(log[1].resumeSeconds,undefined);
  p.retime(120);
  p.pause();

  // 2c. Arbitrary seek(cutBeat, true) into continued cell before late onset: neither misses prev nor rushes tieHead.
  audioCtx.currentTime=70;
  log.length=0;
  p.seek(cutBeat,true);
  near(p.beat,cutBeat);
  assert.equal(p.current,tieCont.i);
  advance(p,.6);
  assert.equal(log[0].m,prev.n.m);
  near(log[0].t,70.045);
  near(log[0].d,prevRemain,1e-4);
  assert.equal(log[1].m,tieHead.n.m);
  near(log[1].t,70.045+prevRemain,1e-4);
  near(log[1].d,tieHead.playSeconds,1e-4);
  assert.equal(log[1].resumeSeconds,undefined);
  p.pause();
}

// 3. Cross-tie late onset after a rest + early onset crossing backward over a rest.
{
  // Cell 0: '1:3/4' [0, 0.75); Cell 1: '0//' [0.75, 1.0) rest;
  // Cell 2: '2//~' [1.0, 1.25); Cell 3: '2:3/4' [1.25, 2.0) continued;
  // Cell 4: '0//' [2.0, 2.25) rest; Cell 5: '5:7/4' [2.25, 4.0) early onset crossing before rest at 2.0!
  const song={id:'v-rest-cross',name:'Virtual Rest Cross',src:'1:3/4 0// 2//~ 2:3/4 0// 5:7/4',root:60,meter:'4/4',bpm:120,pickup:false};
  W.voiceTiming[song.id]=encodeDeltas([[0,-20],[100,0],[-95,0]]);
  const notes=W.arrange(W.parse(song.src,song.root,song.meter),0);
  const p=new W.sound.Player();
  p.set(notes,{song,meter:song.meter,bpm:song.bpm,sound:'reed',expressive:true,backing:0,countIn:0});

  const first=p.plan.sequence[0],tieHead=p.plan.sequence[2],tieCont=p.plan.sequence[3],rest2=p.plan.sequence[4],earlyAfterRest=p.plan.sequence[5];
  assert(first.playStop<1.0,'first note finishes before tie');
  assert(tieHead.playBeat>tieCont.beat+.08,'tie onset is after continued cell boundary');
  assert(earlyAfterRest.playBeat<rest2.beat-.05,'attack after rest starts before the rest written beat');

  // 3a. Resume inside tieCont [1.25, tieHead.playBeat) when no prior note is sounding: stays silent until tieHead.playBeat.
  audioCtx.currentTime=80;
  const probeBeat=1.28;
  p.pos=probeBeat;p.paused=true;p.count=0;
  log.length=0;
  p.play(false);
  const waitSec=p.plan.clock.at(tieHead.playBeat)-p.plan.clock.at(probeBeat);
  assert.equal(log[0].m,tieHead.n.m);
  near(log[0].t,80.045+waitSec);
  near(log[0].d,tieHead.playSeconds);
  assert.equal(log[0].resumeSeconds,undefined);
  p.pause();

  // 3b. Continuous playback schedules earlyAfterRest on time at playBeat (not blocked by continued cell or rest).
  audioCtx.currentTime=90;
  log.length=0;
  p.go(0,true);
  advance(p,2.2);
  assert.equal(log.length,3);
  near(log[2].t,90.045+earlyAfterRest.playTime);
  near(log[2].d,earlyAfterRest.playSeconds);
  assert.equal(log[2].resumeSeconds,undefined);
  p.pause();

  // 3c. Pause & resume between earlyAfterRest.playBeat and rest2.beat/earlyAfterRest.beat recovers earlyAfterRest mid-voice.
  const midEarlyBeat=(earlyAfterRest.playBeat+rest2.beat)/2;
  const midEarlyTime=p.plan.clock.at(midEarlyBeat);
  audioCtx.currentTime=100;
  p.go(0,true);
  advance(p,midEarlyTime+.045);
  p.pause();
  log.length=0;
  p.play(false);
  assert(log.length>=1);
  assert.equal(log[0].m,earlyAfterRest.n.m);
  near(log[0].t,audioCtx.currentTime+.045);
  near(log[0].d,earlyAfterRest.playTime+earlyAfterRest.playSeconds-midEarlyTime,1e-4);
  near(log[0].resumeSeconds,midEarlyTime-earlyAfterRest.playTime,1e-4);
  p.pause();
}

// 4. Regression guard: late release crossing a printed note boundary on resume (virtual equivalent of resume_voice.js).
{
  const song={id:'v-late-release',name:'Virtual Late Release',src:'1 2 3 4',root:60,meter:'4/4',bpm:120,pickup:false};
  // Attack 1 ('2' at beat 1.0, time 0.5s) delayed by +50 units (+0.10s -> playTime 0.60s);
  // Attack 0 ('1' at beat 0.0) sustains to 0.60s (playStop = 1.20 > 1.0).
  W.voiceTiming[song.id]=encodeDeltas([[0,0],[50,0],[0,0],[0,0]]);
  const notes=W.arrange(W.parse(song.src,song.root,song.meter),0);
  const p=new W.sound.Player();
  p.set(notes,{song,meter:song.meter,bpm:song.bpm,sound:'reed',expressive:false});
  const {sequence,clock}=p.plan;
  const prev=sequence[0],s=sequence[1];
  const gap=clock.at(prev.playStop)-s.time;
  assert(gap>.08);
  audioCtx.currentTime=110;
  p.pos=clock.beat(s.time+gap/2);p.paused=true;p.count=0;
  log.length=0;
  p.play(false);
  assert.equal(p.current,s.i);
  assert(log.length>=2);
  assert.equal(log[0].m,prev.n.m);
  near(log[0].t,110.045,1e-6);
  near(log[0].d,gap/2,1e-6);
  assert.equal(log[1].m,s.n.m);
  near(log[1].t,110.045+gap/2,1e-6);
  near(log[1].d,s.playSeconds,1e-6);
  p.pause();
}

console.log('seek_voice: ok');
