/* Unit & library tests for Wind.songSearch (Node.js, offline, no external deps). */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const ROOT = path.resolve(__dirname, '..');

function loadWind() {
  const windowObj = {
    innerWidth: 1280,
    Wind: null,
  };
  const ctx = vm.createContext({
    window: windowObj,
    globalThis: windowObj,
    console,
    Math,
    Set,
    Map,
    WeakMap,
    Array,
    Object,
    String,
    Number,
    RegExp,
    Error,
  });

  const runFile = rel => {
    const code = fs.readFileSync(path.join(ROOT, rel), 'utf8');
    vm.runInContext(code, ctx, { filename: rel });
  };

  runFile('core.js');
  runFile('rhythm.js');
  runFile('library.js');
  runFile('assets/pop.js');
  runFile('catalog.js');
  runFile('assets/jay.js');
  runFile('easybook.js');
  runFile('assets/world.js');
  runFile('collections.js');
  runFile('artist-credits.js');
  const originalNormal = windowObj.Wind.search.normal;
  runFile('song-search.js');
  assert.strictEqual(
    windowObj.Wind.search.normal,
    originalNormal,
    'Wind.search.normal must not be modified'
  );
  return windowObj.Wind;
}

const W = loadWind();
const lib = W.library;
assert(lib.length >= 250);
assert(!lib.some(s => s.id.startsWith('hook-')));
for(const song of lib){
  for(const q of [song.name,song.author,song.author+song.name,song.name+' '+song.author]){
    assert(W.songSearch.compile(q).match(song),song.id+' missing for '+q);
  }
}
const singer=W.songSearch.artistQuery('ﾖｱｿﾋﾞ');
assert(W.artists.filter(singer).some(a=>a.title==='YOASOBI'));

function searchSongs(query, extraSongs = []) {
  const compiled = W.songSearch.compile(query);
  const all = extraSongs.length ? [...lib, ...extraSongs] : lib;
  return all
    .filter(s => compiled.match(s))
    .map((s, i) => ({ s, r: compiled.rank(s), i }))
    .sort((a, b) => b.r - a.r || a.i - b.i)
    .map(x => x.s);
}

// 1. Empty query matches all with rank 0
{
  const c = W.songSearch.compile('   ');
  assert.strictEqual(c.match(lib[0]), true);
  assert.strictEqual(c.rank(lib[0]), 0);
}

// 2. Exact title first ("Lemon" ranks above "Lemon Tree")
{
  const res = searchSongs('Lemon');
  assert(res.length >= 2, 'expected multiple matches for Lemon');
  assert.strictEqual(res[0].name, 'Lemon');
  assert.strictEqual(res[0].author, '米津玄师');
}

// 3. Same-name / artist narrowing & out-of-order multi-keyword
{
  const res1 = searchSongs('米津玄师 Lemon');
  assert.strictEqual(res1[0].name, 'Lemon');
  assert.strictEqual(res1[0].author, '米津玄师');
  assert.strictEqual(res1.length, 1);

  const res2 = searchSongs('Lemon 米津玄师');
  assert.strictEqual(res2[0].name, 'Lemon');
  assert.strictEqual(res2[0].author, '米津玄师');

  // 刘瑞琦 七里香 must NOT be returned for 周杰伦 七里香
  const jayQlx = searchSongs('周杰伦 七里香');
  assert(jayQlx.some(s => s.id === 'song-qilixiang'));
  assert(!jayQlx.some(s => s.author === '刘瑞琦'), 'cover 七里香 must not match 周杰伦');

  // Synthetic same-title songs to verify artist narrowing
  const dupA = { id: 'u-dup-a', user: true, name: 'Test Song', author: 'Alpha', aliases: '', category: '流行', lang: '英语' };
  const dupB = { id: 'u-dup-b', user: true, name: 'Test Song', author: 'Beta', aliases: '', category: '流行', lang: '英语' };
  const narrow = searchSongs('Beta Test Song', [dupA, dupB]);
  assert.strictEqual(narrow.length, 1);
  assert.strictEqual(narrow[0].id, 'u-dup-b');
}

