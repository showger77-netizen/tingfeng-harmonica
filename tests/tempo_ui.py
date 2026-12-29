"""Offline speed controls, imported practice copies, review playback and downloads."""
from browser_lab import lab, OUT
import io, json, wave, sys

def near(a,b,epsilon=1e-6):
    assert abs(a-b)<epsilon,(a,b)

with lab(1366,850) as page:
    js=page.evaluate
    click=page.click
    def close():page.keyboard.press('Escape')
    def reload():
        page.reload()
        page.wait_for_function('Wind.ready')
    def select(id):js('id=>Wind.app.selectSong(id)',id)
    def rate(x):click(f'[data-rate="{x}"]')
    def verify(bpm,total,eps=1e-6):
        state=js("""()=>{
          const a=Wind.app;
          return [a.session.bpm,a.player.opts.bpm,a.player.plan.clock.total,+document.getElementById('seek').max];
        }""")
        for b in state[:2]:near(b,bpm)
        for t in state[2:]:near(t,total,eps)
    def layout(tag,w):
        page.set_viewport_size({'width':w,'height':740 if w<=410 else 850})
        page.wait_for_timeout(190)
        errors=js("""()=>['body','#panel','#panelBody','.play-tools','#player'].flatMap(s=>{
          const el=document.querySelector(s);
          return el.scrollWidth>el.clientWidth+2?[[s,el.clientWidth,el.scrollWidth]]:[];
        })""")
        assert not errors,(w,errors)
        page.screenshot(path=OUT/f'tempo-{tag}-{w}.png')
    def get(button):
        with page.expect_download(timeout=80000) as d:click('#'+button)
        return d.value.suggested_filename,d.value.path().read_bytes()
    def upload(pair):
        name,buf=pair
        click('#add')
        png=name.endswith('.png')
        if not png:click('[data-tab="file"]')
        page.set_input_files('#imageFile' if png else '#file',{'name':name,'buffer':buf,'mimeType':'image/png' if png else 'application/octet-stream'})
        page.wait_for_function("src.value||importStatus.classList.contains('bad')")
        assert page.input_value('#src') and not page.inner_text('#err'),page.inner_text('#importStatus')
        click('#save')
        page.wait_for_function('!importer.open&&Wind.app.song.user')
    select('free')
    verify(151,77.086093)
    click('#tempo')
    rate(.5);verify(75.5,154.172185)
    rate(.75);verify(113.25,102.781457)
    for w in (320,360,390,1366):layout('fractional',w)
    close();select('sky');select('free');verify(113.25,102.781457)
    reload();verify(113.25,102.781457)
    click('#tempo');rate(1);click('#faster');close()
    verify(152,194*60/152)
    select('sky');select('free');verify(151,77.086093)
    click('#tempo');click('#faster');close()
    reload();verify(151,77.086093)
    click('#tempo');rate(.75);close()
    click('#output')
    image,txt,mid,xml=[get(b) for b in ['saveImage','downloadTab','downloadMidi','downloadXML']]
    intro=js('(()=>{const p=Wind.app.player.plan;return -p.clock.at(-p.intro.beats)})()')
    if 'wav' in sys.argv:
        wav=get('saveAudio')[1]
        with wave.open(io.BytesIO(wav)) as f:
            assert (f.getframerate(),f.getnchannels())==(24000,2)
            near(f.getnframes()/24000,102.781457+intro+.8,.00005)
    close()
    for item in (image,txt):
        upload(item);verify(113.25,102.781457)
        reload();verify(113.25,102.781457)
        click('#tempo')
        assert page.get_attribute('[data-rate="0.75"]','aria-pressed')=='true'
        rate(.75);verify(113.25,102.781457)
        rate(1);verify(151,77.086093)
        if item is image:layout('saved',320);layout('saved',1366)
        close();reload();verify(151,77.086093)
        click('#tempo');click('#savedTempo');close();verify(113.25,102.781457)
    for item in (mid,xml):
        upload(item)
        verify(113.25,102.781457,.001)
        click('#tempo');rate(.75);verify(113.25,102.781457,.001)
        rate(1);verify(151,77.086093,.001);close()
    # A tempo edited in another program supersedes the private practice hint.
    m=bytearray(mid[1])
    pos=m.index(b'\xff\x51\x03')+3
    m[pos:pos+3]=(625000).to_bytes(3,'big')
    doc=xml[1].replace(b'<sound tempo="113.25"',b'<sound tempo="96"')
    assert doc!=xml[1]
    for item in ((mid[0],bytes(m)),(xml[0],doc)):
        upload(item)
        verify(96,121.25,.001)
        assert js('Wind.timing.base(Wind.app.song)')==96
    js("""Wind.app.commit({name:'变速长句',root:60,meter:'4/4',bpm:69,src:'1:4 | '.repeat(50),
          timing:[69,'source',[[0,0],[64,53],[144,126],[200,175.753511]]]})""")
    click('#tempo');rate(.75);close();verify(51.75,234.338015)
    click('#output');copy=get('downloadABC');close()
    upload(copy);verify(51.75,234.338015)
    click('#tempo');rate(1);close();verify(69,175.753511)
    # A real 2/4 bar and its return to 4/4 are not tempo spikes.
    for song,number in [('song-hey-jude',27),('song-the-sounds-of-silence',7)]:
        select(song)
        assert js('Wind.app.song.id')==song
        assert str(number)+'  2/4' in page.locator('#score').text_content()
        click('#tempo')
        assert not page.locator('.tempo-review').count()
        close()
    # Preserve both review paths with isolated synthetic spikes.
    for rest in (False,True):
        number=2
        js("""rest=>Wind.app.commit({name:'变速检查',root:60,meter:'4/4',bpm:80,
              src:rest?'1:4 | 1:2 0:2 | 1:4 |':'1:4 | 1:4 | 1:4 |',
              timing:[80,'source',[[0,0],[4,3],[8,5],[12,8]]]})""",rest)
        position=js('Wind.app.player.beat')
        click('#tempo')
        assert f'第 {number} 小节' in page.inner_text('.tempo-review')
        assert ('休止' if rest else '前后衔接') in page.inner_text('.tempo-review')
        layout('review',320);layout('review',1366)
        click('[data-hear-tempo]');page.wait_for_timeout(150)
        assert page.inner_text('[data-hear-tempo]')=='停止试听'
        rate(.75);click('[data-hear-tempo]')
        assert page.inner_text('[data-hear-tempo]')=='试听前后'
        assert js('Wind.app.player.beat')==position
        click('[data-go-tempo]')
        assert page.inner_text('#goto').startswith(str(number)+' /')
    select('sky');click('#tempo')
    assert not page.locator('.tempo-review').count()
    close()
    print('Verified fractional speeds, saved copies, two meter changes, synthetic tempo spikes and four widths.')
