"""Verify POP909 legato remaster session beat migration (voiceVersion=1) offline."""
import json
from browser_lab import lab

STORAGE = 'wind12.studio.v2'


def seed_and_reload(page, payload):
    page.evaluate(
        """([key, val]) => {
          sessionStorage.setItem('__voice_seed__', JSON.stringify([key, val]));
        }""",
        [STORAGE, json.dumps(payload, ensure_ascii=False)],
    )
    page.add_init_script(
        """(() => {
          const raw = sessionStorage.getItem('__voice_seed__');
          if (!raw) return;
          sessionStorage.removeItem('__voice_seed__');
          const [key, val] = JSON.parse(raw);
          localStorage.setItem(key, val);
        })()"""
    )
    page.reload()
    page.wait_for_function('window.Wind?.ready')


def test_pop330_migration():
    with lab() as page:
        prep = page.evaluate(
            """() => {
              const entry = Wind.formerLengths?.['pop-330'];
              if (!entry) return null;
              const [grid, b64] = entry;
              const bin = atob(b64);
              const beats = [0];
              for (let i = 0; i < bin.length; i++) beats.push(beats[i] + bin.charCodeAt(i) / grid);
              const a = Math.floor(bin.length * 0.6);
              const b = Math.min(bin.length - 1, a + 12);
              const pos = +((beats[b + 1] - beats[a]) * 0.5).toFixed(6);
              return {
                oldCount: bin.length,
                a,
                b,
                pos,
                oldA: beats[a],
                oldBEnd: beats[b + 1],
                oldAbsPos: beats[a] + pos,
              };
            }"""
        )
        assert prep, 'Wind.formerLengths["pop-330"] missing'

        seed_and_reload(
            page,
            {
                'last': 'pop-330',
                'fav': ['pop-330'],
                'sessions': {
                    'pop-330': {
                        'bpm': 110,
                        'tempoSet': True,
                        'a': prep['a'],
                        'b': prep['b'],
                        'pos': prep['pos'],
                        'shift': 0,
                        'when': 1700000000000,
                    },
                    'u-user-1': {
                        'bpm': 90,
                        'a': 0,
                        'b': 3,
                        'pos': 1.25,
                        'when': 1700000000000,
                    },
                },
                'history': {},
                'mine': [
                    {
                        'id': 'u-user-1',
                        'name': '自建不受影响',
                        'author': '测试',
                        'root': 60,
                        'bpm': 90,
                        'meter': '4/4',
                        'src': '1 2 3 4 | 5 6 7 1\' |',
                    }
                ],
                'prefs': {},
            },
        )

        migrated = page.evaluate(
            """key => {
              const s = Wind.app.song;
              const st = Wind.app.session;
              const ns = Wind.parse(s.src, s.root, s.meter);
              const newStart = ns[st.a].beat;
              const newEnd = ns[st.b].beat + ns[st.b].len;
              const newAbsPos = newStart + st.pos;
              const stored = JSON.parse(localStorage.getItem(key));
              return {
                id: s.id,
                a: st.a,
                b: st.b,
                pos: st.pos,
                voiceVersion: st.voiceVersion,
                newStart,
                newEnd,
                newAbsPos,
                storedSession: stored.sessions['pop-330'],
                userSession: stored.sessions['u-user-1'],
              };
            }""",
            STORAGE,
        )
        assert migrated['id'] == 'pop-330'
        assert migrated['voiceVersion'] == 1
        assert migrated['storedSession'].get('voiceVersion') == 1
        assert abs(migrated['newStart'] - prep['oldA']) <= 1.0, (migrated['newStart'], prep['oldA'])
        assert abs(migrated['newEnd'] - prep['oldBEnd']) <= 1.0, (migrated['newEnd'], prep['oldBEnd'])
        assert abs(migrated['newAbsPos'] - prep['oldAbsPos']) <= 0.05, (migrated['newAbsPos'], prep['oldAbsPos'])
        assert migrated['userSession']['pos'] == 1.25 and migrated['userSession'].get('voiceVersion') is None

        # Edge cases: idempotency, single point, full song, out-of-bounds, no AB
        edges = page.evaluate(
            """([oldCount, a, b, pos]) => {
              const once = Wind.upgradeCatalog({
                sessions: { 'pop-330': { a, b, pos, voiceVersion: 1 } },
              }).sessions['pop-330'];
              const single = Wind.upgradeCatalog({
                sessions: { 'pop-330': { a: 10, b: 10, pos: 0.1 } },
              }).sessions['pop-330'];
              const full = Wind.upgradeCatalog({
                sessions: { 'pop-330': { a: 0, b: oldCount - 1, pos: 2.0 } },
              }).sessions['pop-330'];
              const oob = Wind.upgradeCatalog({
                sessions: { 'pop-330': { a: -1, b: oldCount + 5, pos: 99999 } },
              }).sessions['pop-330'];
              const noAb = Wind.upgradeCatalog({
                sessions: { 'pop-330': { a: null, b: null, pos: 8.5 } },
              }).sessions['pop-330'];
              const ns = Wind.parse(
                Wind.library.find(s => s.id === 'pop-330').src,
                Wind.library.find(s => s.id === 'pop-330').root,
                Wind.library.find(s => s.id === 'pop-330').meter
              );
              return { once, single, full, oob, noAb, newLen: ns.length };
            }""",
            [prep['oldCount'], migrated['a'], migrated['b'], migrated['pos']],
        )
        assert edges['once'] == {'a': migrated['a'], 'b': migrated['b'], 'pos': migrated['pos'], 'voiceVersion': 1}
        assert edges['single']['a'] <= edges['single']['b'] and edges['single']['voiceVersion'] == 1
        assert edges['full']['a'] == 0 and edges['full']['b'] == edges['newLen'] - 1
        assert 'a' not in edges['oob'] and 'b' not in edges['oob'] and edges['oob']['pos'] < 99999
        assert 'a' not in edges['noAb'] and 'b' not in edges['noAb'] and edges['noAb']['pos'] == 8.5


def main():
    test_pop330_migration()


if __name__ == '__main__':
    main()
