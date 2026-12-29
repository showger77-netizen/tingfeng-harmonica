"""Test live transport and actual WAV output offline, including pickups and held notes.
Run python tests/transport.py [pack] [quick]."""
import json,sys
from browser_lab import lab,OUT

with lab() as page:
    ev,wait,click=page.evaluate,page.wait_for_function,page.click
    page.set_default_timeout(16000)
    report={}
    if 'quick' not in sys.argv:
        report['intros']=ev("""()=>{
  const w=Wind, rows=[],inst=w.instruments;
  const totals={lead:0,band:0,clicks:0,ties:0};
  const realReed=inst.reed,realBand=inst.accompaniment;
  // Exercise the actual scheduler against a virtual clock, substituting only the
  // final sound generators. Real-time and WAV waveform checks follow below.
  try{for (const s of w.library) {
    const ns=w.arrange(w.parse(s.src,s.root,s.meter),0);
    const first=ns.find(n=>n.m!==null)?.beat;
    const p=new w.sound.Player();
    p.set(ns,{sound:'reed',lead:88,backing:55,meter:s.meter,song:s,root:s.root,bpm:s.bpm,pickup:s.pickup,repeat:s.repeat,gentle:s.id==='sky'});
    const {plan,part:track}=p,{clock}=plan;
    const melody=plan.sequence.filter(n=>n.n.m!==null&&!n.continued);
    const band=track.filter(e=>clock.span(e.beat,Math.min(plan.end-e.beat,e.len))>.005);
    const strong=plan.pulses.filter(c=>c.accent);
    const bars=plan.sequence.filter(x=>x.n.local===0&&!(s.pickup&&x.n.measure===1));
    let a=0,b=0;
    const check=(ok,msg)=>{if(!ok)throw Error(s.id+' '+msg)};
    check(strong.length===bars.length&&strong.every((c,i)=>Math.abs(c.beat-bars[i].beat)<.00001),'downbeat');
    check(plan.pulses.every((c,i)=>i===0||c.beat>plan.pulses[i-1].beat+.00001),'duplicate click');
    inst.reed=(out,m,t,d)=>{
      const n=melody[a++];
      check(n&&m===n.n.m&&Math.abs(t-(n.playTime??clock.at(n.beat)))<.000001&&Math.abs(t-clock.at(n.beat))<=.13&&Number.isFinite(d)&&d>0,'lead '+a);
    };
    inst.accompaniment=(out,e,t,d)=>{
      check(e===band[b++]&&Math.abs(t-clock.at(e.beat))<.000001&&Number.isFinite(d)&&d>0,'band '+b);
    };
    p.prePulses=[];p.resetCursors();
    for(let now=-.045;now<clock.total;now+=.14)p.schedule(0,clock.beat(now),clock.beat(now+.32),0);
    check(a===melody.length&&b===band.length,'missed attack');
    totals.lead+=a;totals.band+=b;totals.clicks+=plan.pulses.length;totals.ties+=plan.sequence.filter(n=>n.continued).length;
    const intro=plan.intro;
    const duration=(intro?.beats||0)*clock.lead;
    const sound=intro?.events||track.filter(e=>e.beat<first);
    const start=sound[0]?.beat+(intro?.beats||0);
    const anomaly=sound.some(e=>!Number.isFinite(e.m+e.v+e.len+e.beat)||e.len<=0||e.v<=0||e.m<21||e.m>109||intro&&e.beat+e.len>.0001);
    rows.push({id:s.id,first,measure:s.meter,tempo:s.bpm,written:!intro,duration,prep:duration+clock.at(first),start,anomaly,count:sound.length});
  }}finally{inst.reed=realReed;inst.accompaniment=realBand}
  return {totals,all:rows.length,original:rows.filter(r=>r.written).length,generated:rows.filter(r=>!r.written).length,
    longest:rows.filter(r=>!r.written).sort((a,b)=>b.duration-a.duration).slice(0,1),
    shortest:rows.sort((a,b)=>a.prep-b.prep).slice(0,1),
    issues:rows.filter(r=>!r.count||r.anomaly||Math.abs(r.start)>.001||r.duration>4.751||r.prep<1.299)};
}""")
        print('Intro coverage',report['intros'],flush=True)
        assert not report['intros']['issues']

    ev("""()=>{
      const w=Wind,app=w.app.player;
      const log=window.labClock={app,ticks:[],clicks:[],lead:[],band:[]};
      const tick=app.onTick,osc=OscillatorNode.prototype.start;
      app.onTick=(i,b,c)=>{
        tick(i,b,c);
        if(log.ticks.at(-1)?.count!==c)log.ticks.push({count:c,text:document.getElementById('cue').textContent});
      };
      OscillatorNode.prototype.start=function(t){
        if(this.type==='sine')log.clicks.push(t);
        return osc.call(this,t);
      };
      const real=w.instruments.reed,back=w.instruments.accompaniment;
      w.instruments.reed=(...a)=>{log.lead.push([a[1],a[2],a[3]]);return real(...a)};
      w.instruments.accompaniment=(...a)=>{log.band.push([a[1].voice||'piano',a[2],a[3],a[1].beat]);return back(...a)};
      log.clear=()=>{log.clicks=[];log.lead=[];log.band=[];log.ticks=[]};
      log.make=(src,other={})=>{
        log.p?.pause();log.clear();
        const opts={root:60,meter:'4/4',pickup:false,bpm:120,sound:'reed',volume:62,lead:88,backing:55,metro:false,countIn:0,...other};
        const ns=w.arrange(w.parse(src,60,opts.meter),0);
        const p=log.p=new w.sound.Player((i,b,c)=>{
          if(log.ticks.at(-1)?.count!==c)log.ticks.push({count:c,i,b});
        });
        p.set(ns,opts);return p;
      };
      log.src='1/ | 2:3 3~ | 3:2 0:2 | 0:4 | 5:4';
    }""")
    click('#play')
    wait("labClock.app.inIntro && labClock.app.remainingPre<2.72")
    click('#play')
    left=ev("labClock.app.preLeft")
    assert 0<left<3 and ev('labClock.app.pos===0')
    assert ev("labClock.ticks[0].text")=='前奏 3'
    click('#play')
    assert ev('labClock.app.preroll')==left
    wait('labClock.app.beat>.15')
    click('#play')
    report['sky']=ev("""()=>{
      const log=labClock,p=log.app;
      return {remaining:p.preroll,labels:log.ticks.map(x=>x.text),lead:log.lead[0][1]-p.start,
          intro:p.plan.intro.beats,pulses:p.plan.pulses.slice(0,3)};
    }""")
    assert abs(report['sky']['lead'])<.002
    assert '前奏 1' in report['sky']['labels'] and '前奏 2' in report['sky']['labels']
    click('#back');ev('labClock.clear()');click('#play')
    wait('labClock.app.inIntro && labClock.app.remainingPre > 1.5')
    before_solo=ev('[labClock.app.preroll, labClock.app.start]')
    click('#volume');click('[data-mix="solo"]')
    assert ev('([p,s]) => labClock.app.preroll===p && Math.abs(labClock.app.start-s)<1e-6 && labClock.app.hasIntro && !labClock.app.inIntro && labClock.lead.length===0', before_solo)
    wait("document.getElementById('cue').textContent.startsWith('预备 ')",timeout=1200)
    click('[data-mix="light"]')
    assert ev('([p,s]) => labClock.app.preroll===p && Math.abs(labClock.app.start-s)<1e-6 && labClock.app.inIntro', before_solo)
    wait('labClock.app.beat>.05')
    click('#mixPlay');click('#mixReset');page.keyboard.press('Escape')
    click('#back')
    if 'quick' not in sys.argv:
        click('#tempo')
        ev("""()=>{const slider=document.getElementById('tempoRange');slider.value=30;slider.dispatchEvent(new Event('change'))}""")
        assert ev('labClock.app.opts.bpm===30&&labClock.app.plan.intro.beats*2<=4.75')
        page.keyboard.press('Escape')
    print('DOM transport',report['sky'],flush=True)

    # Count from the next written downbeat, even when the pickup is only half a beat.
    ev("""()=>{labClock.make(labClock.src,{pickup:true,countIn:4,metro:true}).play()}""")
    wait('labClock.p.beat>1.65')
    report['pickup']=ev("""()=>{
      const log=labClock,p=log.p;
      p.pause();
      const clicks=log.clicks.map(x=>2*(x-p.start)),ticks=log.ticks.map(x=>x.count);
      const remaining=p.preLeft,pos=p.pos;
      p.play();
      const resume=p.start+pos*.5-Wind.sound.init().currentTime;
      const count=p.preroll;p.pause();
      return {clicks,ticks,remaining,pos,resume,count};
    }""")
    print('Half-beat pickup',report['pickup'],flush=True)
    pickup=report['pickup']
    assert pickup['ticks']==[4,3,2,1,0]
    assert len(pickup['clicks'])>=6 and max(abs(x-(i-3.5)) for i,x in enumerate(pickup['clicks']))<.005
    assert pickup['remaining']==pickup['count']==0 and pickup['resume']<.07

    # Pausing a count without a backing track must also retain only the remaining clicks.
    ev("""()=>{labClock.make('1 2 3 4',{backing:0,countIn:3}).play()}""")
    wait("labClock.p.remainingPre<2.3")
    assert ev("""()=>{
      const p=labClock.p;p.pause();const left=p.preLeft;
      p.play();const okay=left>0&&p.preroll===left&&!p.hasIntro;
      p.pause();return okay;
    }""")

    # Initial solo with countIn=0 starts immediately; pausing in intro -> backing=0 -> play keeps remaining count.
    assert ev("""()=>{
      const p=labClock.make(labClock.src,{pickup:true,backing:0,countIn:0});
      p.play();const direct=p.preroll===0&&!p.hasIntro&&!p.inIntro;p.pause();return direct;
    }""")
    ev("""()=>{labClock.make(labClock.src,{pickup:true}).play()}""")
    wait("labClock.p.remainingPre<2.8")
    assert ev("""()=>{
      const log=labClock,p=log.p;p.pause();const left=p.preLeft;
      p.mix(88,0);log.clear();p.play();
      const held=left>0&&p.preroll===left&&p.hasIntro&&!p.inIntro&&p.pos===0&&log.lead.length===0;
      p.mix(88,55);const restored=p.inIntro;p.pause();
      return held&&restored;
    }""")

    # A change of tempo in the intro must leave the score parked on its first note.
    ev("""()=>{labClock.make(labClock.src,{pickup:true}).play()}""")
    wait("labClock.p.remainingPre<3.1")
    report['retime']=ev("""()=>{
      const log=labClock,p=log.p;
      const track=p.part,plan=p.plan,before=p.remainingPre;
      p.retime(60);
      const reflow=p.part!==track&&p.plan!==plan,after=p.preroll;
      const intro=p.inIntro,pos=p.pos;
      p.seek(8.3);log.clear();
      // Seek into the middle of a six-beat rest, without a new lead-in.
      p.seek(8.3,true);
      const seek={intro:p.inIntro,preroll:p.preroll,lead:log.lead.length,parts:log.band.length};
      p.pause();return {reflow,before,after,intro,pos,seek};
    }""")
    row=report['retime']
    assert row['reflow'] and row['intro'] and row['pos']==0 and 0<row['after']<=row['before']+.00001
    assert row['seek']['parts'] and not row['seek']['lead'] and not row['seek']['preroll']

    # A-B starts on the second half of a tie, so that half needs one fresh attack per lap.
    ev("""()=>{labClock.make(labClock.src,{pickup:true,bpm:240,a:3,b:3,metro:true,loop:true}).play()}""")
    wait("labClock.lead.length>=4")
    report['loop']=ev("""()=>{
      const log=labClock,p=log.p;p.pause();
      return {held:p.plan.sequence[0].n.hold,intro:p.plan.intro,preroll:p.preroll,
        starts:log.lead.map(([m,t])=>[m,t-log.lead[0][1]]),ticks:log.clicks.map(t=>t-log.clicks[0])};
    }""")
    loop=report['loop']
    assert loop['held'] and not loop['intro'] and not loop['preroll']
    assert all(m==64 and abs(t-i*.5)<.002 for i,(m,t) in enumerate(loop['starts']))
    assert len(loop['ticks'])>=7 and all(abs(t-i*.25)<.002 for i,t in enumerate(loop['ticks']))
    print('Retiming and A-B',row,loop,flush=True)

    # Fast-tempo count: the intro runs for two bars, but only once under repeat;
    # retiming across the 1.3s threshold must not shrink remaining preroll.
    ev("""()=>{labClock.make('1/ 2/',{bpm:240,metro:true}).play()}""")
    wait("labClock.p.remainingPre<6.5")
    assert ev("""()=>{
      const p=labClock.p,before=p.remainingPre;
      labClock.clear();
      p.retime(120);
      const start=p.start+p.plan.clock.at(-p.preroll);
      const okay=p.pos===0&&p.inIntro&&p.preroll>4.5&&Math.abs(p.preroll-before)<.15
        &&p.plan.intro.beats===4&&labClock.band.some(e=>Math.abs(e[1]-start)<.002);
      p.pause();return okay;
    }""")

    ev("""()=>{labClock.make('1/ 2/',{bpm:240,metro:true,loop:true}).play()}""")
    wait("labClock.lead.length>=8")
    report['introLoop']=ev("""()=>{
      const log=labClock,p=log.p;p.pause();
      return {strong:p.prePulses.filter(x=>x.accent).map(x=>x.beat),
        clicks:log.clicks.map(t=>t-log.clicks[0]),lead:log.lead.map(x=>x[1]-log.lead[0][1]),
        expected:p.plan.intro.events.length,played:log.band.filter(x=>x[3]<0).length};
    }""")
    fast=report['introLoop']
    assert fast['strong']==[-8,-4] and fast['expected']==fast['played']
    assert len(fast['clicks'])>=11 and all(abs(t-i*.25)<.002 for i,t in enumerate(fast['clicks']))
    assert all(abs(t-i*.125)<.002 for i,t in enumerate(fast['lead']))

    report['waves']=ev("""async()=>{
      const w=Wind,log=labClock;
      const rows={};
      const cases=[['mix',log.src,{pickup:true}],['solo',log.src,{pickup:true,backing:0}],
        ['band',log.src,{pickup:true,lead:0}],['written','0:4 | 1 2 3 4',{}],
        ['cut',log.src,{pickup:true,a:3,b:4}],['compound','1/ 2/ 3/ 4/ 5/ 6/',{meter:'6/8'}]];
      for(const [name,src,opts]of cases){
        const p=log.make(src,{...opts,metro:true,countIn:4});
        const {plan,part}=p,sec=60/p.opts.bpm;
        const offset=p.opts.backing&&plan.intro?plan.intro.beats*sec:0;
        const buf=await w.bounce.render(plan,part,p.opts),wav=w.bounce.wave(buf),view=new DataView(wav.buffer);
        const sr=view.getUint32(24,true),seconds=view.getUint32(40,true)/(4*sr);
        const power=(a,b)=>{
          let sum=0,n=0;
          for(let i=Math.floor(a*sr);i<Math.floor(b*sr);i++){
            const l=view.getInt16(44+i*4,true)/32768,r=view.getInt16(46+i*4,true)/32768;
            sum+=(l*l+r*r)/2;n++;
          }
          return +(10*Math.log10(sum/n+1e-14)).toFixed(2);
        };
        const expected=plan.sequence.filter(s=>s.n.m!==null&&!s.continued).map(s=>offset+s.beat*sec);
        rows[name]={sr,seconds,offset,timingError:seconds-(offset+plan.end*sec+.8),
          intro:plan.intro?.beats||0,lead:log.lead.map(([m,t])=>t),expected:p.opts.lead?expected:[],
          firstDb:power(.12,.45),restDb:seconds>offset+5.3?power(offset+4.5,offset+5.3):null,clicks:log.clicks.length};
      }
      return rows;
    }""")
    waves=report['waves']
    for key,w in waves.items():
        assert w['sr']==24000 and abs(w['timingError'])<.00005 and w['clicks']==0,(key,w)
        assert w['expected']==w['lead'] and w['firstDb']>-49,(key,w)
    assert waves['mix']['intro']==3.5 and waves['mix']['offset']==waves['band']['offset']==1.75
    assert waves['mix']['lead']==[1.75,2,3.5,8] and waves['solo']['offset']==0
    assert waves['mix']['restDb']>-48 and waves['band']['restDb']>-48 and waves['solo']['restDb']<-65
    assert waves['written']['offset']==0 and waves['written']['lead'][0]==2 and waves['cut']['offset']==0
    assert waves['compound']['intro']==3
    print('WAV',[(k,v['seconds'],v['firstDb'])for k,v in waves.items()])
    (OUT/('transport-pack.json' if 'pack' in sys.argv else 'transport.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')

