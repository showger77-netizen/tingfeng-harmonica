"""Browser UI regression tests for default featured shelf, full-library search & 360px playback."""
from browser_lab import lab,OUT


def check_no_overflow(p, selectors):
    bad = p.evaluate(
        """sels => sels.filter(s => {
          const el = document.querySelector(s);
          return el && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 2;
        })""",
        selectors,
    )
    assert not bad, f"Horizontal overflow at {p.viewport_size}: {bad}"


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(10000)

        # 1. Default [data-filter="featured"] ("精选") active on first load
        feat_btn = p.locator('#filters [data-filter="featured"]')
        assert feat_btn.count() == 1 and "精选" in feat_btn.inner_text()
        assert "active" in (feat_btn.get_attribute("class") or "")

        feat = js(
            """() => {
              const items = [...document.querySelectorAll('#songs .song')];
              const ids = items.map(b => b.dataset.song);
              const langs = new Set(ids.map(id => Wind.library.find(s => s.id === id)?.lang));
              return {
                total: Number(document.getElementById('total').textContent),
                ids,
                uniqueCount: new Set(ids).size,
                langs: [...langs],
              };
            }"""
        )
        assert feat["total"] == 36, feat
        assert len(feat["ids"]) == feat["total"] == feat["uniqueCount"], feat
        assert feat["ids"][0] == "sky", feat["ids"][0]
        assert {"华语", "英语", "日语"}.issubset(set(feat["langs"])), feat["langs"]
        check_no_overflow(p, ["body", "#shelf", ".shelf-head", "#filters", "#player"])
        assert not p.locator("#songs .pager").count()
        assert p.locator('#fullFilters').is_hidden()
        assert p.locator('#featuredLang').is_visible()
        p.screenshot(path=OUT/'featured-desktop.png')
        # Main-score durations are shown for full pieces without .excerpt.
        for sid in ('sky', 'pop-330', 'song-love-story'):
            btn = p.locator(f'#songs [data-song="{sid}"]')
            tag = btn.locator('.song-tag.duration')
            assert tag.count() == 1
            dur_text = js("el => [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('')", tag.element_handle())
            assert ':' in dur_text and f'1× 主谱 {dur_text}' in (btn.get_attribute('title') or '')
        for lang, total in [('华语',18),('英语',10),('日语',8)]:
            select=p.locator(f'#featuredLang [data-lang="{lang}"]')
            select.click()
            assert select.get_attribute('aria-pressed')=='true'
            assert int(p.inner_text('#total'))==total
            assert js("""lang => [...document.querySelectorAll('#songs .song')].every(b=>
                       Wind.library.find(s=>s.id===b.dataset.song)?.lang===lang)""",lang)
        p.fill('#query','周杰伦')
        assert p.locator('#featuredLang').is_hidden() and p.locator('#fullFilters').is_visible()
        assert js("document.querySelector('#songs .song')?.innerText.includes('周杰伦')")
        p.fill('#query','')
        assert p.locator('#featuredLang [data-lang="日语"]').get_attribute('aria-pressed')=='true'
        assert int(p.inner_text('#total'))==8
        click('#featuredLang [data-lang=""]')
        assert int(p.inner_text('#total'))==36
        for phrase,artist in [('Perfect','Ed Sheeran'),('Lemon','米津玄师')]:
            p.fill('#query',phrase)
            row=p.locator('#songs .song').first
            assert row.locator('.song-info b').inner_text()==phrase
            assert artist in row.inner_text(), row.inner_text()
        p.fill('#query','')

        # 2. Searching Chinese artist or a non-featured song searches full library; clearing returns to featured
        non_feat = js(
            """featIds => {
              const set = new Set(featIds);
              const s = Wind.library.find(x => !set.has(x.id) && x.name.length >= 2 && !x.user);
              return s ? { id: s.id, name: s.name } : null;
            }""",
            feat["ids"],
        )
        assert non_feat, "Expected a non-featured song in Wind.library"

        p.fill("#query", "周杰伦")
        wait("document.querySelectorAll('#songs .song').length > 0")
        assert js("() => [...document.querySelectorAll('#songs .song')].some(b => Wind.library.find(s => s.id === b.dataset.song)?.author.includes('周杰伦'))")

        p.fill("#query", non_feat["name"])
        wait("id => !!document.querySelector(`#songs .song[data-song=\"${id}\"]`)", arg=non_feat["id"])

        p.fill("#query", "")
        wait("n => Number(document.getElementById('total').textContent) === n", arg=feat["total"])
        assert "active" in (feat_btn.get_attribute("class") or "")
        assert js("() => document.querySelector('#songs .song')?.dataset.song") == "sky"

        # 3. Switching to [data-filter="all"] restores full library
        click('[data-filter="all"]')
        wait("Number(document.getElementById('total').textContent) === Wind.library.length && Wind.library.length >= 200")
        assert js("() => Number(document.getElementById('total').textContent) === Wind.library.length")

        # 4. fav / recent / mine and singers / discover remain independent
        for f in ("fav", "recent", "mine"):
            click(f'[data-filter="{f}"]')
            assert "active" in (p.locator(f'[data-filter="{f}"]').get_attribute("class") or "")
            assert js("() => document.querySelectorAll('#songs .song').length <= Number(document.getElementById('total').textContent)")

        click("#singers")
        wait("panel.open && document.querySelectorAll('#whoList [data-artist]').length > 0")
        p.locator("#whoList [data-artist]").first.click()
        wait("!panel.open && !collectionBar.hidden")
        click("#quitCollection")
        wait("collectionBar.hidden")

        click("#discover")
        wait("panel.open && document.querySelectorAll('[data-collection]').length > 0")
        p.locator("[data-collection]").first.click()
        wait("!panel.open && !collectionBar.hidden")
        click("#quitCollection")
        wait("collectionBar.hidden")

        click('[data-filter="featured"]')
        wait("n => Number(document.getElementById('total').textContent) === n", arg=feat["total"])

        p.set_viewport_size({"width": 320, "height": 720})
        click('#openShelf')
        click('#featuredLang [data-lang="英语"]')
        check_no_overflow(p, ["body", "#shelf", ".shelf-head", "#filters", "#featuredLang", "#songs"])
        assert p.locator('#songs .song-tag.duration').first.is_visible()
        p.screenshot(path=OUT/'featured-phone.png')
        click('#featuredLang [data-lang=""]')
        click('#closeShelf')
        # 5. 360px mobile: play, open shelf, search, switch song while playing, return cleanly, no overflow
        p.set_viewport_size({"width": 360, "height": 800})
        wait("document.getElementById('openShelf').offsetWidth > 0")

        prev_id = js("() => Wind.app.song.id")
        click("#play")
        wait("Wind.app.player.playing")

        click("#openShelf")
        wait("document.getElementById('shelf').classList.contains('opened')")
        check_no_overflow(p, ["body", "#shelf", ".shelf-head", "#filters", "#songs"])

        p.fill("#query", non_feat["name"])
        target = p.locator(f'#songs .song[data-song="{non_feat["id"]}"]')
        target.wait_for(state="visible")
        target.click()

        wait("prev => !document.getElementById('shelf').classList.contains('opened') && Wind.app.song.id !== prev && Wind.app.player.playing", arg=prev_id)
        check_no_overflow(p, ["body", "#sheet", ".tools", "#player", ".deck"])

        click("#play")
        wait("!Wind.app.player.playing")

        print("featured_ui OK", flush=True)


if __name__ == "__main__":
    main()
