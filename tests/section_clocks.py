"""Independent verification of section-timed scores (always + Rolling Stone song-*) and 0.75x scaling."""
from bisect import bisect_right
import json
from pathlib import Path
from browser_lab import lab, OUT

AUDIT_PATH = Path(__file__).resolve().parents[1] / "tests" / "results" / "world-audit.json"


def interp(points, x):
    beats = [p[0] for p in points]
    times = [p[1] for p in points]
    if x <= beats[0]:
        i = 0
    elif x >= beats[-1]:
        i = len(beats) - 2
    else:
        i = min(len(beats) - 2, max(0, bisect_right(beats, x) - 1))
    b0, b1 = beats[i], beats[i + 1]
    t0, t1 = times[i], times[i + 1]
    return t0 + (x - b0) * (t1 - t0) / (b1 - b0)


def main():
    audit = json.loads(AUDIT_PATH.read_text("utf8"))
    section_ids = ["always"] + [sid for sid, meta in audit.items() if meta.get("kind") == "section"]
    assert len(section_ids) >= 8, section_ids

    with lab() as p:
        js = p.evaluate
        report = []

        for sid in section_ids:
            matches = js("id => Wind.library.filter(s => s.id === id).length", sid)
            assert matches == 1, f"Expected single entry for {sid}, got {matches}"

            data = js(
                """id => {
                  Wind.app.selectSong(id, false);
                  const a = Wind.app;
                  const rec = Wind.timing.record(a.song);
                  return {
                    id: a.song.id,
                    type: Wind.timing.info(a.song).type,
                    points: rec ? rec[2] : null,
                    total: a.player.plan.clock.total,
                    seq: a.player.plan.sequence
                      .filter(s => s.n.m !== null && !s.continued)
                      .map(s => ({ m: s.n.m, beat: s.beat, time: s.time, playTime: s.playTime ?? s.time })),
                  };
                }""",
                sid,
            )
            assert data["id"] == sid and data["type"] == "section", (sid, data["type"])
            pts = data["points"]
            assert pts and len(pts) > 2, f"Expected variable section points for {sid}"
            seq = data["seq"]
            assert len(seq) > 20

            if sid in audit:
                assert len(seq) == audit[sid]["attacks"], (sid, len(seq), audit[sid]["attacks"])
                assert abs(data["total"] - audit[sid]["seconds"]) < 0.01, (sid, data["total"], audit[sid]["seconds"])

            max_err = 0.0
            if sid != "always":
                for s in seq:
                    exp_t = interp(pts, s["beat"])
                    err = abs(s["time"] - exp_t)
                    max_err = max(max_err, err)
                    assert err < 1e-4, (sid, s["beat"], s["time"], exp_t)

            # Check 0.75x tempo scaling preserves exact 4/3 time ratio across every attack
            p.click("#tempo")
            p.click('[data-rate="0.75"]')
            p.keyboard.press("Escape")
            slow_times = js(
                """() => Wind.app.player.plan.sequence
                  .filter(s => s.n.m !== null && !s.continued)
                  .map(s => s.time)"""
            )
            assert len(slow_times) == len(seq)
            max_slow_err = 0.0
            for i, (t1, t75) in enumerate(zip((s["time"] for s in seq), slow_times)):
                serr = abs(t75 - t1 / 0.75)
                max_slow_err = max(max_slow_err, serr)
                assert serr < 1e-4, (sid, i, t1, t75)

            stats = dict(
                id=sid,
                attacks=len(seq),
                segments=len(pts) - 1,
                maxOnsetErrorMs=round(max_err * 1000, 4),
                maxSlowErrorMs=round(max_slow_err * 1000, 5),
            )
            print(stats)
            report.append(stats)

        (OUT / "section-clocks.json").write_text(json.dumps(report, indent=2), "utf8")
        print("section_clocks OK", flush=True)


if __name__ == "__main__":
    main()
