"""Real WAV import, instrument rendering, rest edit and fresh PNG re-import."""
import io, json, math, struct, sys, wave
from browser_lab import lab,OUT
from audio_to_png import SNAPSHOT_JS,reimport_png_fresh

def source(gain):
    rate=22050
    stream=io.BytesIO()
    # Deliberately place louder attacks on weaker beats.
    with wave.open(stream,'wb') as w:
        w.setparams((1,2,rate,0,'NONE','uncompressed'))
        for amp in [.08,.30,.09,.32,.10,.36,.08,.32]:
            block=[]
            for k in range(rate//2):
                t=k/rate
                env=max(0,min(1,t/.015,(.443-t)/.02))
                phi=math.tau*523.25*t
                block.append(round(gain*amp*env*32000*(.85*math.sin(phi)+.12*math.sin(2*phi))))
            w.writeframes(struct.pack('<'+'h'*len(block),*block))
    return stream.getvalue()

def check(gain,rest):
    with lab(420,802) as p:
        p.click('#add')
        p.click('[data-tab="audio"]')
        p.set_input_files('#audioFile',dict(name='take.wav',mimeType='audio/wav',buffer=source(gain)))
        p.wait_for_function('!audioTools.hidden')
        p.select_option('#engine','solo')
        p.uncheck('#estimate')
        p.fill('#speed','120')
        p.click('#analyzeAudio')
        p.wait_for_function('!remap.hidden || importStatus.classList.contains("bad")')
        if 'before' not in sys.argv:
            assert '录音强弱' in p.inner_text('#reviewInfo'),p.inner_text('#importStatus')
        if rest:
            p.click('#draftScore [data-i="2"]')
            p.click('#restDraft')
            p.select_option('#grid','2')
            p.click('#remap')
            assert '1 处手动休止' in p.inner_text('#importStatus')
        p.click('#save')
        p.wait_for_function('!importer.open&&Wind.app.song.user')
        before=p.evaluate(SNAPSHOT_JS)
        db=p.evaluate("""async()=>{
          const W=Wind,p=W.app.player,plan=p.plan;
          const b=await W.bounce.render(plan,[],{...p.opts,sound:'reed',backing:0,lead:88,
              expressive:true,includeIntro:false});
          const a=b.getChannelData(0),rate=b.sampleRate;
          return plan.sequence.filter(s=>!s.continued&&s.n.m!=null).map(s=>{
            const i=Math.round(rate*(s.time+.10)),end=i+Math.round(rate*.21);
            let q=0;for(let k=i;k<end;k++)q+=a[k]**2;
            return +(10*Math.log10(q/(end-i))).toFixed(2);
          });
        }""")
        p.click('#output')
        with p.expect_download() as file:p.click('#saveImage')
        png=file.value.path().read_bytes()
    restored=reimport_png_fresh(png,'new.png')
    assert before==restored
    vel=before['velocities']
    assert len(db)==8-int(rest),db
    margin=None if rest else round(sum(db[i+1]-db[i] for i in range(0,8,2))/4,2)
    print(gain,rest,vel,db,margin,flush=True)
    if 'before' not in sys.argv:
        assert len(vel)==len(db)
        if not rest:
            assert margin>2 and all(db[i+1]>db[i] for i in range(0,8,2))
    return dict(gain=gain,rest=rest,velocities=vel,db=db,contrast=margin,png=True)

before='before' in sys.argv
rows=[check(1,False)]
if not before:
    rows.extend([check(.01,False),check(1,True)])
    v=rows[0]['velocities']
    assert all(abs(x-y)<=1 for x,y in zip(v,rows[1]['velocities']))
    assert rows[2]['velocities']==v[:2]+v[3:]
(OUT/('dynamics-roundtrip'+('-before' if before else '')+'.json')).write_text(json.dumps(rows,indent=2),'utf8')
