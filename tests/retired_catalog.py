"""Verify retired built-in catalog compatibility, W.replacements, textScore.read and #restore."""
import json
from browser_lab import lab

STORAGE = 'wind12.studio.v2'


def seed_and_reload(page, payload):
    page.evaluate(
        """([key, val]) => {
          sessionStorage.setItem('__retired_seed__', JSON.stringify([key, val]));
        }""",
        [STORAGE, json.dumps(payload, ensure_ascii=False)],
    )
    page.add_init_script(
        """(() => {
          const raw = sessionStorage.getItem('__retired_seed__');
          if (!raw) return;
          sessionStorage.removeItem('__retired_seed__');
          const [key, val] = JSON.parse(raw);
          localStorage.setItem(key, val);
        })()"""
    )
    page.reload()
    page.wait_for_function('window.Wind?.ready')


def test_retired_storage_and_fallback():
    with lab() as page:
        live_timing = [96, 'score', [[0, 0], [4, 2.5]]]
        seed = {
            'last': 'hook-retired-01',
            'fav': ['hook-retired-01', 'sky'],
            'sessions': {
                'hook-retired-01': {'bpm': 88, 'tempoSet': True, 'a': 0, 'b': 3, 'pos': 1.5, 'shift': 2, 'when': 1700000000000},
                'hook-RzojwBbjmDe': {'bpm': 90, 'tempoSet': True, 'pos': 1.0, 'when': 1700000000000},
            },
            'history': {
                '2026-01-01': {'seconds': 120, 'songs': ['hook-retired-01', 'sky']},
            },
            'mine': [
                {
                    'id': 'u-old-import-1',
                    'name': '旧导入谱保留',
                    'author': '测试',
                    'root': 60,
                    'bpm': 96,
                    'meter': '4/4',
                    'src': '1 2 3 4 |',
                    'reference': 'hook-retired-01',
                    'timing': live_timing,
                }
            ],
            'prefs': {},
        }
        seed_and_reload(page, seed)

        state = page.evaluate(
            """key => {
              const raw = JSON.parse(localStorage.getItem(key));
              const fallbackId = Wind.library[0].id;
              return {
                currentId: Wind.app.song.id,
                fallbackId,
                inList: [...document.querySelectorAll('#songs .song')].some(el => el.dataset.song.startsWith('hook-retired')),
                raw,
              };
            }""",
            STORAGE,
        )
        assert state['currentId'] == state['fallbackId'], f'Expected fallback to {state["fallbackId"]}, got {state["currentId"]}'
        assert not state['inList'], 'Retired song appeared in song list'
        raw = state['raw']
        assert 'hook-retired-01' in raw['fav'], 'Retired fav was dropped'
        assert 'hook-retired-01' in raw['sessions'], 'Retired session was dropped'
        assert 'hook-retired-01' in raw['history']['2026-01-01']['songs'], 'Retired history was dropped'
        mine_song = next(s for s in raw['mine'] if s['id'] == 'u-old-import-1')
        assert mine_song['src'] == '1 2 3 4 |'
        assert mine_song['timing'] == live_timing
        assert not mine_song.get('reference'), f'Retired reference leaked: {mine_song}'

        # Visiting stats must not crash or render retired songs
        page.click('#statsTab')
        page.wait_for_selector('#stats:not([hidden])')
        assert not page.evaluate("() => !!document.querySelector('#stats [data-resume=\"hook-retired-01\"]')")


