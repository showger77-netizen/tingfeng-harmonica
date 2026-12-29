"""Browser UI tests for dirty-editor discard confirmation, undo-to-clean & beforeunload."""
from browser_lab import lab
import io
import math
import struct
import wave


def make_wav(seconds=3.0, rate=22050):
    dest = io.BytesIO()
    with wave.open(dest, "wb") as wav:
        wav.setnchannels(1)
        wav.setframerate(rate)
        wav.setsampwidth(2)
        n = int(seconds * rate)
        vals = [round(12000.0 * math.sin(math.tau * (i / rate) * 440.0)) for i in range(n)]
        wav.writeframes(struct.pack("<" + "h" * n, *vals))
    return dest.getvalue()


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

        # 1. Clean open & close (both [data-close] and Esc) -> no confirm
        click("#add")
        wait("importer.open")
        click("#importer [data-close]")
        wait("!importer.open")
        assert not dialogs

        click("#add")
        wait("importer.open")
        p.keyboard.press("Escape")
        wait("!importer.open")
        assert not dialogs

        # 2. Load file without editing -> closes without confirm
        click("#add")
        wait("importer.open")
        click('[data-tab="file"]')
        p.set_input_files("#file", {"name": "clean.txt", "mimeType": "text/plain", "buffer": b"1 2 3 4 |"})
        wait("src.value.includes('1 2 3 4')")
        click("#importer [data-close]")
        wait("!importer.open")
        assert not dialogs

        # 3. Dirty #edit: cancel Esc & [data-close] keeps draft, undo back to original closes cleanly
        click("#edit")
        wait("importer.open && draftScore.querySelectorAll('[data-i]').length > 0")
        orig_src = p.input_value("#src")

        click('#draftScore [data-i="0"]')
        click('[data-correct="1"]')
        edited_src = p.input_value("#src")
        assert edited_src != orig_src

        # beforeunload must be active while dirty
        assert js("() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; }")

        action["accept"] = False
        dialogs.clear()
        p.keyboard.press("Escape")
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm"
        assert js("() => importer.open") and p.input_value("#src") == edited_src

        dialogs.clear()
        click("#importer [data-close]")
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm"
        assert js("() => importer.open") and p.input_value("#src") == edited_src

        # Undo back to original -> clean again, closes without confirm & beforeunload inactive
        click("#undoPitch")
        assert p.input_value("#src") == orig_src
        assert not js("() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; }")
        dialogs.clear()
        click("#importer [data-close]")
        wait("!importer.open")
        assert not dialogs

        # 4. Audio draft with manual edit: drop replacement cancelled keeps audio/undo; accepted replaces once
        click("#add")
        wait("importer.open")
        click('[data-tab="audio"]')
        js(
            """() => {
              Wind.audio.transcribe = async (_a, opt = {}) => {
                const notes = Array.from({ length: 8 }, (_, i) => ({ m: 60 + (i % 5), start: i * 0.3, end: i * 0.3 + 0.25 }));
                return { notes, ...Wind.audio.quantize(notes, 120, opt.meter || '4/4', opt.division || 4) };
              };
            }"""
        )
        p.set_input_files("#audioFile", {"name": "clip.wav", "mimeType": "audio/wav", "buffer": make_wav(3.0)})
        wait("!audioTools.hidden")
        click("#analyzeAudio")
        wait("!remap.hidden")
        audio_url = js("() => original.src")

        # Manual pitch edit makes draft dirty
        click('#draftScore [data-i="0"]')
        click('[data-correct="1"]')
        audio_edited_src = p.input_value("#src")

        action["accept"] = False
        dialogs.clear()
        js(
            r"""() => {
              const dt = new DataTransfer();
              dt.items.add(new File(["5 5 6 5 |"], "replace.txt", { type: "text/plain" }));
              window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, cancelable: true }));
            }"""
        )
        assert len(dialogs) == 1 and dialogs[0][0] == "confirm"
        assert js("() => original.src") == audio_url and p.input_value("#src") == audio_edited_src
        assert not p.is_disabled("#undoPitch")

        # Accept drop replacement -> single confirm, loads new file, closing afterward needs no confirm
        action["accept"] = True
        dialogs.clear()
        js(
            r"""() => {
              const dt = new DataTransfer();
              dt.items.add(new File(["5 5 6 5 |"], "replace.txt", { type: "text/plain" }));
              window.dispatchEvent(new DragEvent("drop", { dataTransfer: dt, cancelable: true }));
            }"""
        )
        wait("src.value.includes('5 5 6 5')")
        assert len(dialogs) == 1
        assert js("() => !original.hasAttribute('src')")
        dialogs.clear()
        click("#importer [data-close]")
        wait("!importer.open")
        assert not dialogs

        # 5. Normal save (#save) closes cleanly without confirm or beforeunload
        click("#add")
        wait("importer.open")
        click('[data-tab="text"]')
        p.fill("#name", "手改保存曲")
        p.fill("#src", "1 2 3 4 |")
        dialogs.clear()
        click("#save")
        wait("!importer.open && Wind.app.song.user")
        assert not dialogs
        assert not js("() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; }")

        print("dirty_editor OK", flush=True)


if __name__ == "__main__":
    main()
