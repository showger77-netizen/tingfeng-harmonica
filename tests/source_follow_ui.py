"""Browser UI regression tests for real HTMLAudioElement source-follow playback."""
from audio_review_ui import make_long_wav
from browser_lab import lab, OUT


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(15000)

        click("#add")
        wait("importer.open")
        click('[data-tab="audio"]')
        assert p.is_hidden("#sourceRead"), "#sourceRead must be hidden before audio recognition"

        # 15 notes relative to the cropped [1.2, 10.8] selection:
        # includes a 0.7s pause (rest inserted by quantize) and a 2.2s sustained note (barline tie).
        # Last note ends at 8.5s (1.2 + 8.5 = 9.7s, safely inside 11.0s WAV).
        stub_notes = [
            {"m": 67, "start": 0.0, "end": 0.45},
            {"m": 69, "start": 0.5, "end": 0.95},
            {"m": 71, "start": 1.0, "end": 1.45},
            {"m": 72, "start": 1.5, "end": 1.95},
            # 0.7s pause -> quantize inserts rest
            {"m": 74, "start": 2.65, "end": 3.10},
            {"m": 72, "start": 3.15, "end": 3.60},
            # 2.2s long note -> crosses barline (tie)
            {"m": 71, "start": 3.65, "end": 5.85},
            {"m": 69, "start": 5.90, "end": 6.20},
            {"m": 67, "start": 6.25, "end": 6.55},
            {"m": 69, "start": 6.60, "end": 6.90},
            {"m": 71, "start": 6.95, "end": 7.25},
            {"m": 72, "start": 7.30, "end": 7.60},
            {"m": 74, "start": 7.65, "end": 7.95},
            {"m": 72, "start": 8.00, "end": 8.25},
            {"m": 71, "start": 8.28, "end": 8.50},
        ]

        js(
            """notes => {
              Wind.audio.transcribe = async (_audio, opt = {}) => {
                const copy = notes.map(n => ({ ...n }));
                return {
                  notes: copy,
                  ...Wind.audio.quantize(copy, 120, opt.meter || '4/4', opt.division || 4),
                };
              };
            }""",
            stub_notes,
        )

        p.set_input_files("#audioFile", {"name": "follow-test.wav", "mimeType": "audio/wav", "buffer": make_long_wav(11.0)})
        wait("!audioTools.hidden && original.readyState >= 1")
        p.fill("#from", "1.2")
        p.fill("#to", "10.8")
        p.select_option("#engine", "mix")
        p.uncheck("#estimate")
        p.fill("#speed", "120")
        click("#analyzeAudio")
        wait("!remap.hidden && !sourceRead.hidden")

        # Verify quantize produced rest and barline tie, and #sourceRead controls are ready
        meta = js(
            """() => ({
              count: draftScore.querySelectorAll('[data-i]').length,
              text: src.value,
              readBtn: readPlay.textContent.trim(),
              scrollChecked: readScroll.checked,
            })"""
        )
        assert "0" in meta["text"] and "~" in meta["text"], f"Expected rest and tie in draft: {meta}"
        assert meta["readBtn"] == "原声跟谱" and meta["scrollChecked"] is True, meta

        # 320px mobile layout check + screenshot
        p.set_viewport_size({"width": 320, "height": 740})
        p.wait_for_timeout(180)
        js("sourceRead.scrollIntoView({block:'start'})")
        overflow = js(
            "() => ['#importer', '.import-body', '#sourceRead'].filter(s => {"
            "  const el = document.querySelector(s);"
            "  return el && el.scrollWidth > el.clientWidth + 2;"
            "})"
        )
        assert not overflow, f"320px horizontal overflow: {overflow}"
        p.screenshot(path=OUT / "source-follow-320.png")
        # On a narrow display the first and last rows should sit on exactly
        # the same line. Only the inner score pane should move while playing.
        assert js("draftScore.querySelectorAll('.system').length >= 3")
        js("original.playbackRate=.5")
        click("#readStart")
        wait("!original.paused && !!draftScore.querySelector('.playing-row')")
        aligned = """() => {
          const row=draftScore.querySelector('.playing-row .selected')?.ownerSVGElement;
          if(!row)return false;
          const r=row.getBoundingClientRect(),v=draftScore.getBoundingClientRect();
          return Math.abs((r.top+r.bottom-v.top-v.bottom)/2)<2;
        }"""
        wait(aligned)
        outer = js("[scrollY,document.querySelector('.import-body').scrollTop]")
        js("original.currentTime=1.2+7.92")
        wait("!!draftScore.querySelector('.system:last-child .selected')")
        wait(aligned)
        assert js("draftScore.scrollTop>100")
        assert js("[scrollY,document.querySelector('.import-body').scrollTop]")==outer
        js("draftScore.dispatchEvent(new WheelEvent('wheel',{deltaY:-100}));original.currentTime=1.2")
        wait("!!draftScore.querySelector('.system:first-child .selected')")
        assert js("!readScroll.checked && draftScore.scrollTop>100")
        p.check("#readScroll")
        wait(aligned)
        click("#readPlay")
        js("original.playbackRate=1")
        p.set_viewport_size({"width": 1366, "height": 850})

        # Select a mid-score note and start source-follow from it
        mid_idx = min(6, meta["count"] - 3)
        click(f'#draftScore [data-i="{mid_idx}"]')
        wait("!noteTools.hidden")
        click("#readPlay")
        wait("readPlay.getAttribute('aria-pressed') === 'true' && !original.paused")

        playing_state = js(
            """() => ({
              t: original.currentTime,
              sel: draftScore.querySelector('.selected')?.dataset.i ?? null,
              btn: readPlay.textContent.trim(),
              pos: readPosition.textContent,
            })"""
        )
        expected=js("([notes,i])=>1.2 + Wind.audio.quantize(notes,120,'4/4',4).ranges[i][0]",[stub_notes,mid_idx])
        assert expected-.02<=playing_state["t"]<=expected+.8, (playing_state, expected)
        assert playing_state["sel"] is not None and int(playing_state["sel"]) >= mid_idx, playing_state
        assert "暂停原声" in playing_state["btn"], playing_state
        p.screenshot(path=OUT / "source-follow-playing.png")

        # Pause & resume via #readPlay
        click("#readPlay")
        wait("readPlay.getAttribute('aria-pressed') === 'false' && original.paused")
        paused_info = js("() => ({ t: original.currentTime, sel: draftScore.querySelector('.selected')?.dataset.i ?? null, btn: readPlay.textContent.trim() })")
        assert paused_info["sel"] is not None and "继续原声" in paused_info["btn"], paused_info

        click("#readPlay")
        wait("readPlay.getAttribute('aria-pressed') === 'true' && !original.paused")
        resumed_t = js("() => original.currentTime")
        assert resumed_t >= paused_info["t"] - 0.05, (paused_info, resumed_t)

        # Seek forward and backward on #original -> updates #draftScore .selected
        js("original.currentTime = 1.2 + 6.35")
        wait("Number(draftScore.querySelector('.selected')?.dataset.i ?? -1) > 7")
        # Seek to explicit range midpoints using Wind.audio.quantize-aligned timestamps via pause/seeked
        click("#readPlay")
        wait("original.paused")
        js("() => { original.currentTime = 1.2 + 7.40; }")
        wait("Number(draftScore.querySelector('.selected')?.dataset.i ?? -1) >= 10")
        fwd_sel = js("() => Number(draftScore.querySelector('.selected')?.dataset.i)")

        js("() => { original.currentTime = 1.2 + 0.60; }")
        wait("Number(draftScore.querySelector('.selected')?.dataset.i ?? 99) <= 2")
        back_sel = js("() => Number(draftScore.querySelector('.selected')?.dataset.i)")
        assert fwd_sel > back_sel, (fwd_sel, back_sel)
        js("original.currentTime=1.2+2.30")
        wait("readPosition.textContent.includes('休止')")
        js("original.currentTime=1.2+4.8")
        wait("readPosition.textContent.includes('延音')")

        # Scroll toggle
        p.uncheck("#readScroll")
        assert not p.is_checked("#readScroll")
        p.check("#readScroll")
        assert p.is_checked("#readScroll")

        # #readStart ("从头") restarts from note 0 at offset 1.2
        click("#readStart")
        wait("readPlay.getAttribute('aria-pressed') === 'true' && !original.paused && draftScore.querySelector('.selected')?.dataset.i === '0'")
        start_t = js("() => original.currentTime")
        assert 1.0 <= start_t <= 1.7, f"Expected #readStart near offset 1.2s, got {start_t}"

        # Seek near end of last note (1.2 + 8.5 = 9.7s, before 11.0s WAV end) -> auto-stops cleanly
        js("() => { original.currentTime = 1.2 + 8.20; }")
        wait("original.paused && readPlay.getAttribute('aria-pressed') === 'false' && !draftScore.querySelector('.selected')", timeout=6000)
        stopped_t = js("() => original.currentTime")
        assert 9.5 <= stopped_t <= 10.6, f"Expected auto-stop near 9.7s (before 11s WAV end), got {stopped_t}"

        # Pitch edit preserves #sourceRead; manual text edit hides it; #remap restores it
        click('#draftScore [data-i="0"]')
        click('[data-correct="12"]')
        assert p.is_visible("#sourceRead"), "Pitch edit must preserve #sourceRead"
        edited=p.input_value('#src')
        # A second correction is made on the tied part of the long note.
        tied=js("Wind.parse(src.value,60,meter.value).findIndex(n=>n.hold)")
        assert tied>0
        click(f'#draftScore [data-i="{tied}"]')
        click('[data-correct="-1"]')
        changed=p.input_value('#src')
        pitches="Wind.parse(src.value,60,meter.value).filter(n=>n.m!=null&&!n.hold).map(n=>n.m)"
        before=js(pitches)
        assert before[0]==79 and before[6]==70, before
        p.select_option('#grid','2')
        p.select_option('#meter','3/4')
        p.fill('#speed','94')
        click('#remap')
        assert p.input_value('#src')!=changed
        assert js(pitches)==before
        assert '保留 2 个音' in p.inner_text('#importStatus')
        assert p.is_visible('#sourceRead')
        click('#undoText')
        assert p.input_value('#src')==changed
        assert js("[meter.value,grid.value,speed.value]")==['4/4','4','120']
        assert p.is_visible('#sourceRead')
        click('#undoText')
        assert p.input_value('#src')==edited

        p.fill("#src", "1 2 3")
        wait("sourceRead.hidden")

        click("#remap")
        wait("!sourceRead.hidden")
        click("#undoText")
        assert p.input_value('#src')=='1 2 3'
        assert p.is_hidden('#sourceRead')
        click("#undoText")
        wait("!sourceRead.hidden")
        assert p.input_value('#src')==edited

        # Tab switch stops playback and hides #sourceRead
        click("#readStart")
        wait("readPlay.getAttribute('aria-pressed') === 'true' && !original.paused")
        click('[data-tab="text"]')
        wait("original.paused && sourceRead.hidden && readPlay.getAttribute('aria-pressed') === 'false'")

        # Switch back, play again, then replace with another file -> stops playback
        click('[data-tab="audio"]')
        wait("!sourceRead.hidden")
        click("#readStart")
        wait("readPlay.getAttribute('aria-pressed') === 'true' && !original.paused")
        click('[data-tab="file"]')
        from browser_lab import expect_discard
        dialogs=expect_discard(p)
        p.set_input_files("#file", {"name": "replace.txt", "mimeType": "text/plain", "buffer": b"1 2 3 4 |"})
        assert len(dialogs)==1,dialogs
        wait("original.paused && sourceRead.hidden && src.value.includes('1 2 3 4')")

        # Re-upload audio, start playback, and close importer -> stops playback & clears src
        click('[data-tab="audio"]')
        p.set_input_files("#audioFile", {"name": "follow-close.wav", "mimeType": "audio/wav", "buffer": make_long_wav(11.0)})
        wait("!audioTools.hidden && original.readyState >= 1")
        p.fill("#from", "1.2")
        p.fill("#to", "10.8")
        click("#analyzeAudio")
        wait("!sourceRead.hidden")
        click("#readStart")
        wait("readPlay.getAttribute('aria-pressed') === 'true' && !original.paused")
        click("#importer [data-close]")
        wait("!importer.open && original.paused && !original.hasAttribute('src')")

        print("source_follow_ui OK", flush=True)


if __name__ == "__main__":
    main()
