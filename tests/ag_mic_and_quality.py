"""Offline Sprint 2 acceptance. A real Web Audio stream replaces only the microphone."""
from browser_lab import lab, expect_discard


def widths(p, *selectors):
    for w, h in [(320, 568), (360, 740), (390, 844), (1366, 850)]:
        p.set_viewport_size({'width': w, 'height': h})
        sizes = p.evaluate("""selectors => selectors.map(s => {
          const el=document.querySelector(s);
          return [s, el.clientWidth, el.scrollWidth];
        })""", selectors)
        assert all(0 < width and scroll <= width + 1 for _, width, scroll in sizes), (w, sizes)


def microphone(p):
    js, wait, click = p.evaluate, p.wait_for_function, p.click
    js("""() => {
      const Native=AudioContext;
      const lab=window.micLab={calls:[],stops:0,contexts:[],mode:'ok',files:[]};
      window.AudioContext=class extends Native {
        constructor(...args){ super(...args); lab.contexts.push(this); }
      };
      const decode=Wind.audio.decode;
      Wind.audio.decode=async file=>{
        lab.files.push(file);
        return decode(file);
      };
      navigator.mediaDevices.getUserMedia=async options=>{
        lab.calls.push(options.audio);
        if(lab.mode==='deny')throw new DOMException('denied','NotAllowedError');
        if(lab.mode==='fallback'&&options.audio!==true)
          throw new DOMException('unsupported','OverconstrainedError');
        const ctx=new Native(), dest=ctx.createMediaStreamDestination();
        await ctx.resume();
        const track=dest.stream.getAudioTracks()[0], stop=track.stop.bind(track);
        track.stop=()=>{lab.stops++;stop();ctx.close();};
        const start=ctx.currentTime+.18;
        [72,74,76,79,76,72].forEach((m,i)=>{
          const osc=ctx.createOscillator(),gain=ctx.createGain(),at=start+i*.42;
          osc.frequency.value=440*2**((m-69)/12);
          gain.gain.setValueAtTime(0,at);
          gain.gain.linearRampToValueAtTime(.4,at+.02);
          gain.gain.setValueAtTime(.4,at+.33);
          gain.gain.linearRampToValueAtTime(0,at+.37);
          osc.connect(gain).connect(dest);osc.start(at);osc.stop(at+.38);
        });
        if(lab.mode==='pending')await new Promise(resolve=>lab.grant=resolve);
        return dest.stream;
      };
    }""")
    click('#online')
    p.fill('#remote', 'First Love')
    wait('Number(countInfo.textContent)>0')
    click('[data-tier="info"]')
    p.locator('[data-kind="info"]').filter(has_text='宇多田光').click()
    assert p.is_visible('#audioTab')
    fields = lambda: (p.input_value('#name'), p.input_value('#author'))
    assert fields() == ('First Love', '宇多田光')
    widths(p, '#importer', '.import-body', '#audioTab', '#micRecorder')
    click('#recordMic')
    wait("micRecorder.classList.contains('recording') && parseFloat(recordMeter.firstChild.style.width)>0")
    widths(p, '#importer', '.import-body', '#audioTab', '#micRecorder', '.mic-actions')
    wait("recordClock.textContent>='00:03'")
    click('#stopMic')
    wait("micLab.stops===1 && !micRecorder.classList.contains('recording')")
    wait("!sourceRead.hidden && draftScore.querySelectorAll('.cell').length>=6")
    assert js('micLab.contexts[0].state') == 'closed'
    assert fields() == ('First Love', '宇多田光') and p.input_value('#engine') == 'solo'
    assert js("micLab.calls[0]") == dict(echoCancellation=False, noiseSuppression=False, autoGainControl=False)
    wav = js("""async () => {
      const file=micLab.files[0],h=new DataView(await file.arrayBuffer());
      return [file instanceof File,file.type,h.getUint16(20,true),h.getUint16(22,true),
              h.getUint16(34,true),h.getUint32(40,true)===file.size-44];
    }""")
    assert wav == [True, 'audio/wav', 1, 1, 16, True], wav
    pitches = js("Wind.parse(src.value,60,meter.value).filter(n=>n.m!=null&&!n.hold).map(n=>n.m)")
    assert pitches == [72, 74, 76, 79, 76, 72], pitches
    click('#readPlay')
    wait("!original.paused && draftScore.querySelector('.selected')")
    before = p.input_value('#src')
    click('#recordMic')
    wait("micRecorder.classList.contains('recording') && original.paused")
    click('#cancelMic')
    assert js('micLab.stops===2 && micLab.contexts.at(-1).state==="closed"')
    assert p.input_value('#src') == before
    widths(p, '#importer', '.import-body', '#audioTab', '#audioTools', '#micRecorder')
    js("micLab.mode='deny'")
    click('#recordMic')
    wait("importStatus.textContent.includes('未获得麦克风权限')")
    assert fields() == ('First Love', '宇多田光') and js('micLab.calls.length===3')
    js("micLab.mode='fallback'")
    click('#recordMic')
    wait("micRecorder.classList.contains('recording')")
    click('#stopMic')
    assert '录音时间太短' in p.inner_text('#importStatus')
    assert js('micLab.stops===3 && micLab.calls.at(-1)===true && micLab.files.length===1')
    js("micLab.mode='pending'")
    click('#recordMic')
    wait('!!micLab.grant')
    click('[data-tab="text"]')
    js('micLab.grant()')
    wait('micLab.stops===4')
    assert p.input_value('#src') == before and fields() == ('First Love', '宇多田光')
    js("micLab.mode='ok'")
    for i, action in enumerate(['tab', 'pagehide', 'close'], 5):
        click('[data-tab="audio"]')
        click('#recordMic')
        wait("micRecorder.classList.contains('recording')")
        if action == 'pagehide':
            js("dispatchEvent(new Event('pagehide'))")
        else:
            click('[data-tab="text"]' if action == 'tab' else '#importer [data-close]')
        wait(f"micLab.stops==={i} && micLab.contexts.at(-1).state==='closed'")
    click('#add')
    click('[data-tab="audio"]')
    p.fill('#name', '手填曲名')
    p.fill('#author', '手填作者')
    p.fill('#src', '1234 |')
    calls = js('micLab.calls.length')
    click('#recordMic')  # Playwright dismisses a confirmation by default.
    assert js('micLab.calls.length') == calls
    seen = expect_discard(p)
    click('#recordMic')
    assert len(seen) == 1
    wait("recordClock.textContent>='00:03'")
    click('#stopMic')
    wait("!sourceRead.hidden")
    assert fields() == ('手填曲名', '手填作者')
    click('#importer [data-close]')
    print('PASS microphone, WAV, solo, source playback and cleanup', flush=True)


