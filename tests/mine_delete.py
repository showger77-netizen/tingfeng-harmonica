"""Verify deleting user-created/imported songs from '我的' on desktop and 360px mobile."""
import json
from browser_lab import lab

STORAGE = 'wind12.studio.v2'


def seed_user_songs(page):
    page.evaluate(
        r"""() => {
          Wind.app.commit({ name: '同名测试', author: '作者甲', root: 60, bpm: 100, meter: '4/4', src: '1 2 3 4 | 5 6 7 1\' |' });
          Wind.app.commit({ name: '同名测试', author: '作者乙', root: 60, bpm: 110, meter: '4/4', src: '5 5 6 5 | 1\' 7 0 0 |' });
          Wind.app.commit({ name: '第三首自建', author: '作者丙', root: 60, bpm: 120, meter: '4/4', src: '1 3 5 1\' |' });
        }"""
    )


def test_desktop_delete_flows():
    with lab(1366, 850) as page:
        # Built-in songs must never have a delete button
        assert not page.evaluate("() => !!document.querySelector('#songs .song-delete')")

        seed_user_songs(page)
        page.click('#filters [data-filter="mine"]')

        # Verify non-nested button, aria-label, duration preserved
        dom_ok = page.evaluate(
            """() => {
              const rows = [...document.querySelectorAll('#songs .song-row')];
              if (rows.length !== 3) return false;
              return rows.every(r => {
                const songBtn = r.querySelector('.song');
                const delBtn = r.querySelector('.song-delete');
                const tag = songBtn?.querySelector('.song-tag.duration');
                return songBtn && delBtn && !songBtn.contains(delBtn) &&
                  delBtn.tagName === 'BUTTON' &&
                  (delBtn.getAttribute('aria-label') || '').includes('删除') &&
                  tag && /^\\d+:\\d{2}$/.test([...tag.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(''));
              });
            }"""
        )
        assert dom_ok, 'Invalid .song-row / .song-delete DOM structure'

        # Record IDs, favorite all 3, and seed practice history
        ids = page.evaluate(
            """key => {
              const raw = JSON.parse(localStorage.getItem(key));
              const ids = raw.mine.map(s => s.id);
              for (const id of ids) {
                Wind.app.selectSong(id, false);
                if (!document.getElementById('fav').classList.contains('active')) {
                  document.getElementById('fav').click();
                }
              }
              raw.history = { '2026-12-20': { seconds: 185, songs: [ids[0]] } };
              const cur = JSON.parse(localStorage.getItem(key));
              cur.history = raw.history;
              sessionStorage.setItem("delete-history", JSON.stringify(cur));
              return ids;
            }""",
            STORAGE,
        )
        id_third, id_b, id_a = ids[0], ids[1], ids[2]

        page.add_init_script("""{
          const data=sessionStorage.getItem('delete-history');
          if(data){localStorage.setItem('wind12.studio.v2',data);sessionStorage.removeItem('delete-history')}
        }""")
        page.reload()
        page.wait_for_function('window.Wind?.ready')
        page.click('#filters [data-filter="mine"]')
        # Current song is id_a (作者甲). Cancel delete on id_b (作者乙)
        page.click(f'#songs .song-delete[data-delete="{id_b}"]')
        page.wait_for_selector('#panel[open]')
        panel_text = page.text_content('#panelBody')
        assert '同名测试' in panel_text and '作者乙' in panel_text, panel_text
        page.click('#panelBody [data-close]')
        assert page.evaluate("() => document.querySelectorAll('#songs .song-row').length") == 3

        # Start playing id_a, then delete non-playing id_b (same name, different author)
        page.evaluate("id => { Wind.app.selectSong(id, false); Wind.app.player.play(); }", id_a)
        assert page.evaluate("() => Wind.app.player.playing")
        page.click(f'#songs .song-delete[data-delete="{id_b}"]')
        page.wait_for_selector('#confirmDelete')
        page.click('#confirmDelete')

        after_non_cur = page.evaluate(
            """([key, idA, idB]) => ({
              playing: Wind.app.player.playing,
              currentId: Wind.app.song.id,
              filter: document.querySelector('#filters .active')?.dataset.filter,
              raw: JSON.parse(localStorage.getItem(key)),
            })""",
            [STORAGE, id_a, id_b],
        )
        assert after_non_cur['playing'], 'Deleting non-playing song stopped playback'
        assert after_non_cur['currentId'] == id_a, 'Deleting non-playing song switched song'
        assert after_non_cur['filter'] == 'mine', 'Filter jumped away from mine'
        mine_ids = [s['id'] for s in after_non_cur['raw']['mine']]
        assert id_a in mine_ids and id_third in mine_ids and id_b not in mine_ids, mine_ids
        assert id_b not in after_non_cur['raw']['fav'] and id_a in after_non_cur['raw']['fav']
        assert id_b not in after_non_cur['raw']['sessions']

        # Storage failure test: must not delete or report success
        page.evaluate(
            """() => {
              window.__origSetItem = Storage.prototype.setItem;
              Storage.prototype.setItem = function() { throw new Error('QuotaExceededError'); };
            }"""
        )
        page.click(f'#songs .song-delete[data-delete="{id_third}"]')
        page.wait_for_selector('#confirmDelete')
        page.click('#confirmDelete')
        fail_state = page.evaluate(
            """([key, idThird]) => {
              Storage.prototype.setItem = window.__origSetItem;
              const toastText = document.getElementById('deleteError').innerText;
              const raw = JSON.parse(localStorage.getItem(key));
              return {
                toastText,
                stillInMine: raw.mine.some(s => s.id === idThird),
                panelOpen: document.getElementById('panel').open,
              };
            }""",
            [STORAGE, id_third],
        )
        assert fail_state['stillInMine'], 'Song was deleted despite localStorage failure'
        assert '无法写入' in fail_state['toastText'], fail_state['toastText']
        page.click('#panelBody [data-close]')

        # Delete currently playing song (id_a): must pause safely, move to next song, keep history
        page.click(f'#songs .song-delete[data-delete="{id_a}"]')
        page.wait_for_selector('#confirmDelete')
        page.click('#confirmDelete')

        after_cur = page.evaluate(
            """([key, idA, idThird]) => ({
              playing: Wind.app.player.playing,
              currentId: Wind.app.song.id,
              filter: document.querySelector('#filters .active')?.dataset.filter,
              raw: JSON.parse(localStorage.getItem(key)),
            })""",
            [STORAGE, id_a, id_third],
        )
        assert not after_cur['playing'], 'Deleting current song did not stop playback'
        assert after_cur['currentId'] == id_third, f'Expected switch to {id_third}, got {after_cur["currentId"]}'
        assert after_cur['filter'] == 'mine'
        assert not any(s['id'] == id_a for s in after_cur['raw']['mine'])
        assert after_cur['raw']['history']['2026-12-20']['seconds'] == 185

        # Reload preserves deletion
        page.reload()
        page.wait_for_function('window.Wind?.ready')
        reloaded_ids = page.evaluate("k => JSON.parse(localStorage.getItem(k)).mine.map(s => s.id)", STORAGE)
        assert reloaded_ids == [id_third], reloaded_ids


