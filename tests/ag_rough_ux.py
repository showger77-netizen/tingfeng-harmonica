"""Offline preview and intercepted network checks for the extended search dialog."""
from time import monotonic
from urllib.parse import urlsplit

from browser_lab import lab


SOURCES = ['raw.githubusercontent.com', 'fastly.jsdelivr.net', 'gcore.jsdelivr.net']
EXERCISE = 'title=童话\nbpm=80\n%---\n4/4 1 2 3 4 | 4 3 2 1 |\n%END'


def widths(p):
    for w, h in [(320, 568), (360, 740), (1366, 850)]:
        p.set_viewport_size({'width': w, 'height': h})
        overflow = p.evaluate("""() => [...document.querySelectorAll(
            '#panel,#panelBody,#onlineOptions,#onlineState,#onlineList,.online-empty,.empty-actions,#onlineList button'
        )].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => [e.id || e.className, e.clientWidth, e.scrollWidth])""")
        assert not overflow, (w, overflow)


def main():
    with lab() as p:
        p.set_default_timeout(12000)
        calls, pending = [], []
        mode = 'hold'

        def intercept(route):
            url = urlsplit(route.request.url)
            if url.scheme == 'file':
                route.continue_()
                return
            calls.append(url.hostname)
            if url.hostname == 'musicbrainz.org':
                route.fulfill(json={'recordings': [
                    {'id': '1', 'title': 'Mock Remote Song', 'artist-credit': [{'name': 'Mock Singer'}]}
                ]})
            elif url.hostname == SOURCES[0] and mode == 'hold':
                pending.append(route)
            elif url.hostname == SOURCES[1] and mode == 'hold':
                route.fulfill(content_type='text/plain; charset=utf-8', body=EXERCISE)
            else:
                route.abort('failed')

        def tier(name):
            p.click(f'#onlineTiers [data-tier="{name}"]')

        def active():
            return p.get_attribute('#onlineTiers [aria-selected="true"]', 'data-tier')

        def notice_in_view():
            return p.evaluate("""() => {
                const area = document.querySelector('#panelBody').getBoundingClientRect();
                const state = document.querySelector('#onlineState').getBoundingClientRect();
                return state.top >= area.top - 1 && state.bottom <= area.bottom + 1;
            }""")

        def search(q):
            p.fill('#remote', q)
            p.wait_for_function("document.querySelector('#countReady').textContent !== ''")

        def begin_load(row):
            with p.expect_request('https://raw.githubusercontent.com/**'):
                row.click()
            assert row.get_attribute('aria-busy') == 'true'
            assert row.locator('.draft-badge').inner_text() == '正在读取…'
            assert p.locator('#onlineList .is-loading').count() == 1
            assert p.is_visible('#cancelOnlineLoad')
            assert '正在读取《童话》参考谱稿…' in p.inner_text('#onlineState')

        p.route('**/*', intercept)
        p.click('#online')
        tier('rough')
        rows = p.locator('#onlineList [data-kind="midi"]')
        assert rows.count() == 10
        assert rows.locator('.draft-badge').all_inner_texts() == ['MIDI 参考谱'] * 10
        assert p.locator('.resultCount small').all_inner_texts() == [
            '精选参考谱稿（离线秒开预览）', '输入歌名可搜 3.8 万份参考谱']
        assert p.evaluate("""() => {
            const keys = [...document.querySelectorAll('#onlineList .onlineTitle b')].map(b => Wind.finder.titleKey(b.textContent));
            const local = new Set(Wind.library.map(s => Wind.finder.titleKey(s.name)));
            const cached = new Set(Wind.recordingIndex.tracks.filter(t => Wind.cachedTracks[t[2]]).map(t => Wind.finder.titleKey(t[0])));
            return new Set(keys).size === 10 && keys.every(k => !local.has(k) && cached.has(k));
        }""")
        widths(p)
        first_title = rows.first.locator('b').inner_text()
        rows.first.click()
        p.wait_for_selector('#importer[open]', timeout=2000)
        assert p.input_value('#name') == first_title and p.input_value('#src').strip()
        p.click('#reselectOnline')
        assert active() == 'rough' and rows.count() == 10
        for name in ['rough', 'info']:
            tier(name)
            for button, text in [('#remoteGo', '搜索'), ('#moreArtists', '联网补搜歌名')]:
                p.click(button)
                assert p.inner_text('#onlineState') == f'请先在上方输入歌名或歌手，再点击「{text}」。'
                assert p.evaluate("document.activeElement.id === 'remote'")
                assert active() == name
        assert 4 <= p.locator('.online-empty [data-quick]').count() <= 5
        widths(p)
        p.click('.online-empty [data-quick="First Love"]')
        p.wait_for_selector('#onlineList [data-kind="info"]')
        assert p.input_value('#remote') == 'First Love' and active() == 'info'
        search('约定')
        assert active() == 'ready'
        tier('rough')
        search('七里香')
        assert active() == 'ready'
        tier('rough')
        assert p.inner_text('.online-empty b') == '该曲目已在「可练曲谱」提供校对版，无需使用未校对谱稿'
        assert p.is_visible('#showReady')
        search('Stay')
        assert active() == 'rough' and 'Stay' in rows.first.inner_text()
        for name in ['Heal the World', '陈奕迅']:
            p.click(f'#examples [data-quick="{name}"]')
            p.wait_for_selector('#onlineList [data-kind]')
            assert active() == 'rough' and int(p.inner_text('#countRough')) > 0
        draft = p.locator('#onlineList [data-kind="draft"]').first
        assert p.evaluate('Wind.cachedDrafts.count === 3000 && !navigator.onLine')
        for title in ['海阔天空', '童话']:
            search(title)
            if active() != 'rough':
                tier('rough')
            assert draft.locator('b').inner_text() == title
            assert draft.locator('.draft-badge').inner_text() == '离线谱稿'
            ms = draft.evaluate("""async b => {
                const start=performance.now();
                b.click();
                while(!document.querySelector('#importer[open]') && performance.now()-start<1000)
                    await new Promise(requestAnimationFrame);
                return performance.now()-start;
            }""")
            assert ms < 500 and p.is_visible('#importer[open]'), (title, ms)
            assert p.input_value('#name') == title and p.input_value('#src').strip()
            assert p.is_visible('#reloadMidi') and not calls, calls
            print(f'{title} offline preview {ms:.1f} ms, 0 requests')
            if title == '海阔天空':
                p.click('#reselectOnline')

        p.context.set_offline(False)
        # Force a real source read while a cached preview still exists.
        original = p.input_value('#src')
        with p.expect_request('https://raw.githubusercontent.com/**'):
            p.click('#reloadMidi')
        assert calls == SOURCES[:1]
        p.click('#reloadMidi')
        pending.pop().abort('aborted')
        assert p.input_value('#src') == original
        p.evaluate('Wind.drafts.clearOfflineCache()')
        p.click('#reselectOnline')
        assert active() == 'rough' and '网络谱稿' in draft.inner_text()
        for cancel in ['button', 'tab']:
            calls.clear()
            begin_load(draft)
            if cancel == 'button':
                widths(p)
                p.click('#cancelOnlineLoad')
            else:
                tier('info')
                assert active() == 'info'
            assert p.inner_text('#onlineState') == '已取消读取谱稿。'
            assert not p.locator('#cancelOnlineLoad,.is-loading').count()
            pending.pop().abort('aborted')
            if cancel == 'tab':
                tier('rough')
            assert draft.is_enabled() and draft.locator('.draft-badge').inner_text() == '网络谱稿'
            assert not p.is_visible('#importer') and calls == SOURCES[:1], calls

        # The 900 ms hedge must rescue a stalled primary before its 4.2 s deadline.
        calls.clear()
        start = monotonic()
        begin_load(draft)
        p.wait_for_selector('#importer[open]', timeout=7500)
        elapsed = monotonic() - start
        assert 0.7 <= elapsed < 3.2 and calls == SOURCES[:2], (elapsed, calls)
        pending.pop().abort('aborted')
        assert p.input_value('#name') == '童话' and p.input_value('#src').strip()
        p.click('#reselectOnline')
        assert active() == 'rough'

        search('Mock Remote Song')
        p.click('#moreArtists')
        p.wait_for_selector('#onlineList [data-kind="info"]')
        tier('rough')
        assert '联网补搜仅查询歌名与歌手资料（在「歌曲资料」栏），不含现成乐谱；点选歌曲资料可直接录哼唱或导入音频转谱。' in p.inner_text('.online-empty')
        widths(p)

        calls.clear()
        search('陈奕迅')
        p.set_viewport_size({'width': 320, 'height': 568})
        last = p.locator('#onlineList [data-kind="draft"]').last
        last.scroll_into_view_if_needed()
        assert p.evaluate("document.querySelector('#panelBody').scrollTop > 0")
        last.evaluate('(b) => window.lastDraft = b')
        top = last.bounding_box()['y']
        with p.expect_request('https://raw.githubusercontent.com/**'):
            last.click()
        assert notice_in_view() and abs(last.bounding_box()['y'] - top) <= 2
        assert p.locator('#onlineList [data-kind]:disabled').count() > 0
        p.click('#cancelOnlineLoad')
        pending.pop().abort('aborted')
        assert notice_in_view() and p.inner_text('#onlineState') == '已取消读取谱稿。'
        assert not p.locator('#onlineList [data-kind]:disabled').count()
        assert calls == SOURCES[:1], calls

        mode = 'fail'
        calls.clear()
        last.click()
        p.wait_for_selector('#toast:not([hidden])')
        assert calls == SOURCES, calls
        message = p.inner_text('#onlineState')
        assert '无法从源站或镜像读取谱稿' in message and p.inner_text('#toast') == message
        assert last.evaluate('(b) => b === window.lastDraft && !b.disabled')
        assert not p.locator('#cancelOnlineLoad,.is-loading').count()
        assert notice_in_view() and p.is_visible('#panel #toast')
        widths(p)
        p.click('#panel [data-close]')
        p.wait_for_selector('body > #toast', state='attached')
        print(f'ag_rough_ux OK: offline, tiers, cancel, fallback ({elapsed:.2f}s), errors, 320/360/1366 px')


if __name__ == '__main__':
    main()
