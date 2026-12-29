"""Isolated extended-search checks. Intercept all network traffic before enabling mock routes."""
from urllib.parse import parse_qs, urlsplit
from browser_lab import lab


def main():
    with lab(1366, 850) as p:
        p.set_default_timeout(12000)
        requests = []
        mode = 'wrong'

        def route_search(route):
            url = urlsplit(route.request.url)
            if url.scheme == 'file':
                route.continue_()
                return
            params = parse_qs(url.query)
            requests.append((url.hostname, params.get('country', [None])[0]))
            if url.hostname == 'musicbrainz.org' and url.path == '/ws/2/recording':
                if mode == 'fallback':
                    route.fulfill(status=503, json={'error': 'busy'})
                    return
                pairs = {
                    'wrong': [('Lemon', '米津玄師'), ('Rolling in the Deep', 'Adele'), ('Imagine', 'John Lennon')],
                    'existing': [('约定', '王菲')],
                    'new': [('约定', '新歌手'), ('约定', '王菲')],
                }[mode]
                route.fulfill(json={'recordings': [
                    {'id': str(i), 'title': title, 'artist-credit': [{'name': artist}]}
                    for i, (title, artist) in enumerate(pairs)
                ]})
            elif url.hostname == 'lrclib.net' and url.path == '/api/search':
                route.fulfill(json=[])
            elif url.hostname == 'itunes.apple.com' and url.path == '/search':
                results = [{'trackId': 42, 'trackName': 'Hello', 'artistName': 'Lionel Richie'}]
                route.fulfill(json={'results': results if mode == 'fallback' else []})
            else:
                route.abort('blockedbyclient')

        def search(q):
            p.fill('#remote', q)
            p.wait_for_function("() => document.querySelector('#countReady').textContent !== ''")

        def counts():
            return tuple(int(p.inner_text('#count' + name)) for name in ('Ready', 'Rough', 'Info'))

        def supplement(message):
            p.click('#moreArtists')
            p.wait_for_function("() => !document.querySelector('#moreArtists').disabled")
            assert message in p.inner_text('#onlineState'), (requests, p.inner_text('#onlineState'))

        def check_widths():
            for width, height in [(320, 568), (360, 740), (390, 844), (1366, 850)]:
                p.set_viewport_size({'width': width, 'height': height})
                sizes = p.evaluate("""() => ['panel','panelBody','onlineOptions','onlineList'].map(id => {
                    const el = document.getElementById(id);
                    return [id, el.clientWidth, el.scrollWidth];
                })""")
                assert all(0 < client and scroll <= client + 2 for _, client, scroll in sizes), (width, sizes)

        p.route('**/*', route_search)
        p.context.set_offline(False)
        p.click('#online')
        for q in ['周杰伦 十年', '陈奕迅 晴天', 'Taylor Swift Hello', 'Adele Lemon']:
            search(q)
            assert counts() == (0, 0, 0), (q, counts())
        assert not requests, requests
        supplement('未查到符合「Adele Lemon」的歌曲资料')
        assert counts() == (0, 0, 0)
        assert p.locator('#onlineList [data-kind]').count() == 0
        assert requests == [('musicbrainz.org', None), ('lrclib.net', None),
                            ('itunes.apple.com', 'us'), ('itunes.apple.com', 'jp')]

        search('约定')
        assert counts() == (1, 1, 0), counts()
        assert '周蕙' in p.inner_text('#onlineList [data-kind="local"]')
        assert '王菲、张靓颖' in p.inner_text('#toggleVariants')
        check_widths()
        p.click('[data-tier="rough"]')
        assert '陈奕迅' in p.inner_text('#onlineList [data-kind="draft"]')
        p.click('[data-tier="info"]')
        assert p.is_visible('.online-empty #toggleVariants')
        check_widths()
        p.click('#toggleVariants')
        assert counts() == (1, 1, 3), counts()
        assert '收起为每曲最多 2 位' in p.inner_text('#toggleVariants')
        for name in ['王菲', '张靓颖', '光良']:
            assert name in p.inner_text('#onlineList')
        check_widths()
        p.locator('#onlineList [data-kind="info"]').first.click()
        p.wait_for_selector('#importer[open]')
        p.click('#reselectOnline')
        p.wait_for_selector('#panel[open] #toggleVariants')
        assert counts() == (1, 1, 3) and p.get_attribute('#toggleVariants', 'aria-expanded') == 'true'
        p.click('#toggleVariants')
        assert counts() == (1, 1, 0)
        assert len(requests) == 4, requests
        mode = 'existing'
        supplement('已核对联网资料，当前结果已包含匹配版本。')
        assert counts() == (1, 1, 0)
        assert requests[4:] == [('musicbrainz.org', None)]

        for name in ['王菲', '张靓颖']:
            search(name + ' 约定')
            assert counts() == (0, 0, 1)
            p.click('[data-tier="info"]')
            assert name in p.inner_text('#onlineList [data-kind="info"]')
            assert not p.locator('#toggleVariants').count()

        search('Stay')
        assert counts() == (0, 1, 1), counts()
        p.click('[data-tier="rough"]')
        assert 'Kid Laroi and Justin Bieber' in p.inner_text('#onlineList [data-kind="midi"]')
        p.click('[data-tier="info"]')
        assert 'Zedd' in p.inner_text('#onlineList [data-kind="info"]')
        assert 'Post Malone' in p.inner_text('#toggleVariants')
        p.click('#toggleVariants')
        assert p.locator('[data-kind="info"]').filter(has_text='Post Malone').count() == 1
        search('Post Malone Stay')
        p.click('[data-tier="info"]')
        assert 'Post Malone' in p.inner_text('#onlineList [data-kind="info"]')

        search('遇见')
        p.click('[data-tier="rough"]')
        assert '未署名' in p.inner_text('#onlineList [data-kind="draft"]')

        # Prefix queries like 'Love' or '爱' must not lose built-in playable songs to unverified exact-word hits
        search('Love')
        assert counts()[0] >= 4, counts()
        search('爱')
        assert counts()[0] >= 10, counts()
        mode = 'fallback'
        search('Hello Lionel Richie')
        supplement('已补搜到歌曲资料')
        assert requests[-3:] == [('musicbrainz.org', None), ('lrclib.net', None), ('itunes.apple.com', 'us')]
        assert counts() == (0, 0, 1)
        assert 'Lionel Richie' in p.inner_text('#onlineList [data-kind="info"]')
        check_widths()

        # Keep synthetic user rows in this temporary page only.
        p.evaluate("""() => {
            Wind.recordings.clearCache();
            for (let i=0; i<3; i++) Wind.app.commit({
                name:'约定', author:'个人版本'+i, root:60, bpm:80, meter:'4/4', src:'1 2 3 4 |'
            });
        }""")
        mode = 'new'
        search('约定')
        assert counts() == (4, 1, 0), counts()
        assert p.locator('#onlineList [data-kind="local"]').filter(has_text='个人版本').count() == 3
        supplement('已补搜到 1 条歌曲资料')
        assert '可展开同名版本查看' in p.inner_text('#onlineState')
        assert counts() == (4, 1, 0)
        p.click('#toggleVariants')
        assert '可展开同名版本查看' not in p.inner_text('#onlineState')
        p.click('[data-tier="info"]')
        assert '点选可预填曲名歌手' in p.inner_text('#onlineState')
        assert counts() == (4, 1, 4)
        assert '新歌手' in p.inner_text('#onlineList')
        print('ag_search_ui OK: isolated routes, tiers, variants, 320/360/390/1366 px')


if __name__ == '__main__':
    main()
