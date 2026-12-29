"""Regression tests for catalog ID redirects across localStorage, #restore, TXT and PNG."""
from browser_lab import lab
import base64
import json
import time

STORAGE = "wind12.studio.v2"
SEED_KEY = "__wind12_test_seed__"
CLEAR_SENTINEL = "__CLEAR__"
REDIRECTS = [
    ("hook-RzojwBbjmDe", "hook-nZgWnLVYmry"),
    ("hook-ROmNzXQQmNw", "hook-JNgqO-QXorz"),
    ("hook-_QLgnJ_Pg-V", "hook-eWxLkwd-gaK"),
]

INIT_SEED_SCRIPT = r"""
(() => {
  const standIns = [
    {
      id: "hook-nZgWnLVYmry",
      name: "迁移替身练习一",
      author: "合成测试",
      category: "流行",
      root: 60,
      meter: "4/4",
      bpm: 100,
      src: "1 2 3 4 | 5 6 5 - | 4 3 2 1 | 1 2 3 4 |",
    },
    {
      id: "hook-JNgqO-QXorz",
      name: "迁移替身练习二",
      author: "合成测试",
      category: "流行",
      root: 62,
      meter: "4/4",
      bpm: 96,
      src: "1 3 5 1' | 5 3 1 - | 2 4 6 5 | 3 2 1 - |",
    },
    {
      id: "hook-eWxLkwd-gaK",
      name: "迁移替身练习三",
      author: "合成测试",
      category: "流行",
      root: 64,
      meter: "3/4",
      bpm: 108,
      src: "1 2 3 | 4 5 6 | 5 3 1 | 2 1 - |",
    },
  ];
  let windRef;
  Object.defineProperty(window, "Wind", {
    configurable: true,
    get() { return windRef; },
    set(w) {
      delete window.Wind;
      window.Wind = windRef = w;
      if (!w || typeof w !== "object") return;
      let jayRef;
      Object.defineProperty(w, "jaySongs", {
        configurable: true,
        get() { return jayRef; },
        set(list) {
          delete w.jaySongs;
          const base = Array.isArray(list) ? list.slice() : [];
          for (const s of standIns) {
            if (!base.some(x => x.id === s.id)) base.push({ ...s });
          }
          w.jaySongs = jayRef = base;
        },
      });
    },
  });

  const seedKey = "__wind12_test_seed__";
  const raw = sessionStorage.getItem(seedKey);
  if (raw === null) return;
  sessionStorage.removeItem(seedKey);
  if (raw === "__CLEAR__") {
    localStorage.removeItem("wind12.studio.v2");
    localStorage.removeItem("wind12");
  } else {
    localStorage.setItem("wind12.studio.v2", raw);
  }
})();
"""


def load_storage(js):
    raw = js("k => localStorage.getItem(k)", STORAGE)
    assert raw, f"Missing {STORAGE} in localStorage"
    return json.loads(raw)


def seed_and_reload(p, payload):
    value = CLEAR_SENTINEL if payload is None else json.dumps(payload, ensure_ascii=False)
    p.evaluate("([k, v]) => sessionStorage.setItem(k, v)", [SEED_KEY, value])
    p.reload()
    p.wait_for_function("window.Wind?.ready")
    assert p.evaluate("k => sessionStorage.getItem(k)", SEED_KEY) is None, "One-shot seed was not consumed"


def reset_page(p):
    seed_and_reload(p, None)