// 4. Full artist name: primary artist > participating/featured > partial title/alias
{
  const primary = { id: 'u-art-1', user: true, name: 'Solo Track', author: 'Jane Doe', aliases: '', category: '流行', lang: '英语' };
  const collab = { id: 'u-art-2', user: true, name: 'Duet Track', author: 'John Smith feat. Jane Doe', aliases: '', category: '流行', lang: '英语' };
  const partialTitle = { id: 'u-art-3', user: true, name: 'Remember Jane Doe Forever', author: 'Other', aliases: '', category: '流行', lang: '英语' };
  const ranked = searchSongs('Jane Doe', [partialTitle, collab, primary]);
  assert.deepStrictEqual(ranked.map(s => s.id), ['u-art-1', 'u-art-2', 'u-art-3']);

  // Real library: "周杰伦" primary songs rank before any song only mentioning 周杰伦 in aliases
  const jayRes = searchSongs('周杰伦');
  assert(jayRes.length >= 10);
  const firstNonJayIdx = jayRes.findIndex(s => s.author !== '周杰伦');
  if (firstNonJayIdx >= 0) {
    assert(firstNonJayIdx >= 5, 'primary周杰伦 songs should appear first');
    assert(jayRes.slice(0, firstNonJayIdx).every(s => s.author === '周杰伦'));
  }
}

// 5. Japanese Hiragana / Katakana / Half-width Katakana equivalence
{
  const r1 = searchSongs('YOASOBI 群青');
  const r2 = searchSongs('よあそび 群青');
  const r3 = searchSongs('ﾖｱｿﾋﾞ 群青');
  const r4 = searchSongs('YOASOBI群青');
  for (const r of [r1, r2, r3, r4]) {
    assert.strictEqual(r[0].name, '群青');
    assert.strictEqual(r[0].author, 'YOASOBI');
  }

  const b1 = searchSongs('茶太 だんご大家族');
  const b2 = searchSongs('ちゃた ダンゴ大家族');
  const b3 = searchSongs('茶太 ﾀﾞﾝｺﾞ大家族');
  for (const r of [b1, b2, b3]) {
    assert.strictEqual(r[0].name, 'だんご大家族');
    assert.strictEqual(r[0].author, '茶太');
  }
}

// 6. English diacritics & collab separators (feat. / & / /)
{
  const cel = searchSongs('Celine Dion');
  assert(cel.length >= 1 && cel.some(s => s.name === 'My Heart Will Go On'));

  const featSlash = searchSongs('The Chainsmokers / Coldplay');
  assert.strictEqual(featSlash[0].name, 'Something Just Like This');

  const featDot = searchSongs('Wiz Khalifa feat. Charlie Puth See You Again');
  assert.strictEqual(featDot[0].name, 'See You Again');

  const amp = searchSongs('The Chainsmokers & Coldplay');
  assert(amp.length >= 1 && amp[0].author.includes('Coldplay'));
}

// 7. No-space Chinese/English & Chinese-alias + Title combinations
{
  const ts = searchSongs('TaylorSwift爱情故事');
  assert.strictEqual(ts[0].name, 'Love Story');
  assert.strictEqual(ts[0].author, 'Taylor Swift');

  const jay = searchSongs('周董青花瓷');
  assert.strictEqual(jay[0].name, '青花瓷');
  assert.strictEqual(jay[0].author, '周杰伦');

  const yz = searchSongs('八爷Lemon');
  assert.strictEqual(yz[0].name, 'Lemon');
  assert.strictEqual(yz[0].author, '米津玄师');
}

// 8. Pinyin initials, category, language & personal user songs
{
  const qhc = searchSongs('qhc');
  assert(qhc.some(s => s.name === '青花瓷'));

  const langRes = searchSongs('日语');
  assert(langRes.some(s => s.lang === '日语'));

  const userSong = { id: 'u-custom-1', user: true, name: '我的独奏练习', author: '我自己', aliases: '', category: '我的', lang: '华语' };
  const userRes = searchSongs('独奏练习', [userSong]);
  assert.strictEqual(userRes[0].id, 'u-custom-1');
}

// 9. Short-word boundary protection & no accidental alias-as-artist promotion
{
  // Short ASCII "ai" must NOT match substring inside "Again" / "Waiting" / "California"
  const aiRes = searchSongs('ai');
  assert(!aiRes.some(s => s.name === 'Right Here Waiting'), 'short "ai" should not match substring inside "Waiting"');

  // "天空の城ラピュタ" is a title alias on sky, NOT an artist;
  // searching "天空の城ラピュタ" should match, but rank below an actual artist named "天空の城ラピュタ" if one existed.
  const laputa = searchSongs('天空の城ラピュタ');
  assert(laputa.some(s => s.id === 'sky'));
  const fakeArtist = { id: 'u-laputa-art', user: true, name: '某首歌', author: '天空の城ラピュタ', aliases: '', category: '流行', lang: '日语' };
  const laputaWithArt = searchSongs('天空の城ラピュタ', [fakeArtist]);
  assert.strictEqual(laputaWithArt[0].id, 'u-laputa-art');
}

console.log(`song_search.js: all tests passed (${lib.length} library songs)`);
