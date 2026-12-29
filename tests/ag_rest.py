"""Browser acceptance test for #restDraft (turn cross-bar tie into rest, source audition,
undo, remap preserving rest & pitch edits, 320px layout, and saving with 'source' clock)."""
import io
import math
import struct
import wave

from browser_lab import lab, OUT


def make_scale_wav(seconds=6.5, rate=22050):
    """Build a simple synthetic C-major scale WAV (>= 6s) with no library song content."""
    pitches = [60, 62, 64, 65, 67, 65, 64, 62, 60, 64, 67, 72, 67]
    step = int(rate * 0.5)
    total = max(len(pitches), int(math.ceil(seconds / 0.5)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setframerate(rate)
        wav.setsampwidth(2)
        for idx in range(total):
            m = pitches[idx % len(pitches)]
            f = 440.0 * (2.0 ** ((m - 69) / 12.0))
            samples = []
            for i in range(step):
                t = i / rate
                env = min(1.0, t * 60.0, max(0.0, (0.47 - t) * 20.0))
                samples.append(round(env * (12000.0 * math.sin(math.tau * t * f) + 1800.0 * math.sin(math.tau * t * 2.0 * f))))
            wav.writeframes(struct.pack("<" + "h" * len(samples), *samples))
    return buf.getvalue()


def main():
    with lab(1366, 850) as p:
        js, wait, click = p.evaluate, p.wait_for_function, p.click
        p.set_default_timeout(10000)

        click("#add")
        wait("importer.open")
        click('[data-tab="audio"]')

        # At 120 BPM (0.5s/beat), 4/4 bar = 2.0s:
        # Note 1 (m=62, 1.5s..2.5s) crosses bar 1 -> bar 2 as a tie (1 beat + 1 beat).
        stub_notes = [
            {"m": 60, "start": 0.0, "end": 1.5},
            {"m": 62, "start": 1.5, "end": 2.5},
            {"m": 64, "start": 2.5, "end": 3.5},
            {"m": 65, "start": 3.5, "end": 4.5},
            {"m": 67, "start": 4.5, "end": 5.5},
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
                const copy = notes.map((n,i) => ({ ...n, velocity:50+10*i }));
                return {
                  notes: copy,
                  ...Wind.audio.quantize(copy, 120, opt.meter || '4/4', opt.division || 4),
                };
              };
            }""",
            stub_notes,
        )

        p.set_input_files("#audioFile", {"name": "scale.wav", "mimeType": "audio/wav", "buffer": make_scale_wav(6.5)})
        wait("!audioTools.hidden")
        p.select_option("#engine", "solo")
        p.uncheck("#estimate")
        p.fill("#speed", "120")
        click("#analyzeAudio")
        wait("!remap.hidden && draftScore.querySelectorAll('[data-i]').length >= 6")

        # Locate the cross-bar tie tail cell (bar 1 -> bar 2) and the following note
        tie_info = js(
            """() => {
              const ns = Wind.parse(src.value, 60 + key.selectedIndex + 12 * +octave.value, meter.value);
              const tail = ns.findIndex(n => n.hold && n.measure === 2);
              const head = tail - 1;
              const after = ns.findIndex((n, i) => i > tail && n.m != null && !n.hold);
              return {
                head, tail, after,
                headBeat: ns[head]?.beat,
                tailBeat: ns[tail]?.beat,
                totalLen: (ns[head]?.len || 0) + (ns[tail]?.len || 0),
                afterMidi: ns[after]?.m,
              };
            }"""
        )
        assert tie_info["tail"] > 0 and tie_info["head"] == tie_info["tail"] - 1, tie_info
        assert abs(tie_info["totalLen"] - 2.0) < 1e-4, tie_info

        # 1. Raise semitone (+1) on the note after the tie
        click(f'#draftScore [data-i="{tie_info["after"]}"]')
        wait("!noteTools.hidden")
        click('[data-correct="1"]')
        raised_midi = js(
            "idx => Wind.parse(src.value, 60 + key.selectedIndex + 12 * +octave.value, meter.value)[idx].m",
            tie_info["after"],
        )
        assert raised_midi == tie_info["afterMidi"] + 1, (raised_midi, tie_info)

        # 2. Select the cross-bar tie tail cell, audition source, then click #restDraft
        click(f'#draftScore [data-i="{tie_info["tail"]}"]')
        wait("!noteTools.hidden && !sourceTone.hidden && !restDraft.hidden")
        click("#sourceTone")
        clips = js("window.__heardClips")
        assert len(clips) == 1 and 1.25 <= clips[0][0] <= 1.55 and 2.45 <= clips[0][1] <= 2.75, clips

        click("#restDraft")
        rest_state = js(
            """([h, t]) => {
              const ns = Wind.parse(src.value, 60 + key.selectedIndex + 12 * +octave.value, meter.value);
              return {
                headM: ns[h]?.m, tailM: ns[t]?.m,
                headLen: ns[h]?.len, tailLen: ns[t]?.len,
                pitch: draftPitch.textContent,
                sourceVisible: !sourceTone.hidden,
              };
            }""",
            [tie_info["head"], tie_info["tail"]],
        )
        assert rest_state["headM"] is None and rest_state["tailM"] is None, rest_state
        assert abs((rest_state["headLen"] + rest_state["tailLen"]) - tie_info["totalLen"]) < 1e-4, rest_state
        assert "休止" in rest_state["pitch"], rest_state
        assert rest_state["sourceVisible"] is True, rest_state

        # Can still listen to original audio after turning into rest
        click("#sourceTone")
        clips = js("window.__heardClips")
        assert len(clips) == 2 and 1.25 <= clips[1][0] <= 1.55 and 2.45 <= clips[1][1] <= 2.75, clips

        # 3. Undo restores the tied note while keeping the earlier semitone edit
        click("#undoPitch")
        undo_state = js(
            """([h, t, a]) => {
              const ns = Wind.parse(src.value, 60 + key.selectedIndex + 12 * +octave.value, meter.value);
              return { headM: ns[h]?.m, tailM: ns[t]?.m, tailHold: !!ns[t]?.hold, afterM: ns[a]?.m };
            }""",
            [tie_info["head"], tie_info["tail"], tie_info["after"]],
        )
        assert undo_state["headM"] is not None and undo_state["tailM"] == undo_state["headM"], undo_state
        assert undo_state["tailHold"] is True and undo_state["afterM"] == raised_midi, undo_state

        # Turn into rest again before remap & layout check
        click("#restDraft")
        assert js(
            "([h, t]) => { const ns = Wind.parse(src.value, 60 + key.selectedIndex + 12 * +octave.value, meter.value); return ns[h]?.m === null && ns[t]?.m === null; }",
            [tie_info["head"], tie_info["tail"]],
        )

        # 4. #remap preserves both the rest and the other note's +1 semitone edit
        p.select_option("#grid", "2")
        click("#remap")
        wait("!remap.hidden")
        after_remap = js(
            """([h, t, a]) => {
              const ns = Wind.parse(src.value, 60 + key.selectedIndex + 12 * +octave.value, meter.value);
              return { headM: ns[h]?.m, tailM: ns[t]?.m, afterM: ns[a]?.m };
            }""",
            [tie_info["head"], tie_info["tail"], tie_info["after"]],
        )
        assert after_remap["headM"] is None and after_remap["tailM"] is None, after_remap
        assert after_remap["afterM"] == raised_midi, after_remap

        # 5. 320px viewport has no horizontal overflow
        p.set_viewport_size({"width": 320, "height": 740})
        p.wait_for_timeout(180)
        click(f'#draftScore [data-i="{tie_info["tail"]}"]')
        assert p.is_visible('#restDraft') and p.is_disabled('#restDraft')
        click("#sourceTone")
        assert js("window.__heardClips.at(-1)") == clips[0]
        p.locator("#noteTools").screenshot(path=OUT/"rest-mobile.png")
        click(f'#draftScore [data-i="{tie_info["after"]}"]')
        click("#sourceTone")
        assert abs(js("window.__heardClips.at(-1)[0]") - 2.47) < .001
        overflow = js(
            """() => ['#importer', '.import-body', '#noteTools', '#draftScore'].filter(s => {
              const el = document.querySelector(s);
              return el && el.scrollWidth > el.clientWidth + 2;
            })"""
        )
        assert not overflow, f"320px overflow: {overflow}"
        p.set_viewport_size({"width": 1366, "height": 850})

        # 6. Save and verify timing clock remains 'source'
        p.fill("#name", "休止校对基础练习")
        click("#save")
        wait("!importer.open && Wind.app.song.user")
        saved = js(
            """() => ({
              clockType: Wind.timing.info(Wind.app.song).type,
              timingKind: Wind.app.song.timing?.[1] ?? null,
              nextTime: Wind.app.player.plan.clock.at(5),
              dynamics: Wind.app.song.velocities,
              duration: Wind.app.player.plan.clock.total,
              rests: Wind.app.notes.filter(n => n.m === null).length,
            })"""
        )
        assert saved["clockType"] == "source" and saved["timingKind"] == "source", saved
        assert saved["rests"] >= 2, saved
        assert saved["dynamics"] == [50,70,80,90], saved
        assert abs(saved["nextTime"]-2.5)<.001 and abs(saved["duration"]-5.5)<.001, saved

        print("PASS ag_rest", flush=True)


if __name__ == "__main__":
    main()
