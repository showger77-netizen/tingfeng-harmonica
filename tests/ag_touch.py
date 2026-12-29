"""Isolated offline mobile touch test for #seek scrubbing and #mobileBack using CDP touch events."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab


def touch(cdp, kind, x=None, y=None):
    pts = [{"x": round(x, 1), "y": round(y, 1), "id": 1}] if kind in ("touchStart", "touchMove") else []
    cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": pts})


def run_touch_suite(width, height):
    with lab(width=width, height=height) as page:
        cdp = page.context.new_cdp_session(page)
        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})

        js, click, wait = page.evaluate, page.click, page.wait_for_function

        # Synthetic 24-bar basic exercise (no library song content)
        long_src = " ".join(["1 2 3 4 |"] * 24)
        js(
            "src => Wind.app.commit({ name: '触摸长基础练习', author: '测试', root: 60, meter: '4/4', bpm: 120, src })",
            long_src,
        )
        wait("Wind.app.song.user && Wind.app.notes.length === 96")

        # Install seek spy and initial scroll position to detect unwanted page scroll
        js(
            """() => {
              const p = Wind.app.player;
              const orig = p.seek.bind(p);
              window._seekCalls = [];
              p.seek = function(to, resume) {
                window._seekCalls.push({ to, resume });
                return orig(to, resume);
              };
              window.scrollTo(0, 140);
            }"""
        )

        box = js(
            """() => {
              const r = document.getElementById('seek').getBoundingClientRect();
              return { left: r.left, width: r.width, y: r.top + r.height / 2 };
            }"""
        )
        x_start = box["left"] + box["width"] * 0.15
        x_mid = box["left"] + box["width"] * 0.55
        x_end = box["left"] + box["width"] * 0.72
        y = box["y"]

        # 1. Paused state: touchStart -> touchMove -> touchEnd commits ONCE and stays paused
        scroll_before = js("window.scrollY")
        beat_before = js("Wind.app.player.beat")
        js("window._seekCalls.length = 0")

        touch(cdp, "touchStart", x_start, y)
        touch(cdp, "touchMove", x_mid, y)
        drag_state = js(
            """() => ({
              calls: window._seekCalls.length,
              hintHidden: document.getElementById('seekHint').hidden,
              hintText: document.getElementById('seekHint').textContent,
              dragging: document.getElementById('seekWrap').classList.contains('dragging'),
              beat: Wind.app.player.beat,
              scrollY: window.scrollY,
              held: document.getElementById('followMobile').classList.contains('held'),
            })"""
        )
        assert drag_state["calls"] == 0, drag_state
        assert drag_state["hintHidden"] is False and "小节" in drag_state["hintText"], drag_state
        assert drag_state["dragging"] is True, drag_state
        assert abs(drag_state["beat"] - beat_before) < 1e-6, drag_state
        assert abs(drag_state["scrollY"] - scroll_before) <= 1, drag_state
        assert drag_state["held"] is False, drag_state

        touch(cdp, "touchEnd")
        end_state = js(
            """() => ({
              calls: window._seekCalls.length,
              hintHidden: document.getElementById('seekHint').hidden,
              dragging: document.getElementById('seekWrap').classList.contains('dragging'),
              playing: Wind.app.player.playing,
              beat: Wind.app.player.beat,
            })"""
        )
        assert end_state["calls"] == 1, end_state
        assert end_state["hintHidden"] is True and end_state["dragging"] is False, end_state
        assert end_state["playing"] is False, end_state
        assert end_state["beat"] > 20, end_state

        # 2. touchCancel does NOT commit seek and restores preview
        beat_pre_cancel = end_state["beat"]
        js("window._seekCalls.length = 0")
        touch(cdp, "touchStart", x_mid, y)
        touch(cdp, "touchMove", x_end, y)
        assert js("!document.getElementById('seekHint').hidden && window._seekCalls.length === 0")
        touch(cdp, "touchCancel")
        cancel_state = js(
            """() => ({
              calls: window._seekCalls.length,
              hintHidden: document.getElementById('seekHint').hidden,
              dragging: document.getElementById('seekWrap').classList.contains('dragging'),
              beat: Wind.app.player.beat,
            })"""
        )
        assert cancel_state["calls"] == 0, cancel_state
        assert cancel_state["hintHidden"] is True and cancel_state["dragging"] is False, cancel_state
        assert abs(cancel_state["beat"] - beat_pre_cancel) < 1e-6, cancel_state

        # 3. Playing state: touchStart -> touchMove -> touchEnd commits ONCE and stays playing
        click("#play")
        wait("Wind.app.player.playing === true")
        js("window._seekCalls.length = 0")
        touch(cdp, "touchStart", x_end, y)
        touch(cdp, "touchMove", x_mid, y)
        assert js("window._seekCalls.length === 0 && !document.getElementById('seekHint').hidden")
        assert js("!document.getElementById('followMobile').classList.contains('held')")
        touch(cdp, "touchEnd")
        play_end = js(
            """() => ({
              calls: window._seekCalls.length,
              playing: Wind.app.player.playing,
              beat: Wind.app.player.beat,
              hintHidden: document.getElementById('seekHint').hidden,
            })"""
        )
        assert play_end["calls"] == 1 and play_end["playing"] is True and play_end["hintHidden"] is True, play_end
        assert 30 < play_end["beat"] < 70, play_end

        # 4. #mobileBack returns to beat 0 and stops playback
        assert js("getComputedStyle(document.getElementById('mobileBack')).display !== 'none'")
        click("#mobileBack")
        back_state = js("() => ({ playing: Wind.app.player.playing, beat: Wind.app.player.beat })")
        assert back_state["playing"] is False and abs(back_state["beat"]) < 1e-6, back_state


if __name__ == "__main__":
    run_touch_suite(390, 844)
    run_touch_suite(320, 568)
    print("PASS ag_touch")
