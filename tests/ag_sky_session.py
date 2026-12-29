"""Isolated offline check for Castle in the Sky ('sky') session, metadata, alias search, and calibration."""
from browser_lab import lab

STORAGE_KEY = "wind12.studio.v2"


def seed_sky_session(page, session_patch):
    page.evaluate(
        "([key, patch]) => sessionStorage.setItem('nextSession', JSON.stringify({key,patch}))",
        [STORAGE_KEY, session_patch],
    )
    page.reload()
    page.wait_for_function("window.Wind?.ready")
    assert abs(page.evaluate("Wind.app.player.beat") - 7) < 1e-6


with lab(1366, 850) as page:
    js = page.evaluate
    # Apply the test state after pagehide saves the outgoing session and
    # before the new page reads it. Ordinary reloads never reapply a fixture.
    page.add_init_script("""if (sessionStorage.nextSession) {
      const {key,patch}=JSON.parse(sessionStorage.nextSession);
      sessionStorage.removeItem('nextSession');
      const raw=JSON.parse(localStorage.getItem(key));
      raw.last='sky';
      raw.sessions.sky={pos:7,shift:0,repeat:true,when:Date.now(),...patch};
      localStorage.setItem(key,JSON.stringify(raw));
    }""")

    # 1. Metadata: title, 43 bars, 3-beat intro, 116 BPM reference, and movie alias search
    js("Wind.app.selectSong('sky')")
    meta = js(
        """() => {
          const a = Wind.app;
          const p = a.player.plan;
          return {
            id: a.song.id,
            title: document.getElementById('title').textContent.trim(),
            docTitle: document.title,
            metaText: document.getElementById('meta').textContent,
            bpmText: document.getElementById('bpm').textContent.trim(),
            sourceText: document.getElementById('source').textContent,
            measures: a.notes.at(-1).measure - (a.song.pickup ? 1 : 0),
            introBeats: p.intro?.beats ?? 0,
            introStartsAt: Math.min(...p.intro.events.map(e => e.beat)),
            introEndsAt: Math.max(...p.intro.events.map(e => e.beat + e.len)),
            seconds: p.clock.total,
            baseBpm: Wind.timing.base(a.song),
            sessionBpm: a.session.bpm
          };
        }"""
    )
    assert meta["id"] == "sky", meta
    assert meta["title"] == "天空之城", meta
    assert "天空之城" in meta["docTitle"], meta
    assert "43 小节" in meta["metaText"], meta
    assert meta["measures"] == 43, meta
    assert meta["introBeats"] == 3 and meta["introStartsAt"] == -3, meta
    assert abs(meta["introEndsAt"]) < 1e-6 and abs(meta["seconds"]-173*60/116)<1e-5, meta
    assert "久石让" in meta["sourceText"] and "2 分 28 秒" in meta["sourceText"], meta
    assert meta["baseBpm"] == 116 and meta["sessionBpm"] == 116, meta
    assert meta["bpmText"].startswith("116"), meta

    page.click("#tempo")
    tempo_text = page.inner_text("#panelBody")
    assert "116 BPM" in tempo_text and "43 小节" in tempo_text and "从天而降的少女" in tempo_text, tempo_text
    page.keyboard.press("Escape")

    for alias in ("天空之城", "从天而降的少女", "空から降ってきた少女", "久石让", "宫崎骏"):
        page.fill("#query", alias)
        result=page.locator('#songs .song[data-song="sky"]')
        assert result.count()==1 and "久石让" in result.inner_text(), alias
    page.fill("#query", "")

    # 2. Old 118 auto-session and too-fast practice progress return to 116
    for old_session in (
        {"bpm": 118, "tempoSet": False},
        {"bpm": 118, "tempoSet": True},
        {"bpm": 132, "tempoSet": True},
    ):
        seed_sky_session(page, old_session)
        state = js("() => [Wind.app.song.id, Wind.app.session.bpm, Wind.app.player.opts.bpm, document.getElementById('bpm').textContent.trim()]")
        assert state[0] == "sky", state
        assert state[1] == 116 and state[2] == 116, (old_session, state)
        assert state[3].startswith("116"), (old_session, state)

    # 3. Manual slow practice is preserved across song switches and reload
    page.click("#tempo")
    page.click('[data-rate="0.75"]')
    page.keyboard.press("Escape")
    assert js("() => [Wind.app.session.bpm, Wind.app.player.opts.bpm]") == [87, 87]

    js("Wind.app.selectSong('always'); Wind.app.selectSong('sky');")
    assert js("() => [Wind.app.session.bpm, Wind.app.player.opts.bpm]") == [87, 87]

    page.reload()
    page.wait_for_function("window.Wind?.ready")
    assert js("() => [Wind.app.song.id, Wind.app.session.bpm, Wind.app.player.opts.bpm]") == ["sky", 87, 87]
    assert "87" in page.inner_text("#bpm")

    # Restore 1x before calibration check
    page.click("#tempo")
    page.click('[data-rate="1"]')
    page.keyboard.press("Escape")
    assert js("Wind.app.session.bpm") == 116

    # 4. Calibration is preserved (not cleared) across reload and song switches
    cal = {"bpm": 108, "matches": 24, "span": 18.5}
    seed_sky_session(page, {"bpm": 130, "tempoSet": True, "calibration": cal})
    cal_state = js(
        """() => ({
          id: Wind.app.song.id,
          sessionCal: Wind.app.session.calibration,
          songCal: Wind.app.song.calibration,
          base: Wind.timing.base(Wind.app.song),
          sessionBpm: Wind.app.session.bpm,
          playerBpm: Wind.app.player.opts.bpm
        })"""
    )
    assert cal_state["id"] == "sky", cal_state
    assert cal_state["sessionCal"] == cal and cal_state["songCal"] == cal, cal_state
    assert cal_state["base"] == 108 and cal_state["sessionBpm"] == 108 and cal_state["playerBpm"] == 108, cal_state

    page.click("#tempo")
    assert "已采用" in page.inner_text("#tuneClock summary")
    page.click("#tuneClock summary")
    assert "116 BPM" in page.inner_text("#undoFit"), page.inner_text("#undoFit")
    page.keyboard.press("Escape")

    js("Wind.app.selectSong('always'); Wind.app.selectSong('sky');")
    assert js("Wind.app.session.calibration") == cal
    assert js("Wind.app.song.calibration") == cal

    page.click("#tempo")
    page.click("#tuneClock summary")
    page.click("#undoFit")
    page.reload()
    page.wait_for_function("window.Wind?.ready")
    assert js("!Wind.app.song.calibration && Wind.app.player.opts.bpm===116")

    print("PASS ag_sky_session")
