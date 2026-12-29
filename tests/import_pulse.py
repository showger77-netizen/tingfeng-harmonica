"""Browser UI regression tests for automatic half/double-pulse BPM alignment in audio import."""
from browser_lab import lab
import io
import math
import struct
import wave


def make_wav(seconds=20.0, rate=22050):
    n = int(seconds * rate)
    dest = io.BytesIO()
    with wave.open(dest, "wb") as wav:
        wav.setnchannels(1)
        wav.setframerate(rate)
        wav.setsampwidth(2)
        vals = [round(12000.0 * math.sin(math.tau * (i / rate) * 440.0)) for i in range(n)]
        wav.writeframes(struct.pack("<" + "h" * n, *vals))
    return dest.getvalue()


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(15000)

        notes = [
            {"m": 67 + (i % 7), "start": i * 0.52, "end": i * 0.52 + 0.44}
            for i in range(34)
        ]

        click("#add")
        wait("importer.open")
        click('[data-tab="audio"]')
        p.set_input_files("#audioFile", {"name": "pulse-test.wav", "mimeType": "audio/wav", "buffer": make_wav(20.0)})
        wait("!audioTools.hidden && original.readyState >= 1")
        p.fill("#from", "0")
        p.fill("#to", "20")

        # Helper to stub transcribe at `est_bpm` (with timing) and melodySearch.find
        def setup_stubs(est_bpm, match_obj, delay=False):
            js(
                """([ns, bpm, match, delay]) => {
                  window.__lateMatchDone = false;
                  window.__releaseMatch = null;
                  Wind.audio.transcribe = async (_audio, opt = {}) => {
                    const copy = ns.map(n => ({ ...n }));
                    const usedBpm = opt.bpm || bpm;
                    const q = Wind.audio.quantize(copy, usedBpm, opt.meter || '4/4', opt.division || 4);
                    if (!q.timing) throw Error('Expected timing on quantized draft');
                    return { notes: copy, ...q };
                  };
                  Wind.melodySearch.find = async (_heard,{signal}) => {
                    window.__matchSignal=signal;
                    if (delay) await new Promise(r => {window.__releaseMatch=r});
                    window.__lateMatchDone = true;
                    return match;
                  };
                }""",
                [notes, est_bpm, match_obj, delay],
            )

        # 1. #estimate checked: 59 BPM aligns to matched sky 118 BPM
        p.check("#estimate")
        setup_stubs(59, {"id": "sky", "index": 0, "matches": 30, "span": 16.5, "bpm": 118})
        click("#analyzeAudio")
        wait("!remap.hidden && !melodyMatch.hidden && !!document.getElementById('openMelody')")
        wait("Math.abs(Number(speed.value) - 118) < 1")

        # 2. #estimate checked: 136 BPM aligns to matched song-always-love-you 68 BPM
        setup_stubs(136, {"id": "song-always-love-you", "index": 0, "matches": 30, "span": 16.5, "bpm": 68})
        click("#analyzeAudio")
        wait("!remap.hidden && !melodyMatch.hidden && !!document.getElementById('openMelody')")
        wait("Math.abs(Number(speed.value) - 68) < 1")

        # 3. #estimate unchecked with manual 136 BPM -> keeps 136 BPM despite 68 BPM match
        p.uncheck("#estimate")
        p.fill("#speed", "136")
        click("#analyzeAudio")
        wait("!remap.hidden && !melodyMatch.hidden && !!document.getElementById('openMelody')")
        assert abs(float(p.input_value("#speed")) - 136) < 0.01, p.input_value("#speed")

        # 4. No match -> keeps estimated 59 BPM
        p.check("#estimate")
        setup_stubs(59, None)
        click("#analyzeAudio")
        wait("!remap.hidden && !melodyMatch.hidden && !melodyMatch.textContent.includes('正在')")
        assert not p.locator("#openMelody").count()
        assert abs(float(p.input_value("#speed")) - 59) < 0.01, p.input_value("#speed")

        # 5. A slowdown must keep its measured tempo. Too few notes, a
        # short fragment or unrelated metrical evidence must not force a fit.
        for est, candidate, count, span, expected in [(136,34,30,16.5,34),(135,67.99,14,16,135),
                                                       (136,68,18,8.5,136),(95,82,30,16,95)]:
            setup_stubs(est, {"id":"song-always-love-you","index":0,"matches":count,"span":span,"bpm":candidate})
            click("#analyzeAudio")
            wait("window.__lateMatchDone && !remap.disabled && !melodyMatch.hidden")
            assert float(p.input_value("#speed"))==expected

        # 6. Click stop, then release a stale lookup that ignores its abort.
        sky = {"id": "sky", "index": 0, "matches": 30, "span": 16.5, "bpm": 118}
        setup_stubs(59,sky,True)
        draft = p.input_value("#src")
        click("#analyzeAudio")
        wait("!!window.__releaseMatch && !audioProgress.hidden")
        click("#analyzeAudio")
        assert js("__matchSignal.aborted && melodyMatch.hidden && audioProgress.hidden")
        js("window.__releaseMatch()")
        wait("window.__lateMatchDone")
        assert p.input_value("#src")==draft and p.input_value("#speed")=="95"

        # 7. Editing #src while melodySearch.find is in flight -> late match must NOT overwrite user edit
        setup_stubs(59,sky,True)
        click("#analyzeAudio")
        wait("!!window.__releaseMatch")
        p.fill("#src", "1 2 3 4 |")
        assert js("__matchSignal.aborted")
        js("window.__releaseMatch()")
        wait("window.__lateMatchDone")
        assert p.input_value("#src") == "1 2 3 4 |"
        assert p.input_value("#speed")=="95" and p.is_hidden("#melodyMatch")

        # 8. Normal aligned flow + #remap + #save
        setup_stubs(59,sky)
        click("#analyzeAudio")
        wait("!remap.hidden && Math.abs(Number(speed.value) - 118) < 1")
        p.select_option("#grid", "2")
        click("#remap")
        wait("!remap.hidden")
        click("#save")
        wait("!importer.open && Wind.app.song.user")
        got=js("Wind.app.player.plan.sequence.filter(s=>s.n.m!=null&&!s.continued).map(s=>[s.n.m,s.time])")
        assert len(got)==len(notes)
        assert all(m==n["m"] and abs(t-n["start"])<.00001 for (m,t),n in zip(got,notes))
        assert js("Wind.app.session.bpm===118 && Wind.timing.info(Wind.app.song).type==='source'")

        print("import_pulse OK", flush=True)


if __name__ == "__main__":
    main()
