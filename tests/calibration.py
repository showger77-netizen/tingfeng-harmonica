"""Exercise local recording calibration with waveform-only input, offline."""
from browser_lab import lab,OUT
import io,wave,json,math,sys
import numpy as np

def performance(events,backing=False,seconds=27,offset=1.2,transpose=3):
    sr=22050
    snd=np.zeros(round((seconds+offset+.3)*sr))
    def note(m,t,d,level):
        left=max(0,round(t*sr));right=min(len(snd),round((t+d)*sr))
        if right-left<50:return
        x=np.arange(right-left)/sr
        env=np.minimum(1,np.minimum(x/.018,np.maximum(0,d-x)/.028))
        p=x*2*np.pi*440*2**((m-69)/12)
        snd[left:right]+=level*env*(np.sin(p)+.18*np.sin(2*p)+.05*np.sin(3*p))*(1+.035*np.sin(30*x))
    for m,t,d in events:
        if t<seconds:note(m+transpose,t+offset,max(.08,min(d,seconds-t)-.026),.31)
    if backing:
        for i in range(int(seconds*2)):
            base=[43,48,41,45][(i//4)%4]
            note(base+12+[0,7,12,7][i%4],offset+i*.5,.45,.071)
            if i%4==0:note(base,offset+i*.5,1.88,.073)
    raw=io.BytesIO()
    with wave.open(raw,'wb') as f:
        f.setparams((1,2,sr,0,'NONE',''))
        f.writeframes(np.round(32767*np.clip(snd,-1,1)).astype('<i2').tobytes())
    return raw.getvalue()

with lab(1320,850) as p:
    js=p.evaluate
    click=p.click
    def close():p.keyboard.press('Escape')
    def reload():
        p.reload()
        p.wait_for_function('Wind.ready')
    def openbox():
        click('#tempo')
        click('#tuneClock summary')
    def music(bpm):
        return js("""v=>{
          const a=Wind.app,s=a.song,w=Wind;
          const plan=w.sound.timeline(a.notes,{...a.player.opts,bpm:v});
          return plan.sequence.filter(x=>x.n.m!==null&&!x.continued).map(x=>[x.n.m,x.time,x.seconds]);
        }""",bpm)
    def upload(data,mode='solo'):
        p.set_input_files('#fitFile',{'name':'example.wav','mimeType':'audio/wav','buffer':data})
        p.wait_for_function("!fitControl.hidden||fitStatus.textContent.includes('无法')")
        assert p.is_visible('#fitControl')
        p.select_option('#fitVoice',mode)
    def run():
        click('#fitRun')
        p.wait_for_function("!fitRun.textContent.includes('停止')",timeout=90000)
        print(p.inner_text('#fitStatus'),flush=True)
    def inspect(w):
        p.set_viewport_size({'width':w,'height':775})
        p.wait_for_timeout(250)
        p.screenshot(path=OUT/f'fit-{w}.png')
        assert js("['body','#panelBody','#panel','#tuneClock','#player'].every(s=>{const v=document.querySelector(s);return v.scrollWidth<=v.clientWidth+2;})")
    for sid,target,back in [('sky',94.4,False),('always',107.1,True)]:
        js("id=>Wind.app.selectSong(id)",sid)
        start=js('Wind.app.player.plan.clock.points')
        old=js('Wind.app.session.bpm')
        audio=performance(music(target),back)
        openbox()
        upload(audio,'mix' if back else 'solo')
        if not back:
            p.fill('#fitStart','99');run()
            assert '太短' in p.inner_text('#fitStatus')
            p.fill('#fitStart','0')
        run()
        assert p.is_visible('#applyFit')
        assert js('Wind.app.session.bpm')==old
        if not back:inspect(320);inspect(390);inspect(1320)
        click('#tryFit')
        assert p.inner_text('#tryFit')=='停止试听'
        click('#tryFit')
        click('#applyFit')
        p.wait_for_function('!panel.open')
        data=js("Wind.app.session.calibration")
        assert data and abs(data['bpm']/target-1)<.01,data
        assert set(data)=={'bpm','matches','span'}
        assert 'example.wav' not in js("localStorage.getItem('wind12.studio.v2')")
        print('Adopted',sid,data,flush=True)
        reload()
        assert js('Wind.app.session.bpm')==data['bpm']
        current=js('Wind.app.player.plan.clock.points')
        assert len(current)==len(start)
        for (x,t),(a,b) in zip(start,current):
            assert abs(x-a)<1e-7 and abs(t*old/b-data['bpm'])<1e-6 if b else (not t and not x)
        click('#tempo');click('[data-rate="0.75"]');close();reload()
        assert abs(js('Wind.app.session.bpm')-data['bpm']*.75)<1e-6
        click('#tempo');click('[data-rate="1"]');close()
        assert js('Wind.app.session.bpm')==data['bpm']
        openbox();click('#undoFit');reload()
        assert js('Wind.app.player.plan.clock.points')==start
    js("Wind.app.selectSong('free')")
    openbox();upload(audio,'mix');run()
    assert not p.is_visible('#applyFit') and js('Wind.app.session.bpm')==151
    click('#fitRun');close()
    p.wait_for_timeout(200)
    assert js('!Wind.app.session.calibration')
    print('Confirmed source BPM and protected against mismatching, autoplay, storage and cancellation errors.')