def test_replacements_text_and_restore():
    with lab() as page:
        res = page.evaluate(
            """() => {
              const target = Wind.library[1].id;
              // 1. Replacement pointing to a non-existent song must be ignored
              Wind.replacements = { 'hook-retired-01': 'song-nonexistent-999' };
              const ignored = Wind.upgradeCatalog({
                last: 'hook-retired-01',
                fav: ['hook-retired-01'],
                sessions: { 'hook-retired-01': { pos: 3, a: 1, b: 4, when: 100 } },
                history: { '2026-01-02': { seconds: 60, songs: ['hook-retired-01'] } },
              });

              // 2. Replacement pointing to a live song maps last/fav/history, never sessions or scoreReference
              Wind.replacements = { 'hook-retired-01': target };
              const applied = Wind.upgradeCatalog({
                last: 'hook-retired-01',
                fav: ['hook-retired-01', target],
                sessions: { 'hook-retired-01': { pos: 3, a: 1, b: 4, when: 100 } },
                history: { '2026-01-02': { seconds: 60, songs: ['hook-retired-01', target] } },
              });

              // 3. textScore.read on retired reference preserves src & timing, never links to replacement
              const txt = [
                '曲名　旧谱文本',
                '作者　测试',
                '1 = C4　4/4　♩ = 96',
                '曲库编号　hook-retired-01',
                '',
                '1 2 3 4 |',
                '',
                '演奏时间　[96,"score",[[0,0],[4,2.5]]]',
              ].join('\\n');
              const parsed = Wind.textScore.read(txt).tracks[0];
              return {
                target,
                ignored,
                applied,
                scoreRef: Wind.scoreReference('hook-retired-01') ?? null,
                parsed,
              };
            }"""
        )
        assert res['ignored']['last'] == 'hook-retired-01'
        assert res['ignored']['fav'] == ['hook-retired-01']
        assert res['ignored']['history']['2026-01-02']['songs'] == ['hook-retired-01']

        target = res['target']
        assert res['applied']['last'] == target
        assert res['applied']['fav'] == [target], f'Expected deduped fav, got {res["applied"]["fav"]}'
        assert res['applied']['history']['2026-01-02']['songs'] == [target]
        assert target not in res['applied']['sessions'], 'Old excerpt session coordinates must not be moved to new song'
        assert res['scoreRef'] is None, 'scoreReference must not map W.replacements'

        parsed = res['parsed']
        assert not parsed.get('reference'), f'Retired reference should not bind: {parsed}'
        assert parsed['text'] == '1 2 3 4 |'
        assert parsed['timing'] == [96, 'score', [[0, 0], [4, 2.5]]]
        assert '下架' in parsed['source'], parsed['source']

        # 4. UI favorite toggle after replacement migration: no stuck favorite / no duplicate
        seed_and_reload(
            page,
            {
                'last': 'sky',
                'fav': ['hook-retired-01'],
                'sessions': {},
                'history': {},
                'mine': [],
                'prefs': {},
            },
        )
        page.evaluate(
            """target => {
              Wind.replacements = { 'hook-retired-01': target };
              const raw = JSON.parse(localStorage.getItem('wind12.studio.v2'));
              Wind.upgradeCatalog(raw);
              sessionStorage.setItem('__retired_seed__', JSON.stringify(['wind12.studio.v2', JSON.stringify(raw)]));
            }""",
            target,
        )
        page.reload()
        page.wait_for_function('window.Wind?.ready')
        page.evaluate("target => Wind.app.selectSong(target, false)", target)
        assert page.evaluate("() => document.getElementById('fav').classList.contains('active')")
        page.click('#fav')
        assert not page.evaluate("() => document.getElementById('fav').classList.contains('active')")
        favs_after_unfav = page.evaluate("k => JSON.parse(localStorage.getItem(k)).fav", STORAGE)
        assert target not in favs_after_unfav and 'hook-retired-01' not in favs_after_unfav, favs_after_unfav
        page.click('#fav')
        favs_after_refav = page.evaluate("k => JSON.parse(localStorage.getItem(k)).fav", STORAGE)
        assert favs_after_refav.count(target) == 1, favs_after_refav

        # 5. Actual #restore preserves retired fav/sessions/history and imported mine timing
        backup_payload = {
            'format': 'wind12',
            'version': 2,
            'last': 'hook-retired-02',
            'fav': ['hook-retired-02'],
            'sessions': {'hook-retired-02': {'bpm': 72, 'tempoSet': True, 'pos': 2, 'when': 1700000000000}},
            'history': {'2026-01-03': {'seconds': 90, 'songs': ['hook-retired-02']}},
            'mine': [
                {
                    'id': 'u-backup-import-1',
                    'name': '备份旧谱',
                    'author': '测试',
                    'root': 60,
                    'bpm': 100,
                    'meter': '4/4',
                    'src': '5 5 6 5 |',
                    'reference': 'hook-retired-02',
                    'timing': [100, 'score', [[0, 0], [4, 2.4]]],
                }
            ],
        }
        page.click('#libraryTools')
        page.wait_for_selector('#restore', state='attached')
        page.set_input_files(
            '#restore',
            {
                'name': 'backup.json',
                'mimeType': 'application/json',
                'buffer': json.dumps(backup_payload, ensure_ascii=False).encode('utf8'),
            },
        )
        page.wait_for_function("() => document.getElementById('restoreState')?.textContent.includes('已恢复')")
        restored = page.evaluate("k => JSON.parse(localStorage.getItem(k))", STORAGE)
        assert 'hook-retired-02' in restored['fav']
        assert 'hook-retired-02' in restored['sessions']
        assert 'hook-retired-02' in restored['history']['2026-01-03']['songs']
        bm = next(s for s in restored['mine'] if s['name'] == '备份旧谱')
        assert bm['src'] == '5 5 6 5 |' and bm['timing'] == [100, 'score', [[0, 0], [4, 2.4]]]
        assert not bm.get('reference')


def main():
    test_retired_storage_and_fallback()
    test_replacements_text_and_restore()


if __name__ == '__main__':
    main()
