"""End-to-end offline test: ensemble WAV -> mix recognition -> save -> PNG -> fresh browser re-import.
Pass photos to use the three full-length user-supplied photo score examples.
"""
from browser_lab import lab, OUT, ROOT
import io
import json
import sys
import wave

SONGS = ["ブルーバード", "Love Story", "Someone Like You", "Perfect"]
BASE = dict(zip(SONGS, [152, 119, 68, 96]))
PHOTOS = "photos" in sys.argv
if PHOTOS:
    BASE = {"天空之城": 116, "永远常在": 126, "Free Loop": 151}
    SONGS = list(BASE)

SNAPSHOT_JS = """() => {
  const a = Wind.app;
  return {
    name: a.song.name,
    author: a.song.author,
    meter: a.song.meter,
    bpm: a.session.bpm,
    root: a.song.root + a.session.shift,
    velocities: a.song.velocities || null,
    notes: a.notes.map(n => [n.m, n.len, n.bar, !!n.hold, n.tie, n.f?.h ?? null, n.f?.d ?? null, n.f?.p ?? null]),
    clock: a.player.plan.clock.points,
  };
}"""


def wav_clip(title, seconds=30):
    path = ROOT / "output" / "audio" / f"{title}-合奏.wav"
    assert path.is_file(), f"Missing source audio: {path}"
    if seconds is None:
        return path.read_bytes()
    with wave.open(str(path), "rb") as src:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as dst:
            dst.setparams(src.getparams())
            dst.writeframes(src.readframes(int(seconds * src.getframerate())))
    return buf.getvalue()


def reimport_png_fresh(png_bytes, filename):
    with lab() as p2:
        p2.set_default_timeout(20000)
        p2.click("#add")
        p2.wait_for_function("importer.open")
        p2.set_input_files("#imageFile", {"name": filename, "mimeType": "image/png", "buffer": png_bytes})
        p2.wait_for_function("!Wind.scanning && Wind.lastImage?.mode === 'embedded'", timeout=15000)
        assert not p2.inner_text("#err"), p2.inner_text("#err")
        p2.click("#save")
        p2.wait_for_function("!importer.open && Wind.app.song.user")
        return p2.evaluate(SNAPSHOT_JS)


def main():
    results = []
    for idx, title in enumerate(SONGS, 1):
        anon_wav = f"anon-{idx}.wav"
        anon_png = f"anon-{idx}.png"
        wav_bytes = wav_clip(title, None if PHOTOS else 30)

        with lab() as p:
            p.set_default_timeout(30000)
            p.click("#add")
            p.wait_for_function("importer.open")
            p.click('[data-tab="audio"]')
            p.set_input_files("#audioFile", {"name": anon_wav, "mimeType": "audio/wav", "buffer": wav_bytes})
            p.wait_for_function("!audioTools.hidden && original.readyState >= 1")
            assert p.input_value("#engine") == "mix"
            if PHOTOS:
                p.click("#fullAudio")
                assert p.evaluate("Math.abs(+document.getElementById('to').value-original.duration)<.11")
            p.click("#analyzeAudio")
            p.wait_for_function("!remap.hidden || importStatus.classList.contains('bad')", timeout=120000)
            assert p.input_value("#src"), f"{title}: empty draft ({p.inner_text('#importStatus')})"

            p.wait_for_function("!melodyMatch.hidden && !melodyMatch.textContent.includes('正在')", timeout=30000)
            match_text = p.inner_text("#melodyMatch").strip()
            matched = p.is_visible("#openMelody")
            if matched:
                assert title in match_text, f"{title}: matched wrong song -> {match_text}"
            print(title, match_text.splitlines()[:2], flush=True)

            flagged_at=None
            if PHOTOS and title=='Free Loop' and 'before' not in sys.argv:
                draft=p.input_value("#src")
                assert p.is_visible('#checkBass') and '较轻的单音' in p.inner_text('#bassHelp')
                p.click('#checkBass')
                flagged_at=p.inner_text('#draftHint')
                assert '0:01.6' in flagged_at, flagged_at
                p.click('#restDraft')
                assert p.is_hidden('#bassHelp') and p.is_visible('#sourceTone')
                assert '休止' in p.inner_text('#draftPitch')
                p.click('#undoPitch')
                assert p.is_visible('#checkBass') and p.input_value('#src')==draft

            # Save the recognized draft directly (never substitute built-in score)
            fitted = p.is_visible("#fitOutside")
            if fitted:
                p.click("#fitOutside")
                p.wait_for_function("rangeHelp.hidden")
            p.click("#save")
            p.wait_for_function("!importer.open && Wind.app.song.user")
            before = p.evaluate(SNAPSHOT_JS)
            assert p.evaluate("Wind.timing.info(Wind.app.song).type==='source'")
            assert all(n[0] is None or n[5] in range(1,13) for n in before["notes"])

            p.click("#output")
            p.wait_for_function("panel.open && !!document.getElementById('saveImage')")
            with p.expect_download(timeout=30000) as dl:
                p.click("#saveImage")
            png_bytes = dl.value.path().read_bytes()
            assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
            p.keyboard.press("Escape")
            p.wait_for_function("!panel.open")

        after = reimport_png_fresh(png_bytes, anon_png)
        assert before == after, {
            "title": title,
            "diff": [k for k in before if before[k] != after[k]],
        }
        assert abs(before["bpm"]-BASE[title])<.11 and matched, (title, before["bpm"],match_text)

        row = {
            "title": title,
            "anonFile": anon_wav,
            "draftGenerated": True,
            "fitOutside": fitted,
            "noteCount": len(before["notes"]),
            "velocityCount": len(before["velocities"] or []),
            "reviewedAt": flagged_at,
            "bpm": before["bpm"],
            "matched": matched,
            "matchText": match_text,
            "pngBytes": len(png_bytes),
            "roundtripOk": True,
        }
        results.append(row)
        print(row, flush=True)

    report = "audio-to-png-photos.json" if PHOTOS else "audio-to-png.json"
    (OUT / report).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("audio_to_png OK", flush=True)


if __name__ == "__main__":
    main()
