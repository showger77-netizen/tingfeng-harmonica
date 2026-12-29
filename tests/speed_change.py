"""Probe the real Player with a controlled audio clock, real timers are disabled
only during this deterministic test. Numeric reference independently reviewed
in the Antigravity conversation '口琴播放器节奏测试复核'.
"""
import json,sys
from browser_lab import lab,OUT

with lab() as p:
    result=p.evaluate("""async()=>{
      const W=Wind;
      const ctx=W.sound.init();
      await ctx.suspend();
      const emit=W.instruments.reed,band=W.instruments.accompaniment;
      const song={bpm:120,meter:'4/4',pickup:true,root:60,
        timing:[120,'source',[[0,0],[.5,.32],[1,.5],[2,1],[3,1.75],[4,2.5],[6,3.5]]]};
      const notes=W.arrange(W.parse('1/ | 2 3:0.75 4:1.25 5 | 6:1.25 7:0.25',60),0);
      const tied=W.arrange(W.parse('1/ | 2 3:0.75~ 3:1.25 5 | 6:1.25 7:0.25',60),0);
      const opts={song,bpm:120,meter:song.meter,pickup:true,lead:80,backing:0,sound:'reed'};
      let now=4,log=[],active;
      const make=(ns,custom={})=>{
        active?.pause();
        const p=active=new W.sound.Player();
        p.set(ns,{...opts,...custom});log=[];
        return p;
      };
      const data={};
      try{
        Object.defineProperty(ctx,'currentTime',{configurable:true,get:()=>now});
        W.instruments.reed=(bus,m,t,d,dynamic,style)=>log.push({m,t,d,carry:style.resumeSeconds||0});
        W.instruments.accompaniment=()=>{};
        const plan=make(notes).plan;
        data.onsets=plan.sequence.map(s=>s.time);
        data.held=make(tied).plan.sequence[2].seconds;
        data.inverse=plan.clock.beat(1.375);
        for(const rate of [1,.75]){
          const p=make(notes,{a:1,b:3,loop:true,bpm:rate*120});
          p.play(false);clearInterval(p.timer);
          now=p.start;
          const first=now;
          // Uneven callbacks, never missing the lookahead horizon, should
          // not change the scheduled Web Audio start times.
          for(let i=0;now-first<99.4*1.805/rate;i++){
            p.update();now+=[.015,.022,.027,.047,.17,.069][i%6];
          }
          const hits=log.filter(n=>n.m===62);
          data[rate]={period:p.plan.clock.total,count:hits.length,end:hits[99].t-hits[0].t,
            drift:Math.max(...hits.map(({t},i)=>Math.abs(t-first-i*1.805/rate))),
            wrong:log.filter((v,i)=>v.m!==[62,64,65][i%3]).length};
        }
        const p=make(tied);
        p.play(false);clearInterval(p.timer);
        const first=p.start,oldBus=p.bus;
        now=first+1.375;
        // Simulate a long lookahead in a background tab.
        p.schedule(first,0,4.1,0);
        const planned=log.find(n=>n.m===67).t-first;
        log=[];
        p.retime(90);clearInterval(p.timer);
        const boundary=p.beat;
        p.schedule(p.start,boundary,4.1,boundary);
        data.switched={planned,boundary,newBus:p.bus!==oldBus,log:log.map(v=>({...v,t:v.t-first}))};
        const current=p.bus;
        p.retime(90);clearInterval(p.timer);
        data.stable=current===p.bus;
      }finally{
        active?.pause();delete ctx.currentTime;
        W.instruments.reed=emit;W.instruments.accompaniment=band;
      }
      return data;
    }""")
    print(result,flush=True)
    (OUT/('speed-change'+('-before' if 'before' in sys.argv else '')+'.json')).write_text(json.dumps(result,indent=2),'utf8')
    assert result['onsets']==[0,.32,.75,1.1875,2.125,2.75,3.375]
    assert result['held']==1.375 and result['inverse']==2.5
    for key,seconds in [('1',178.695),('0.75',238.26)]:
        loop=result[key]
        assert loop['drift']<1e-6 and loop['count']==100 and not loop['wrong']
        assert abs(loop['end']-seconds)<1e-6
    change=result['switched']
    assert change['planned']==2.125 and abs(change['boundary']-2.5)<1e-7 and change['newBus']
    if 'before' not in sys.argv:
        held,after=change['log']
        assert abs(held['t']-1.375)<1e-7 and held['carry']>.8 and held['m']==64
        assert after['m']==67 and abs(after['t']-2.375)<1e-7 and not after['carry']
        assert result['stable']
