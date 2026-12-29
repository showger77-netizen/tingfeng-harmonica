"""Real offline WAV import, matching, navigation, resume and replacement."""
from browser_lab import lab, OUT, ROOT
from flows import binary_song
import io,wave,json
with lab() as p:
    js,wait,click=p.evaluate,p.wait_for_function,p.click
    p.set_default_timeout(30000)
    def source(name,fromSec=0):
        with wave.open(str(ROOT/'output/audio'/(name+'-合奏.wav'))) as f:
            clip=io.BytesIO()
            with wave.open(clip,'wb') as dst:
                dst.setparams(f.getparams())
                f.setpos(round(fromSec*f.getframerate()))
                dst.writeframes(f.readframes(30*f.getframerate()))
        return clip.getvalue()
    def send(data,name):
        p.set_input_files('#audioFile',{'name':name,'mimeType':'audio/wav','buffer':data})
        wait("!audioTools.hidden&&original.readyState>=1&&document.getElementById('audioLabel').textContent.includes('wav')")
        click('#analyzeAudio')
        wait("!remap.hidden||importStatus.classList.contains('bad')",timeout=120000)
        assert p.input_value('#src'),p.inner_text('#importStatus')
    def recognized(data,name,title):
        send(data,name)
        wait("!melodyMatch.hidden&&!melodyMatch.textContent.includes('正在')",timeout=30000)
        print(p.inner_text('#melodyMatch'),flush=True)
        assert title in p.inner_text('#melodyMatch') and p.is_visible('#openMelody')
    def size(w):
        p.set_viewport_size({'width':w,'height':850})
        p.locator('#openMelody').scroll_into_view_if_needed()
        wait('document.body.scrollWidth<=innerWidth+2')
        for s in ['#importer','.import-body','#melodyMatch']:
            assert p.locator(s).evaluate('e=>e.clientWidth+1>=e.scrollWidth'),(s,w)
        p.screenshot(path=OUT/f'audio-found-{w}.png')
    click('#add');click('[data-tab="audio"]')
    recognized(source('Free Loop'),'天空之城.wav','Free Loop')
    for width in [1366,390,320]:size(width)
    draft=p.input_value('#src')
    # Observe the actual decoded file, preserving the original player function.
    js("""()=>{
      window.played=[]; const play=Wind.sound.testClip;
      Wind.sound.testClip=(buf,a,b)=>{played.push([buf.length,a,b]);return play(buf,a,b);};
    }""")
    assert p.is_visible('#checkBass'),p.inner_text('#reviewInfo')
    p.locator('#checkBass').scroll_into_view_if_needed()
    click('#checkBass')
    wait("!noteTools.hidden&&!sourceTone.hidden")
    p.screenshot(path=OUT/'review-bass-320.png')
    assert p.input_value('#src')==draft
    assert js("""()=>['#draftScore .selected','#sourceTone','#noteTools','#bassHelp'].every(s=>{
      const r=document.querySelector(s).getBoundingClientRect();
      return r.left>=-1&&r.right<=innerWidth+1;
    })""")
    seen=[]
    count=int(p.inner_text('#bassHelp').split(' 处')[0].split()[-1])
    for step in range(count):
        if step:click('#checkBass')
        click('#sourceTone')
        seen.append(js('Number(draftScore.querySelector(".selected").dataset.i)'))
    assert seen==sorted(set(seen)),seen
    clips=js('played')
    assert len(clips)==count and all(0<=a<b<=n/22050+.25 for n,a,b in clips)
    assert any(14<=a<=15.5 for n,a,b in clips), clips
    assert p.input_value('#src')==draft
    print('Original clips, real WAV',clips,flush=True)
    click('#readPlay')
    wait("!original.paused&&original.currentTime>25.35&&readPlay.getAttribute('aria-pressed')==='true'")
    assert js('original.currentTime')<27.5
    js("original.currentTime=14.42")
    wait("Number(draftScore.querySelector('.selected')?.dataset.i) <= "+str(seen[0]+1))
    click('#readPlay')
    assert js('original.paused')
    p.screenshot(path=OUT/'source-real-320.png')
    assert p.input_value('#src')==draft
    assert p.is_visible('#fitOutside')
    click('#fitOutside')
    assert p.is_hidden('#rangeHelp') and p.is_visible('#sourceTone')
    assert p.is_visible('#sourceRead')
    assert '均在音域内' in p.inner_text('#reviewInfo')
    revised_pitches=js("Wind.parse(src.value).filter(n=>n.m!=null&&!n.hold).map(n=>n.m)")
    p.select_option('#grid','3')
    click('#remap')
    assert js("Wind.parse(src.value).filter(n=>n.m!=null&&!n.hold).map(n=>n.m)")==revised_pitches
    assert p.is_hidden('#rangeHelp') and p.is_visible('#sourceRead')
    click('#undoText')
    click('#undoText')
    assert p.input_value('#src')==draft and p.is_visible('#rangeHelp')
    click('#draftScore [data-i="2"]');click('[data-correct="1"]')
    revised=p.input_value('#src');assert revised!=draft
    url=js('original.src')
    click('#openMelody')
    wait("!importer.open&&Wind.app.song.id==='free'")
    assert js('Wind.app.session.bpm===151&&!Wind.app.player.playing')
    assert '返回识别稿' in p.inner_text('#add')
    assert js('document.body.scrollWidth<=innerWidth+1')
    click('#play');wait('Wind.app.player.playing')
    click('#add');wait('importer.open&&!Wind.app.player.playing')
    assert p.input_value('#src')==revised and js('original.src')==url
    click('#draftScore [data-i="2"]');click('#sourceTone');click('#undoPitch')
    assert p.input_value('#src')==draft
    click('#importer [data-close]');wait("!importer.open&&!original.hasAttribute('src')")
    assert '导入转谱' in p.inner_text('#add')
    assert '天空之城.wav' not in js("localStorage.getItem('wind12.studio.v2')")
    click('#add');click('[data-tab="audio"]')
    recognized(source('天空之城',26),'secret.wav','天空之城')
    click('#openMelody');wait("!importer.open&&Wind.app.song.id==='sky'")
    position=js('Wind.app.player.beat')
    print('Located excerpt at beat',position,flush=True)
    assert 43<=position<=57 and not js('Wind.app.player.playing')
    click('#add');wait('importer.open')
    p.select_option('#engine','solo')
    send(binary_song(),'Free Loop.wav')
    assert not p.is_visible('#openMelody')
    click('#importer [data-close]');wait("!importer.open&&!original.hasAttribute('src')")
    assert js('Wind.app.song.id')=='sky'
    print('Draft restored without duplicates. Wrong filenames ignored and source audio released.')