def probe_songs(js):
    return js(
        r"""pairs => {
          const W = Wind;
          const out = {};
          for (const [oldId, newId] of pairs) {
            if (W.catalogId(oldId) !== newId) throw Error(`catalogId(${oldId}) !== ${newId}`);
            if (W.catalogId(newId) !== newId) throw Error(`catalogId(${newId}) !== ${newId}`);
            if (W.library.some(s => s.id === oldId)) throw Error(`old id still in library: ${oldId}`);
            const song = W.library.find(s => s.id === newId);
            if (!song) throw Error(`new id missing from library: ${newId}`);
            const raw = W.parse(song.src, song.root, song.meter);
            const a = Math.min(2, Math.max(0, raw.length - 4));
            const b = Math.min(raw.length - 1, a + 8);
            const mid = Math.min(b, a + 3);
            const loopEnd = raw[b].beat + raw[b].len - raw[a].beat;
            const pos1 = +Math.min(Math.max(0.25, raw[mid].beat - raw[a].beat), Math.max(0.1, loopEnd - 0.1)).toFixed(4);
            const pos2 = +Math.min(Math.max(0.125, pos1 * 0.5), Math.max(0.05, loopEnd - 0.1)).toFixed(4);
            const base = W.timing.base(song);
            const cap = Math.min(base, song.bpm);
            const slow1 = Math.max(20, Math.round(cap * 0.75));
            const slow2 = Math.max(18, Math.round(cap * 0.65));
            const mod = raw.map(n => ({ ...n }));
            const k = mod.findIndex(n => n.m != null && !n.hold);
            if (k < 0) throw Error(`no playable note in ${newId}`);
            const bump = n => {
              const m = n.m + (n.m < 120 ? 1 : -1);
              return { ...n, m, degree: W.degree(m, song.root) };
            };
            mod[k] = bump(mod[k]);
            for (let j = k + 1; j < mod.length && mod[j].hold; j++) mod[j] = bump(mod[j]);
            const modSrc = W.serialize(mod);
            out[newId] = {
              oldId, newId, name: song.name, author: song.author || '',
              root: song.root, meter: song.meter, bpm: song.bpm, base,
              src: song.src, modSrc, a, b, pos1, pos2, slow1, slow2,
            };
          }
          return out;
        }""",
        REDIRECTS,
    )


def assert_session_active(js, song_id, expect):
    js("id => Wind.app.selectSong(id)", song_id)
    state = js(
        r"""() => ({
          id: Wind.app.song.id,
          a: Wind.app.session.a,
          b: Wind.app.session.b,
          bpm: Wind.app.session.bpm,
          shift: Wind.app.session.shift,
          pos: Wind.app.session.pos,
          beat: Wind.app.player.beat,
          loopHidden: document.getElementById('loopBar').hidden,
        })"""
    )
    assert state["id"] == expect["id"], state
    assert state["a"] == expect["a"] and state["b"] == expect["b"], state
    assert abs(state["bpm"] - expect["bpm"]) < 1e-3, (state["bpm"], expect["bpm"])
    assert state["shift"] == expect["shift"], state
    assert abs(state["beat"] - expect["pos"]) < 1e-3, (state["beat"], expect["pos"])
    assert state["loopHidden"] is False, state


def import_via_ui(p, filename, data, mime, expect_bound):
    p.click("#add")
    p.wait_for_function("importer.open", timeout=5000)
    if mime == "image/png":
        p.click('[data-tab="image"]')
        p.set_input_files("#imageFile", {"name": filename, "buffer": data, "mimeType": mime})
        p.wait_for_function("(src.value && !Wind.scanning) || importStatus.classList.contains('bad')", timeout=5000)
        status_text = p.inner_text("#importStatus")
        assert p.input_value("#src") and not p.inner_text("#err"), status_text
        assert p.evaluate("() => Wind.lastImage?.mode") == "embedded", status_text
        assert "从原图还原整首" in status_text, status_text
        assert ("已匹配原曲伴奏" in status_text) is expect_bound, status_text
    else:
        p.click('[data-tab="file"]')
        p.set_input_files("#file", {"name": filename, "buffer": data, "mimeType": mime})
        p.wait_for_function("src.value || importStatus.classList.contains('bad')", timeout=5000)
        status_text = p.inner_text("#importStatus")
        assert p.input_value("#src") and not p.inner_text("#err"), status_text
        assert ("已匹配曲库伴奏" in status_text) is expect_bound, status_text
        if not expect_bound:
            assert "旋律已变化" in status_text, status_text
    p.click("#save")
    p.wait_for_function("!importer.open && Wind.app.song.user", timeout=5000)
    p.reload()
    p.wait_for_function("window.Wind?.ready")
    return p.evaluate(
        r"""() => ({
          id: Wind.app.song.id,
          user: !!Wind.app.song.user,
          reference: Wind.app.song.reference ?? null,
          name: Wind.app.song.name,
        })"""
    )


