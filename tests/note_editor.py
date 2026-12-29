"""Check the offline correct-by-ear flow: clips, ties, screenshot context and undo."""
from browser_lab import lab,OUT
from flows import binary_song
import sys

with lab(1440,910) as p:
    wait,js,click=p.wait_for_function,p.evaluate,p.click
    def cell(i):
        click('#draftScore [data-i="'+str(i)+'"]')
        assert p.is_visible('#noteTools')
    def checkWidth():
        assert js("importer.scrollWidth<=importer.clientWidth+1&&noteTools.scrollWidth<=noteTools.clientWidth+1")
    def close():p.keyboard.press('Escape')
    click('#add');click('[data-tab="text"]')
    p.fill('#src','1 2 3~ 3~ | 3 4 5 0 |')
    wait('draftScore.children.length>0')
    cell(4)
    assert '3 拍' in p.inner_text('#draftHint')
    click('[data-correct="1"]')
    assert p.input_value('#src')=='1 2 4~ 4~ | 4 4 5 0 |',p.input_value('#src')
    assert 'F4' in p.inner_text('#draftPitch') and '2 孔吸' in p.inner_text('#draftPitch')
    click('#undoPitch')
    assert p.input_value('#src')=='1 2 3~ 3~ | 3 4 5 0 |'
    assert js("src.value.slice(src.selectionStart,src.selectionEnd)==='3'")
    click('#draftPhrase')
    assert js("draftPhrase.getAttribute('aria-pressed')==='true'")
    click('#draftPhrase')
    assert js("draftPhrase.getAttribute('aria-pressed')==='false'")
    cell(7)
    assert p.is_disabled('[data-correct="1"]') and p.is_disabled('#nextDraft')
    click('#priorDraft');click('[data-correct="12"]')
    assert 'G5' in p.inner_text('#draftPitch')
    click('#save');wait('!importer.open&&Wind.app.song.user')
    assert js("Wind.app.notes[6].m===79&&Wind.app.notes[4].hold")
    # A realistic cropped recording. Capture playback offsets sent by the UI.
    click('#add');click('[data-tab="audio"]')
    js("""()=>{
      const fn=Wind.sound.testClip;
      Wind.sound.testClip=(s,a,b)=>{window.heard=[a,b,s.length];fn(s,a,b)};
    }""")
    p.set_input_files('#audioFile',dict(name='melody.wav',mimeType='audio/wav',buffer=binary_song()))
    wait("!audioTools.hidden")
    p.select_option('#engine','solo');p.fill('#from','1')
    p.uncheck('#estimate');p.fill('#speed','120')
    click('#analyzeAudio');wait("!remap.hidden||importStatus.classList.contains('bad')")
    assert p.input_value('#src'),p.inner_text('#importStatus')
    cell(2)
    assert p.is_visible('#sourceTone') and not p.is_visible('#originalNote')
    click('#sourceTone')
    start,end,samples=js('heard')
    print('original interval',start,end,samples,flush=True)
    assert 1.88<=start<=2.05 and 2.4<=end<=2.61 and samples==88200
    click('[data-correct="-1"]')
    assert p.is_visible('#sourceTone')
    click('#draftTone');click('#draftPhrase')
    wait("draftPhrase.getAttribute('aria-pressed')==='false'")
    assert js("draftScore.querySelector('.selected').dataset.i==='2'")
    p.screenshot(path=OUT/'correct-audio.png')
    for width in (390,320):
        p.set_viewport_size({'width':width,'height':740})
        p.wait_for_timeout(295);checkWidth()
        assert js("""()=>{
          const r=document.querySelector('.import-body').getBoundingClientRect();
          const t=noteTools.getBoundingClientRect(),n=draftScore.querySelector('.selected').getBoundingClientRect();
          return t.bottom<=r.bottom+2&&n.top>=r.top-2&&n.right<=r.right+2;
        }""")
        p.screenshot(path=OUT/f'correct-audio-{width}.png')
    p.fill('#src','1 2 3')
    wait("draftScore.querySelectorAll('[data-i]').length===3")
    cell(1);assert not p.is_visible('#sourceTone')
    click('#remap');cell(1);assert p.is_visible('#sourceTone')
    # Each screenshot is made and decoded in the browser. Remove the embedded
    # metadata to exercise the same recognizer as ordinary image uploads.
    close();p.set_viewport_size({'width':1280,'height':880})
    js("""async()=>{
      const W=Wind,s=W.library[0],a=W.arrange(W.parse(s.src,s.root,s.meter),0);
      const book=await W.picture.prepare(s,a,{...s,mode:'all'});
      const img=await createImageBitmap(await book.page(0));
      const c=document.createElement('canvas');
      c.width=1080;c.height=Math.round(img.height*1080/img.width);
      c.getContext('2d').drawImage(img,0,0,c.width,c.height);img.close();
      const file=await new Promise(r=>c.toBlob(r,'image/jpeg',.77));
      await W.studio.receive(new File([file],'practice.jpg',{type:'image/jpeg'}),'image');
    }""")
    cell(9)
    assert p.is_visible('#originalNote') and not p.is_visible('#sourceTone')
    p.screenshot(path=OUT/'correct-photo.png')
    click('[data-correct="1"]');assert p.is_visible('#originalNote')
    click('#undoPitch');click('#save')
    wait('Wind.app.song.user&&!importer.open')
    assert js("Wind.app.song.reference==='sky'")
    print('Editor, comparison, timing map, ties and restoration passed.',flush=True)
