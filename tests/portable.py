"""End-to-end offline acceptance test for the portable single-file HTML bundle."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PACK_HTML = ROOT / "听风口琴-单文件版.html"


@contextmanager
def portable_page(width=1366, height=850):
    assert PACK_HTML.is_file(), f"Missing portable bundle: {PACK_HTML}"
    with tempfile.TemporaryDirectory(prefix="wind12_portable_") as tmp:
        dest_dir = Path(tmp) / "离线 测试 目录"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / "听风口琴 单文件版.html"
        shutil.copy2(PACK_HTML, dest_file)

        with sync_playwright() as api:
            exe = next(
                (
                    x
                    for x in [
                        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                        api.chromium.executable_path,
                    ]
                    if Path(x).is_file()
                ),
                None,
            )
            browser = api.chromium.launch(headless=True, executable_path=exe)
            page = browser.new_page(viewport={"width": width, "height": height}, accept_downloads=True)
            page_errors = []
            console_errors = []
            external_requests = []
            failed_requests = []

            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on(
                "request",
                lambda r: external_requests.append(r.url)
                if r.url != dest_file.as_uri() and not r.url.startswith(("data:", "blob:"))
                else None,
            )
            page.on("requestfailed", lambda r: failed_requests.append(f"{r.url} ({r.failure})"))

            page.context.set_offline(True)
            page.goto(dest_file.as_uri())
            page.wait_for_function("window.Wind?.ready", timeout=15000)
            try:
                yield page
                assert not page_errors, f"Page errors: {page_errors}"
                assert not console_errors, f"Console errors: {console_errors}"
                assert not external_requests, f"External requests detected: {external_requests}"
                assert not failed_requests, f"Failed requests: {failed_requests}"
            finally:
                browser.close()


def search_and_open(page, query, expect_title, expect_author_part):
    page.fill("#query", query)
    page.wait_for_function(
        "t => document.querySelector('#songs .song .song-info b')?.textContent === t",
        arg=expect_title,
        timeout=5000,
    )
    page.locator("#songs .song").first.click()
    page.wait_for_function(
        "t => document.getElementById('title')?.textContent === t",
        arg=expect_title,
        timeout=5000,
    )
    assert expect_author_part in page.inner_text("#subtitle"), page.inner_text("#subtitle")


def main():
    assert (ROOT / "assets/recordings.js").is_file(), "Missing assets/recordings.js"
    assert (ROOT / "assets/cached-tracks.js").is_file(), "Missing assets/cached-tracks.js"
    with portable_page() as p:
        p.set_default_timeout(10000)
        assert p.evaluate("() => Wind.instruments.status().ok"), "Bundled instrument samples incomplete"
        assets_ok = p.evaluate(
            """() => {
              const idx = Wind.recordingIndex;
              const cached = Wind.cachedTracks;
              if (!idx?.hits?.length || !idx?.tracks?.length || !cached) return 'missing globals';
              const trackMids = new Set(idx.tracks.map(t => t[2]));
              const cachedKeys = Object.keys(cached);
              if (!cachedKeys.length) return 'empty cachedTracks';
              const orphan = cachedKeys.filter(k => !trackMids.has(k));
              return orphan.length ? 'orphan keys: ' + orphan.slice(0, 5).join(',') : 'ok';
            }"""
        )
        assert assets_ok == "ok", f"Bundled recording/cached-tracks consistency failed: {assets_ok}"

        # 1. Search queries via UI
        for q, title, author in [
            ("周董青花瓷", "青花瓷", "周杰伦"),
            ("TaylorSwift爱情故事", "Love Story", "Taylor Swift"),
            ("ちゃた だんご大家族", "だんご大家族", "茶太"),
            ("米津玄师Lemon", "Lemon", "米津玄师"),
        ]:
            search_and_open(p, q, title, author)

        # Clear search filter to restore full song list
        p.fill("#query", "")
        p.wait_for_function("document.querySelectorAll('#songs .song').length > 10", timeout=5000)

        # 2. Switch song while playing
        first_id = p.evaluate("() => Wind.app.song.id")
        p.click("#play")
        p.wait_for_function("Wind.app.player.playing", timeout=5000)
        p.locator('#songs .song[data-song="sky"]').click()
        p.wait_for_function(
            "prev => Wind.app.song.id !== prev && Wind.app.player.playing",
            arg=first_id,
            timeout=5000,
        )
        p.click("#play")
        p.wait_for_function("!Wind.app.player.playing", timeout=5000)

        # 3. Open artist browser
        p.click("#singers")
        p.wait_for_function(
            "panel.open && !!document.getElementById('who') && document.querySelectorAll('#whoList [data-artist]').length > 0",
            timeout=5000,
        )
        p.keyboard.press("Escape")
        p.wait_for_function("!panel.open", timeout=5000)

        # 4. Open BPM & calibration panel
        p.click("#tempo")
        p.wait_for_function(
            "panel.open && !!document.getElementById('tempoRange') && !!document.getElementById('tNum')?.textContent",
            timeout=5000,
        )
        assert "跟练速度" in p.inner_text("#panelTitle")
        assert "BPM" in p.inner_text("#tNum")
        assert p.locator('.tempo-source a').get_attribute('href').startswith("https://")
        p.click('#tuneClock summary')
        assert p.locator('#fitFile').count()==1 and p.locator('#fitFileName').is_visible()
        p.keyboard.press("Escape")
        p.wait_for_function("!panel.open", timeout=5000)

        # 5. Favorite current song
        active_id = p.evaluate("() => Wind.app.song.id")
        if p.get_attribute("#fav", "aria-pressed") != "true":
            p.click("#fav")
        p.wait_for_function("document.getElementById('fav')?.getAttribute('aria-pressed') === 'true'", timeout=5000)

        # 6. Export & download PNG
        p.click("#output")
        p.wait_for_function("panel.open && !!document.getElementById('saveImage')", timeout=5000)
        with p.expect_download(timeout=60000) as dl:
            p.click("#saveImage")
        png_bytes = dl.value.path().read_bytes()
        assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n") and len(png_bytes) > 1000
        assert b"Wind12" in png_bytes, "Downloaded PNG missing Wind12 metadata chunk"
        p.keyboard.press("Escape")
        p.wait_for_function("!panel.open", timeout=5000)

        # 7. Reload and verify persisted song & favorite
        p.reload()
        p.wait_for_function("window.Wind?.ready", timeout=15000)
        assert p.evaluate("() => Wind.app.song.id") == active_id
        assert p.get_attribute("#fav", "aria-pressed") == "true"
        p.click('[data-filter="fav"]')
        p.wait_for_function(
            "id => !!document.querySelector(`#songs .song[data-song=\"${id}\"]`)",
            arg=active_id,
            timeout=5000,
        )

        print("portable OK", flush=True)


if __name__ == "__main__":
    main()
