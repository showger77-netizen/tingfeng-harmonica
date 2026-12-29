"""Verify 1x main-score duration display in song rows against player.plan.clock.total."""
import re
from browser_lab import lab

TARGETS = ('sky', 'free', 'pop-330')
CLOCK_RE = re.compile(r'^\d+:\d{2}$')


def row_info(page, song_id):
    return page.evaluate(
        """id => {
          const row = document.querySelector(`#songs .song[data-song="${CSS.escape(id)}"]`);
          if (!row) return null;
          const tag = row.querySelector('.song-tag');
          const sub = tag?.querySelector('span');
          const titleEl = row.querySelector('.song-info b');
          const box = document.getElementById('songs').getBoundingClientRect();
          const rr = row.getBoundingClientRect();
          const tr = titleEl.getBoundingClientRect();
          const tagText = tag ? [...tag.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('') : '';
          return {
            tagText,
            subText: sub ? sub.textContent.trim() : '',
            hasExcerptClass: tag?.classList.contains('excerpt') || false,
            titleAttr: row.getAttribute('title') || '',
            tagVisible: tag ? tag.offsetWidth > 0 && tag.offsetHeight > 0 : false,
            titleWidth: tr.width,
            rowOverflow: rr.right > box.right + 1.5,
          };
        }""",
        song_id,
    )


def select_and_total(page, song_id):
    return page.evaluate(
        """id => {
          Wind.app.selectSong(id, false);
          const total = Wind.app.player.plan.clock.total;
          return {
            total,
            clock: Wind.toClock(Math.round(total)),
            bpm: Wind.app.player.opts.bpm,
            base: Wind.timing.base(Wind.app.song),
          };
        }""",
        song_id,
    )


def check_desktop():
    with lab(1366, 850) as page:
        # Ensure no hook- excerpt tags remain in the UI or catalog
        has_excerpt = page.evaluate(
            "() => Wind.library.some(s => s.id.startsWith('hook-')) || !!document.querySelector('#songs .song-tag.excerpt')"
        )
        assert not has_excerpt, 'Found unexpected hook- song or .excerpt tag'

        # Check sky, free (Free Loop), pop-330
        for sid in TARGETS:
            page.fill('#query', '')
            if sid == 'pop-330':
                page.click('#filters [data-filter="all"]')
                page.fill('#query', '小幸运')
            elif sid == 'free':
                page.click('#filters [data-filter="featured"]')
                info = row_info(page, sid)
                if not info:
                    page.click('#filters [data-filter="all"]')
                    page.fill('#query', 'Free Loop')
            else:
                page.click('#filters [data-filter="featured"]')

            info = row_info(page, sid)
            assert info, f'Missing song row for {sid}'
            assert not info['hasExcerptClass'], f'{sid} still has .excerpt class'
            assert '选段' not in info['tagText'] and '原唱全长' not in info['titleAttr'], info
            assert CLOCK_RE.match(info['tagText']), f'{sid} invalid clock tag: {info}'
            assert f"1× 主谱 {info['tagText']}" in info['titleAttr'], f'{sid} title missing 1x duration: {info["titleAttr"]}'
            assert info['subText'], f'{sid} missing difficulty/category sub-label on desktop'

            actual = select_and_total(page, sid)
            assert actual['bpm'] == actual['base'], f'{sid} not at 1x base bpm: {actual}'
            assert info['tagText'] == actual['clock'], f'{sid} row {info["tagText"]} != clock {actual["clock"]} ({actual["total"]}s)'

        # Check an exercise item keeps exercise label without duration
        ex_id = page.evaluate(
            "() => Wind.library.find(s => s.category === '练习')?.id || null"
        )
        if ex_id:
            page.click('#filters [data-filter="all"]')
            ex_name = page.evaluate("id => Wind.library.find(s => s.id === id).name", ex_id)
            page.fill('#query', ex_name)
            ex_info = row_info(page, ex_id)
            assert ex_info and ex_info['tagText'] == '练习', f'Exercise {ex_id} unexpected tag: {ex_info}'

        # Check user-created / imported song duration matches 1x player.plan.clock.total
        user_id = page.evaluate(
            r"""() => {
              Wind.app.commit({
                name: '自建时长测试',
                author: '测试',
                root: 60,
                bpm: 120,
                meter: '4/4',
                src: '1 2 3 4 | 5 6 7 1\' |'
              });
              return Wind.app.song.id;
            }"""
        )
        u_info = row_info(page, user_id)
        assert u_info and CLOCK_RE.match(u_info['tagText']), f'User song missing duration: {u_info}'
        u_actual = select_and_total(page, user_id)
        assert u_info['tagText'] == u_actual['clock'], f'User song {u_info["tagText"]} != {u_actual["clock"]}'


def check_mobile():
    with lab(360, 740) as page:
        page.click('#openShelf')
        page.wait_for_selector('#shelf.opened')
        overflow = page.evaluate(
            "() => document.getElementById('shelf').scrollWidth > document.getElementById('shelf').clientWidth + 1"
        )
        assert not overflow, 'Shelf horizontal overflow at 360px'

        for sid in TARGETS:
            page.fill('#query', '')
            if sid == 'pop-330':
                page.click('#filters [data-filter="all"]')
                page.fill('#query', '小幸运')
            else:
                page.click('#filters [data-filter="featured"]')
                if not row_info(page, sid):
                    page.click('#filters [data-filter="all"]')
                    page.fill('#query', 'Free Loop' if sid == 'free' else sid)

            info = row_info(page, sid)
            assert info, f'Mobile missing row for {sid}'
            assert info['tagVisible'] and CLOCK_RE.match(info['tagText']), f'Mobile duration hidden/invalid for {sid}: {info}'
            assert info['titleWidth'] >= 72, f'Mobile song title squeezed for {sid}: {info}'
            assert not info['rowOverflow'], f'Mobile row overflow for {sid}: {info}'


def main():
    check_desktop()
    check_mobile()


if __name__ == '__main__':
    main()
