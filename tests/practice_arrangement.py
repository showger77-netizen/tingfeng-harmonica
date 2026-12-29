"""Verify accompaniment p.part stays invariant across 1x, 0.75x, 0.5x and restored 1x."""
import json, sys
from catalog_manifest import verify_catalog
from browser_lab import lab, OUT

BATCH_CHECK_JS = r"""items => {
  const W = Wind;
  const failures = [];
  let events = 0, maxError = 0;
  const near = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

  function checkSong(song, extraOpts = {}) {
    const shift = extraOpts.shift ?? 0;
    const ns = W.arrange(W.parse(song.src, song.root, song.meter), shift);
    const base = W.timing.base(song);
    const common = {
      song,
      root: song.root + shift,
      shift,
      meter: song.meter,
      pickup: !!song.pickup,
      repeat: song.repeat || null,
      gentle: song.id === 'sky',
      chords: !shift ? song.chords || null : null,
      sound: 'reed',
      lead: 88,
      backing: 55,
      ...extraOpts,
    };

    const p = new W.sound.Player();
    p.set(ns, { ...common, bpm: base });
    const basePart = p.part.map(e => ({
      voice: e.voice || 'piano',
      m: e.m,
      beat: e.beat,
      len: e.len,
      v: e.v,
    }));
    const baseTimes = basePart.map(e => p.plan.clock.at(e.beat));
    events += basePart.length;
    if (!basePart.length || (extraOpts.loop && p.plan.intro)) {
      failures.push({id: song.id, reason: 'empty accompaniment or unexpected A-B intro'});
      return;
    }

    for (const rate of [0.75, 0.5, 1]) {
      const bpm = W.timing.speed(base * rate);
      if (rate===0.5) p.set(ns, { ...common, bpm });
      else p.retime(bpm);
      if (p.part.length !== basePart.length) {
        failures.push({ id: song.id, rate, reason: `part.length ${p.part.length} !== ${basePart.length}` });
        return;
      }
      const actualRatio = base / bpm;
      for (let i = 0; i < basePart.length; i++) {
        const a = basePart[i], b = p.part[i];
        if ((b.voice || 'piano') !== a.voice || b.m !== a.m ||
            !near(b.beat, a.beat, 1e-6) || !near(b.len, a.len, 1e-6) || !near(b.v, a.v, 1e-6)) {
          failures.push({ id: song.id, rate, reason: `event[${i}] mismatch`, a, b });
          return;
        }
        const t = p.plan.clock.at(b.beat);
        const exp = baseTimes[i] * actualRatio;
        maxError = Math.max(maxError,Math.abs(t-exp));
        if (!near(t, exp, 1e-5)) {
          failures.push({ id: song.id, rate, reason: `clock.at[${i}] ${t} !== ${exp}` });
          return;
        }
      }
    }
  }

  for (const raw of items) {
    const song = typeof raw === 'string' ? W.library.find(s => s.id === raw) : raw;
    if (!song) {
      failures.push({ id: String(raw), rate: 1, reason: 'song not found' });
      continue;
    }
    checkSong(song, raw._opts || {});
  }
  return { checked: items.length, events, maxError, failures };
}"""


def main():
    use_catalog = "catalog" in sys.argv
    with lab() as page:
        page.set_default_timeout(20000)
        ev = page.evaluate

        ev("() => {window.checkArrangement=" + BATCH_CHECK_JS + "}")
        total = ev("Wind.library.length" if use_catalog else "Wind.featured.length")
        assert (total == verify_catalog(page) if use_catalog else total == 36)

        all_failures = []
        rows = []
        batch_size = 120
        for offset in range(0, total, batch_size):
            res = ev(
                """([useCatalog, start, end]) => {
                  const list = useCatalog ? Wind.library : Wind.featured;
                  return checkArrangement(list.slice(start, end));
                }""",
                [use_catalog, offset, offset + batch_size],
            )
            rows.append(res)
            all_failures.extend(res["failures"])

        # Explicit A-B excerpts for Free Loop & 前前前世 + a custom user melody
        extra_res = ev(
            """() => {
              const W = Wind;
              const free = W.library.find(s => s.id === 'free');
              const zen = W.library.find(s => s.id === 'song-zenzenzense');
              if (!free || !zen) throw Error('Missing free or song-zenzenzense in library');
              const userSong = {
                id: 'u-practice-arr',
                user: true,
                name: '自建测试曲',
                root: 62,
                meter: '3/4',
                bpm: 108,
                pickup: true,
                src: '5,/ | 1 3 5 | 6 5 3 | 2 4 2 | 1:2',
              };
              const items = [
                { ...free, _opts: { a: 4, b: 20, loop: true } },
                { ...zen, _opts: { a: 2, b: 18, loop: true } },
                { ...userSong, _opts: { shift: 2 } },
              ];
              return checkArrangement(items);
            }""",
        )
        all_failures.extend(extra_res["failures"])

        if all_failures:
            print("Failures (first 5):", all_failures[:5], flush=True)
        assert not all_failures, f"{len(all_failures)} failures, first: {all_failures[0]}"
        assert sum(r['checked'] for r in rows)==total and extra_res['checked']==3
        report=dict(songs=total, events=sum(r['events'] for r in rows),
                    maxErrorSeconds=max(r['maxError'] for r in rows), extra=extra_res)
        if use_catalog:
            (OUT/'practice-arrangement.json').write_text(json.dumps(report,indent=2),'utf8')
        print(report)
        print(f"practice_arrangement OK ({'catalog' if use_catalog else 'featured'}: {total} + 3 extra)", flush=True)


if __name__ == "__main__":
    main()
