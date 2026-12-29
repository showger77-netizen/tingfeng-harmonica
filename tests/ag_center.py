"""Isolated offline acceptance test for lyric-style vertical-centered score following."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab


def wait_scroll_stable(page, min_wait_ms=450, timeout_ms=2500):
    page.wait_for_timeout(min_wait_ms)
    page.wait_for_function(
        """() => {
          const y = window.scrollY;
          if (window.__lastY === y && performance.now() - window.__lastYT >= 120) return true;
          if (window.__lastY !== y) { window.__lastY = y; window.__lastYT = performance.now(); }
          return false;
        }""",
        timeout=timeout_ms,
    )


def measure_center(page):
    return page.evaluate(
        """() => {
          const idx = Wind.app.player.current;
          const cell = document.querySelector(`#score [data-i="${idx}"]`);
          const svg = cell?.closest('svg.system');
          if (!svg) return null;
          const r = svg.getBoundingClientRect();
          const tools = document.querySelector('.tools').getBoundingClientRect();
          const browse = document.querySelector('.browse-row');
          const br = browse && getComputedStyle(browse).display !== 'none' ? browse.getBoundingClientRect() : null;
          const player = document.getElementById('player').getBoundingClientRect();
          // Keep the same center even on row one, before the toolbar sticks.
          const pinned = getComputedStyle(document.querySelector('.tools')).position === 'sticky';
          const visTop = (br?.height || 0) + (pinned ? tools.height : 0);
          const visBot = player.top;
          const midY = (visTop + visBot) / 2;
          const sysCenter = (r.top + r.bottom) / 2;
          return {
            idx,
            sysCenter: +sysCenter.toFixed(1),
            midY: +midY.toFixed(1),
            diff: +Math.abs(sysCenter - midY).toFixed(1),
            sysHeight: +r.height.toFixed(1),
            visTop: +visTop.toFixed(1),
            visBot: +visBot.toFixed(1),
            scrollY: +window.scrollY.toFixed(1),
          };
        }"""
    )


def system_note_indices(page):
    return page.evaluate(
        """() => {
          const systems = [...document.querySelectorAll('#score svg.system')];
          return systems.map(svg => {
            const first = svg.querySelector('[data-i]');
            return first ? +first.dataset.i : null;
          }).filter(v => v !== null);
        }"""
    )


def run_viewport(width, height, follow_sel):
    with lab(width=width, height=height) as page:
        js, click, wait = page.evaluate, page.click, page.wait_for_function

        # Use default song ('sky'), ensure >= 4 systems for first/middle/last checks
        sys_starts = system_note_indices(page)
        assert len(sys_starts) >= 4, f"Expected >=4 systems on {width}x{height}, got {len(sys_starts)}"
        first_i = sys_starts[0]
        mid_i = sys_starts[len(sys_starts) // 2]
        last_i = sys_starts[-1]

        # Start playback
        click("#play")
        wait("Wind.app.player.playing === true")
        wait(f"document.querySelector('{follow_sel}').classList.contains('active')")

        # 1. Check first, middle, and last system centering during playback
        for tag, target_i in [("first", first_i), ("middle", mid_i), ("last", last_i)]:
            js("i => Wind.app.player.go(i, true)", target_i)
            wait_scroll_stable(page, min_wait_ms=450)
            m = measure_center(page)
            assert m is not None, (width, tag)
            tol = 2
            print(width, height, tag, m["diff"], flush=True)
            assert m["diff"] <= tol, f"{width}x{height} {tag} not centered (diff={m['diff']} > {tol}): {m}"

        # 2. Jump back to middle, manually scroll away -> must stay held (not pulled back)
        js("i => Wind.app.player.go(i, true)", mid_i)
        wait_scroll_stable(page, min_wait_ms=450)
        before = js("window.scrollY")
        page.mouse.wheel(0, -340)
        wait(f"document.querySelector('{follow_sel}').classList.contains('held')")
        wait("y => scrollY < y - 100", arg=before)
        held_y = js("window.scrollY")
        page.wait_for_timeout(500)
        after_y = js("window.scrollY")
        assert abs(after_y - held_y) <= 2, f"{width}x{height} pulled back during manual scroll: {held_y} -> {after_y}"
        assert js(f"document.querySelector('{follow_sel}').textContent.includes('回到当前音')")

        # 3. Click '回到当前音' -> re-centers current system
        click(follow_sel)
        wait(f"document.querySelector('{follow_sel}').classList.contains('active')")
        wait_scroll_stable(page, min_wait_ms=450)
        resumed = measure_center(page)
        tol = 2
        assert resumed["diff"] <= tol, f"{width}x{height} resume not centered (diff={resumed['diff']} > {tol}): {resumed}"

        click("#play")


if __name__ == "__main__":
    run_viewport(1366, 850, "#followScore")
    run_viewport(390, 844, "#followMobile")
    print("PASS ag_center", flush=True)
