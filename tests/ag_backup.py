"""Isolated offline test for backup/restore: same-name versions, idempotency,
latest position export, corrupted retry with same filename, write error rollback,
and closing dialog during slow restore."""
import json
from browser_lab import lab

STORAGE_KEY = "wind12.studio.v2"


def upload_json(page, name, text):
    page.set_input_files(
        "#restore",
        {"name": name, "mimeType": "application/json", "buffer": text.encode("utf8")},
    )


with lab(1280, 860) as page:
    js, click, wait = page.evaluate, page.click, page.wait_for_function
    page.set_default_timeout(7500)

    # 1. Create 6 synthetic basic exercises sharing the same name, src, and root,
    #    differing in author, meter, bpm, repeat, timing, and edition.
    base_src = "1 2 3 4 | 5 6 5 - | 4 3 2 1 |"
    variants = [
        {"name": "同题基础练习", "author": "甲", "src": base_src, "root": 60, "meter": "4/4", "bpm": 90},
        {"name": "同题基础练习", "author": "乙", "src": base_src, "root": 60, "meter": "4/4", "bpm": 90},
        {"name": "同题基础练习", "author": "甲", "src": base_src, "root": 60, "meter": "2/2", "bpm": 90},
        {"name": "同题基础练习", "author": "甲", "src": base_src, "root": 60, "meter": "4/4", "bpm": 120},
        {"name": "同题基础练习", "author": "甲", "src": base_src, "root": 60, "meter": "4/4", "bpm": 90, "repeat": [1, 2]},
        {
            "name": "同题基础练习",
            "author": "甲",
            "src": base_src,
            "root": 60,
            "meter": "4/4",
            "bpm": 90,
            "timing": [90, "source", [[0, 0], [4, 2.5], [12, 8.0]]],
        },
    ]
    for v in variants:
        js("v => Wind.app.commit(v)", v)
    assert js("Wind.app.mine.length") == 6

    # Advance position on the current exercise without pausing to test backup() calling remember()
    js("Wind.app.player.seek(2.25,false)")
    expected_pos = js("Wind.app.player.beat")
    assert expected_pos > 0
    current_id = js("Wind.app.song.id")

    click("#libraryTools")
    with page.expect_download() as dl:
        click("#backup")
    backup_bytes = dl.value.path().read_bytes()
    backup_text = backup_bytes.decode("utf8")
    backup_data = json.loads(backup_text)
    assert len(backup_data["mine"]) == 6
    assert abs(backup_data["sessions"][current_id]["pos"] - expected_pos) < 1e-6
    page.keyboard.press("Escape")

    # 2. Reset local storage to empty and restore -> all 6 variants must be preserved
    page.add_init_script("""if (!sessionStorage.didReset) {
        localStorage.removeItem('wind12.studio.v2');
        sessionStorage.didReset='yes';
    }""")
    page.reload()
    wait("window.Wind?.ready")
    assert js("Wind.app.mine.length") == 0

    click("#libraryTools")
    upload_json(page, "backup.json", backup_text)
    wait("document.getElementById('restoreState').textContent.includes('新增 6 首')")
    assert js("Wind.app.mine.length") == 6
    assert abs(js("id => JSON.parse(localStorage.getItem('wind12.studio.v2')).sessions[id].pos", current_id) - expected_pos) < 1e-6

    # 3. Idempotent re-restore + preserve existing local progress
    page.keyboard.press("Escape")
    js("id=>{ Wind.app.selectSong(id); Wind.app.player.seek(7.5,false); }", current_id)
    page.reload()
    wait("window.Wind?.ready")
    assert abs(js("Wind.app.player.beat") - 7.5) < 1e-6

    click("#libraryTools")
    upload_json(page, "backup.json", backup_text)
    wait("document.getElementById('restoreState').textContent.includes('新增 0 首')")
    assert js("Wind.app.mine.length") == 6
    assert abs(js("Wind.app.player.beat") - 7.5) < 1e-6
    page.keyboard.press("Escape")

    # 4. Corrupted backup fails cleanly, and retrying with the SAME filename succeeds
    extra_song = {
        **variants[0],
        "id": "u-retry-00001",
        "name": "重试练习",
        "author": "丙",
    }
    valid_extra = json.dumps({
        "format": "wind12",
        "version": 2,
        "mine": [extra_song],
        "fav": [extra_song["id"]],
        "sessions": {},
        "history": {},
    })

    click("#libraryTools")
    upload_json(page, "same.json", "{broken json")
    wait("document.getElementById('restoreState').textContent.includes('恢复失败')")
    assert js("Wind.app.mine.length") == 6

    upload_json(page, "same.json", valid_extra)
    wait("document.getElementById('restoreState').textContent.includes('新增 1 首')")
    assert js("Wind.app.mine.length") == 7
    page.keyboard.press("Escape")

    # 5. Write exception (QuotaExceeded) must leave zero partial merge in memory or storage
    js(
        """() => {
          window._origSetItem = Storage.prototype.setItem;
          Storage.prototype.setItem = function() { throw new Error('QuotaExceeded'); };
        }"""
    )
    extra_song_2 = {**variants[0], "id": "u-quota-00002", "name": "写入异常练习", "author": "丁"}
    valid_extra_2 = json.dumps({
        "format": "wind12",
        "version": 2,
        "mine": [extra_song_2],
        "fav": [extra_song_2["id"]],
        "sessions": {extra_song_2["id"]: {"pos": 2, "bpm": 90, "when": 1700000000000}},
        "history": {"2026-12-28": {"seconds": 30, "songs": [extra_song_2["id"]]}},
    })
    click("#libraryTools")
    upload_json(page, "quota.json", valid_extra_2)
    wait("document.getElementById('restoreState').textContent.includes('恢复失败')")
    assert js("Wind.app.mine.length") == 7
    assert js("id => !JSON.parse(localStorage.getItem('wind12.studio.v2')).fav.includes(id)", extra_song_2["id"])
    js("() => { Storage.prototype.setItem = window._origSetItem; delete window._origSetItem; }")
    page.keyboard.press("Escape")

    # 6. Closing panel while File.text() is in flight cancels restore with zero side effects
    js(
        """() => {
          window._origFileText = File.prototype.text;
          File.prototype.text = function() {
            const self = this;
            return new Promise(resolve => setTimeout(() => resolve(window._origFileText.call(self)), 250));
          };
        }"""
    )
    extra_song_3 = {**variants[0], "id": "u-slow-00003", "name": "慢读取消练习", "author": "戊"}
    valid_extra_3 = json.dumps({
        "format": "wind12",
        "version": 2,
        "mine": [extra_song_3],
        "fav": [extra_song_3["id"]],
        "sessions": {},
        "history": {},
    })
    click("#libraryTools")
    upload_json(page, "slow.json", valid_extra_3)
    wait("document.getElementById('restoreState').textContent.includes('正在读取备份')")
    page.keyboard.press("Escape")
    wait("!document.getElementById('panel').open")
    page.wait_for_timeout(350)
    assert js("Wind.app.mine.length") == 7
    assert js("id => !JSON.parse(localStorage.getItem('wind12.studio.v2')).mine.some(s => s.id === id)", extra_song_3["id"])
    js("() => { File.prototype.text = window._origFileText; delete window._origFileText; }")

    print("PASS ag_backup")
