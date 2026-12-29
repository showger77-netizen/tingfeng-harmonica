"""Browser UI tests for async import cancellation, tab switching, file replacement & stale-promise isolation."""
from browser_lab import lab
import io
import math
import struct
import wave


def make_long_wav(seconds=10.5, rate=22050):
    pitches = [67, 71, 74, 72, 43, 67, 71, 76, 74, 59, 67, 72, 74, 71, 67, 69, 71, 72, 74, 72, 71]
    step_samples = int(rate * 0.5)
    dest = io.BytesIO()
    with wave.open(dest, "wb") as wav:
        wav.setnchannels(1)
        wav.setframerate(rate)
        wav.setsampwidth(2)
        for m in pitches[: int(math.ceil(seconds / 0.5))]:
            f = 440.0 * (2.0 ** ((m - 69) / 12.0))
            vals = [
                round(min(1.0, (i / rate) * 80.0, max(0.0, (0.47 - i / rate) * 22.0)) * 14000.0 * math.sin(math.tau * (i / rate) * f))
                for i in range(step_samples)
            ]
            wav.writeframes(struct.pack("<" + "h" * len(vals), *vals))
    return dest.getvalue()


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(10000)

        click("#add")
        wait("importer.open")
        click('[data-tab="audio"]')

        good_notes = [
            {"m": 67, "start": 0.2, "end": 0.65},
            {"m": 71, "start": 0.7, "end": 1.15},
            {"m": 74, "start": 1.2, "end": 1.65},
            {"m": 72, "start": 1.7, "end": 2.15},
            {"m": 43, "start": 2.2, "end": 2.65},
            {"m": 67, "start": 2.7, "end": 3.15},
            {"m": 71, "start": 3.2, "end": 3.65},
            {"m": 76, "start": 3.7, "end": 4.15},
            {"m": 74, "start": 4.2, "end": 4.65},
            {"m": 59, "start": 4.7, "end": 5.15},
            {"m": 67, "start": 5.2, "end": 5.65},
            {"m": 72, "start": 5.7, "end": 6.15},
            {"m": 74, "start": 6.2, "end": 6.65},
            {"m": 71, "start": 6.7, "end": 7.15},
            {"m": 67, "start": 7.2, "end": 7.65},
            {"m": 69, "start": 7.7, "end": 8.15},
            {"m": 71, "start": 8.2, "end": 8.65},
            {"m": 72, "start": 8.7, "end": 9.15},
        ]

        # 1. First recognition succeeds cleanly
        js(
            """notes => {
              Wind.melodySearch.find = async () => ({ id: 'sky', index: 0, matches: 16, span: 9.0, bpm: 118 });
              Wind.audio.transcribe = async (_audio, opt = {}) => {
                const copy = notes.map(n => ({ ...n }));
                return { notes: copy, ...Wind.audio.quantize(copy, 120, opt.meter || '4/4', opt.division || 4) };
              };
            }""",
            good_notes,
        )
        p.set_input_files("#audioFile", {"name": "first.wav", "mimeType": "audio/wav", "buffer": make_long_wav(10.5)})
        wait("!audioTools.hidden")
        p.select_option("#engine", "mix")
        p.uncheck("#estimate")
        p.fill("#speed", "120")
        click("#analyzeAudio")
        wait("!remap.hidden && !bassHelp.hidden && !melodyMatch.hidden")
        first_src = p.input_value("#src")

        # 2. Re-recognize with delayed promise & delayed progress that STILL fires after abort
        js(
            r"""() => {
              window.__staleTranscribeSettled = false;
              window.__staleProgressFired = false;
              Wind.audio.transcribe = async (_audio, opt = {}) => {
                await new Promise(r => {window.settleOldTake = r;});
                window.__staleProgressFired = true;
                opt.progress?.(0.77);
                await Promise.resolve();
                window.__staleTranscribeSettled = true;
                const badNotes = Array.from({ length: 16 }, (_, i) => ({ m: 60, start: i * 0.5, end: i * 0.5 + 0.4 }));
                return { notes: badNotes, ...Wind.audio.quantize(badNotes, 90, '4/4', 4) };
              };
            }"""
        )
        click("#analyzeAudio")
        wait("analyzeAudio.textContent === '停止识别' && remap.disabled === true && !audioProgress.hidden")
        # Manual stop immediately restores buttons & preserves previous draft
        click("#analyzeAudio")
        wait("analyzeAudio.textContent === '开始识别' && remap.disabled === false && audioProgress.hidden")
        assert p.input_value("#src") == first_src
        assert "已停止识别" in p.inner_text("#importStatus")

        # Wait until stale progress & resolve have both fired -> must NOT overwrite UI
        js("settleOldTake()")
        wait("window.__staleProgressFired && window.__staleTranscribeSettled")
        assert p.input_value("#src") == first_src
        assert p.is_hidden("#audioProgress")
        assert p.inner_text("#analyzeAudio") == "开始识别"
        assert "77%" not in p.inner_text("#importStatus")

        # Previous successful notes can still be remapped
        p.select_option("#grid", "2")
        click("#remap")
        wait("!bassHelp.hidden && bassHelp.textContent.includes('2 处低音跳进')")
        remapped_src = p.input_value('#src')

        # 3. Tab switch during active delayed transcribe -> stale result ignored; switching back keeps draft & bassHelp
        js("() => { window.__staleTranscribeSettled = false; }")
        click("#analyzeAudio")
        wait("analyzeAudio.textContent === '停止识别'")
        click('[data-tab="text"]')
        wait("audioTab.hidden && !textTab.hidden && analyzeAudio.textContent === '开始识别'")
        js("settleOldTake()")
        wait("window.__staleTranscribeSettled")
        assert p.input_value("#src") == remapped_src
        assert p.is_hidden("#audioProgress")
        click('[data-tab="audio"]')
        wait("!audioTab.hidden && !bassHelp.hidden && bassHelp.textContent.includes('2 处低音跳进')")
        click('#draftScore [data-i="0"]')
        wait("!sourceTone.hidden")
        # A correction made while the previous file is processing wins.
        js("window.__staleTranscribeSettled=false")
        click("#analyzeAudio")
        wait("analyzeAudio.textContent === '停止识别'")
        click('[data-correct="1"]')
        manual=p.input_value("#src")
        assert manual!=remapped_src
        js("settleOldTake()")
        wait("window.__staleTranscribeSettled")
        assert p.input_value("#src")==manual and p.is_hidden('#audioProgress')

        # 4. Replace with a new file (delayed readFile): clears ALL old audio/match/bassHelp state immediately,
        # and stale readFile resolving after a newer file does not overwrite the newer file
        js(
            r"""() => {
              const origRead = Wind.files.readFile;
              let call = 0;
              Wind.files.readFile = async file => {
                const c = ++call;
                if (c === 1) {
                  await new Promise(r => {window.settleOldFile = r;});
                  window.__staleFileDone = true;
                  return { title: '旧文件不应出现', author: '', tracks: [{ name: 'T1', text: '7 7 7 7 |', bpm: 60, meter: '4/4', root: 60, source: 'stale' }] };
                }
                return origRead(file);
              };
            }"""
        )
        p.click('[data-tab="file"]')
        from browser_lab import expect_discard
        dialogs=expect_discard(p)
        p.set_input_files("#file", {"name": "slow-old.txt", "mimeType": "text/plain", "buffer": b"1 1 1 1 |"})
        assert len(dialogs)==1,dialogs
        # Old audio state must be completely gone right away
        assert js("() => !original.hasAttribute('src') && audioTools.hidden && bassHelp.hidden && melodyMatch.hidden && remap.hidden")
        # Immediately replace with a fast newer file before slow-old.txt resolves
        p.set_input_files("#file", {"name": "fast-new.txt", "mimeType": "text/plain", "buffer": b"1 2 3 4 | 5 6 7 1' |"})
        wait("src.value.includes('1 2 3 4')")
        js("settleOldFile()")
        wait("window.__staleFileDone")
        assert "1 2 3 4" in p.input_value("#src") and "7 7 7 7" not in p.input_value("#src")
        assert p.input_value("#name") != "旧文件不应出现"

        # 5. Image read aborted by closing & reopening importer -> stale PNG result ignored
        js(
            r"""() => {
              Wind.picture.read = async () => {
                await new Promise(r => {window.settleOldPic = r;});
                window.__stalePicDone = true;
                return { name: '幽灵图片', author: '', src: '6 6 6 6 |', root: 60, meter: '4/4', bpm: 88, count: 4, pageCount: 1 };
              };
            }"""
        )
        p.click('[data-tab="image"]')
        p.set_input_files("#imageFile", {"name": "delayed.png", "mimeType": "image/png", "buffer": bytes([137, 80, 78, 71, 13, 10, 26, 10])})
        click("#importer [data-close]")
        wait("!importer.open")
        click("#add")
        wait("importer.open")
        js("settleOldPic()")
        wait("window.__stalePicDone")
        assert p.input_value("#src") == "" and p.input_value("#name") == ""

        print("import_cancel OK", flush=True)


if __name__ == "__main__":
    main()
