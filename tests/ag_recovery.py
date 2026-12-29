"""Isolated offline test for local storage corruption protection, .recovery preservation,
reload download, quota-full write lock, and clean UI on normal data."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser_lab import lab

STORAGE_KEY = "wind12.studio.v2"
RECOVERY_KEY = STORAGE_KEY + ".recovery"


with lab(1280, 860) as page:
    js, click, wait = page.evaluate, page.click, page.wait_for_function
    # Install each fixture after the previous document's pagehide save.
    page.add_init_script("""
      if (sessionStorage.seed) {
        localStorage.setItem('wind12.studio.v2',sessionStorage.seed);
        delete sessionStorage.seed;
      }
    """)
    def seed(text):
        js("v => sessionStorage.seed=v", text)

    # 1. Normal user: backup panel must NOT show any extra recovery controls
    click("#libraryTools")
    assert js("document.querySelectorAll('[data-recovery]').length") == 0
    page.keyboard.press("Escape")

    # 2. Truncated JSON in main key -> saved verbatim to .recovery, toast shown,
    #    still able to practice temporarily, and after normal reload recovery download still works
    truncated = '{"mine":[{"name":"截断练习","src":"1 2 3 4'
    seed(truncated)
    page.reload()
    wait("window.Wind?.ready")
    assert js("k => localStorage.getItem(k)", RECOVERY_KEY) == truncated
    assert "恢复副本" in page.inner_text("#toast")

    # Practice still works
    click("#next")
    assert js("Wind.app.player.current") >= 1

    # Reload normally (main key is now clean) -> recovery button still available & downloads exact raw text
    page.reload()
    wait("window.Wind?.ready")
    click("#libraryTools")
    assert js("document.querySelectorAll('[data-recovery]').length") == 1
    with page.expect_download() as dl:
        click('[data-recovery]')
    assert dl.value.path().read_text(encoding="utf8") == truncated
    page.keyboard.press("Escape")

    # 3. Partial bad song + non-identical existing .recovery -> must NOT overwrite existing .recovery;
    #    saves new copy under .recovery.<ts>, valid songs still load
    valid_ex = {"id": "u-good-00001", "name": "正常基础练习", "author": "甲", "src": "1 2 3 4 |", "root": 60, "meter": "4/4", "bpm": 90}
    bad_ex = {"id": "u-bad-00002", "name": "坏谱", "src": "invalid $$$", "root": 60, "meter": "4/4", "bpm": 90}
    partial_raw = json.dumps({"format": "wind12", "version": 2, "mine": [valid_ex, bad_ex], "fav": [], "sessions": {}, "history": {}})
    seed(partial_raw)
    page.reload()
    wait("window.Wind?.ready")

    assert js("Wind.app.mine.length") == 1 and js("Wind.app.mine[0].name") == "正常基础练习"
    assert js("k => localStorage.getItem(k)", RECOVERY_KEY) == truncated
    rec_keys = js(
        """prefix => {
          const out = [];
          for (let i = 0; i < localStorage.length; i++) {
            const k = localStorage.key(i);
            if (k === prefix || k.startsWith(prefix + '.')) out.push(k);
          }
          return out.sort();
        }""",
        RECOVERY_KEY,
    )
    assert len(rec_keys) == 2
    alt_key = [k for k in rec_keys if k != RECOVERY_KEY][0]
    assert js("k => localStorage.getItem(k)", alt_key) == partial_raw

    # 4. Space full when saving recovery copy -> writeLocked = true, main key is NEVER overwritten
    js("() => { for (const k of Object.keys(localStorage)) localStorage.removeItem(k); }")
    corrupt_2 = '{"mine":[{"name":"空间满保护'
    seed(corrupt_2)
    page.add_init_script(
        """{
          const orig = Storage.prototype.setItem;
          Storage.prototype.setItem = function(k, v) {
            if (String(k).startsWith('wind12.studio.v2.recovery')) throw new Error('QuotaExceeded');
            return orig.call(this, k, v);
          };
        }"""
    )
    page.reload()
    wait("window.Wind?.ready")
    assert "禁止覆盖原数据" in page.inner_text("#toast")
    assert js("k => localStorage.getItem(k)", STORAGE_KEY) == corrupt_2

    # Triggering practice actions (next, pagehide, persist) must NOT overwrite corrupt_2
    click("#next")
    js("window.dispatchEvent(new Event('pagehide'))")
    assert js("k => localStorage.getItem(k)", STORAGE_KEY) == corrupt_2

    # Restore via backup panel is also blocked while writeLocked
    click("#libraryTools")
    assert "锁定" in page.inner_text("#restoreState")
    with page.expect_download() as dl:
        click('[data-recovery]')
    assert dl.value.path().read_text(encoding="utf8") == corrupt_2
    page.set_input_files("#restore", {"name":"empty.json","mimeType":"application/json",
        "buffer":b'{"version":2,"format":"wind12","mine":[]}'})
    wait("document.getElementById('restoreState').textContent.includes('恢复失败')")
    assert js("k => localStorage.getItem(k)", STORAGE_KEY) == corrupt_2
    page.keyboard.press("Escape")

    page.add_init_script("""{
      const read=Storage.prototype.getItem;
      Storage.prototype.getItem=function(k){
        if(k==='wind12.studio.v2') throw Error('unavailable');
        return read.call(this,k);
      };
      window.originalRead=k=>read.call(localStorage,k);
    }""")
    page.reload()
    wait("window.Wind?.ready")
    assert '无法读取本机存储' in page.inner_text('#toast')
    click('#next')
    assert js("originalRead('wind12.studio.v2')") == corrupt_2

    print("PASS ag_recovery")
