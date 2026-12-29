"""Interaction tests for the offline reader, under a clean, throwaway browser context."""
from pathlib import Path
from catalog_manifest import verify_catalog
import json, math, struct, io, wave, zipfile, time
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tests'/'results'
def binary_song():
    dest=io.BytesIO()
    with wave.open(dest,'wb') as wav:
        wav.setnchannels(1)
        wav.setframerate(22050)
        wav.setsampwidth(2)
        for m in [60,62,64,65,67,69,70,72]:
            vals=[]
            for i in range(11025):
                t=i/22050
                a=min(1,t*80,max(0,(.47-t)*22))
                f=math.tau*t*440*2**((m-69)/12)
                vals.append(round(a*(14500*math.sin(f)+2300*math.sin(2*f))))
            wav.writeframes(struct.pack('<'+'h'*len(vals),*vals))
    return dest.getvalue()
xml=b"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
<work><work-title>Town</work-title></work>
<part-list><score-part id="P1"><part-name>Flute</part-name></score-part></part-list>
<part id="P1"><measure number="1">
<attributes><divisions>8</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes><sound tempo="84"/>
<note><pitch><step>C</step><octave>4</octave></pitch><duration>8</duration><voice>1</voice></note>
<note><pitch><step>D</step><alter>1</alter><octave>4</octave></pitch><duration>8</duration><voice>1</voice></note>
<note><rest/><duration>16</duration><voice>1</voice></note>
<backup><duration>32</duration></backup>
<note><pitch><step>F</step><octave>5</octave></pitch><duration>32</duration><voice>2</voice></note>
</measure></part></score-partwise>"""
abc=b'X:1\nT:Test Tune\nM:4/4\nL:1/4\nK:G\nG A B c | d e f g |'
def packed_xml():
    dest=io.BytesIO()
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('score.musicxml',xml)
        z.writestr('META-INF/container.xml','<container><rootfiles><rootfile full-path="score.musicxml"/></rootfiles></container>')
    return dest.getvalue()
def flows(p,mode,shot):
    p.set_default_timeout(6000)
    def click(s):p.locator(s).first.click()
    def state(s):return p.evaluate(s)
    def val(s):return p.input_value(s)
    def close():p.keyboard.press("Escape");p.wait_for_timeout(75)
    def upload(s,n,content,mime="application/octet-stream"):
        p.set_input_files(s,files={"name":n,"mimeType":mime,"buffer":content})
    if mode=='perf':
        p.set_default_timeout(25000)
        measure=state("""async()=>{
          const W=Wind,bank=W.instruments.banks.reed;
          await W.instruments.prepare();
          const result={samples:Array.from(bank.values(),s=>[s.key,+s.buf.duration.toFixed(3),s.loopEnd<s.buf.duration]),held:[],articulations:[],natural:[]};
          const notes=W.arrange(W.parse("1 1 2 4 | 5 6 #6 7 | 1':4~ | 1':2 0:2"),0)
          const example=W.sound.timeline(notes);
          result.articulations=example.sequence.map((s,i)=>W.instruments.expression(example.sequence,i));
          for(const m of [60,61,65,68,69,72,74,79,82,85,91,97]){
            const hz=24000,dur=4.5,context=new OfflineAudioContext(1,hz*dur,hz);
            W.instruments.reed(context.destination,m,0,dur,true,{strength:.95,finish:true})
            const data=(await context.startRendering()).getChannelData(0);
            const rms=(from,to)=>{
              let power=0;
              for(let i=from;i<to;i++)power+=data[i]*data[i];
              return +(10*Math.log10(Math.max(1e-10,power/(to-from)))).toFixed(1)
            }
            const levels=[];
            for(let k=1;k<=20;k++)levels.push(rms(k*4800,(k+1)*4800));
            result.held.push([m,Math.max(...levels),Math.min(...levels),levels.at(-1)])
          }
          for(const id of ['sky','free','jay-daoxiang','song-lemon','book-bee']){
            W.app.selectSong(id);const p=W.app.player;
            const measure=async expressive=>{
              const buf=await W.bounce.render(p.plan,p.part,{...p.opts,lead:95,backing:0,volume:60,expressive},12);
              return buf.getChannelData(0)
            }
            const a=await measure(false),b=await measure(true);
            let aa=0,bb=0,diff=0,peak=0;
            for(let i=0;i<a.length;i++){aa+=a[i]**2;bb+=b[i]**2;diff+=(b[i]-a[i])**2;peak=Math.max(peak,Math.abs(b[i]));}
            result.natural.push([id,a.length===b.length,+(10*Math.log10(bb/aa)).toFixed(2),+(diff/aa).toFixed(2),+peak.toFixed(3)])
          }
          return result
        }""")
        print('Samples',measure['samples'])
        print('Sustains',measure['held'])
        print('A/B',measure['natural'])
        print('Phrasing',measure['articulations'][:4])
        for pitch,first,low,last in measure['held']:
            assert low>-45 and first-low<21,(pitch,first,low,last)
        for id,same,db,delta,peak in measure['natural']:
            assert same and abs(db)<3.5 and delta>.05 and peak<.8
        return
    if mode=='clock':
        result=state("""()=>{
          const W=Wind,m=W.app.song,arrange=(s,src=s.src)=>W.arrange(W.parse(src,s.root,s.meter),0);
          const guide=(s,opts={})=>W.sound.timeline(arrange(s),{meter:s.meter,pickup:s.pickup,repeat:s.repeat,...opts});
          const checks={};
          for(const [name,src]of Object.entries({gentle:m.src,even:m.even,photo:m.original})){
            const s={...m,src},p=guide(s);
            const strong=p.pulses.filter(v=>v.accent).map(v=>+v.beat.toFixed(3));
            const starts=p.sequence.filter(v=>v.n.local<.0001&&v.n.measure>1).map(v=>+v.beat.toFixed(3));
            if(JSON.stringify(strong)!==JSON.stringify(starts))throw Error('Downbeat mismatch '+name);
            checks[name]=[strong.length,strong[0],strong[13],strong[38]];
          }
          const free=W.library.find(s=>s.id==='free'),f=guide(free);
          const six=guide(W.library.find(s=>s.id==='book-row'));
          const ab=guide(m,{a:3,b:6});
          const short={src:"5/ | 1 2 3 4 | 5:4",root:60,pickup:true,meter:'4/4'};
          return {checks,repeat:f.pulses.filter(p=>p.accent).length,six:six.pulses.slice(0,5),cut:ab.pulses,
            fractional:guide(short).pulses.filter(p=>p.accent).map(p=>p.beat)}
        }""")
        print('Beat alignment',result)
        assert result['checks']['photo']==[43,1,53.5,154] and result['checks']['gentle']==[43,1,53,153]
        assert result['repeat']==48 and result['fractional']==[.5,4.5]
        assert result['six'][1]['beat']==1.5 and result['cut'][0]['beat']==.5
        state("""async()=>{
          const W=Wind;
          await W.instruments.prepare();
          const p=new W.sound.Player();
          const lead=[],clicks=[];
          const realReed=W.instruments.reed,osc=OscillatorNode.prototype.start;
          W.instruments.reed=(...a)=>{lead.push([a[1],a[2]]);return realReed(...a)};
          OscillatorNode.prototype.start=function(t){if(this.type==='sine')clicks.push(t);return osc.call(this,t)};
          self.debugLoop={p,lead,clicks};
          p.set(W.arrange(W.parse("1/ 2/ 3 4 5"),0),{a:0,b:1,bpm:120,loop:true,metro:true,lead:95,backing:26,sound:'reed',meter:'4/4',countIn:2});
        }""")
        p.evaluate('debugLoop.p.play()')
        p.wait_for_function('debugLoop.lead.length>=14 && debugLoop.clicks.length>=7',timeout=11000)
        res=state("""()=>{
          const {p,lead,clicks}=debugLoop;
          p.pause();
          return {count:lead.length,err:Math.max(...lead.map(([m,t],i)=>Math.abs(t-lead[0][1]-i*.25))),
             notes:lead.map(n=>n[0]).slice(0,6),clicks:clicks.length,drift:Math.max(...clicks.map((t,i)=>Math.abs(t-clicks[0]-i*.5)))};
        }""")
        print('Continuous A-B timing',res)
        assert res['count']>=12 and res['err']<.005 and res['notes']==[60,62,60,62,60,62] and res['clicks']>=7 and res['drift']<.005
        return
    if mode=='sky':
        p.set_default_timeout(16000)
        assert not p.locator('#takeSwitch').count() and state("Wind.app.player.opts.gentle")
        assert state('Wind.app.session.bpm===116&&Math.abs(Wind.app.player.plan.end-173)<1e-7')
        shot(p,'desktop')
        print('Variants',state("""()=>{
          const W=Wind,s=W.app.song;
          return [s.src,s.even,s.original].map(src=>{
            const ns=W.arrange(W.parse(src,s.root,s.meter),0);
            const plan=W.sound.timeline(ns);
            return {bars:ns.at(-1).measure-1,beats:plan.end,issues:W.report(ns,s.meter),ties:plan.sequence.filter(v=>v.continued).length,
              entry:plan.sequence.filter(v=>!v.continued&&v.n.m!==null).slice(0,9).map(v=>[v.n.m,v.beat,v.dur])}
          });
        }"""))
        details=state("""()=>{
          const W=Wind,s=W.app.song;
          let changes=[],ref;
          for(const src of [s.src,s.even,s.original]){
            const ns=W.arrange(W.parse(src,s.root,s.meter),0);
            const plan=W.sound.timeline(ns);
            const lead=plan.sequence.filter(v=>!v.continued&&v.n.m!==null);
            const map=lead.map(v=>v.n.m).join('|');
            if(ref&&ref!==map)throw Error('Pitches changed');
            ref=map;
            for(const v of lead){
              const j=plan.sequence.indexOf(v);let k=j+1;
              while(plan.sequence[k]?.continued)k++;
              if(Math.abs(v.beat+v.dur-(plan.sequence[k]?.beat??plan.end))>.00001)throw Error('Orphan tie');
            }
            changes.push(lead.map(v=>v.beat));
          }
          return changes[0].map((beat,i)=>[i,beat,changes[1][i]]).filter(x=>Math.abs(x[1]-x[2])>.0001);
        }""")
        print('Only shifted onsets',details)
        assert min(x[1]-x[2] for x in details)>0 and max(x[1]-x[2] for x in details)<=.500001
        click('#play');p.wait_for_timeout(450)
        assert state('Wind.app.player.playing')
        state('Wind.app.player.seek(55,true)')
        p.wait_for_timeout(320)
        click('#tempo');click('#slowPractice')
        assert state('Wind.app.player.playing&&Wind.app.player.beat>54&&Wind.app.player.beat<68&&Wind.app.session.bpm<Wind.app.song.bpm')
        close();click('#play');click('#back');click('#tempo');shot(p,'tempo-sky')
        state("tempoRange.value='84';tempoRange.dispatchEvent(new Event('change'))")
        assert state('Wind.app.session.bpm===84')
        close();p.reload();p.wait_for_function('Wind.ready')
        assert state('Wind.app.session.bpm===84')
        click('#tempo');click('[data-rate="1"]');close()
        assert state("Wind.app.session.bpm===116")
        click('#ab');p.select_option('#aSel','13');p.select_option('#bSel','15');click('#setAB')
        assert state('Math.abs(Wind.app.player.plan.end-12)<.00001&&Wind.app.notes[Wind.app.session.a].measure===13')
        click('#tempo');click('#slowPractice');close()
        assert state('Wind.app.player.plan.intro==null&&Wind.app.notes[Wind.app.session.a].measure===13')
        click('#tempo');click('[data-rate="1"]');close()
        click('#clearAB')
        state("Wind.app.player.seek(50.8,false)")
        click('#currentNote')
        assert '连音共 2 拍' in p.inner_text('.now-note')
        shot(p,'lesson')
        click('[data-demo="natural"]');p.wait_for_timeout(220)
        assert p.locator('.lesson-key.sounding').count()==1 and not state('Wind.app.player.playing')
        click('[data-demo="plain"]')
        assert p.get_attribute('[data-demo="plain"]','aria-pressed')=='true'
        assert p.get_attribute('[data-demo="natural"]','aria-pressed')=='false'
        p.set_viewport_size({'width':360,'height':800})
        shot(p,'lesson-phone')
        click('#loopLesson')
        assert state('Wind.app.session.a!=null&&Wind.app.player.opts.loop')
        click('#clearAB');click('#goto');click('[data-note="0"]')
        state('scrollTo(0,0)')
        p.wait_for_timeout(250)
        shot(p,'phone')
        p.set_viewport_size({'width':1440,'height':960})
        p.wait_for_timeout(200)
        click('#more')
        assert not p.locator('#takeOptions').count()
        close()
        # Carry an older A–B loop with the longer photographed timing across a reload.
        p.add_init_script("""if(!sessionStorage.carried){
          const v=JSON.parse(localStorage['wind12.studio.v2']);
          v.sessions.sky={bpm:68,tempoSet:true,take:'photo',pos:2.1,a:3,b:7};
          localStorage['wind12.studio.v2']=JSON.stringify(v);sessionStorage.carried=1;
        }""")
        p.reload();p.wait_for_function("Wind.ready")
        assert state("Wind.app.session.bpm===68&&Wind.app.session.a!=null&&Wind.app.session.b>=Wind.app.session.a")
        assert state("Wind.app.player.opts.gentle&&Wind.app.notes[Wind.app.session.a].measure===2")
        click('#clearAB')
        state("""()=>{
          let v=JSON.parse(localStorage['wind12.studio.v2']);v.sessions.sky={bpm:84,pos:5,when:Date.now()};
          localStorage['wind12.studio.v2']=JSON.stringify(v);
        }""")
        p.add_init_script("""if(!sessionStorage.fromV2){let v=JSON.parse(localStorage['wind12.studio.v2']);v.sessions.sky={bpm:84,pos:5,when:Date.now()};localStorage['wind12.studio.v2']=JSON.stringify(v);sessionStorage.fromV2=1}""")
        p.reload();p.wait_for_function("Wind.ready")
        assert state("Wind.app.session.bpm===116&&Wind.app.session.take==='gentle'&&Wind.app.player.beat===5")
        print('Legacy default restored')
        return
    if mode=='previewaudio':
        p.set_default_timeout(35000)
        folder=ROOT/'output'/'audio'
        folder.mkdir(parents=True,exist_ok=True)
        groups=[('gentle',state('Wind.app.song.bpm'),0,43,'天空之城-合奏')]
        for take,bpm,start,end,name in groups:
            assert state("Wind.app.session.take")==take
            with p.expect_download() as dl:
                stats=p.evaluate("""async ([bpm,from,to])=>{
                  const W=Wind,p=W.app.player,ns=W.app.notes;
                  let a=ns.findIndex(n=>n.measure-1===from),b=ns.findLastIndex(n=>n.measure-1===to);
                  const opts={...p.opts,bpm,a:null,b:null,volume:W.app.prefs.volume};
                  const plan=W.sound.timeline(ns,opts),part=W.ensemble.arrange(ns,opts,plan);
                  const buf=await W.bounce.render(plan,part,opts);
                  const signal=buf.getChannelData(0);
                  let peak=0,energy=0;
                  for(const n of signal){peak=Math.max(peak,Math.abs(n));energy+=n*n;}
                  W.files.download('practice.wav',W.bounce.wave(buf,to!==43),'audio/wav');
                  return [part.length,plan.end,buf.duration,+(10*Math.log10(energy/signal.length)).toFixed(1),+peak.toFixed(3)];
                }""",[bpm,start,end])
            dl.value.save_as(folder/(name+'.wav'))
            print(name,stats)
            assert stats[0]>0 and stats[3]>-36 and stats[4]<.9
        return
    if mode=='music':
        p.set_default_timeout(24000)
        print("Banks",state("async()=>{await Wind.instruments.prepare();return Object.values(Wind.instruments.banks).map(b=>b.size)}"))
        click('#volume');shot(p,'mixer')
        click('#mixPlay')
        p.wait_for_timeout(400)
        assert state('Wind.app.player.playing')
        assert state('Wind.app.prefs.lead===88&&Wind.app.prefs.backing===55&&Wind.instruments.status().ok')
        assert state("Wind.app.player.part.some(e=>e.voice==='bass')&&Wind.app.player.part.some(e=>e.voice==='guitar')")
        shot(p,'mixer-live')
        click('[data-mix="band"]')
        p.wait_for_timeout(400)
        p.wait_for_function('Wind.app.player.leadGain.gain.value<.00001&&Wind.app.player.backGain.gain.value>.54',timeout=5500)
        print('Band',state("[Wind.app.prefs.lead,Wind.app.prefs.backing,Wind.app.player.leadGain.gain.value,Wind.app.player.backGain.gain.value,Wind.sound.init().state,Wind.app.player.beat]"))
        assert state('Wind.app.prefs.lead===0&&Wind.app.prefs.backing===70')
        p.select_option('#expression','0')
        click('[data-mix="solo"]')
        p.wait_for_timeout(400)
        p.wait_for_function('Wind.app.player.leadGain.gain.value>.879&&Wind.app.player.backGain.gain.value<.00001',timeout=5500)
        print('Solo',state("[Wind.app.prefs.lead,Wind.app.prefs.backing,Wind.app.player.leadGain.gain.value,Wind.app.player.backGain.gain.value]"))
        assert state('Wind.app.prefs.lead===88&&Wind.app.prefs.backing===0')
        click('#mixPlay');click('#mixReset')
        click('#panel [data-close]')
        click('#back')
        result=state("""async()=>{
            const W=Wind,p=W.app.player;
            const examples={};
            for(const id of ['sky','always','free','song-qinghuaci','pop-516','pop-279','pop-761','book-mary']){
              W.app.selectSong(id);
              const row=[];
              for(const mode of ['lead','back','mix']){
                const opts={...p.opts,includeIntro:false,lead:mode==='back'?0:p.opts.lead,backing:mode==='lead'?0:p.opts.backing,volume:W.app.prefs.volume};
                const buf=await W.bounce.render(p.plan,p.part,opts,12);
                const signal=buf.getChannelData(0);let energy=0,peak=0;
                for(const n of signal){energy+=n*n;peak=Math.max(peak,Math.abs(n));}
                row.push([+(10*Math.log10(energy/signal.length)).toFixed(1),+peak.toFixed(3)]);
                if(id==='sky'&&mode==='mix')W.files.download('sample.wav',W.bounce.wave(buf,true),'audio/wav');
              }
              examples[id]=[p.part.length,W.ensemble.info(W.app.song),row];
            }
            return examples
        }""")
        print('dBFS, peak',result)
        for a in result.values():
            assert a[0]>0 and a[2][1][0]<a[2][0][0]-5 and a[2][1][0]>a[2][0][0]-12 and a[2][1][0]>-40 and a[2][2][1]<.85
        state("Wind.app.selectSong('sky')")
        audio=ROOT/'output'/'audio'
        audio.mkdir(parents=True,exist_ok=True)
        with p.expect_download() as dl:
            state("""async()=>{const W=Wind,p=W.app.player;const buf=await W.bounce.render(p.plan,p.part,{...p.opts,volume:W.app.prefs.volume},19.2);
              W.files.download('preview.wav',W.bounce.wave(buf,true),'audio/wav')}""")
        dl.value.save_as(OUT/'ensemble-opening.wav')
        print('preview OK')
        click('#output')
        with p.expect_download() as dl:click('#saveBacking')
        dl.value.save_as(OUT/'back.wav')
        with wave.open(str(OUT/'back.wav'),'rb')as f:
            assert f.getnchannels()==2 and f.getframerate()==24000
            print('Piano track export',f.getnframes()/f.getframerate())
        close()
        state("Wind.app.selectSong('free')")
        all_parts=state("""()=>{
          const w=Wind,problems=[],stats={};
          for(const s of w.library){
            const ns=w.arrange(w.parse(s.src,s.root,s.meter),0);
            const opts={song:s,root:s.root,shift:0,pickup:s.pickup,meter:s.meter,repeat:s.repeat};
            const plan=w.sound.timeline(ns,opts),part=w.ensemble.arrange(ns,opts,plan);
            const key=w.ensemble.info(s);stats[key]=(stats[key]||0)+1;
            if(!part.length||part.some((e,k)=>!(e.beat>=-.0001&&e.beat+e.len<=plan.end+.0001&&e.len>0&&Number.isFinite(e.v)&&e.m>=21&&e.m<=105)||k&&part[k-1].beat>e.beat+.00001))problems.push(s.id);
          }
          return {stats,problems}
        }""")
        print(all_parts)
        assert not all_parts['problems']
        return
    if mode=='follow':
        click('#play')
        assert state('Wind.app.player.playing')
        state("Wind.app.player.seek(95,true)")
        p.wait_for_timeout(350)
        p.mouse.move(990,570);p.mouse.wheel(0,-2000);p.wait_for_timeout(400)
        y=state("scrollY")
        print('wheel',y,p.inner_text('#followScore'),state('Wind.app.player.beat'))
        p.wait_for_timeout(1600)
        assert state('scrollY')==y and state('Wind.app.player.playing')
        assert '回到当前音' in p.inner_text('#followScore')
        click('#followScore');p.wait_for_timeout(200)
        print('back',state('scrollY'))
        assert state('scrollY')>y
        p.fill('#query','周杰伦')
        assert '回到当前音' in p.inner_text('#followScore')
        click('[data-song="jay-daoxiang"]')
        assert state('Wind.app.player.playing&&Wind.app.song.name==="稻香"')
        click('#followScore')
        assert not state('Wind.app.prefs.autoScroll')
        state("Wind.app.player.seek(110,true)")
        p.wait_for_timeout(580)
        assert state("scrollY")==0
        click('#followScore');p.wait_for_timeout(300);assert state('scrollY')>0
        p.set_viewport_size({'width':390,'height':844});p.wait_for_timeout(300)
        click('#openShelf')
        p.fill('#query','晴天')
        before=state('scrollY')
        p.wait_for_timeout(1500)
        assert before==state('scrollY') and state('Wind.app.player.playing')
        click('[data-song="pop-516"]')
        assert state('Wind.app.player.playing&&Wind.app.song.name==="晴天"')
        state('Wind.app.player.seek(110,true)');p.wait_for_timeout(500)
        shot(p,'follow-phone')
        assert state("document.querySelector('#openShelf').getBoundingClientRect().top>=-1")
        click('#followMobile');click('#play')
        p.reload();p.wait_for_function("Wind.ready")
        assert not state("Wind.app.prefs.autoScroll")
        print('Reading hold, playback continuous, mobile selection, follow toggle OK')
        return
    if mode=='global':
        p.set_default_timeout(10000)
        print('Total, artists, languages',state("""()=>{
          const counts={};for(const s of Wind.library)counts[s.lang]=(counts[s.lang]||0)+1;
          return [Wind.library.length,Wind.artists.length,counts]
        }"""))
        def match(term,expected):
            p.fill('#query',term)
            found=p.locator('.song .song-info b').all_text_contents()
            print('found',term,'=>',found[:3])
            assert expected in found,(term,expected,found[:5])
        def all_songs():click('[data-filter="all"]')
        cases=[
          ('周杰伦 青花瓷','青花瓷'),('周杰倫 晴天','晴天'),('zhoujielun qhc','青花瓷'),('Jay Chou 稻香','稻香'),('陈奕迅 好久不见','好久不见'),
          ('王菲 陈奕迅 因为爱情','因为爱情'),('Taylor Swift Love Story','Love Story'),('霉霉 爱情故事','Love Story'),('披头士 LET IT BE','Let It Be'),
          ('Celine Dion 我心永恒','My Heart Will Go On'),('Ed Sheeran Perfect','Perfect'),
          ('米津玄師 Lemon','Lemon'),('Kenshi Yonezu Lemon','Lemon'),('RADWIMPS zenzenzense','前前前世'),
          ('生物股长 青鸟','ブルーバード'),('いきものがかり ブルーバード','ブルーバード'),('IKIMONOGAKARI Blue Bird','ブルーバード'),
          ('YOASOBI 群青','群青'),('中島美嘉 雪の華','雪の華'),('Joe Hisaishi 天空之城','天空之城'),
          ('井上あずみ 君をのせて','天空之城'),('木村弓 いつもなんどでも','永远常在')]
        for term,name in cases:match(term,name)
        all_songs()
        verify_catalog(p)
        p.fill('#query','')
        for lang in ['英语','日语','华语']:
            n=p.evaluate('lang=>Wind.library.filter(s=>s.lang===lang).length',lang)
            p.select_option('#language',lang)
            assert int(p.inner_text('#total'))==n and n>0
            assert state("Array.from(document.querySelectorAll('.song')).every(b=>Wind.library.find(x=>x.id===b.dataset.song).lang===document.querySelector('#language').value)")
        all_songs()
        click('#singers')
        shot(p,'artists')
        assert state("Array.from(document.querySelectorAll('#hotArtists button')).every(b=>Wind.artists.some(a=>a.title===b.dataset.who))")
        click('#artistPage [data-step="1"]')
        assert '2 /' in p.inner_text('#artistPage')
        for lang,n in [('华语','周杰伦'),('英语','Taylor Swift'),('日语','久石让')]:
            p.select_option('#artistLang',lang)
            rows=p.locator('#whoList b').all_text_contents()
            while p.locator('#artistPage [data-step="1"]:enabled').count():
                click('#artistPage [data-step="1"]')
                rows+=p.locator('#whoList b').all_text_contents()
            assert n in rows, (lang,n,rows)
            assert rows==p.evaluate('lang=>Wind.artists.filter(a=>a.lang===lang).map(a=>a.title)',lang)
        p.select_option('#artistLang','')
        for term,name in [('周董','周杰伦'),('zjl','周杰伦'),('Jay Chou','周杰伦'),('Eason Chan','陈奕迅'),('いきものがかり','生物股长'),('Ikimonogakari','生物股长'),('霉霉','Taylor Swift'),('艾德希兰','Ed Sheeran'),('米津玄師','米津玄师'),('Kenshi Yonezu','米津玄师'),('井上あずみ','井上杏美'),('jiushirang','久石让'),('Joe Hisaishi','久石让')]:
            p.fill('#who',term)
            assert name in p.inner_text('#whoList'),(term,p.inner_text('#whoList'))
        for term in ['Lemon','Love Story','前前前世','爱情故事']:
            p.fill('#who',term)
            assert not p.locator('#whoList button').count(),term
        p.fill('#who','')
        click('[data-who="Taylor Swift"]')
        assert 'Taylor Swift' in p.inner_text('#collectionBar')
        assert set(p.locator('#songs .song-info small').all_text_contents())=={'Taylor Swift'}
        match('Love Story','Love Story')
        p.keyboard.press('Enter')
        assert 'Love Story' in p.title()
        click('#play');p.wait_for_timeout(500)
        assert state('Wind.app.player.playing&&Wind.app.player.part.length>0')
        shot(p,'love-story')
        click('#swapCollection');p.fill('#who','RADWIMPS');p.keyboard.press('Enter')
        click('.song')
        assert '前前前世' in p.title() and state('Wind.app.player.playing')
        shot(p,'zenzenzense')
        for key,lang in [('english','英语'),('japan','日语')]:
            click('#discover');click('[data-collection="'+key+'"]')
            assert state("Array.from(document.querySelectorAll('.song')).every(b=>Wind.library.find(x=>x.id===b.dataset.song).lang==='"+lang+"')")
        click('#quitCollection');click('#play')
        p.set_viewport_size({'width':390,'height':844})
        p.wait_for_timeout(300);click('#openShelf');click('#singers')
        p.select_option('#artistLang','日语');shot(p,'artists-phone')
        assert state("document.querySelector('#panelBody').scrollWidth<=document.querySelector('#panelBody').clientWidth+1")
        p.fill('#who','米津玄師')
        click('#whoList button');shot(p,'kenshi-phone')
        click('.song')
        assert state("Wind.app.song.author==='米津玄师'&&Wind.app.player.part.length>0")
        shot(p,'world-phone')
        print('Artist lists, language filters, bilingual aliases and playback OK')
        return
    if mode=='picks':
        print(state("Wind.collections.map(c=>[c.id,c.list.length,c.list.slice(0,4).map(s=>s.name)])"))
        print('byOther',state("Wind.collections.find(c=>c.id==='jay').list.filter(s=>!s.author.includes('周杰伦')).map(s=>[s.name,s.author])"))
        print('press check',state("Wind.collections.filter(c=>c.id==='simple'||c.id==='starter').map(c=>c.list.filter(s=>Wind.profile(s).presses).map(s=>[s.name,Wind.profile(s).presses]))"))
        click('#discover');shot(p,'picks')
        click('[data-collection="simple"]')
        print('noSlide',p.inner_text('#total'))
        assert state("Wind.collections.find(c=>c.id==='simple').list.every(s=>!Wind.profile(s).presses)")
        click('.song[data-song="song-houlai"]')
        shot(p,'houlai')
        click('[data-song="jay-daoxiang"]')
        print('rice',p.inner_text('#meta'))
        assert '无按键' in p.inner_text('#meta')
        p.fill('#query','起风了')
        p.wait_for_selector('#lookOnline')
        click('#allAgain');assert val('#query')=='起风了'
        assert p.locator('[data-song="song-qifengle"]').count()==1
        click('#finderMore');p.wait_for_selector('#onlineTiers [data-tier="rough"]')
        p.wait_for_selector('#onlineList [data-kind="local"]')
        assert '起风了' in p.inner_text('#onlineList')
        p.fill('#remote','Michael Jackson')
        p.wait_for_function("Number(document.getElementById('countRough').textContent)>0")
        click('#onlineTiers [data-tier="rough"]');p.wait_for_selector('#onlineList button[data-draft]')
        click('#panel [data-close]')
        click('[data-filter="all"]')
        assert p.locator('.song').count()>0
        p.fill('#query','zhoujielun');print('Jay',p.inner_text('#total'))
        p.fill('#query','qhc');assert p.locator('[data-song="song-qinghuaci"]').count()==1
        for w in [320,360,390,768,920,1024,1190,1290,1580]:
            p.set_viewport_size({'width':w,'height':820})
            p.wait_for_timeout(210)
            if w<=900:click('#openShelf')
            print(w,state("Array.from(document.querySelectorAll('.shelf-title,#shelf,.shelf-head,.song')).filter(e=>e.scrollWidth-e.clientWidth>1).map(e=>e.className)"))
            if w==320:shot(p,'small-shelf')
            if w<=900:click('#closeShelf')
        p.set_viewport_size({'width':390,'height':844})
        click('#openShelf');click('#discover')
        shot(p,'picks-phone')
        click('[data-collection="jay"]');click('[data-song="jay-daoxiang"]')
        shot(p,'rice-phone')
        return
    if mode=='draftall':
        # Exercise the JS converter against every original score indexed by the website.
        import gzip, base64, collections
        data=json.loads((ROOT/'assets/jianpu-index.js').read_text('utf8').split('window.Wind.jpIndex=')[1].strip(' ;\n'))
        rows=json.loads(gzip.decompress(base64.b64decode(data['data'])))[1]
        archive=zipfile.ZipFile(OUT/'jp-source.zip')
        failures=[]; stats=collections.Counter()
        for i in range(0,len(rows),150):
            batch=rows[i:i+150]
            records=[(archive.read('jianpu-db-master/scores/'+(r[2] or r[0])+'.txt').decode('utf8'),{'title':r[0],'filename':r[2] or r[0],'grade':r[4],'ordinal':1}) for r in batch]
            res=p.evaluate("""list=>{
                const W=Wind,stats={items:0,variants:0,notes:0},failures=[];
                for(const [txt,rec] of list)try{
                    const data=W.drafts.read(txt,rec);
                    const t=data.tracks[0],ns=W.parse(t.text,t.root,t.meter);
                    if(ns.some(n=>n.m!==null && (n.m<60||n.m>97))||W.report(ns,t.meter).length)throw Error('grid/range');
                    stats.items++;stats.variants+=+(data.tracks.length>1);stats.notes+=ns.length;
                }catch(e){failures.push([rec.filename,e.message]);}
                return {stats,failures}
            }""",records)
            failures.extend(res['failures']);stats.update(res['stats'])
        (OUT/'draft-check.json').write_text(json.dumps([stats,failures],ensure_ascii=False),encoding='utf8')
        print('Drafts',stats,'failed',len(failures),failures[:10],flush=True)
        assert not failures
        return
    if mode=='draft':
        picks=state("""async()=>{
          const local=new Set(Wind.library.map(s=>s.name));
          const out=[];
          for(const term of ['虫儿飞','沧海一声笑','上海滩','童年','同桌的你','朋友']){
            const rows=await Wind.drafts.search(term);
            const hit=rows.find(r=>r.title===term&&!local.has(r.title));
            if(hit)out.push(hit.title);
          }
          return out;
        }""")
        assert len(picks)>=3,picks
        t1,t2,t3=picks[0],picks[1],picks[2]
        click('#online')
        p.fill('#remote',t1);click('#remoteGo')
        click('#onlineTiers [data-tier="rough"]')
        p.wait_for_selector('#onlineList [data-kind="draft"]')
        print('Query',p.locator('#onlineList').inner_text()[:155])
        assert p.locator('#onlineList [data-kind="draft"]').count()>=1
        shot(p,'drafts')
        p.set_viewport_size({'width':390,'height':844})
        shot(p,'drafts-phone')
        p.set_viewport_size({'width':1440,'height':960})
        click('#onlineList [data-kind="draft"]')
        p.wait_for_selector('#importer[open]',timeout=23000)
        assert val('#name')==t1
        print(val('#name'),p.inner_text('#reviewInfo'),p.inner_text('#importStatus'))
        assert not p.inner_text('#err')
        click('#reselectOnline')
        p.fill('#remote',t2);click('#remoteGo')
        click('#onlineTiers [data-tier="rough"]')
        p.wait_for_selector('#onlineList [data-kind="draft"]')
        click('#onlineList [data-kind="draft"]')
        p.wait_for_selector('#importer[open]',timeout=23000)
        print(val('#name'),p.inner_text('#reviewInfo'),p.inner_text('#importStatus'))
        assert val('#name')==t2 and not p.inner_text('#err')
        if p.locator('#track option').count()>1:
            p.select_option('#track',index=1)
        print('Octaves',p.inner_text('#importStatus'))
        shot(p,'draftpreview')
        click('#audition');p.wait_for_timeout(400);click('#audition');click('#save')
        assert t2 in p.title()
        p.reload()
        p.wait_for_function("Wind.ready")
        assert t2 in p.title()
        print('Saved',p.title())
        assert p.evaluate("async()=> (await Wind.drafts.search('qifengle')).some(t=>t.title==='起风了')")
        assert p.evaluate("async()=> (await Wind.drafts.search('周杰伦 青花瓷')).some(t=>t.title==='青花瓷')")
        p.context.set_offline(True)
        click('#online')
        p.fill('#remote',t3);click('#remoteGo')
        click('#onlineTiers [data-tier="rough"]')
        p.wait_for_selector('#onlineList [data-kind="draft"]')
        print('Offline index',p.inner_text('#onlineList')[:80])
        click('#onlineList [data-kind="draft"]')
        p.wait_for_function("document.getElementById('onlineNotice').textContent.length>0")
        assert not p.locator('#importer').is_visible()
        return
    if mode=='online':
        click('#online')
        click('#folkTab')
        click('[data-quick="Scarborough Fair"]')
        p.wait_for_function("!document.querySelector('#onlineList').textContent.includes('正在')",timeout=24000)
        print('Online',p.locator('#onlineList').inner_text()[:150])
        click('[data-online="7522"]')
        p.wait_for_function("document.querySelector('#importer').open||!document.querySelector('#onlineList').textContent.includes('正在')",timeout=24000)
        print('remote status',p.locator('#onlineList').inner_text()[:100])
        assert p.locator('#importer').is_visible()
        print(val('#name'), val('#src')[:120],p.locator('#err').inner_text())
        assert len(val('#src'))>60 and not p.locator('#err').inner_text()
        click('#save')
        assert 'Scarborough' in p.title()
        return
    if mode=='import':
        click('#add');click('[data-tab="file"]')
        for file,b in [('air.musicxml',xml),('air.mxl',packed_xml()),('dance.abc',abc)]:
            upload('#file',file,b)
            p.wait_for_timeout(320)
            print(file,val('#name'),val('#src'),p.locator('#importStatus').inner_text(),p.locator('#err').inner_text())
            if file.endswith('abc'):
                assert "5 6 7 1' | 2' 3' #4' 5'" in val('#src')
            else:
                assert '1 #2 0:2' in val('#src')
                p.select_option('#track',index=1)
                assert "4':4" in val('#src')
        click('[data-tab="audio"]')
        upload('#audioFile','demo.wav',binary_song(),'audio/wav')
        p.wait_for_selector('#audioTools:visible')
        for engine in ['mix','solo','high']:
            p.select_option('#engine',engine)
            click('#analyzeAudio')
            p.wait_for_function("document.getElementById('audioProgress').hidden",timeout=30000)
            print(engine,p.locator('#importStatus').inner_text(),val('#src'))
            assert "1 2 3 4 | 5 6 #6 1'" in val('#src')
        shot(p,'sound')
        click('#save')
        print('saved',p.title(),p.locator('#songs .song').count())
        assert state("Wind.app.notes.length")==8
        click('#output')
        with p.expect_download() as d:click('#downloadMidi')
        midi=d.value.path().read_bytes()
        assert midi[:4]==b'MThd'
        close();click('#add');click('[data-tab="file"]')
        upload('#file','example.mid',midi)
        p.wait_for_timeout(300)
        print('midi',val('#src'),p.locator('#importStatus').inner_text())
        assert "1 2 3 4 | 5 6 #6 1'" in val('#src')
        close();click('#edit')
        p.fill('#name','Revised')
        p.fill('#src',"5 6 #5 b7 | 1' 1' 0:2")
        click('#audition');p.wait_for_timeout(300);click('#audition')
        click('#save')
        print('edited',p.title())
        assert p.title().startswith('Revised')
        p.reload();p.wait_for_function('Wind.ready')
        assert p.title().startswith('Revised')
        click('#libraryTools')
        with p.expect_download() as d:click('#backup')
        backup=d.value.path().read_bytes()
        close()
        click('#output');click('#remove');click('#confirmDelete')
        assert not p.title().startswith('Revised')
        click('#libraryTools')
        upload('#restore','backup.json',backup,'application/json')
        p.wait_for_timeout(250)
        print('Restore',p.locator('#restoreState').inner_text())
        close()
        click('[data-filter="mine"]');click('#songs .song')
        assert p.title().startswith('Revised')
        close()
        click('#add');click('[data-tab="text"]')
        p.fill('#name','<button id="broken">Song</button>')
        p.fill('#src','500 abc');click('#save');assert p.locator('#importer').is_visible()
        p.fill('#src','1 2 3 4');click('#save')
        assert not p.locator('#broken').count()
        print('lifecycle OK')
        return
    if mode=='play':
        print('base',state('[Wind.app.notes[0].m,Wind.app.notes[0].f,Wind.app.player.plan.end]'))
        assert state("Wind.app.notes[0].m ===69 && Wind.app.notes[0].f.d")
        click('#score [data-i="2"]')
        assert state('Wind.app.player.current')==2
        click('#play')
        p.wait_for_function('Wind.app.player.current >= 3', timeout=9000)
        print('live',state("[Wind.app.player.beat,Wind.app.player.current,Wind.sound.init().state]"))
        click('#play')
        assert state('Wind.app.player.current')>=3
        click('#back')
        click('#tempo');click('[data-rate="0.5"]');close()
        assert state("Wind.app.session.bpm")==58
        click('#metro');assert state("Wind.app.prefs.metro")
        click('#ab')
        p.select_option('#aSel','2');p.select_option('#bSel','3');click('#setAB')
        print('AB',state("[Wind.app.session.a,Wind.app.session.b,Wind.app.player.plan.end]"))
        assert state("Wind.app.player.plan.end")==8
        click('#clearAB')
        click('#ab');click('#chooseAB')
        click('#score [data-i="4"]');click('#score [data-i="5"]')
        assert state("Wind.app.player.plan.end")==2
        click('#play');p.wait_for_timeout(1830)
        assert state("Wind.app.player.playing && Wind.app.player.current>=4 &&Wind.app.player.current<=5")
        click('#play');click('#clearAB')
        click('#transpose');click('#raise');click('#pitchDone')
        assert state("Wind.app.notes[0].m")==70
        click('#back')
        print('transposed text',p.locator('#cue').inner_text(),p.locator('#pitch').inner_text())
        click('#fav');click('[data-filter="fav"]');assert p.locator('.song').count()==1
        click('[data-filter="all"]');click('[data-song="free"]')
        print('repeat',state('Wind.app.player.plan.end'))
        assert state('Wind.app.player.plan.end')==194
        click('#settings');click('#takeRepeat');close()
        assert state('Wind.app.player.plan.end')==134
        for modeName in ['number','staff','tab','all']:
            p.select_option('#mode',modeName)
            assert state("document.querySelectorAll('#score .cell').length")==171
        click('#guideTab');click('[data-midi="70"]')
        assert '3' in p.locator('#ways').inner_text()
        shot(p,'guide')
        click('#statsTab');shot(p,'stats')
        click('#practiceTab')
        click('#settings')
        shot(p,'settings')
        close();click('#listen');shot(p,'listen');close()
        click('[data-song="sky"]')
        click('#more');assert not p.locator('#takeOptions').count();close()
        assert abs(state('Wind.app.player.plan.end')-173)<.0001
        click('#focus');p.wait_for_timeout(200);p.keyboard.press('Escape')
        assert state("!document.body.classList.contains('focus')")
        print('play controls OK')
        return
    if mode=='mobile':
        for width in (320,360,390,420,480,576,685,703,768,850,904,956,1024,1152,1280,1440,1720):
            p.set_viewport_size({'width':width,'height':850})
            p.wait_for_timeout(160)
            v=state("""()=>{
              let arr=['body','#sheet','.tools','#player','.deck','#legend','.top-inner','.transport','.play-tools'].map(q=>document.querySelector(q)).filter(x=>x.scrollWidth>x.clientWidth+2).map(x=>[x.id||x.className,x.clientWidth,x.scrollWidth])
              let b=document.querySelector('#player').getBoundingClientRect(),c=document.querySelector('#volume').getBoundingClientRect()
              return [arr,c.right>innerWidth+1||c.bottom>b.bottom+1]
            }""")
            if v[0] or v[1]:print('overflow',width,v)
            if width in (320,420,768,904,1024):shot(p,'w'+str(width))
        p.set_viewport_size({'width':390,'height':844})
        p.wait_for_timeout(250)
        click('#openShelf')
        p.fill('#query','晴天')
        click('#songs .song')
        assert '晴天' in p.title()
        shot(p,'mobileSong')
        click('#add');click('[data-tab="text"]');p.fill('#src','1 2 3 4')
        p.wait_for_timeout(300)
        shot(p,'mobileImport')
        click('#save')
        assert state("Wind.app.notes.length")==4
        print('mobile OK')

    if mode=='verify':
        click('#goto');click('#goSharp')
        print('Find slide',state('[Wind.app.player.current,Wind.app.notes[Wind.app.player.current].f]'))
        assert state('Wind.app.notes[Wind.app.player.current].f.p')
        click('#currentNote')
        assert '按键' in p.locator('#panelBody').inner_text()
        click('#oneSound');click('#locate')
        click('#goto');click('[data-note="0"]')
        assert state('Wind.app.player.current===0')
        click('#back')
        p.fill('#query','七里香')
        click('#songs .song')
        before=state('Wind.app.notes.filter(n=>n.f?.p&&!n.hold).length')
        click('#transpose');click('[data-shift]:last-child');click('#pitchDone')
        after=state('Wind.app.notes.filter(n=>n.f?.p&&!n.hold).length')
        print('Press key counts',before,after)
        assert before>after
        p.fill('#query','')
        click('[data-filter="all"]')
        click('#songs [data-page="1"]')
        assert not p.locator('.song[data-song="sky"]').count()
        click('#songs [data-page="-1"]')
        p.locator('#songs').evaluate('el=>el.scrollTop=0')
        click('#add')
        tiny=ROOT/'天空之城.jpg'
        if tiny.is_file():
            p.set_input_files('#imageFile',tiny)
            p.wait_for_selector('#suggestions button')
            print('Tiny image',p.locator('#importStatus').inner_text())
            click('#suggestions button')
            assert '天空之城' in p.title()
        else:close()
        p.wait_for_timeout(150)
        click('#add')
        p.fill('#src','1 2 3 4')
        from browser_lab import expect_discard
        dialogs=expect_discard(p)
        close()
        assert len(dialogs)==1 and not state('importer.open')
        print('Verified')
        return
    if mode=='mic':
        click('#listen')
        click('#micStart')
        p.wait_for_timeout(3300)
        print('Microphone',p.locator('#heard').inner_text(),p.locator('#micMsg').inner_text(),state('Wind.app.player.current'))
        shot(p,'tuned')
        assert state('Wind.app.player.current')>=1
        close()
        return
    if mode=='life':
        print('fingerings',state("""()=>{
           const W=Wind;return [[60,61,62,63,65,66,67,68,69,70,71,72,73,84,96,97,98].map(n=>[W.pitchName(n), W.fingering(W.holes().byPitch[n]?.[0])]),W.fingering(W.holes(true).byPitch[98][0])]
        }"""))
        p.add_init_script("if (!sessionStorage.initialized){ localStorage.removeItem('wind12.studio.v2');localStorage.wind12=JSON.stringify([['old',7,118,'1 2 3 4 | 5 6 7 -','original']]);sessionStorage.initialized='yes';}")
        p.reload()
        p.wait_for_function('Wind.ready')
        click('[data-filter="mine"]')
        click('.song')
        assert p.title().startswith('old')
        click('#score [data-i="4"]')
        click('#fav')
        p.reload()
        p.wait_for_function('Wind.ready')
        print('Old saved song migrated',p.title(),state('Wind.app.player.current'))
        assert p.title().startswith('old') and state('Wind.app.player.current')==4
        p.set_viewport_size({'width':320,'height':680})
        p.wait_for_timeout(180)
        click('#goto')
        print('narrow size',state('document.body.scrollWidth'))
        close()
        click('#edit')
        p.fill('#src','1 2 3 4 | #5 6 b7 7')
        click('#copySong')
        assert p.locator('#songs .song').count()==2
        click('#output')
        close()
        print('lifecycle OK')
        return

    if mode=='pack':
        print('Packed',p.title(),state('Wind.library.length'))
        verify_catalog(p)
        assert state("!Wind.library.some(s=>s.id.startsWith('hook-'))&&Wind.featured.length===36")
        assert state("Boolean(Wind.recordingIndex&&Wind.cachedTracks)")
        assert state("Wind.app.session.take==='gentle'&&Wind.app.session.bpm===116")
        assert state("async()=>{await Wind.instruments.prepare();return Wind.instruments.status().ok&&Object.values(Wind.instruments.banks).reduce((a,b)=>a+b.size,0)===73}")
        assert state("Wind.library.filter(s=>s.lang==='日语').length>=8&&Wind.library.filter(s=>s.lang==='英语').length>=30&&Wind.library.filter(s=>s.lang==='华语').length>=150")
        assert state("async()=> (await Wind.drafts.search('青花瓷')).some(t=>t.title==='青花瓷')")
        click('#currentNote')
        click('[data-demo="natural"]')
        p.wait_for_timeout(160)
        assert p.locator('.lesson-key.sounding').count()==1
        close()
        for query,title in [('Taylor Swift Love Story','Love Story'),('生物股长 青鸟','ブルーバード'),('周董 七里香','七里香'),('陈奕迅 孤勇者','孤勇者'),('RADWIMPS 前前前世','前前前世'),('米津玄師 Lemon','Lemon'),('陈奕迅 好久不见','好久不见')]:
            p.fill('#query',query);click('.song');assert title in p.title()
            assert state("Wind.app.player.part.length>0")
        p.fill('#query','天空之城');click('.song')
        assert state("Wind.app.player.part.length>250")
        p.fill('#query','')
        assert state("document.fonts.check('36px Bravura')")
        shot(p,'packed')
        click('#add')
        click('[data-tab="audio"]')
        upload('#audioFile','demo.wav',binary_song(),'audio/wav')
        click('#analyzeAudio')
        p.wait_for_function("document.getElementById('audioProgress').hidden",timeout=25000)
        print('Pack audio',val('#src'),p.locator('#importStatus').inner_text())
        assert "1 2 3 4 | 5 6 #6 1'" in val('#src')
        close()
        p.fill('#query','蒲公英的约定')
        click('.song')
        assert state("Wind.app.notes.every(n=>!n.f?.p)")
        click('#play')
        p.wait_for_function("Wind.app.player.current>1",timeout=11000)
        click('#play')
        print('Pack playback',p.title(),state('Wind.app.player.current'))
        return
