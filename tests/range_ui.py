"""Offline 320px mobile UI regression tests for #rangeHelp, #fitDraft, #findOutside & #fitOutside."""
from browser_lab import lab, OUT


def check_no_overflow(p, selectors):
    overflow = p.evaluate(
        """sels => sels.filter(s => {
          const el = document.querySelector(s);
          return el && el.scrollWidth > el.clientWidth + 2;
        })""",
        selectors,
    )
    assert not overflow, f"320px horizontal overflow on: {overflow}"


def main():
    with lab(320, 740) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(12000)

        click("#add")
        wait("importer.open")
        click('[data-tab="text"]')

        # 1. Whole-octave shift case: 5, 6, 7, 1 | at root 60 (C4)
        whole_src = "5, 6, 7, 1 |"
        p.fill("#src", whole_src)
        wait("draftScore.querySelectorAll('[data-i]').length === 4 && !rangeHelp.hidden")
        assert p.inner_text("#fitDraft").strip() == "整谱移八度", p.inner_text("#fitDraft")
        assert "整谱移八度" in p.inner_text("#rangeHint"), p.inner_text("#rangeHint")
        check_no_overflow(p, ["#importer", ".import-body", "#rangeHelp"])
        js("rangeHelp.scrollIntoView({block:'start'})")
        p.screenshot(path=OUT / "range-whole-320.png")

        # Click #fitDraft -> preserves text, shifts root octave (+1 -> 72), hides #rangeHelp
        click("#fitDraft")
        wait("rangeHelp.hidden && octave.value === '1'")
        assert p.input_value("#src") == whole_src
        assert p.inner_text("#fitDraft").strip() == "适配音域"
        assert "均在音域内" in p.inner_text("#reviewInfo")

        # #undoText restores text and octave (60) and brings back #rangeHelp
        click("#undoText")
        wait("!rangeHelp.hidden && octave.value === '0'")
        assert p.input_value("#src") == whole_src
        assert p.inner_text("#fitDraft").strip() == "整谱移八度"

        # 2. Mixed out-of-range case with cross-barline tie, rest & upper notes
        mixed_src = "5 6 7,:2~ | 7,:2 1 2 | 1''' 2''' 3''' 0 |"
        p.fill("#name", "音域测试曲")
        p.select_option("#meter", "4/4")
        p.fill("#speed", "108")
        p.fill("#src", mixed_src)
        wait("draftScore.querySelectorAll('[data-i]').length === 10 && !rangeHelp.hidden")
        assert p.inner_text("#fitDraft").strip() == "查看音域", p.inner_text("#fitDraft")
        check_no_overflow(p, ["#importer", ".import-body", "#rangeHelp"])
        js("rangeHelp.scrollIntoView({block:'start'})")
        p.screenshot(path=OUT / "range-mixed-320.png")

        # Clicking #fitDraft ("查看音域") must NOT alter score or octave
        click("#fitDraft")
        assert p.input_value("#src") == mixed_src
        assert p.input_value("#octave") == "0"
        assert not p.is_hidden("#rangeHelp")

        # #findOutside steps through out-of-range attacks [2, 7, 8] without repeating tied hold (index 3)
        visited = []
        for _ in range(4):
            click("#findOutside")
            wait("!noteTools.hidden && !!draftScore.querySelector('.selected')")
            visited.append(js("() => +draftScore.querySelector('.selected').dataset.i"))
        assert visited == [2, 7, 8, 2], f"Expected [2, 7, 8, 2] skipping hold 3, got {visited}"

        before_notes = js("() => Wind.parse(src.value, 60 + 12 * +octave.value, meter.value)")

        # #fitOutside adjusts only out-of-range notes, preserving key/meter/bpm/rhythm/rests/ties/playable notes
        click("#fitOutside")
        wait("rangeHelp.hidden && !noteTools.hidden")
        assert p.input_value("#octave") == "0"
        assert p.input_value("#meter") == "4/4"
        assert p.input_value("#speed") == "108"
        assert "均在音域内" in p.inner_text("#reviewInfo")
        assert p.inner_text("#fitDraft").strip() == "适配音域"

        after_notes = js("() => Wind.parse(src.value, 60 + 12 * +octave.value, meter.value)")
        assert len(after_notes) == len(before_notes) == 10
        for idx, (a, b) in enumerate(zip(before_notes, after_notes)):
            assert abs(a["len"] - b["len"]) < 1e-6, (idx, a, b)
            assert bool(a.get("bar")) == bool(b.get("bar")), (idx, a, b)
            assert bool(a.get("tie")) == bool(b.get("tie")), (idx, a, b)
            assert bool(a.get("hold")) == bool(b.get("hold")), (idx, a, b)
            if idx in (0, 1, 4, 5, 6, 9):
                assert a["m"] == b["m"], f"Playable/rest note {idx} changed: {a['m']} -> {b['m']}"
        assert after_notes[2]["m"] == after_notes[3]["m"] == 71, (after_notes[2], after_notes[3])
        assert after_notes[7]["m"] == 86 and after_notes[8]["m"] == 88, (after_notes[7], after_notes[8])
        check_no_overflow(p, ["#importer", ".import-body"])
        p.screenshot(path=OUT / "range-fixed-320.png")

        # #undoPitch restores original & allows re-applying #fitOutside
        click("#undoPitch")
        wait("!rangeHelp.hidden")
        assert p.input_value("#src") == mixed_src
        click("#fitOutside")
        wait("rangeHelp.hidden")

        # #undoText restores original & allows re-applying #fitOutside
        click("#undoText")
        wait("!rangeHelp.hidden")
        assert p.input_value("#src") == mixed_src
        click("#fitOutside")
        wait("rangeHelp.hidden")
        fixed_src = p.input_value("#src")

        # Save and re-edit: saved song has all playable notes, re-opening #edit keeps #rangeHelp hidden
        click("#save")
        wait("!importer.open && Wind.app.song.user")
        assert js("() => Wind.app.song.name === '音域测试曲' && Wind.app.notes.every(n => n.m === null || !!n.f)")

        click("#edit")
        wait("importer.open && draftScore.querySelectorAll('[data-i]').length === 10")
        assert p.is_hidden("#rangeHelp")
        assert p.input_value("#src") == fixed_src

        print("range_ui OK", flush=True)


if __name__ == "__main__":
    main()
