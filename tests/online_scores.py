"""End-to-end offline/mocked-route Playwright tests for tiered extended search, unverified preview/trial & MIDI reload."""
import json
import math
import struct
import wave
from browser_lab import OUT, lab


def make_wav_bytes(seconds=32.0, freq=440.0, rate=22050):
    path = OUT / 'online-test-tone.wav'
    n = int(seconds * rate)
    samples = [int(10000 * math.sin(2 * math.pi * freq * i / rate)) for i in range(n)]
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(struct.pack(f'<{n}h', *samples))
    return path


def main():
    wav_path = make_wav_bytes()
    with lab(1366, 850) as p:
        p.set_default_timeout(12000)
        # Allow Playwright routes to serve mocked MusicBrainz / GitHub responses while blocking all real network
        p.context.set_offline(False)

        mb_mode = {'fail': False}
        gh_mode = {'mode': 'fail'}

        def handle_route(route):
            url = route.request.url
            if url.startswith('file://'):
                route.continue_()
                return
            if url.startswith('https://musicbrainz.org/ws/2/recording'):
                if mb_mode['fail']:
                    route.fulfill(status=503, content_type='application/json', body='{"error":"busy"}')
                    return
                payload = {
                    'recordings': [
                        {
                            'id': f'11111111-1111-1111-1111-{str(i).zfill(12)}',
                            'score': 100 - i,
                            'title': f'Mock Remote Song {i}',
                            'length': 210000 + i * 1000,
                            'artist-credit': [{'name': 'Mock Singer'}],
                            'releases': [{'title': 'Mock Album', 'status': 'Official'}],
                        }
                        for i in range(1, 13)
                    ]
                }
                route.fulfill(status=200, content_type='application/json', body=json.dumps(payload))
                return
            if url.startswith('https://raw.githubusercontent.com/'):
                if gh_mode['mode'] == 'fail':
                    route.abort('failed')
                    return
                if gh_mode['mode'] == 'hang':
                    gh_mode['pending'] = route
                    return
            route.abort('blockedbyclient')

        p.route('**/*', handle_route)

        # 1. Initial open is never a blank page; searching '陈奕迅' shows ONLY verified playable songs by default
        p.click('#online')
        p.wait_for_selector('#panel[open]')
        assert p.locator('#onlineList [data-kind="local"]').count() >= 5, 'Empty query should show featured playable songs'

        p.fill('#remote', '陈奕迅')
        p.wait_for_function("() => Number(document.getElementById('countReady')?.textContent) >= 2")
        tier_state = p.evaluate(
            """() => ({
              tier: document.querySelector('#onlineTiers [aria-selected="true"]')?.dataset.tier,
              kinds: [...new Set([...document.querySelectorAll('#onlineList [data-kind]')].map(el => el.dataset.kind))],
              readyCount: Number(document.getElementById('countReady').textContent),
            })"""
        )
        assert tier_state['tier'] == 'ready'
        assert tier_state['kinds'] == ['local'], f'Unverified rows mixed into default ready view: {tier_state}'
        assert tier_state['readyCount'] >= 2

        # 2. Zero verified hits ('Heal the World'): actionable empty state -> user explicitly switches to unverified ('rough')
        p.fill('#remote', 'Heal the World')
        p.wait_for_selector('#onlineList #showRough')
        assert p.inner_text('#countReady') == '0'
        assert p.locator('#onlineList [data-kind="midi"]').count() == 0

        p.click('#showRough')
        p.wait_for_selector('#onlineList [data-kind="midi"]')
        midi_row = p.locator('#onlineList [data-kind="midi"]').first
        row_text = midi_row.inner_text()
        assert 'Michael Jackson' in row_text and '仅供参考' in row_text and '全谱' not in row_text, row_text

        # 3. Preview before confirming + source reload fail/cancel safety + temporary trial without polluting main library
        midi_row.click()
        p.wait_for_selector('#importer[open]')
        orig_src = p.input_value('#src')
        assert len(orig_src.strip()) > 20, 'Offline MIDI preview should populate #src immediately'
        assert p.is_visible('#reselectOnline') and '返回搜索结果' in p.inner_text('#reselectOnline')
        assert p.is_visible('#reloadMidi') and '从源站重读' in p.inner_text('#reloadMidi')
        assert p.is_visible('#tryDraft') and '仅本次试练' in p.inner_text('#tryDraft')
        assert p.evaluate('() => Wind.app.mine.length') == 0

        # Reload failure preserves offline preview
        gh_mode['mode'] = 'fail'
        p.click('#reloadMidi')
        p.wait_for_function("() => document.getElementById('importStatus').textContent.includes('保留当前离线预览')")
        assert p.input_value('#src') == orig_src
        assert p.locator('#draftScore .cell').count() > 0

        # Reload cancel while pending preserves preview
        gh_mode['mode'] = 'hang'
        p.click('#reloadMidi')
        p.wait_for_function("() => document.getElementById('reloadMidi').textContent === '取消重读'")
        p.click('#reloadMidi')
        p.wait_for_function("() => document.getElementById('importStatus').textContent.includes('已取消')")
        assert p.input_value('#src') == orig_src
        if 'pending' in gh_mode:
            gh_mode.pop('pending').abort('aborted')

        # Temporary trial ('仅本次试练') loads into reader WITHOUT polluting Wind.app.mine or localStorage
        p.click('#tryDraft')
        p.wait_for_function("() => !document.getElementById('importer').open")
        trial_info = p.evaluate(
            """() => ({
              temp: !!Wind.app.song.temp,
              user: !!Wind.app.song.user,
              name: Wind.app.song.name,
              mineLen: Wind.app.mine.length,
            })"""
        )
        assert trial_info['temp'] and not trial_info['user'] and trial_info['mineLen'] == 0, trial_info
        assert trial_info['name'].lower() == 'heal the world'

        # Confirming save via #edit -> #save stores in '我的' as '自存参考谱' (not claiming '全谱') and deduplicates in extended search
        p.click('#edit')
        p.wait_for_selector('#importer[open]')
        assert '存入「我的」' in p.inner_text('#save')
        p.click('#save')
        p.wait_for_function("() => !document.getElementById('importer').open")
        saved_info = p.evaluate(
            """() => ({
              user: Wind.app.song.user,
              temp: !!Wind.app.song.temp,
              edition: Wind.app.song.edition,
              author: Wind.app.song.author,
              mineLen: Wind.app.mine.length,
            })"""
        )
        assert saved_info == {
            'user': True,
            'temp': False,
            'edition': '自存参考谱',
            'author': 'Michael Jackson',
            'mineLen': 1,
        }, saved_info

        p.click('#online')
        p.wait_for_selector('#panel[open]')
        p.fill('#remote', 'Heal the World')
        p.wait_for_function("() => document.getElementById('countReady')?.textContent === '1'")
        assert '我的曲谱' in p.locator('#onlineList [data-kind="local"]').first.inner_text()
        assert p.inner_text('#countRough') == '0', 'Saved song+artist should be deduplicated out of unverified rough tier'

        # 4. MusicBrainz failure retains existing results; success populates '歌曲资料' tier with pagination & prefill
        p.fill('#remote', 'Michael Jackson')
        p.wait_for_function("() => document.getElementById('countRough')?.textContent !== ''")
        p.click('#onlineTiers [data-tier="rough"]')
        p.wait_for_selector('#onlineList button[data-draft]')
        local_before = p.locator('#onlineList button[data-draft]').count()

        mb_mode['fail'] = True
        p.click('#moreArtists')
        p.wait_for_function(
            "() => document.getElementById('onlineState').textContent.includes('503') || document.getElementById('onlineState').textContent.includes('不可用')"
        )
        assert p.locator('#onlineList button[data-draft]').count() == local_before, 'MB failure must keep existing results'

        mb_mode['fail'] = False
        p.fill('#remote', 'Mock Remote Song')
        p.wait_for_selector('#onlineList .online-empty')
        p.click('#moreArtists')
        p.wait_for_selector('#onlineList [data-kind="info"]')
        first_info = p.locator('#onlineList [data-kind="info"]').first.inner_text()
        assert '导入录音' in first_info and '仅歌曲资料' in first_info, first_info

        # Pagination on '歌曲资料' tier (12 mocked items -> 2 pages)
        p.click('#onlineList [data-draft-page="1"]')
        p.wait_for_function("() => document.querySelector('#onlineList .pager small')?.textContent.startsWith('2 /')")
        p.click('#onlineList [data-draft-page="-1"]')
        p.wait_for_function("() => document.querySelector('#onlineList .pager small')?.textContent.startsWith('1 /')")

        # Clicking info row prefills title & artist; manual edit before uploading audio survives receive()
        p.locator('#onlineList [data-kind="info"]').first.click()
        p.wait_for_selector('#importer[open]')
        assert 'Mock Remote Song' in p.input_value('#name')
        assert p.input_value('#author') == 'Mock Singer'

        p.fill('#author', '手工歌手名')
        p.set_input_files('#audioFile', str(wav_path))
        p.wait_for_selector('#audioTools:not([hidden])')
        assert float(p.input_value('#to')) == 32
        assert p.input_value('#author') == '手工歌手名'
        assert 'Mock Remote Song' in p.input_value('#name')

        # '返回搜索结果' restores query, active tier ('info'), and results
        p.click('#reselectOnline')
        p.wait_for_selector('#panel[open]')
        assert p.input_value('#remote') == 'Mock Remote Song'
        assert p.locator('#onlineTiers [data-tier="info"][aria-selected="true"]').count() == 1
        assert p.locator('#onlineList [data-kind="info"]').count() > 0
        p.click('#panel [data-close]')

        # 5. 360px mobile layout check without horizontal overflow
        p.set_viewport_size({'width': 360, 'height': 740})
        if not p.is_visible('#online'):
            p.click('#openShelf')
            p.wait_for_selector('#shelf.opened')
        p.click('#online')
        p.wait_for_selector('#panel[open]')
        p.fill('#remote', '陈奕迅')
        p.wait_for_function("() => Number(document.getElementById('countReady')?.textContent) >= 2")
        overflow = p.evaluate(
            """() => ['#panel', '#panelBody', '#onlineOptions', '#onlineList'].filter(sel => {
              const el = document.querySelector(sel);
              return el && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 2;
            })"""
        )
        assert not overflow, f'360px overflow: {overflow}'


if __name__ == '__main__':
    main()
