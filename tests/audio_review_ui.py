"""Browser UI tests for audio-review bass outlier checking, audio clip playback, undo & 320px layout."""
from browser_lab import lab
import io
import math
import struct
import wave


def make_long_wav(seconds=11.0, rate=22050):
    """Build a >=10s real mono PCM WAV so audio range & melodySearch span checks pass."""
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
                vals.append(round(env * (14000.0 * math.sin(math.tau * t * f) + 2000.0 * math.sin(math.tau * t * 2.0 * f))))
            wav.writeframes(struct.pack("<" + "h" * len(vals), *vals))
    return dest.getvalue()


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(10000)

        click("#add")
        wait("importer.open")
        click('[data-tab="audio"]')

        # 19 notes spanning 9.0s (>8s) with two bass bleed outliers (43 and 59) in 67..76 melody
        stub_notes = [
            {"m": 67, "start": 0.2, "end": 0.65},
            {"m": 71, "start": 0.7, "end": 1.15},
            {"m": 74, "start": 1.2, "end": 1.65},
            {"m": 72, "start": 1.7, "end": 2.15},
            {"m": 43, "start": 2.2, "end": 2.65},   # suspect 1
            {"m": 67, "start": 2.7, "end": 3.15},
            {"m": 71, "start": 3.2, "end": 3.65},
            {"m": 76, "start": 3.7, "end": 4.15},
            {"m": 74, "start": 4.2, "end": 4.65},
            {"m": 59, "start": 4.7, "end": 5.15},   # suspect 2
            {"m": 67, "start": 5.2, "end": 5.65},
            {"m": 72, "start": 5.7, "end": 6.15},
            {"m": 74, "start": 6.2, "end": 6.65},
            {"m": 71, "start": 6.7, "end": 7.15},
            {"m": 67, "start": 7.2, "end": 7.65},
            {"m": 69, "start": 7.7, "end": 8.15},
            {"m": 71, "start": 8.2, "end": 8.65},
            {"m": 72, "start": 8.7, "end": 9.15},
            {"m": 74, "start": 9.2, "end": 9.65},
        ]

        js(
            """notes => {
              window.__heardClips = [];
              const origClip = Wind.sound.testClip;
              Wind.sound.testClip = (buf, a, b) => {
                window.__heardClips.push([a, b, buf.length]);
                return origClip(buf, a, b);
              };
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

        # Upload real >=10s WAV and run real quantize in 'mix' mode
        p.set_input_files("#audioFile", {"name": "mix-test.wav", "mimeType": "audio/wav", "buffer": make_long_wav(11.0)})
        wait("!audioTools.hidden")
        p.select_option("#engine", "mix")
        p.uncheck("#estimate")
        p.fill("#speed", "120")
        click("#analyzeAudio")
        wait("!remap.hidden && !bassHelp.hidden")

        # 1. Banner appears with 2 suspects and non-destructive wording
        help_text = p.inner_text("#bassHelp")
        assert "2 处低音跳进" in help_text and "正常低音" in help_text, help_text
        assert p.is_visible("#checkBass")

        # 2. Check 320px mobile layout has no horizontal overflow
        p.set_viewport_size({"width": 320, "height": 740})
        p.wait_for_timeout(180)
        overflow = js(
            "() => ['#importer', '.import-body', '#bassHelp'].filter(s => {"
            "  const el = document.querySelector(s);"
            "  return el && el.scrollWidth > el.clientWidth + 2;"
            "})"
        )
        assert not overflow, f"320px overflow: {overflow}"
        p.set_viewport_size({"width": 1366, "height": 850})

        # 3. Click #checkBass -> selects 1st suspect, allows "听原声", "高八度", "撤销修改"
        click("#checkBass")
        wait("!noteTools.hidden && !sourceTone.hidden")
        first_idx = js("() => +draftScore.querySelector('.selected').dataset.i")
        click("#sourceTone")
        clips = js("() => window.__heardClips")
        assert len(clips) == 1 and 2.0 <= clips[0][0] <= 2.3 and 2.5 <= clips[0][1] <= 2.85, clips

        # Mark one bass event as a rest. The second one must keep its
        # position, and undo must restore both events and the time map.
        original_text=p.input_value("#src")
        click("#restDraft")
        wait("bassHelp.textContent.includes('1 处低音跳进') && !sourceRead.hidden")
        assert "休止" in p.inner_text("#draftPitch")
        click("#checkBass")
        assert js("+draftScore.querySelector('.selected').dataset.i") > first_idx
        click("#sourceTone")
        assert 4.5 < js("window.__heardClips.at(-1)[0]") < 4.75
        click("#undoPitch")
        wait("bassHelp.textContent.includes('2 处低音跳进') && !sourceRead.hidden")
        assert p.input_value("#src")==original_text

        # Click #checkBass again -> moves to 2nd suspect
        click("#checkBass")
        second_idx = js("() => +draftScore.querySelector('.selected').dataset.i")
        assert second_idx > first_idx, (first_idx, second_idx)

        # Fix 2nd suspect with "高八度" (+12): count drops from 2 to 1
        click('[data-correct="12"]')
        wait("bassHelp.textContent.includes('1 处低音跳进')")

        # Undo restores count back to 2
        click("#undoPitch")
        wait("bassHelp.textContent.includes('2 处低音跳进')")

        # 4. Tab switch hides #bassHelp on image tab and restores on audio tab
        click('[data-tab="image"]')
        wait("bassHelp.hidden")
        click('[data-tab="audio"]')
        wait("!bassHelp.hidden && bassHelp.textContent.includes('2 处低音跳进')")

        # 5. #remap recomputes cleanly
        p.select_option("#grid", "2")
        click("#remap")
        wait("!bassHelp.hidden && bassHelp.textContent.includes('2 处低音跳进')")

        # 6. Manual rhythm edit breaks syncMap.shape -> #bassHelp hides cleanly
        p.fill("#src", "1 2 3 4 |")
        wait("bassHelp.hidden")
        click("#remap")
        wait("!bassHelp.hidden")

        # 7. Real #openMelody -> holdDraft -> #add ("返回识别稿") resume() preserves #bassHelp
        js("() => { Wind.melodySearch.find = async () => ({ id: 'sky', index: 0, matches: 14, span: 9.0, bpm: 118 }); }")
        click("#analyzeAudio")
        wait("!remap.hidden && !bassHelp.hidden && !melodyMatch.hidden && !!document.getElementById('openMelody')")
        click("#openMelody")
        wait("!importer.open")
        assert "返回识别稿" in p.inner_text("#add")
        click("#add")
        wait("importer.open && !bassHelp.hidden && bassHelp.textContent.includes('2 处低音跳进')")

        # 8. Switching to 'solo' mode and re-analyzing hides #bassHelp
        p.select_option("#engine", "solo")
        click("#analyzeAudio")
        wait("!remap.hidden")
        assert p.is_hidden("#bassHelp"), "solo mode must not show bass bleed warning"

        # 9. Closing importer waits for close callback to clear original.src and #bassHelp
        click("#importer [data-close]")
        wait("!importer.open && !original.hasAttribute('src') && bassHelp.hidden && bassHelp.children.length === 0")

        print("audio_review_ui OK", flush=True)


if __name__ == "__main__":
    main()