def test_mobile_360_layout():
    with lab(360, 740) as page:
        seed_user_songs(page)
        page.click('#openShelf')
        page.wait_for_selector('#shelf.opened')
        page.click('#filters [data-filter="mine"]')

        metrics = page.evaluate(
            """() => {
              const shelf = document.getElementById('shelf');
              const box = document.getElementById('songs').getBoundingClientRect();
              const rows = [...document.querySelectorAll('#songs .song-row')];
              return {
                shelfOverflow: shelf.scrollWidth > shelf.clientWidth + 1,
                rows: rows.map(r => {
                  const del = r.querySelector('.song-delete');
                  const title = r.querySelector('.song-info b');
                  const dr = del.getBoundingClientRect();
                  const tr = title.getBoundingClientRect();
                  return {
                    delW: dr.width,
                    delH: dr.height,
                    titleW: tr.width,
                    overflow: dr.right > box.right + 1.5,
                  };
                }),
              };
            }"""
        )
        assert not metrics['shelfOverflow'], f'Shelf overflow at 360px: {metrics}'
        assert len(metrics['rows']) == 3
        for r in metrics['rows']:
            assert r['delW'] >= 36 and r['delH'] >= 36, f'Delete button too small on touch: {r}'
            assert r['titleW'] >= 64, f'Title squeezed on 360px: {r}'
            assert not r['overflow'], f'Row overflow at 360px: {r}'


def main():
    test_desktop_delete_flows()
    test_mobile_360_layout()


if __name__ == '__main__':
    main()
