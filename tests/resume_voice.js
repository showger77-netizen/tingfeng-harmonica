/* Silent event probe: resume just past a printed boundary while a voice still sounds. */
global.window=global;
global.document={hidden:false};
const assert=require('node:assert/strict');
for(const k of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook',
 'assets/world','assets/editions','collections','assets/pop-timing','assets/world-timing','timing','playback'])
 require('../'+k+'.js');
const W=Wind,log=[];
const node=()=>({gain:{},connect(){}});
global.AudioContext=class {currentTime=0;createGain(){return node()}createPeriodicWave(){}};
global.setInterval=()=>0;
W.instruments={prepare(){},output:node,mixer(){return {}},isHarp:()=>true,
 durationFor:d=>d,reed:(bus,m,t,d)=>log.push({m,t,d})};
let cuts=0,affected=0,missed=0,max=0;
for(const song of W.library){
 if(!W.voiceTiming?.[song.id]&&!W.worldVoiceTiming?.[song.id])continue;
 const p=new W.sound.Player();
 p.set(W.arrange(W.parse(song.src,song.root,song.meter),0),
   {song,meter:song.meter,bpm:song.bpm,pickup:song.pickup,expressive:false});
 const {sequence,clock}=p.plan;
 let prev,found=false;
 for(const s of sequence){
   if(s.continued)continue;
   if(prev?.playStop>s.beat){
     const gap=clock.at(prev.playStop)-s.time;
     if(gap>.02){
       found=true;cuts++;max=Math.max(max,gap);
       p.pos=clock.beat(s.time+gap/2);p.paused=true;p.count=0;
       log.length=0;p.play(false);p.playing=false;p.bus=null;
       if(!log.length||log[0].m!==prev.n.m||Math.abs(log[0].t-.045)>1e-6||
          Math.abs(log[0].d-gap/2)>1e-6)missed++;
       assert.equal(p.current,s.i);
     }
   }
   prev=s;
 }
 if(found)affected++;
}
console.log({affected,cuts,missed,max});
assert(cuts>0);assert.equal(missed,0);
