"""Wave B, offline and intercepted file:// checks. Pass pack to browser_lab for release QA."""
from urllib.parse import parse_qs, urlsplit

from browser_lab import expect_discard, lab


CATEGORIES = dict(featured='精选必吹', cn='华语金曲', screen='影视动漫',
                  folk='怀旧民谣', west='欧美经典', classic='古典民歌')
SIZES = [(320, 568), (360, 740), (390, 844), (1366, 850)]


def widths(p, selectors):
    for w, h in SIZES:
        p.set_viewport_size({'width': w, 'height': h})
        overflow = p.evaluate("""selectors => [...document.querySelectorAll(selectors)].filter(e => {
            const r=e.getBoundingClientRect();
            return !r.width || r.left < -1 || r.right > innerWidth + 1 || e.scrollWidth > e.clientWidth + 1;
        }).map(e=>[e.id || e.className, e.clientWidth, e.scrollWidth])""", selectors)
        assert not overflow, (w, overflow)


def main():
    with lab() as p:
        p.set_default_timeout(12000)
        requests = []

        def intercept(route):
            url = urlsplit(route.request.url)
            if url.scheme == 'file':
                route.continue_()
                return
            requests.append(url.hostname)
            if url.hostname == 'musicbrainz.org':
                route.fulfill(status=503, json={'error': 'busy'})
            elif url.hostname == 'lrclib.net' and url.path == '/api/search':
                q = parse_qs(url.query)['q'][0]
                route.fulfill(headers={'Access-Control-Allow-Origin': '*'}, json=[
                    {'id': 61, 'trackName': q, 'artistName': '模拟歌手', 'duration': 175, 'albumName': '模拟专辑'}
                ])
            else:
                route.abort('failed')

        def tier():
            return p.get_attribute('#onlineTiers [aria-selected=true]', 'data-tier')

        def trial(unverified=True):
            first = p.locator('.remote-item').first
            title = first.locator('b').inner_text()
            elapsed = first.locator('.quick-try').evaluate("""async b => {
                const start=performance.now();
                b.click();
                while(document.querySelector('#panel').open && performance.now()-start<1100)
                    await new Promise(requestAnimationFrame);
                return performance.now()-start;
            }""")
            assert elapsed < 1000, (title, elapsed)
            assert p.evaluate("""title => Wind.app.song.temp === true && !Wind.app.mine.length &&
                Wind.app.song.name===title && Wind.app.notes.length>0 && !document.querySelector('#practice').hidden &&
                !document.querySelector('dialog[open]')""", title), title
            assert p.evaluate('Wind.app.song.unverified') is unverified
            assert p.input_value('#mode') == 'all' and p.evaluate('Wind.app.prefs.mode') == 'tab'
            p.click('#edit')
            p.click('#reselectOnline')
            p.wait_for_selector('#panel[open]')
            return round(elapsed)

        p.route('**/*', intercept)
        assert p.evaluate("location.protocol === 'file:' && window.origin === 'null'")
        assert p.locator('nav button').count() == 4 and p.inner_text('#plazaTab') == '淘谱广场'
        widths(p, '#top, .top-inner, nav, nav button')
        p.select_option('#mode', 'tab')
        p.click('#statsTab')
        p.click('#plazaTab')
        assert p.get_attribute('nav .active', 'id') == 'statsTab'
        assert tier() == 'rough' and p.input_value('#remote') == ''
        assert p.locator('#roughCats [role=tab]').all_inner_texts() == list(CATEGORIES.values())
        p.wait_for_function("document.getElementById('countRough').textContent==='4351'")
        assert p.locator('#onlineList b').all_inner_texts() == [
            'Heal The World', 'Stay', 'Hero', 'My Love', '亲亲我的宝贝', '亲密爱人', '三寸日光', '今天', '一吻之间', '不分手的恋爱']
        for key, label in CATEGORIES.items():
            p.click(f'#roughCats [data-cat="{key}"]')
            assert p.inner_text('#roughCats [aria-selected=true]') == label
            count = int(p.inner_text('#countRough'))
            assert count > 10, (key, count)
            if key != 'featured':
                assert p.locator('.resultCount small').all_inner_texts() == [
                    f'共 {count} 份离线秒开参考谱', '断网可用 · 点「试吹」直达练习室']
            assert p.locator('.remote-item > button[data-kind] + .quick-try').count() == 10
            assert not p.locator('#onlineList button button').count()
            assert all('离线秒开' in s and '仅供参考' in s for s in p.locator('.onlineTitle small').all_inner_texts())
            widths(p, '#panel, #panelBody, #roughCats, #roughCats button, #onlineList, .remote-item, .remote-item button')
            p.click('[data-draft-page="1"]')
            assert p.inner_text('.pager small').startswith('2 / ')
            assert '离线秒开' in p.locator('.remote-item').first.inner_text()
            ms = trial()
            assert p.inner_text('#roughCats [aria-selected=true]') == label
            assert p.inner_text('.pager small').startswith('2 / ')
            print(f'{label} {count} drafts, offline trial {ms} ms')
            p.click('[data-draft-page="-1"]')

        p.fill('#remote', '海阔天空')
        p.wait_for_selector('[data-kind=draft]')
        assert not p.is_visible('#roughCats')
        p.locator('[data-kind=draft]').first.click()
        p.wait_for_selector('#chooseEdition')
        assert p.is_visible('#reloadMidi')
        widths(p, '#importer, #chooseEdition, #editionSelect')
        options = p.locator('#editionSelect option').all_inner_texts()
        assert len(options) >= 2 and all('版本 ' in s and ' · 约 ' in s for s in options)
        old = p.input_value('#editionSelect')
        value = next(v for v in p.locator('#editionSelect option').evaluate_all(
            "os => os.filter(o=>o.text.includes('（离线）')).map(o=>o.value)") if v != old)
        src = p.input_value('#src')
        p.fill('#author', '手改署名')
        p.once('dialog', lambda d: d.dismiss())
        p.select_option('#editionSelect', value)
        assert p.input_value('#editionSelect') == old and p.input_value('#author') == '手改署名'
        accepted = expect_discard(p)
        p.select_option('#editionSelect', value)
        p.wait_for_function("s => !document.querySelector('#editionSelect').disabled && document.querySelector('#src').value !== s", arg=src)
        assert len(accepted) == 1 and p.input_value('#editionSelect') == value
        assert p.is_visible('#importer[open]') and p.locator('#draftScore .cell').count() > 0
        assert not requests, requests
        # A failed switch must leave the preview and the selected edition in sync.
        alternate = p.locator('#editionSelect option').evaluate_all(
            "os => os.find(o=>!o.text.includes('（离线）')).value")
        updated = p.input_value('#src')
        p.context.set_offline(False)
        p.select_option('#editionSelect', alternate)
        p.wait_for_function("document.querySelector('#importStatus').textContent.includes('保留当前版本')")
        assert p.input_value('#editionSelect') == value and p.input_value('#src') == updated
        assert requests == ['raw.githubusercontent.com', 'fastly.jsdelivr.net', 'gcore.jsdelivr.net'], requests
        requests.clear()
        p.context.set_offline(True)
        p.click('#reselectOnline')
        p.click('#folkTab')
        p.fill('#remote', '')
        trial(False)
        p.evaluate("""() => {
            Wind.files.findOnline=async()=>[{id: 732, name: 'Plaza Demo', type: 'jig'}];
            Wind.files.lookup=async()=>({title:'Plaza Demo',author:'The Session',
                tracks:[{text:'1 2 3 4 |', root:60, meter:'4/4', bpm:80}]});
        }""")
        p.fill('#remote', 'Plaza Demo')
        p.click('#remoteGo')
        p.wait_for_selector('[data-try-online="732"]')
        trial()
        p.click('#panel [data-close]')
        p.click('#online')
        assert tier() == 'ready'
        p.fill('#remote', 'Heal the World')
        p.wait_for_selector('#showRough')
        assert tier() == 'ready'
        p.press('#remote', 'Enter')
        p.wait_for_selector('[data-kind=midi]')
        assert tier() == 'rough' and not requests, requests

        p.context.set_offline(False)
        for i, q in enumerate(['拾风测试曲零六号', 'WaveBMockSongZZ902']):
            p.fill('#remote', q)
            p.wait_for_function("document.querySelector('#countRough').textContent === '0'")
            assert not requests, requests
            if i:
                p.press('#remote', 'Enter')
            else:
                p.click('#remoteGo')
            p.wait_for_selector('[data-kind=info]')
            assert tier() == 'info' and requests == ['musicbrainz.org', 'lrclib.net'], requests
            assert all(s in p.inner_text('#onlineList') for s in [q, '模拟歌手', '模拟专辑'])
            requests.clear()
        print('ag_plaza_and_online OK: six categories, trials, editions, explicit search, LRCLIB, 320/360/390/1366 px')


if __name__ == '__main__':
    main()
