"""Wave D. Run against index.html or pass pack after the release build."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import urlopen
import json
import struct
import sys

from browser_lab import ROOT, lab


def widths(p, selectors):
    for width, height in [(320, 568), (360, 740), (390, 844), (1366, 850)]:
        p.set_viewport_size(dict(width=width, height=height))
        overflow = p.evaluate("""selectors => [document.documentElement, ...document.querySelectorAll(selectors)]
          .filter(e=>e.clientWidth && (e.scrollWidth>e.clientWidth+1 ||
            e.getBoundingClientRect().left < -1 || e.getBoundingClientRect().right>innerWidth+1))
          .map(e=>[e.id||e.className||e.tagName,e.clientWidth,e.scrollWidth])""", selectors)
        assert not overflow, (width, overflow)


def trial(p):
    p.locator('.quick-try').first.click()
    p.wait_for_selector('#trialBar')
    assert p.inner_text('#backToPlaza') == '‹ 返回淘谱'
    assert p.inner_text('#keepTrial') == '＋ 收入「我的」'
    assert p.evaluate('Wind.app.song.temp && !document.querySelector("dialog[open]")')


def plaza(p):
    p.click('#plazaTab')
    p.wait_for_function("document.querySelector('#countRough').textContent==='4351'")
    assert p.get_attribute('#noSlideRough', 'aria-pressed') == 'false'
    p.click('#noSlideRough')
    assert p.get_attribute('#noSlideRough', 'aria-pressed') == 'true'
    total = int(p.inner_text('#countRough'))
    assert 0 < total < 4351 and total == p.evaluate('new Set(Wind.cachedDrafts.zeroSlide).size')
    widths(p, '#panel,#panelBody,#onlineOptions,#roughCats,#onlineList,.remote-item')
    # Visit every filtered page, including the partially filled last page.
    rows = p.evaluate("""() => {
      let seen=0;
      for(let i=0;i<436;i++){
        const items=[...document.querySelectorAll('#onlineList .onlineTitle small')];
        if(!items.length || items.some(s=>!s.textContent.includes('零按键')))throw Error('bad page '+i);
        seen+=items.length;
        const next=document.querySelector('[data-draft-page="1"]:enabled');
        if(!next)return seen;
        next.click();
      }
    }""")
    assert rows == total
    for cat in ['cn', 'screen', 'folk', 'west', 'classic', 'featured']:
        p.click(f'[data-cat="{cat}"]')
        labels = p.locator('.onlineTitle small').all_inner_texts()
        assert labels and all('零按键' in s for s in labels), cat
    p.click('[data-cat="cn"]')
    p.click('[data-draft-page="1"]')
    page_label = p.inner_text('.pager small')
    assert page_label.startswith('2 / ')
    title = p.locator('.onlineTitle b').first.inner_text()
    scroll = p.eval_on_selector('#panelBody', 'b=>{b.scrollTop=120;return b.scrollTop}')
    trial(p)
    widths(p, '.tools,#trialBar,.trial-actions,#sheet')
    assert p.evaluate('Wind.app.mine.length===0')
    p.click('#play')
    p.click('#backToPlaza')
    p.wait_for_function("y=>Math.abs(document.querySelector('#panelBody').scrollTop-y)<2", arg=scroll)
    assert not p.evaluate('Wind.app.player.playing')
    assert p.get_attribute('#roughCats [aria-selected=true]', 'data-cat') == 'cn'
    assert p.get_attribute('#noSlideRough', 'aria-pressed') == 'true'
    assert p.inner_text('.pager small') == page_label
    assert p.locator('.onlineTitle b').first.inner_text() == title
    trial(p)
    assert p.evaluate("""() => {
      const s=Wind.app.song, ns=Wind.arrange(Wind.parse(s.src,s.root,s.meter),0);
      return ns.every(n=>n.m===null || (n.f && (n.hold || !n.f.p)));
    }""")
    p.click('#transpose')
    p.click('#raise')
    p.click('#pitchDone')
    p.click('#next')
    p.click('#play')
    assert p.evaluate("""() => {
      const {app}=Wind, {player,song,session}=app, bus=player.bus;
      const beat=player.beat;
      document.querySelector('#keepTrial').click();
      const saved=app.mine[0], db=JSON.parse(localStorage['wind12.studio.v2']);
      return app.mine.length===1 && saved.name===song.name && saved.edition==='自存参考谱' &&
        saved.bpm===session.bpm && ['author','meter','root','pickup','source','timing','velocities'].every(
          k=>JSON.stringify(saved[k])===JSON.stringify(song[k])) &&
        app.song.id===saved.id && db.sessions[saved.id].shift===1 && session.shift===1 &&
        player.playing && bus===player.bus && player.beat>=beat && !document.querySelector('#importer').open;
    }""")
    p.click('#play')
    assert p.is_hidden('#trialBar')
    p.click('#plazaTab')
    p.wait_for_function("document.querySelector('#countRough').textContent==='4351'")
    p.click('#noSlideRough')
    # Load actual first tracks through both the MIDI and manuscript UI paths.
    for kind, cat in [('midi', 'west'), ('draft', 'classic')]:
        p.click(f'[data-cat="{cat}"]')
        p.locator(f'[data-kind="{kind}"] + .quick-try').first.click()
        p.wait_for_selector('#trialBar')
        assert p.evaluate("""() => {
          const s=Wind.app.song, ns=Wind.arrange(Wind.parse(s.src,s.root,s.meter),0);
          return ns.some(n=>n.f) && !ns.some(n=>n.m!==null&&(!n.f||(!n.hold&&n.f.p)));
        }"""), kind
        p.click('#backToPlaza')
    p.click('[data-cat="featured"]')
    p.click('#noSlideRough')
    assert p.inner_text('#countRough') == '4351'
    p.fill('#remote', '陈奕迅')
    p.wait_for_function("Number(document.querySelector('#countRough').textContent)>0")
    p.click('#noSlideRough')
    labels = p.locator('.onlineTitle small').all_inner_texts()
    assert labels and all('零按键' in s for s in labels)
    trial(p)
    p.click('#backToPlaza')
    assert p.input_value('#remote') == '陈奕迅'
    trial(p)
    p.click('#fav')
    assert p.is_hidden('#trialBar') and p.is_hidden('#importer')
    assert p.inner_text('#toast') == '已存入「我的」并加入收藏'
    assert p.evaluate("""Wind.app.mine.length===2 && Wind.app.mine[0].edition==='自存参考谱' &&
        JSON.parse(localStorage['wind12.studio.v2']).fav.includes(Wind.app.song.id)""")
    p.click('#plazaTab')
    p.click('#folkTab')
    assert p.is_hidden('#noSlideRough')
    trial(p)
    assert '公版老谱' in p.inner_text('#trialBar')
    p.click('#keepTrial')
    assert p.evaluate("Wind.app.mine[0].edition==='公版老谱' && Wind.app.mine.length===3")
    print('Plaza, trial, favorite and public score OK. Zero slide', total)


def practice(p):
    p.evaluate("Wind.app.selectSong('song-qilixiang')")
    presses = 'Wind.app.notes.filter(n=>!n.hold&&n.m!==null&&n.f?.p).length'
    before = p.evaluate(presses)
    assert before > 0 and p.is_visible('#quickEasyKey')
    widths(p, '.tools,.tools .compact,#sheet')
    p.click('#quickEasyKey')
    after = p.evaluate(presses)
    assert after < before and p.inner_text('#quickEasyKey') == '还原原调'
    easy = p.evaluate('Wind.app.session.shift')
    assert p.evaluate('Wind.app.player.opts.shift===Wind.app.session.shift && Wind.app.player.part.length>0')
    p.click('#quickEasyKey')
    assert p.evaluate(presses) == before and p.evaluate('Wind.app.session.shift') == 0
    p.click('#transpose')
    names = p.locator('.presets [data-shift]').all_inner_texts()
    assert len(names) == 3 and all(s.startswith(label) and '按键 ' in s
                                    for s, label in zip(names, ['原调', '整八度适配', '少按键']))
    assert f'按键 {before}）' in names[0] and f'按键 {after}）' in names[-1]
    p.click('[data-shift]:last-child')
    assert p.get_attribute('[data-shift]:last-child', 'aria-pressed') == 'true'
    p.click('#pitchDone')
    assert p.evaluate('Wind.app.session.shift') == easy and p.evaluate(presses) == after
    p.evaluate("Wind.app.selectSong('sky')")
    p.click('#ab')
    p.click('#setAB')
    assert p.inner_text('#stepSpeed') == '渐进提速'
    assert p.evaluate('Wind.app.session.bpm===Wind.timing.base(Wind.app.song)')
    p.click('#stepSpeed')
    assert '70%' in p.inner_text('#stepSpeed')
    widths(p, '#sheet,.tools,#loopBar,.loop-actions')
    p.click('#stepSpeed')
    assert p.get_attribute('#stepSpeed', 'aria-pressed') == 'false'
    assert p.evaluate('Wind.app.session.bpm===Wind.timing.speed(Wind.timing.base(Wind.app.song)*.7)')
    p.click('#stepSpeed')
    # Move the audio origin across each boundary, exercising real update / retime / play.
    progression = p.evaluate("""() => {
      const {player,session,song}=Wind.app, ctx=Wind.sound.init(), speeds=[];
      player.play(false);
      for(let i=0;i<14;i++){
        const start=ctx.currentTime-player.plan.clock.total-.001;
        player.origin=start-player.laps*player.plan.clock.total;player.start=start;
        player.update();
        if(!player.playing||player.opts.bpm!==session.bpm)throw Error('audio clock lost');
        speeds.push(Math.round(session.bpm/Wind.timing.base(song)*100));
      }
      player.pause();
      return speeds;
    }""")
    assert progression == [70, 75, 75, 80, 80, 85, 85, 90, 90, 95, 95, 100, 100, 100], progression
    assert p.get_attribute('#stepSpeed', 'aria-pressed') == 'false'
    assert p.evaluate('Wind.app.session.bpm===Wind.timing.base(Wind.app.song)')
    p.click('#stepSpeed')
    p.click('#clearAB')
    assert p.is_hidden('#loopBar')
    p.click('#ab')
    p.click('#setAB')
    assert p.get_attribute('#stepSpeed', 'aria-pressed') == 'false'
    print('Practice OK. Presses', before, after, 'ramp', progression)


@contextmanager
def server():
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def translate_path(self, path):
            # Exercise relative URLs at a GitHub Pages-style subpath.
            return super().translate_path(path.removeprefix('/wind12'))

    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(ROOT))) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{http.server_port}/wind12/'
        finally:
            http.shutdown()
            thread.join()


def pwa(p):
    with server() as base:
        def read(name):
            with urlopen(base + name, timeout=10) as response:
                assert response.status == 200
                return response.read()

        manifest = json.loads(read('manifest.webmanifest'))
        assert manifest['name'] == '听风 · 口琴练习室' and manifest['display'] == 'standalone'
        assert manifest['start_url'] == './index.html' and b'install' in read('sw.js')
        for n in (192, 512):
            path = f'assets/icon-{n}.png'
            assert any(i['src'] == path and i['sizes'] == f'{n}x{n}' for i in manifest['icons'])
            data = read(path)
            assert data[:8] == bytes.fromhex('89504e470d0a1a0a') and struct.unpack('>II', data[16:24]) == (n, n)
        p.context.set_offline(False)
        p.goto(base)
        p.wait_for_function('window.Wind?.ready && navigator.serviceWorker.controller', timeout=30000)
        missing = p.evaluate("""async () => {
          const urls=[...document.scripts].map(s=>s.src).filter(Boolean);
          urls.push('index.html','style.css','assets/pitch-kit.js','assets/bravura.woff2','manifest.webmanifest');
          return (await Promise.all(urls.map(async url=>await caches.match(url)?null:url))).filter(Boolean);
        }""")
        assert not missing, missing
        p.context.set_offline(True)
    # The server has stopped. Both navigation entry points must still boot.
    for path in ['', 'index.html']:
        response = p.goto(base + path)
        assert response.from_service_worker
        p.wait_for_function('window.Wind?.ready && Wind.library.length===519')
    p.click('#plazaTab')
    p.wait_for_function("document.querySelector('#countRough').textContent==='4351'")
    trial(p)
    print('Manifest, PNGs, service worker and offline subpath restart OK')


if __name__ == '__main__':
    with lab() as page:
        page.set_default_timeout(12000)
        assert page.evaluate("location.protocol==='file:' && Wind.library.length===519")
        plaza(page)
        practice(page)
        if 'pack' in sys.argv or 'trial' in sys.argv:
            assert not page.locator('link[rel=manifest],link[rel=apple-touch-icon]').count()
        else:
            pwa(page)

