"""Offline regression suite for curated catalog quality:
- Key artist repertoire coverage & strict per-artist title/ID deduplication
- Cleanup of obscure singers & retired short excerpts (no hardcoded song total)
- Duet / collaboration attribution, search isolation & non-splitting of bands
"""
from __future__ import annotations

import json
from browser_lab import OUT, lab
from catalog_manifest import verify_catalog

EXCLUDED_ARTISTS = [
    "云菲菲",
    "暴林",
    "波拉",
    "川子",
    "阿杜",
    "陈瑞",
    "大哲",
    "银临",
]


def main():
    with lab(1366, 850) as page:
        page.set_default_timeout(15000)
        verify_catalog(page)
        report = page.evaluate(
            r"""excluded => {
              const W = Wind;
              const issues = [];
              const fail = msg => issues.push(msg);

              const normTitle = raw => {
                if (W.finder && typeof W.finder.titleKey === 'function') {
                  const k = W.finder.titleKey(raw);
                  if (k) return k;
                }
                return String(raw || '')
                  .toLowerCase()
                  .normalize('NFKC')
                  .replace(/[\s\p{P}\p{S}]+/gu, '');
              };

              const searchSongs = q => {
                const c = W.songSearch.compile(q);
                return W.library
                  .filter(s => c.match(s))
                  .map((s, i) => ({ s, r: c.rank(s), i }))
                  .sort((a, b) => b.r - a.r || a.i - b.i)
                  .map(x => x.s);
              };

              const searchArtists = q => {
                const fn = W.songSearch.artistQuery(q);
                return W.artists
                  .map(a => ({ a, score: fn(a) }))
                  .filter(x => x.score > 0)
                  .sort((x, y) => y.score - x.score)
                  .map(x => x.a);
              };

              // 1. Structural & excerpt hygiene without hardcoding catalog total
              const seenLibraryIds = new Set(), titleCounts = new Map();
              for (const s of W.library) {
                if (seenLibraryIds.has(s.id)) fail(`Duplicate library id: ${s.id}`);
                seenLibraryIds.add(s.id);
                const title=normTitle(s.name);
                titleCounts.set(title,(titleCounts.get(title)||0)+1);
                if(titleCounts.get(title)>2)fail(`Too many editions of ${s.name}`);
                if(s.excerpt)fail(`Short excerpt still in library: ${s.id}`);
                if (s.id.startsWith('hook-')) fail(`Retired hook- excerpt still in library: ${s.id}`);
              }
              for (const orig of ['sky', 'always', 'free']) {
                if (!seenLibraryIds.has(orig)) fail(`Missing original full score: ${orig}`);
              }

              // Superseded editions mapped in W.replacements must not coexist with their replacement
              const repl = W.replacements || {};
              for (const [oldId, newId] of Object.entries(repl)) {
                if (oldId === newId) fail(`Self replacement in W.replacements: ${oldId}`);
                if (seenLibraryIds.has(oldId) && seenLibraryIds.has(newId)) {
                  fail(`Superseded id ${oldId} coexists with replacement ${newId}`);
                }
              }
              for (const retiredDup of ['jay-qinghuaci', 'pop-161']) {
                if (seenLibraryIds.has(retiredDup)) fail(`Superseded duplicate ${retiredDup} still in W.library`);
              }

              // Featured shelf invariants (36 = 18 华语 + 10 英语 + 8 日语, sky first)
              const featLangs = {};
              const featIds = new Set();
              for (const s of W.featured) {
                if (featIds.has(s.id)) fail(`Duplicate featured id: ${s.id}`);
                featIds.add(s.id);
                if (!seenLibraryIds.has(s.id)) fail(`Featured song missing from library: ${s.id}`);
                featLangs[s.lang] = (featLangs[s.lang] || 0) + 1;
              }
              if (W.featured.length !== 36 || W.featured[0]?.id !== 'sky' ||
                  featLangs['华语'] !== 18 || featLangs['英语'] !== 10 || featLangs['日语'] !== 8) {
                fail(`Featured shelf mismatch: len=${W.featured.length}, first=${W.featured[0]?.id}, langs=${JSON.stringify(featLangs)}`);
              }

              // 2. Obscure singer cleanup (user-cited excluded list)
              for (const name of excluded) {
                for (const s of W.library) {
                  const fields = [
                    s.author || '',
                    s.vocalist || '',
                    s.aliases || '',
                    Array.isArray(s.artistTags) ? s.artistTags.join(' ') : (s.artistTags || ''),
                  ].join(' | ');
                  if (fields.includes(name)) {
                    fail(`Excluded singer "${name}" found on built-in song ${s.id} (${s.name} / ${s.author})`);
                  }
                }
                for (const a of W.artists) {
                  const hay = [a.title, ...(a.terms || [])].join(' | ');
                  if (hay.includes(name)) {
                    fail(`Excluded singer "${name}" present in W.artists entry ${a.id} (${a.title})`);
                  }
                }
                const artistHits = searchArtists(name);
                if (artistHits.length) {
                  fail(`Excluded singer "${name}" matched W.artists via artistQuery: ${artistHits.map(a => a.title).join(',')}`);
                }
                const songHits = searchSongs(name);
                if (songHits.length) {
                  fail(`Excluded singer "${name}" matched W.library songs: ${songHits.map(s => s.id).join(',')}`);
                }
              }

              // 3. Per-artist ID & normalized song-title deduplication across ALL shelves
              const artistIds = new Set();
              const artistTitles = new Set();
              for (const a of W.artists) {
                if (artistIds.has(a.id)) fail(`Duplicate artist id: ${a.id}`);
                artistIds.add(a.id);
                if (artistTitles.has(a.title)) fail(`Duplicate artist shelf title: ${a.title}`);
                artistTitles.add(a.title);
                if (a.ranks.size !== a.list.length) {
                  fail(`Artist ${a.title} ranks.size (${a.ranks.size}) !== list.length (${a.list.length})`);
                }
                const idsInArtist = new Set();
                const titlesInArtist = new Map();
                a.list.forEach((s, idx) => {
                  if (a.ranks.get(s.id) !== idx) {
                    fail(`Artist ${a.title} rank index mismatch for ${s.id} at ${idx}`);
                  }
                  if (idsInArtist.has(s.id)) {
                    fail(`Duplicate song id ${s.id} in artist shelf ${a.title}`);
                  }
                  idsInArtist.add(s.id);
                  const tk = normTitle(s.name);
                  if (!tk) {
                    fail(`Empty normalized title for ${s.id} (${s.name})`);
                  } else if (titlesInArtist.has(tk)) {
                    const prev = titlesInArtist.get(tk);
                    fail(`Duplicate song title under ${a.title}: ${prev.id}(${prev.name}) vs ${s.id}(${s.name})`);
                  } else {
                    titlesInArtist.set(tk, s);
                  }
                });
              }

              // 4. Priority artists: rich coverage, zero misbinding, aliases & core songs
              const byArtist = name => W.artists.find(a => a.title === name);
              const eason = byArtist('陈奕迅');
              const jay = byArtist('周杰伦');
              if (!eason || eason.list.length < 12) {
                fail(`Expected rich 陈奕迅 repertoire (>=12), got ${eason?.list.length ?? 0}`);
              } else {
                for (const must of ['好久不见', '浮夸', '一丝不挂', '孤勇者', '富士山下', '因为爱情']) {
                  if (!eason.list.some(s => s.name === must)) fail(`陈奕迅 shelf missing ${must}`);
                }
                for (const q of ['陈奕迅', '陳奕迅', 'Eason Chan']) {
                  if (!searchArtists(q).some(a => a.title === '陈奕迅')) fail(`artistQuery failed for ${q}`);
                }
              }

              if (!jay || jay.list.length < 20) {
                fail(`Expected rich 周杰伦 repertoire (>=20), got ${jay?.list.length ?? 0}`);
              } else {
                for (const must of ['青花瓷', '七里香', '稻香', '晴天', '告白气球', '一路向北']) {
                  const matches = jay.list.filter(s => s.name === must);
                  if (matches.length !== 1) {
                    fail(`周杰伦 shelf expected exactly 1 "${must}", got ${matches.map(s => s.id).join(',')}`);
                  }
                }
                const qlx = W.library.filter(s => s.name === '七里香');
                if (qlx.some(s => s.author.includes('刘瑞琦') && (s.aliases || '').includes('周杰伦'))) {
                  fail('七里香 cover wrongly cross-bound to 周杰伦');
                }
                for (const q of ['周杰伦', '周杰倫', 'Jay Chou', '周董', 'zjl']) {
                  if (!searchArtists(q).some(a => a.title === '周杰伦')) fail(`artistQuery failed for ${q}`);
                }
              }

              for (const hot of ['王菲', '林俊杰', '邓紫棋', '毛不易', '薛之谦', '孙燕姿', '刘若英', 'Taylor Swift', 'The Beatles', 'Ed Sheeran', '米津玄师', '生物股长', 'RADWIMPS', '久石让']) {
                const shelf = byArtist(hot);
                if (!shelf || !shelf.list.length) fail(`Missing priority artist shelf: ${hot}`);
              }

              // 5. Duet & collaboration correctness + solo isolation + band non-splitting
              const checkCollab = (songId, expectedAuthor, members) => {
                const song = W.library.find(s => s.id === songId);
                if (!song) {
                  fail(`Missing collaboration song ${songId}`);
                  return;
                }
                if (expectedAuthor && song.author !== expectedAuthor) {
                  fail(`${songId} author expected "${expectedAuthor}", got "${song.author}"`);
                }
                for (const m of members) {
                  const shelf = byArtist(m);
                  if (!shelf) {
                    fail(`Missing collaborator shelf "${m}" for ${songId}`);
                    continue;
                  }
                  const hits = shelf.list.filter(s => s.id === songId);
                  if (hits.length !== 1) {
                    fail(`Expected ${songId} once in "${m}" shelf, got ${hits.length}`);
                  }
                  const top = searchSongs(`${m} ${song.name}`)[0];
                  if (top?.id !== songId) {
                    fail(`Mixed query "${m} ${song.name}" expected ${songId} first, got ${top?.id}`);
                  }
                }
              };

              checkCollab('song-yinweiaiqing', '王菲、陈奕迅', ['王菲', '陈奕迅']);
              checkCollab('song-city-of-stars', 'Ryan Gosling & Emma Stone', ['Ryan Gosling', 'Emma Stone']);
              checkCollab('sky', '久石让', ['久石让']);
              checkCollab('song-see-you-again', 'Wiz Khalifa feat. Charlie Puth', ['Wiz Khalifa', 'Charlie Puth']);
              checkCollab('song-payphone', 'Maroon 5 feat. Wiz Khalifa', ['Maroon 5', 'Wiz Khalifa']);
              checkCollab('song-apologize', 'Timbaland feat. OneRepublic', ['Timbaland', 'OneRepublic']);
              checkCollab('song-something-just-like-this', 'The Chainsmokers & Coldplay', ['The Chainsmokers', 'Coldplay']);

              // Solo isolation across duet partners
              if (searchSongs('王菲').some(s => s.author === '陈奕迅')) {
                fail('Searching 王菲 leaked 陈奕迅 solo songs');
              }
              if (searchSongs('陈奕迅').some(s => s.author === '王菲')) {
                fail('Searching 陈奕迅 leaked 王菲 solo songs');
              }
              if (byArtist('井上杏美')?.list.some(s => s.id === 'sky')) {
                fail('Opening instrumental credited to the closing vocalist');
              }
              if (byArtist('Charlie Puth')?.list.some(s => s.id === 'song-payphone')) {
                fail('Charlie Puth shelf leaked Maroon 5 feat. Wiz Khalifa track');
              }
              if (byArtist('Maroon 5')?.list.some(s => s.id === 'song-see-you-again')) {
                fail('Maroon 5 shelf leaked Wiz Khalifa feat. Charlie Puth track');
              }

              // Bands containing '&' must never be auto-split into fake solo artists
              if (!byArtist('Simon & Garfunkel')) fail('Missing band Simon & Garfunkel');
              for (const fake of ['Simon', 'Garfunkel', 'The Mamas', 'the Papas']) {
                if (byArtist(fake)) fail(`Band name wrongly split into fake artist "${fake}"`);
              }

              return {
                libraryCount: W.library.length,
                artistCount: W.artists.length,
                featuredCount: W.featured.length,
                easonCount: eason?.list.length ?? 0,
                easonSongs: eason ? eason.list.map(s => `${s.id}:${s.name}`) : [],
                jayCount: jay?.list.length ?? 0,
                fayeCount: byArtist('王菲')?.list.length ?? 0,
                issues,
              };
            }""",
            EXCLUDED_ARTISTS,
        )

        # Also verify UI search & artist shelf click for duet《因为爱情》and zero UI hit for excluded singers
        page.click("#singers")
        page.wait_for_selector("#panel[open]")
        for bad in ("云菲菲", "阿杜", "银临"):
            page.fill("#who", bad)
            assert page.locator("#whoList button").count() == 0, f"UI #who unexpectedly matched {bad}"
        page.fill("#who", "陈奕迅")
        assert page.locator("#whoList b").first.inner_text() == "陈奕迅"
        page.locator("#whoList button").first.click()
        page.wait_for_function("!panel.open && !collectionBar.hidden")
        assert page.locator('#songs .song[data-song="song-yinweiaiqing"]').count() == 1
        page.click("#quitCollection")

        for bad in ("暴林", "陈瑞", "川子"):
            page.fill("#query", bad)
            assert page.locator("#songs .song").count() == 0, f"UI #query unexpectedly matched {bad}"
        page.fill("#query", "")

    (OUT / "curated-catalog.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"curated_catalog: songs={report['libraryCount']}, artists={report['artistCount']}, "
        f"陈奕迅={report['easonCount']}, 周杰伦={report['jayCount']}, 王菲={report['fayeCount']}",
        flush=True,
    )
    assert not report["issues"], "Curated catalog regressions:\n" + "\n".join(report["issues"])
    print("curated_catalog OK", flush=True)


if __name__ == "__main__":
    main()