def historical(p):
    js, wait, click = p.evaluate, p.wait_for_function, p.click
    click('#online')
    click('#folkTab')
    rows = p.locator('#onlineList [data-kind="public"]')
    assert rows.count() == 3
    widths(p, '#panel', '#panelBody', '#folkTab', '#onlineList', '[data-kind="public"]')
    for i, (year, book) in enumerate([(1796, 'Scots Musical Museum'), (1823, 'Clari'),
                                      (1859, 'Popular Music of the Olden Time')]):
        subtitle = rows.nth(i).locator('small').inner_text()
        assert str(year) in subtitle and book in subtitle
    js("""() => {
      window.abcCalls=0;
      const read=Wind.files.readABC;
      Wind.files.readABC=abc=>{abcCalls++;return read(abc)};
    }""")
    for i, q in enumerate(['Auld Lang Syne', '甜蜜的家', 'Greensleeves']):
        if i == 1:
            p.fill('#remote', 'Home Sweet Home')
            assert rows.count() == 1
        p.fill('#remote', q)
        assert rows.count() == 1 and q in rows.first.inner_text()
        if i == 2:
            p.press('#remote', 'Enter')
            wait("onlineState.textContent && !onlineState.textContent.includes('正在')")
            assert rows.count() == 1
        rows.first.click()
        wait("importer.open && draftScore.querySelector('.cell')")
        assert js('abcCalls') == i + 1
        assert '公版老谱' in p.inner_text('#importStatus')
        assert '确认存入' in p.inner_text('#save')
        assert js("""() => {
          const ns=Wind.parse(src.value,60,meter.value);
          return ns.filter(n=>n.m!==null&&!n.hold).length>40 &&
            !Wind.report(ns,meter.value).length &&
            Wind.arrange(ns,0).every(n=>n.m===null||n.f);
        }""")
        if i == 2:
            click('#tryDraft')
            wait('Wind.app.song.temp && !importer.open')
            assert js("!Wind.app.mine.length && Wind.app.song.source.includes('1859') && !Wind.app.song.unverified")
            click('#edit')
        click('#reselectOnline')
        assert p.input_value('#remote') == q and rows.count() == 1
    js("""() => {
      Wind.files.findOnline=async()=>[{name:'Greensleeves',type:'jig',id:123}];
      Wind.files.lookup=async()=>({title:'练习',tracks:[{
        text:'1~ 1 2 3 | 4 0 5 6 |',meter:'4/4',root:60,bpm:90,name:'练习'
      }]});
    }""")
    click('#remoteGo')
    assert rows.count() == 1 and p.locator('[data-kind="folk"] .caution').count() == 1
    click('[data-kind="folk"]')
    assert '仅 6 个音' in p.inner_text('#qualityHelp')
    p.fill('#src', '1234 | ' * 4)
    wait("draftScore.querySelectorAll('.cell').length===16")
    assert js('qualityHelp.hidden')
    expect_discard(p)
    click('#reselectOnline')
    rows.first.click()
    click('#save')
    wait("Wind.app.mine.length===1")
    assert js("Wind.app.song.source.includes('Popular Music') && Wind.app.song.edition==='公版老谱'")
    print('PASS historical scores, offline fallback, merge, trial and save', flush=True)


