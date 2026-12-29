"""Verify bounce.render 2s suspend / 0.25s lookahead boundaries, ties, rests & 0.75x A-B export."""
import json
import sys
from browser_lab import lab, OUT


def main():
    with lab() as page:
        page.set_default_timeout(30000)

        # 1. Synthetic 60 BPM score hitting exact 2.25s & 4.25s boundaries, cross-2s/4s/6s/8s ties & 3.25s rest
        res1 = page.evaluate(
            """async () => {
              const W = Wind;
              await W.instruments.prepare();
              const src = "1:2.25 3:1.75~ | 3:0.25 5:3.75~ | 5:0.75 0:3.25 | 6:4 |";
              const ns = W.arrange(W.parse(src, 60, '4/4'), 0);
              const song = { id: 'u-boundary', user: true, name: 'boundary', root: 60, meter: '4/4', bpm: 60, src };
              const opts = {
                song, root: 60, shift: 0, meter: '4/4', bpm: 60,
                pickup: false, repeat: null, includeIntro: false,
                sound: 'reed', expressive: false, lead: 88, backing: 55, volume: 62,
              };
              const plan = W.sound.timeline(ns, opts);
              const part = W.ensemble.arrange(ns, opts, plan);

              const expectedLead = [
                { m: 60, beat: 0.0, dur: 2.25 },
                { m: 64, beat: 2.25, dur: 2.00 },
                { m: 67, beat: 4.25, dur: 4.50 },
                { m: 69, beat: 12.0, dur: 4.00 },
              ];

              const reedCalls = [], bandCalls = [];
              const origReed = W.instruments.reed;
              const origBand = W.instruments.accompaniment;
              W.instruments.reed = (...args) => {
                reedCalls.push({ m: args[1], when: args[2], len: args[3] });
                return origReed(...args);
              };
              W.instruments.accompaniment = (...args) => {
                bandCalls.push({ voice: args[1].voice || 'piano', m: args[1].m, when: args[2], len: args[3] });
                return origBand(...args);
              };

              let buf;
              try {
                buf = await W.bounce.render(plan, part, opts);
              } finally {
                W.instruments.reed = origReed;
                W.instruments.accompaniment = origBand;
              }

              // Measure the lead separately. A prominent piano chord in the
              // full mix could conceal an interrupted sustained note.
              const solo = await W.bounce.render(plan, part, {...opts, backing:0});
              const l = buf.getChannelData(0), r = buf.getChannelData(1), sr = buf.sampleRate;
              let nonFinite = 0;
              for (let i = 0; i < l.length; i++) {
                if (!Number.isFinite(l[i]) || !Number.isFinite(r[i])) { nonFinite++; break; }
              }
              const rmsDb = (t0, t1, source=buf) => {
                const l = source.getChannelData(0), r = source.getChannelData(1);
                const a = Math.max(0, Math.floor(t0 * sr)), b = Math.min(l.length, Math.floor(t1 * sr));
                let sum = 0;
                for (let i = a; i < b; i++) sum += 0.5 * (l[i] * l[i] + r[i] * r[i]);
                return 10 * Math.log10(Math.max(1e-12, sum / Math.max(1, b - a)));
              };
              const wav = W.bounce.wave(buf);
              const minDb = (src, a, n) => Math.min(...Array.from({length:n},(_,i)=>rmsDb(a+i*.025,a+(i+1)*.025,src)));
              return {
                expectedLead,
                reedCalls,
                bandCount: bandCalls.length,
                bandInRest: bandCalls.filter(e => e.when >= 8.74 && e.when < 12.0).length,
                nonFinite,
                dbAcross2s: minDb(solo,1.8,16),
                dbAcross4sTie: minDb(solo,3.8,16),
                dbAcross6sTie: minDb(solo,5.8,16),
                dbAcross8sTie: minDb(solo,7.8,16),
                dbInLongRest: minDb(buf,9.2,88),
                wavHeader: String.fromCharCode(...wav.slice(0, 4)),
                duration: buf.duration,
              };
            }"""
        )

        assert res1["nonFinite"] == 0, res1
        assert res1["wavHeader"] == "RIFF" and res1["duration"] > 16.0, res1
        assert len(res1["reedCalls"]) == len(res1["expectedLead"]) == 4, res1["reedCalls"]
        for exp, got in zip(res1["expectedLead"], res1["reedCalls"]):
            assert got["m"] == exp["m"], (exp, got)
            assert abs(got["when"] - exp["beat"]) < 1e-6, (exp, got)
            # The plain reed articulation leaves 14 ms between consecutive attacks.
            assert abs(got["len"] - (exp["dur"] - .014)) < .00001, (exp, got)
        assert res1["bandCount"] > 0 and res1["bandInRest"] > 0, res1
        for k in ("dbAcross2s", "dbAcross4sTie", "dbAcross6sTie", "dbAcross8sTie", "dbInLongRest"):
            assert res1[k] > -45.0, (k, res1[k])

        # 2. Real synchronized variable-tempo catalog score ('always') at 0.75x A-B without intro
        res2 = page.evaluate(
            """async () => {
              const W = Wind;
              const song = W.library.find(s => s.id === 'always');
              const ns = W.arrange(W.parse(song.src, song.root, song.meter), 0);
              const base = W.timing.base(song);
              const bpm = W.timing.speed(base * 0.75);
              const a = 4, b = 46;
              const opts1x = {
                song, root: song.root, shift: 0, meter: song.meter, bpm: base,
                pickup: !!song.pickup, repeat: null, a, b,
                sound: 'reed', expressive: true, lead: 88, backing: 55, volume: 62,
              };
              const opts75 = { ...opts1x, bpm };
              const plan1x = W.sound.timeline(ns, opts1x);
              const plan75 = W.sound.timeline(ns, opts75);
              const part1x = W.ensemble.arrange(ns, opts1x, plan1x);
              const part75 = W.ensemble.arrange(ns, opts75, plan75);
              if(plan75.intro || plan75.clock.points.length < 3) throw Error('Expected a variable clock and no intro');

              const expLead = plan1x.sequence
                .filter(s => s.n.m !== null && !s.continued)
                .map(s => ({ m: s.n.m, when: plan1x.clock.at(s.beat) * (base / bpm) }));
              const expBand = part1x.map(e => ({
                m: e.m,
                when: plan1x.clock.at(e.beat) * (base / bpm),
              }));

              const reedCalls = [], bandCalls = [];
              const origReed = W.instruments.reed;
              const origBand = W.instruments.accompaniment;
              W.instruments.reed = (...args) => {
                reedCalls.push({ m: args[1], when: args[2] });
                return origReed(...args);
              };
              W.instruments.accompaniment = (...args) => {
                bandCalls.push({ m: args[1].m, when: args[2] });
                return origBand(...args);
              };

              let buf;
              try {
                buf = await W.bounce.render(plan75, part75, opts75);
              } finally {
                W.instruments.reed = origReed;
                W.instruments.accompaniment = origBand;
              }

              const l = buf.getChannelData(0), r = buf.getChannelData(1);
              let energy = 0, nonFinite = 0;
              for (let i = 0; i < l.length; i++) {
                if (!Number.isFinite(l[i]) || !Number.isFinite(r[i])) { nonFinite++; break; }
                energy += 0.5 * (l[i] * l[i] + r[i] * r[i]);
              }
              const rmsDb = 10 * Math.log10(Math.max(1e-12, energy / l.length));
              return { expLead, reedCalls, expBand, bandCalls, nonFinite, rmsDb, duration:buf.duration,
                points:plan75.clock.points, expectedDuration:plan1x.clock.total*base/bpm+.8 };
            }"""
        )

        assert res2["nonFinite"] == 0 and res2["rmsDb"] > -45.0, res2
        assert abs(res2["duration"]-res2["expectedDuration"]) < 1/24000
        assert len(res2["reedCalls"]) == len(res2["expLead"]) > 0
        for exp, got in zip(res2["expLead"], res2["reedCalls"]):
            assert got["m"] == exp["m"] and abs(got["when"] - exp["when"]) < 1e-5, (exp, got)
        assert len(res2["bandCalls"]) == len(res2["expBand"]) > 0
        for exp, got in zip(res2["expBand"], res2["bandCalls"]):
            assert got["m"] == exp["m"] and abs(got["when"] - exp["when"]) < 1e-5, (exp, got)

        name="export-boundaries"+("-pack" if "pack" in sys.argv else "")+".json"
        (OUT/name).write_text(json.dumps({"ties":res1, "ab":res2},indent=1),"utf8")
        print("export_boundaries OK", {k:v for k,v in res1.items() if k.startswith("db")},
              "A–B",res2["duration"],len(res2["reedCalls"]),len(res2["bandCalls"]),flush=True)


if __name__ == "__main__":
    main()