def main():
    with lab() as p:
        p.add_init_script(INIT_SEED_SCRIPT)
        reset_page(p)
        js = p.evaluate
        info = probe_songs(js)
        (old1, new1), (old2, new2), (old3, new3) = REDIRECTS
        s1, s2, s3 = info[new1], info[new2], info[new3]
        now = int(time.time() * 1000)

        # 1. Preload legacy localStorage via one-shot sessionStorage seed and reload
        legacy_db = {
            "mine": [
                {
                    "id": "u-mig-valid-ref1",
                    "name": "旧引用有效转调谱",
                    "author": "迁移测试",
                    "root": min(105, s1["root"] + 2),
                    "meter": s1["meter"],
                    "bpm": s1["bpm"],
                    "src": s1["src"],
                    "reference": old1,
                },
                {
                    "id": "u-mig-mod-ref2",
                    "name": "旧引用改旋律谱",
                    "author": "迁移测试",
                    "root": s2["root"],
                    "meter": s2["meter"],
                    "bpm": s2["bpm"],
                    "src": s2["modSrc"],
                    "reference": old2,
                },
            ],
            "fav": [old1, new1, old2, "sky", old3, new3],
            "sessions": {
                old1: {
                    "bpm": s1["slow1"], "tempoSet": True, "a": s1["a"], "b": s1["b"],
                    "shift": 2, "pos": s1["pos1"], "when": now - 50_000,
                },
                old2: {
                    "bpm": s2["slow1"], "tempoSet": True, "a": s2["a"], "b": s2["b"],
                    "shift": -1, "pos": s2["pos1"], "when": now - 20_000,
                },
                new2: {
                    "bpm": s2["slow2"], "tempoSet": True, "a": 0, "b": s2["a"],
                    "shift": 3, "pos": s2["pos2"], "when": now - 80_000,
                },
                old3: {
                    "bpm": s3["slow2"], "tempoSet": True, "a": 0, "b": s3["a"],
                    "shift": -2, "pos": s3["pos2"], "when": now - 90_000,
                },
                new3: {
                    "bpm": s3["slow1"], "tempoSet": True, "a": s3["a"], "b": s3["b"],
                    "shift": 1, "pos": s3["pos1"], "when": now - 10_000,
                },
            },
            "history": {
                "2026-03-01": {"seconds": 185, "songs": [old1, new1, old2]},
                "2026-03-02": {"seconds": 95, "songs": [old3, "sky", new3]},
            },
            "prefs": {},
            "last": old1,
        }
        seed_and_reload(p, legacy_db)

        # Verify last & active session for pair 1 directly after reload
        cur = js(
            r"""() => ({
              id: Wind.app.song.id,
              a: Wind.app.session.a,
              b: Wind.app.session.b,
              bpm: Wind.app.session.bpm,
              shift: Wind.app.session.shift,
              beat: Wind.app.player.beat,
              favPressed: document.getElementById('fav').getAttribute('aria-pressed'),
              loopHidden: document.getElementById('loopBar').hidden,
            })"""
        )
        assert cur["id"] == new1, cur
        assert cur["a"] == s1["a"] and cur["b"] == s1["b"], cur
        assert abs(cur["bpm"] - s1["slow1"]) < 1e-3, cur
        assert cur["shift"] == 2 and abs(cur["beat"] - s1["pos1"]) < 1e-3, cur
        assert cur["favPressed"] == "true" and cur["loopHidden"] is False, cur

        stored = load_storage(js)
        assert stored["last"] == new1, stored["last"]
        assert stored["fav"] == [new1, new2, "sky", new3], stored["fav"]
        assert stored["history"]["2026-03-01"] == {"seconds": 185, "songs": [new1, new2]}, stored["history"]
        assert stored["history"]["2026-03-02"] == {"seconds": 95, "songs": [new3, "sky"]}, stored["history"]
        for old_id, _ in REDIRECTS:
            assert old_id not in stored["sessions"], f"stale old session key {old_id}"
            assert old_id not in stored["fav"], f"stale old fav {old_id}"

        # Pair 2 kept newer old2; pair 3 kept newer new3
        assert stored["sessions"][new2]["when"] == now - 20_000, stored["sessions"][new2]
        assert stored["sessions"][new2]["bpm"] == s2["slow1"] and stored["sessions"][new2]["shift"] == -1
        assert stored["sessions"][new3]["when"] == now - 10_000, stored["sessions"][new3]
        assert stored["sessions"][new3]["bpm"] == s3["slow1"] and stored["sessions"][new3]["shift"] == 1

        # Tie-breaking on upgradeCatalog: prefer existing new ID
        tie_kept = js(
            r"""([o, n]) => {
              const d = Wind.upgradeCatalog({
                last: o, fav: [], history: {},
                sessions: { [o]: { bpm: 60, when: 1000 }, [n]: { bpm: 72, when: 1000 } },
              });
              return { kept: d.sessions[n]?.bpm, hasOld: o in d.sessions };
            }""",
            [old3, new3],
        )
        assert tie_kept == {"kept": 72, "hasOld": False}, tie_kept

        # User song references upgraded / stripped on reload
        mine_by_id = {x["id"]: x for x in stored["mine"]}
        assert mine_by_id["u-mig-valid-ref1"].get("reference") == new1, mine_by_id["u-mig-valid-ref1"]
        assert "reference" not in mine_by_id["u-mig-mod-ref2"], mine_by_id["u-mig-mod-ref2"]

        # Selecting pair 2 (via old ID) and pair 3 restores A-B, slow practice BPM and position
        assert_session_active(
            js, old2,
            {"id": new2, "a": s2["a"], "b": s2["b"], "bpm": s2["slow1"], "shift": -1, "pos": s2["pos1"]},
        )
        assert_session_active(
            js, new3,
            {"id": new3, "a": s3["a"], "b": s3["b"], "bpm": s3["slow1"], "shift": 1, "pos": s3["pos1"]},
        )

        # Normal reload after migration persists migrated state without re-seeding
        p.reload()
        p.wait_for_function("window.Wind?.ready")
        assert js("() => Wind.app.song.id") == new3

        # 2. Import legacy backup via #restore: must NOT overwrite existing progress
        cur_db = {
            "mine": [],
            "fav": ["sky"],
            "sessions": {
                new1: {
                    "bpm": s1["slow2"], "tempoSet": True, "a": s1["a"], "b": s1["b"],
                    "shift": 1, "pos": s1["pos2"], "when": now - 60_000,
                }
            },
            "history": {"2026-04-01": {"seconds": 120, "songs": ["sky"]}},
            "prefs": {},
            "last": "sky",
        }
        seed_and_reload(p, cur_db)

        backup_payload = {
            "format": "wind12",
            "version": 2,
            "mine": [
                {
                    "id": "u-bak-ref3",
                    "name": "旧备份引用谱",
                    "author": "备份测试",
                    "root": s3["root"],
                    "meter": s3["meter"],
                    "bpm": s3["bpm"],
                    "src": s3["src"],
                    "reference": old3,
                }
            ],
            "fav": [old1, old2, "sky"],
            "sessions": {
                old1: {
                    "bpm": s1["slow1"], "tempoSet": True, "a": 0, "b": s1["a"],
                    "shift": -3, "pos": s1["pos1"], "when": now - 5_000,
                },
                old2: {
                    "bpm": s2["slow1"], "tempoSet": True, "a": s2["a"], "b": s2["b"],
                    "shift": 2, "pos": s2["pos1"], "when": now - 15_000,
                },
                new2: {
                    "bpm": s2["slow2"], "tempoSet": True, "a": 0, "b": s2["a"],
                    "shift": -2, "pos": s2["pos2"], "when": now - 90_000,
                },
            },
            "history": {
                "2026-04-01": {"seconds": 60, "songs": [old1, old2]},
                "2026-04-02": {"seconds": 210, "songs": [old3, new3]},
            },
            "prefs": {},
            "last": old1,
        }
        p.click("#libraryTools")
        p.wait_for_function("panel.open && !!document.getElementById('restore')", timeout=5000)
        p.set_input_files(
            "#restore",
            {
                "name": "legacy-backup.json",
                "buffer": json.dumps(backup_payload, ensure_ascii=False).encode("utf-8"),
                "mimeType": "application/json",
            },
        )
        p.wait_for_function("restoreState.textContent.includes('已恢复')", timeout=5000)
        p.keyboard.press("Escape")
        p.wait_for_function("!panel.open", timeout=5000)

        restored = load_storage(js)
        # Existing progress on new1 must be preserved despite newer old1 in backup
        assert restored["sessions"][new1]["bpm"] == s1["slow2"], restored["sessions"][new1]
        assert restored["sessions"][new1]["shift"] == 1, restored["sessions"][new1]
        assert abs(restored["sessions"][new1]["pos"] - s1["pos2"]) < 1e-4, restored["sessions"][new1]
        assert restored["sessions"][new1]["a"] == s1["a"] and restored["sessions"][new1]["b"] == s1["b"]
        # Missing progress on new2 is imported from newer old2 in backup
        assert restored["sessions"][new2]["bpm"] == s2["slow1"], restored["sessions"][new2]
        assert restored["sessions"][new2]["shift"] == 2 and restored["sessions"][new2]["a"] == s2["a"]
        for old_id, _ in REDIRECTS:
            assert old_id not in restored["sessions"], f"backup leaked old session {old_id}"
        assert restored["fav"] == ["sky", new1, new2], restored["fav"]
        assert restored["history"]["2026-04-01"] == {"seconds": 120, "songs": ["sky", new1, new2]}, restored["history"]
        assert restored["history"]["2026-04-02"] == {"seconds": 210, "songs": [new3]}, restored["history"]
        bak_song = next((x for x in restored["mine"] if x["name"] == "旧备份引用谱"), None)
        assert bak_song and bak_song.get("reference") == new3, bak_song

        p.reload()
        p.wait_for_function("window.Wind?.ready")
        assert_session_active(
            js, new1,
            {"id": new1, "a": s1["a"], "b": s1["b"], "bpm": s1["slow2"], "shift": 1, "pos": s1["pos2"]},
        )
        assert_session_active(
            js, new2,
            {"id": new2, "a": s2["a"], "b": s2["b"], "bpm": s2["slow1"], "shift": 2, "pos": s2["pos1"]},
        )

        # 3. Simulated legacy TXT & PNG with old ID: valid melody binds, modified melody does not
        reset_page(p)
        assert js("() => Wind.app.song.id") == "sky"
        artifacts = js(
            r"""async ([o1, n1, modSrc1, o2, n2, modSrc2]) => {
              const W = Wind;
              const toB64 = async blob => {
                const bytes = new Uint8Array(await blob.arrayBuffer());
                let bin = '';
                for (let i = 0; i < bytes.length; i += 0x8000) {
                  bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
                }
                return btoa(bin);
              };

              // TXT (pair 1)
              const s1 = W.library.find(s => s.id === n1);
              const opt1 = { root: s1.root, meter: s1.meter, bpm: s1.bpm, repeat: s1.repeat, pickup: s1.pickup, pref: 'low', highD: false };
              const ns1 = W.arrange(W.parse(s1.src, s1.root, s1.meter), 0, false, 'low');
              const txtValid = W.textScore.write({ ...s1, user: true, reference: o1 }, ns1, opt1, true);
              const ns1Mod = W.arrange(W.parse(modSrc1, s1.root, s1.meter), 0, false, 'low');
              const txtMod = W.textScore.write(
                { ...s1, name: s1.name + ' 改音', user: true, reference: o1, src: modSrc1, timing: undefined, velocities: undefined },
                ns1Mod, opt1, false
              );
              const readTxtValid = W.textScore.read(txtValid).tracks[0];
              const readTxtMod = W.textScore.read(txtMod).tracks[0];

              // PNG (pair 2)
              const s2 = W.library.find(s => s.id === n2);
              const opt2 = { root: s2.root, meter: s2.meter, bpm: s2.bpm, repeat: s2.repeat, pickup: s2.pickup, pref: 'low', highD: false, mode: 'number' };
              const ns2 = W.arrange(W.parse(s2.src, s2.root, s2.meter), 0, false, 'low');
              const pngValidBlob = await (await W.picture.prepare({ ...s2, user: true, reference: o2 }, ns2, opt2)).page(0);
              const ns2Mod = W.arrange(W.parse(modSrc2, s2.root, s2.meter), 0, false, 'low');
              const pngModBlob = await (await W.picture.prepare(
                { ...s2, name: s2.name + ' 改音', user: true, reference: o2, src: modSrc2, timing: undefined, velocities: undefined },
                ns2Mod, opt2
              )).page(0);
              const readPngValid = await W.picture.read(new File([pngValidBlob], 'old-valid.png', { type: 'image/png' }));
              const readPngMod = await W.picture.read(new File([pngModBlob], 'old-mod.png', { type: 'image/png' }));

              return {
                txtValid, txtMod,
                readTxtValidRef: readTxtValid.reference ?? null,
                readTxtValidSrc: readTxtValid.source,
                readTxtModRef: readTxtMod.reference ?? null,
                readTxtModSrc: readTxtMod.source,
                pngValidB64: await toB64(pngValidBlob),
                pngModB64: await toB64(pngModBlob),
                readPngValidRef: readPngValid?.reference ?? null,
                readPngModRef: readPngMod?.reference ?? null,
              };
            }""",
            [old1, new1, s1["modSrc"], old2, new2, s2["modSrc"]],
        )

        # Verify simulated files genuinely embed the OLD ID, not the new ID
        assert f"曲库编号　{old1}" in artifacts["txtValid"] and new1 not in artifacts["txtValid"]
        assert f"曲库编号　{old1}" in artifacts["txtMod"] and new1 not in artifacts["txtMod"]
        assert artifacts["readTxtValidRef"] == new1 and "已匹配曲库伴奏" in artifacts["readTxtValidSrc"]
        assert artifacts["readTxtModRef"] is None and "旋律已变化" in artifacts["readTxtModSrc"]

        png_valid = base64.b64decode(artifacts["pngValidB64"])
        png_mod = base64.b64decode(artifacts["pngModB64"])
        assert old2.encode("utf-8") in png_valid and new2.encode("utf-8") not in png_valid
        assert old2.encode("utf-8") in png_mod and new2.encode("utf-8") not in png_mod
        assert artifacts["readPngValidRef"] == new2
        assert artifacts["readPngModRef"] is None

        # End-to-end UI import & reload for TXT and PNG (valid vs modified melody)
        imp_txt_valid = import_via_ui(p, "old-valid.txt", artifacts["txtValid"].encode("utf-8"), "text/plain", True)
        assert imp_txt_valid["user"] and imp_txt_valid["reference"] == new1, imp_txt_valid

        imp_txt_mod = import_via_ui(p, "old-mod.txt", artifacts["txtMod"].encode("utf-8"), "text/plain", False)
        assert imp_txt_mod["user"] and imp_txt_mod["reference"] is None, imp_txt_mod

        imp_png_valid = import_via_ui(p, "old-valid.png", png_valid, "image/png", True)
        assert imp_png_valid["user"] and imp_png_valid["reference"] == new2, imp_png_valid

        imp_png_mod = import_via_ui(p, "old-mod.png", png_mod, "image/png", False)
        assert imp_png_mod["user"] and imp_png_mod["reference"] is None, imp_png_mod

        print("catalog_migration OK", flush=True)


if __name__ == "__main__":
    main()
