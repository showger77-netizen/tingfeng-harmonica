"""Verify clean local/mine library search without unverified draft pollution, manual extended-search entry & 360px layout."""
from browser_lab import lab


def main():
    with lab(1366, 850) as p:
        p.set_default_timeout(10000)

        # 0. Catalog sanity: flexible size (~260+), no retired hook- excerpts
        cat_info = p.evaluate(
            """() => ({
              total: Wind.library.length,
              hooks: Wind.library.filter(s => s.id.startsWith('hook-')).length,
              qilixiang: Wind.library.find(s => s.id === 'song-qilixiang')?.author || '',
            })"""
        )
        assert cat_info['total'] >= 200, cat_info
        assert cat_info['hooks'] == 0, f'Unexpected hook- items: {cat_info}'
        assert cat_info['qilixiang'] == '周杰伦', cat_info

        # 1. Artist search ('陈奕迅'): multiple built-in hits, keeps focus, zero unverified cards pushed, understated manual entry
        p.click('#query')
        p.fill('#query', '陈奕迅')
        eason_info = p.evaluate(
            """() => ({
              focused: document.activeElement?.id === 'query',
              ids: [...document.querySelectorAll('#songs .song')].map(el => el.dataset.song),
              pushedCards: document.querySelectorAll('#songs .finder-item, #finderSuggest').length,
              moreEntry: !!document.getElementById('finderMore'),
              bottomOnline: !!document.getElementById('online'),
            })"""
        )
        assert eason_info['focused'], 'Search input lost focus'
        assert len(eason_info['ids']) >= 2, eason_info
        assert eason_info['pushedCards'] == 0, 'Main library must not push unverified draft/info cards'
        assert eason_info['moreEntry'] and eason_info['bottomOnline'], eason_info

        # 2. Title + artist / pinyin search ('周杰伦 qilixiang'): exact song-qilixiang first
        p.fill('#query', '周杰伦 qilixiang')
        top_hit = p.evaluate("() => document.querySelector('#songs .song')?.dataset.song || ''")
        assert top_hit == 'song-qilixiang', f'Expected song-qilixiang first, got {top_hit}'

        # 3. Zero local hits ('Heal the World'): clean empty state, no proactive unverified cards, manual entry opens extended dialog
        p.fill('#query', 'Heal the World')
        empty_info = p.evaluate(
            """() => ({
              focused: document.activeElement?.id === 'query',
              songs: document.querySelectorAll('#songs .song').length,
              total: document.getElementById('total').textContent,
              lookOnline: !!document.getElementById('lookOnline'),
              emptyImport: !!document.getElementById('emptyImport'),
              pushedCards: document.querySelectorAll('#songs .finder-item, #finderSuggest').length,
            })"""
        )
        assert empty_info['focused']
        assert empty_info['songs'] == 0 and empty_info['total'] == '0', empty_info
        assert empty_info['lookOnline'] and empty_info['emptyImport'], empty_info
        assert empty_info['pushedCards'] == 0, empty_info

        p.click('#lookOnline')
        p.wait_for_selector('#panel[open]')
        assert p.input_value('#remote') == 'Heal the World'
        p.wait_for_selector('#onlineList #showRough')
        assert p.locator('#onlineList [data-kind="midi"]').count() == 0, 'Unverified MIDI must not mix in before user expands'
        p.click('#panel [data-close]')

        # 4. User '我的' song: searchable in main shelf, has delete button in '我的', isolated filters stay clean
        p.evaluate(
            r"""() => {
              Wind.app.commit({
                name: 'Heal the World',
                author: 'Michael Jackson',
                root: 60,
                bpm: 80,
                meter: '4/4',
                src: '1 2 3 4 | 5 6 7 1\' |',
              });
            }"""
        )
        # Wind.app.commit switches filter to 'mine'
        assert p.locator('#songs .song-delete').count() == 1
        p.fill('#query', '陈奕迅')
        assert p.locator('#songs .song').count() == 0
        assert p.locator('#finderMore').count() == 0, 'Isolated mine filter must not show extended search link'

        # Global search finds user's saved song alongside built-in catalog
        p.click('#filters [data-filter="all"]')
        p.fill('#query', 'Heal the World')
        mine_hit = p.evaluate(
            """() => [...document.querySelectorAll('#songs .song')].map(el => el.innerText)"""
        )
        assert len(mine_hit) == 1 and 'Heal the World' in mine_hit[0] and 'Michael Jackson' in mine_hit[0], mine_hit

        # 5. Switching songs from search results during playback continues playing
        p.click('#play')
        p.wait_for_function('() => Wind.app.player.playing')
        p.fill('#query', '陈奕迅')
        target_id = p.evaluate("() => document.querySelector('#songs .song')?.dataset.song")
        p.locator('#songs .song').first.click()
        assert p.evaluate('() => Wind.app.player.playing && Wind.app.song.id') == target_id
        p.click('#play')

        # 6. 360px mobile layout: no horizontal overflow
        p.set_viewport_size({'width': 360, 'height': 740})
        p.click('#openShelf')
        p.wait_for_selector('#shelf.opened')
        for q in ('陈奕迅', 'NonexistentXYZSong'):
            p.fill('#query', q)
            overflow = p.evaluate(
                """() => ['#shelf', '#songs'].filter(sel => {
                  const el = document.querySelector(sel);
                  return el && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 2;
                })"""
            )
            assert not overflow, f'360px overflow for {q}: {overflow}'


if __name__ == '__main__':
    main()
