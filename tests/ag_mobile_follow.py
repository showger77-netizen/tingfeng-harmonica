"""Mobile follow-score, shelf browsing, song switching, and viewport checks."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab


def rect_of(page, selector):
    return page.evaluate(
        """sel => {
          const el = document.querySelector(sel);
          if (!el) return null;
          const cs = getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden') return null;
          const r = el.getBoundingClientRect();
          return {
            left: r.left, top: r.top, right: r.right, bottom: r.bottom,
            width: r.width, height: r.height,
            vw: window.innerWidth, vh: window.innerHeight
          };
        }""",
        selector,
    )


def assert_in_viewport(page, selector, label=None):
    r = rect_of(page, selector)
    name = label or selector
    assert r is not None, f"{name} should be visible"
    assert r["width"] > 0 and r["height"] > 0, f"{name} has empty box: {r}"
    assert r["left"] >= -1 and r["right"] <= r["vw"] + 1, f"{name} overflows horizontally: {r}"
    assert r["top"] >= -1 and r["bottom"] <= r["vh"] + 1, f"{name} overflows vertically: {r}"
    return r


def follow_state(page):
    return page.evaluate(
        """() => {
          const b = document.getElementById('followMobile');
          return {
            text: b.textContent.trim(),
            active: b.classList.contains('active'),
            held: b.classList.contains('held'),
            pressed: b.getAttribute('aria-pressed'),
            playing: window.Wind.app.player.playing,
            current: window.Wind.app.player.current,
            songId: window.Wind.app.song.id,
            scrollY: window.scrollY
          };
        }"""
    )


def test_mobile_follow_browse_and_switch():
    with lab(width=390, height=844) as page:
        scrollable = page.evaluate("document.documentElement.scrollHeight > window.innerHeight + 100")
        assert scrollable, "Expected default song to be vertically scrollable on 390x844"

        # 1. Start playback and verify active follow state
        page.click("#play")
        page.wait_for_function("window.Wind.app.player.playing === true")
        st = follow_state(page)
        assert st["active"] and not st["held"] and st["pressed"] == "true", f"Expected active follow: {st}"
        assert "跟谱中" in st["text"], st

        # 2. Manual scroll during playback -> holds auto-scroll and does not jump back
        # A wheel over the player still scrolls the page. Measure the new
        # position only when Chromium has applied the wheel event.
        before = st["scrollY"]
        page.mouse.wheel(0, 420)
        page.wait_for_function("y=>scrollY > y+100 && document.getElementById('followMobile').classList.contains('held')",arg=before,timeout=3500)
        scrolled_y = page.evaluate("window.scrollY")
        assert scrolled_y > 100, f"Expected page to scroll down, got scrollY={scrolled_y}"

        start_idx = page.evaluate("window.Wind.app.player.current")
        page.wait_for_function(
            "prev => window.Wind.app.player.current !== prev",
            arg=start_idx,
            timeout=5000,
        )
        after_y = page.evaluate("window.scrollY")
        assert abs(after_y - scrolled_y) <= 2, f"Scroll jumped back during playback: {scrolled_y} -> {after_y}"
        st = follow_state(page)
        assert st["held"] and not st["active"] and "回到当前音" in st["text"], st

        # 3. Open shelf drawer, search & browse without jumping back
        page.click("#openShelf")
        page.wait_for_function("document.getElementById('shelf').classList.contains('opened')")
        assert page.evaluate("document.getElementById('shade').hidden") is False

        page.fill("#query", "小星星")
        page.wait_for_function("document.querySelectorAll('#songs .song').length > 0")
        page.mouse.move(150, 400)
        page.mouse.wheel(0, 120)
        page.wait_for_timeout(450)
        assert abs(page.evaluate("window.scrollY") - scrolled_y) <= 2, "Browsing shelf caused page scroll jump"
        assert page.evaluate("document.getElementById('shelf').classList.contains('opened')")

        # 4. Close drawer without picking a song -> remains held, then tap followMobile to resume
        page.click("#closeShelf")
        page.wait_for_function("!document.getElementById('shelf').classList.contains('opened')")
        assert page.evaluate("document.getElementById('shade').hidden") is True
        st = follow_state(page)
        assert st["held"] and "回到当前音" in st["text"], f"Expected held state after closing drawer: {st}"

        page.click("#followMobile")
        page.wait_for_function("document.getElementById('followMobile').classList.contains('active')")
        st = follow_state(page)
        assert st["active"] and not st["held"] and "跟谱中" in st["text"], st

        # 5. Open shelf again, clear query, switch to a different song while playing
        page.click("#openShelf")
        page.wait_for_function("document.getElementById('shelf').classList.contains('opened')")
        page.fill("#query", "")
        page.wait_for_function("document.querySelectorAll('#songs .song').length >= 2")

        prev_id = page.evaluate("window.Wind.app.song.id")
        target_id = page.evaluate(
            """prev => {
              const items = [...document.querySelectorAll('#songs .song')];
              const other = items.find(el => el.dataset.song !== prev);
              return other ? other.dataset.song : null;
            }""",
            prev_id,
        )
        assert target_id and target_id != prev_id, "Expected another song in shelf"
        page.click(f'#songs .song[data-song="{target_id}"]')
        page.wait_for_function(
            "tid => window.Wind.app.song.id === tid && !document.getElementById('shelf').classList.contains('opened')",
            arg=target_id,
        )
        st = follow_state(page)
        assert st["playing"] is True, "Playback should continue after switching song"
        assert st["active"] and not st["held"] and "跟谱中" in st["text"], f"Follow should reset on song switch: {st}"

        # 6. Hold scroll again, open shelf, tap the SAME current song -> closes drawer & resumes follow
        page.mouse.move(180, 370)
        page.mouse.wheel(0, 260)
        page.wait_for_function("document.getElementById('followMobile').classList.contains('held')")
        page.click("#openShelf")
        page.wait_for_function("document.getElementById('shelf').classList.contains('opened')")
        page.click(f'#songs .song[data-song="{target_id}"]')
        page.wait_for_function("!document.getElementById('shelf').classList.contains('opened')")
        st = follow_state(page)
        assert st["songId"] == target_id and st["playing"] is True
        assert st["active"] and not st["held"] and "跟谱中" in st["text"], f"Same song tap should resume follow: {st}"

        page.click("#play")


def test_narrow_320_visibility():
    with lab(width=320, height=568) as page:
        overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        assert not overflow, "320px viewport has horizontal overflow"

        # Step once so current hole is lit
        page.click("#next")
        assert page.evaluate("document.querySelectorAll('#holes .lit').length === 1")

        # Current hole & 12-hole strip visibility
        for sel in ("#currentNote", "#liveMark", "#cue", "#pitch", "#holes", "#holes .lit"):
            assert_in_viewport(page, sel)

        # Primary browse, follow, and transport controls visibility
        for sel in ("#openShelf", "#followMobile", "#play", "#prev", "#next", "#tempo", "#volume", "#metro", "#loop"):
            assert_in_viewport(page, sel)

        r_open = rect_of(page, "#openShelf")
        r_follow = rect_of(page, "#followMobile")
        assert r_open["right"] <= r_follow["left"] + 1, f"Browse and follow buttons overlap: {r_open} vs {r_follow}"

        # Shelf drawer usability at 320px
        page.click("#openShelf")
        page.wait_for_function("document.getElementById('shelf').classList.contains('opened')")
        for sel in ("#closeShelf", "#query", "#songs .song"):
            assert_in_viewport(page, sel)
        page.click("#closeShelf")


def test_landscape_844x390_visibility():
    with lab(width=844, height=390) as page:
        overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        assert not overflow, "844x390 viewport has horizontal overflow"

        page.click("#next")
        # Current hole cue & controls visibility
        for sel in ("#currentNote", "#liveMark", "#cue", "#pitch", "#holes .lit", "#openShelf", "#followMobile", "#play", "#prev", "#next", "#back", "#tempo", "#volume", "#metro", "#loop"):
            assert_in_viewport(page, sel)

        # Play and verify follow keeps active note system visible between sticky tools and fixed player
        page.click("#play")
        page.wait_for_function("window.Wind.app.player.playing === true")
        assert follow_state(page)["active"]
        sys_box = page.evaluate(
            """() => {
              const i = window.Wind.app.player.current;
              const g = document.querySelector(`[data-i="${i}"]`);
              const svg = g?.closest('svg.system');
              if (!svg) return null;
              const r = svg.getBoundingClientRect();
              const tools = document.querySelector('.tools').getBoundingClientRect();
              const player = document.getElementById('player').getBoundingClientRect();
              return { top: r.top, bottom: r.bottom, toolsBottom: tools.bottom, playerTop: player.top };
            }"""
        )
        assert sys_box is not None, "Current note system SVG not found"
        assert sys_box["bottom"] <= sys_box["playerTop"] and sys_box["top"] >= sys_box["toolsBottom"]-1, (
            f"Current system not visible between tools and player on 844x390: {sys_box}"
        )
        page.click("#play")

        # Shelf drawer usability at 844x390
        page.click("#openShelf")
        page.wait_for_function("document.getElementById('shelf').classList.contains('opened')")
        for sel in ("#closeShelf", "#query", "#songs .song"):
            assert_in_viewport(page, sel)
        page.click("#closeShelf")


if __name__ == "__main__":
    test_mobile_follow_browse_and_switch()
    test_narrow_320_visibility()
    test_landscape_844x390_visibility()
    print("PASS ag_mobile_follow")
