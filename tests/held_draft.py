"""Browser UI tests for held-draft discard confirmation, cancel, resume, and accept paths."""
from browser_lab import lab
import io
import math
import struct
import wave


def make_long_wav(seconds=11.0, rate=22050):
    pitches = [67, 71, 74, 72, 43, 67, 71, 76, 74, 59, 67, 72, 74, 71, 67, 69, 71, 72, 74, 72, 71, 67]
    step_samples = int(rate * 0.5)
    total_notes = max(len(pitches), int(math.ceil(seconds / 0.5)))
    dest = io.BytesIO()
    with wave.open(dest, "wb") as wav:
        wav.setnchannels(1)
        wav.setframerate(rate)
        wav.setsampwidth(2)
        for idx in range(total_notes):
            m = pitches[idx % len(pitches)]
            f = 440.0 * (2.0 ** ((m - 69) / 12.0))
            vals = []
            for i in range(step_samples):
                t = i / rate
                env = min(1.0, t * 80.0, max(0.0, (0.47 - t) * 22.0))
                vals.append(round(env * (14000.0 * math.sin(math.tau * t * f))))
            wav.writeframes(struct.pack("<" + "h" * len(vals), *vals))
    return dest.getvalue()


def setup_held_draft(p):
    js, wait, click = p.evaluate, p.wait_for_function, p.click
    click("#add")
    wait("importer.open")
    click('[data-tab="audio"]')

    stub_notes = [
        {"m": 67 + (i % 5), "start": 0.2 + i * 0.5, "end": 0.65 + i * 0.5}
        for i in range(19)
    ]
    stub_notes[4]["m"] = 43
    js(
        """notes => {
          Wind.audio.transcribe = async (_audio, opt = {}) => {
            const copy = notes.map(n => ({ ...n }));
            return { notes: copy, ...Wind.audio.quantize(copy, 120, opt.meter || '4/4', opt.division || 4) };
          };
          Wind.melodySearch.find = async () => ({ id: 'sky', index: 0, matches: 16, span: 9.0, bpm: 118 });
        }""",
        stub_notes,
    )
    p.set_input_files("#audioFile", {"name": "held-source.wav", "mimeType": "audio/wav", "buffer": make_long_wav(11.0)})
    wait("!audioTools.hidden")
    click("#analyzeAudio")
    wait("!remap.hidden && !melodyMatch.hidden && !!document.getElementById('openMelody')")

    # Edit draft pitch & scroll so we can verify full preservation across cancel/resume
    click('#draftScore [data-i="0"]')
    click('[data-correct="1"]')
    revised_src = p.input_value("#src")
    audio_url = js("() => original.src")
    js("() => { document.querySelector('#importer .dialog-body').scrollTop = 120; }")

    click("#openMelody")
    wait("!importer.open && Wind.app.song.id === 'sky'")
    assert "返回识别稿" in p.inner_text("#add")
    return revised_src, audio_url


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(10000)

        dialogs = []
        action = {"accept": False}

        def on_dialog(d):
            dialogs.append((d.type, d.message))
            if action["accept"]:
                d.accept()
            else:
                d.dismiss()

        p.on("dialog", on_dialog)

        revised_src, audio_url = setup_held_draft(p)

        # 1. Cancel #edit -> draft, audio URL and "返回识别稿" remain untouched
        click("#play")
        wait("Wind.app.player.playing")
        action["accept"] = False
        dialogs.clear()
        click("#edit")
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm", dialogs
        assert js("() => !importer.open")
        assert js("Wind.app.player.playing"), "Cancel must not pause the current song"
        assert js("() => original.src") == audio_url
        assert p.input_value("#src") == revised_src
        assert "返回识别稿" in p.inner_text("#add")

        # 2. Cancel drop of a new file -> no importer open, draft preserved
        dialogs.clear()
        js(
            """() => {
              const dt = new DataTransfer();
              dt.items.add(new File(['1 2 3 4 |'], 'other.txt', { type: 'text/plain' }));
              window.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, cancelable: true }));
            }"""
        )
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm", dialogs
        assert js("() => !importer.open")
        assert js("() => original.src") == audio_url and p.input_value("#src") == revised_src

        # 3. Cancel paste of an image -> no importer open, draft preserved
        dialogs.clear()
        js(
            """() => {
              const dt = new DataTransfer();
              dt.items.add(new File([new Uint8Array([137, 80, 78, 71])], 'clip.png', { type: 'image/png' }));
              const ev = new ClipboardEvent('paste', { clipboardData: dt, cancelable: true });
              window.dispatchEvent(ev);
            }"""
        )
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm", dialogs
        assert js("() => !importer.open")
        assert js("() => original.src") == audio_url and p.input_value("#src") == revised_src

        # 4. Cancel #online -> #noMatch -> #panel stays open, draft preserved
        dialogs.clear()
        click("#online")
        wait("panel.open && !!document.getElementById('noMatch')")
        click("#noMatch")
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm", dialogs
        assert js("() => panel.open && !importer.open")
        assert js("() => original.src") == audio_url and p.input_value("#src") == revised_src
        p.keyboard.press("Escape")
        wait("!panel.open")

        # 5. Click #add ("返回识别稿") -> NO confirm, resumes exact draft, audio & scroll position
        dialogs.clear()
        click("#add")
        wait("importer.open")
        assert not dialogs, f"Resume must not show confirm: {dialogs}"
        assert p.input_value("#src") == revised_src
        assert js("() => original.src") == audio_url
        assert js("() => document.querySelector('#importer .dialog-body').scrollTop >= 80")

        # Hold draft again, then ACCEPT #edit -> clears draft and opens 'sky' in editor
        click("#openMelody")
        wait("!importer.open")
        action["accept"] = True
        dialogs.clear()
        click("#edit")
        wait("importer.open")
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm", dialogs
        assert "导入转谱" in p.inner_text("#importTitle") or "编辑曲谱" in p.inner_text("#importTitle")
        assert "导入转谱" in p.inner_text("#add")
        assert js("() => !original.hasAttribute('src')")
        assert p.input_value("#src") != revised_src
        click("#importer [data-close]")
        wait("!importer.open")

        # 6. Second held draft -> ACCEPT new dropped file -> opens importer with new file content
        revised_src2, _ = setup_held_draft(p)
        action["accept"] = True
        dialogs.clear()
        js(
            r"""() => {
              const dt = new DataTransfer();
              dt.items.add(new File(["1 2 3 4 | 5 6 7 1' |"], 'new-drop.txt', { type: 'text/plain' }));
              window.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, cancelable: true }));
            }"""
        )
        wait("importer.open && src.value.includes('1 2 3 4')")
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm", dialogs
        assert "导入转谱" in p.inner_text("#add")
        assert js("() => !original.hasAttribute('src')")
        assert "held-source.wav" not in (js("() => localStorage.getItem('wind12.studio.v2')") or "")

        click("#importer [data-close]")
        wait("!importer.open")
        print("held_draft OK", flush=True)


if __name__ == "__main__":
    main()