def quality(p):
    js, wait, click = p.evaluate, p.wait_for_function, p.click
    click('#add')
    click('[data-tab="text"]')
    clean = '5 | 1 2/ 3/ 4 5~ | [2/4] 5 6 | ' + '0:2 | ' * 3 + '7 1 |'
    p.fill('#src', clean)
    wait("draftScore.querySelectorAll('.cell').length===13")
    assert js('qualityHelp.hidden && rhythmHelp.hidden')
    p.fill('#src', '0:4 | ' * 5 + '1// 0// 2// 0// 3// 0// 4:2.5 | ' + '0:4 | ' * 5)
    wait("draftScore.querySelectorAll('.cell').length===17")
    assert js('qualityHelp.hidden')
    p.fill('#src', '[2/4] 1:2 | ' + '0:2 | ' * 4 + '2:2 |')
    wait("qualityHelp.textContent.includes('连续 4 小节')")
    click('#locateLongRest')
    assert js("draftScore.querySelector('.selected').dataset.i==='1'")
    fast = '1// 2// 3// 4// 5// 6// 7// 6// 5:2 | '
    text = '1:4 | ' + '0:4 | ' * 5 + '1// 0// 2// 0// 3// 0// 4// 0// 5:2 | ' + fast * 2
    p.fill('#speed', '120')
    p.fill('#src', text)
    wait("document.querySelector('#locateDense') && document.querySelector('#locateStaccato')")
    assert '连续 5 小节长休止' in p.inner_text('#qualityHelp')
    assert '有 2 个小节' in p.inner_text('#qualityHelp')
    widths(p, '#importer', '.import-body', '#qualityHelp')
    for button, index in [('LongRest', 1), ('Staccato', 6), ('Dense', 15), ('Dense', 24), ('Dense', 15)]:
        click('#locate' + button)
        assert js("Number(draftScore.querySelector('.selected').dataset.i)") == index
        assert p.input_value('#src') == text and p.input_value('#speed') == '120'
    expect_discard(p)
    click('#importer [data-close]')
    wait('!importer.open')
    js("""Wind.studio.open({name:'时钟练习',author:'',src:'1:4 | '.repeat(5),meter:'4/4',
      root:60,bpm:100,timing:[100,'midi',[[0,0],[8,4.8],[12,6.72],[20,11.52]]]},'text')""")
    assert '第 3 小节速度明显突快（约 125 BPM）' in p.inner_text('#qualityHelp')
    click('#locateTempoSpike')
    assert js("draftScore.querySelector('.selected').dataset.i==='2' && speed.value==='100'")
    click('#importer [data-close]')
    exercises = js("Wind.library.filter(s=>s.category==='练习').map(s=>s.id)")
    assert exercises
    for song_id in exercises:
        js("id=>Wind.app.selectSong(id)", song_id)
        click('#edit')
        assert js('qualityHelp.hidden && !!draftScore.querySelector(".cell")'), song_id
        click('#importer [data-close]')
    print('PASS non-destructive quality hints, locations and responsive widths', flush=True)


if __name__ == '__main__':
    with lab() as page:
        page.set_default_timeout(12000)
        microphone(page)
        historical(page)
        quality(page)
