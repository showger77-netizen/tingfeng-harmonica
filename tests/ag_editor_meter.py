"""Offline check for jianpu editor token selection with explicit meters, 1=C prefix,
concatenated digits, dashes, fullwidth characters, single-note edit, undo, and bar numbers."""
from browser_lab import lab

with lab(1280, 860) as p:
    wait, js, click = p.wait_for_function, p.evaluate, p.click

    def cell(i):
        click(f'#draftScore [data-i="{i}"]')
        assert p.is_visible("#noteTools")

    def selected_text():
        return js("src.value.slice(src.selectionStart, src.selectionEnd)")

    sample = "1=C ［２／４］ １２ | [4/4] 3-- 4 | 5 6 7 1' |"

    click("#add")
    click('[data-tab="text"]')
    p.fill("#src", sample)
    wait("draftScore.querySelectorAll('[data-i]').length === 8")

    # 1. Verify clicking each preview cell highlights the exact source token
    expected_tokens = ["１", "２", "3", "4", "5", "6", "7", "1'"]
    for idx, tok in enumerate(expected_tokens):
        cell(idx)
        got = selected_text()
        assert got == tok, f"Cell {idx}: expected {tok!r}, got {got!r}"

    # The complete opening 2/4 bar counts as bar 1.
    cell(0)
    assert "第 1 小节" in p.inner_text("#draftPitch")
    cell(2)
    assert "第 2 小节" in p.inner_text("#draftPitch")
    assert "3 拍" in p.inner_text("#draftHint")
    cell(4)
    assert "第 3 小节" in p.inner_text("#draftPitch")

    # 2. The 3-beat note is normalized to a single token after the edit.
    cell(2)
    click('[data-correct="1"]')
    assert "F4" in p.inner_text("#draftPitch"), p.inner_text("#draftPitch")
    assert selected_text() == "4:3", selected_text()
    assert "[2/4]" in p.input_value("#src") and "[4/4]" in p.input_value("#src")

    # 3. Undo and verify original text & selection on exact note ('3') are restored
    click("#undoPitch")
    assert p.input_value("#src") == sample, p.input_value("#src")
    assert selected_text() == "3", f"After undo expected '3', got {selected_text()!r}"
    assert "第 2 小节" in p.inner_text("#draftPitch")

    # 4. Save, reopen via #edit, verify bar count & preview selection still aligned
    p.fill("#name", "变拍基础练习")
    click("#save")
    wait("!importer.open && Wind.app.song.user")
    assert "3 小节" in p.inner_text("#meta"), p.inner_text("#meta")

    click("#edit")
    wait("importer.open && draftScore.querySelectorAll('[data-i]').length === 8")
    cell(7)
    assert selected_text() == "1'", f"After reopen expected \"1'\", got {selected_text()!r}"
    assert "第 3 小节" in p.inner_text("#draftPitch")

    print("PASS ag_editor_meter")
