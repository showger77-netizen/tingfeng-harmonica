/* Node.js tests for Wind artist-credits.js & integration with songSearch. */
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const ROOT = path.resolve(__dirname, '..');

function loadWind() {
  const windowObj = { innerWidth: 1280, Wind: null };
  const ctx = vm.createContext({
    window: windowObj,
    globalThis: windowObj,
    console, Math, Set, Map, WeakMap, Array, Object, String, Number, RegExp, Error,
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
  runFile('assets/editions.js');
  runFile('collections.js');

  const beforeLen = windowObj.Wind.library.length;
  assert.ok(beforeLen >= 200);
  assert.ok(!windowObj.Wind.library.some(s => s.id.startsWith('hook-')));
  const beforeOrder = windowObj.Wind.library.map(s => s.id);
  const skyBefore = windowObj.Wind.library.find(s => s.id === 'sky');
  const snapshotSky = { name: skyBefore.name, author: skyBefore.author, bpm: skyBefore.bpm, src: skyBefore.src };

  runFile('artist-credits.js');
  runFile('song-search.js');

  assert.equal(windowObj.Wind.library.length, beforeLen, 'library length must not change');
  assert.deepEqual(windowObj.Wind.library.map(s => s.id), beforeOrder, 'library order must not change');
  assert.equal(skyBefore.name, snapshotSky.name);
  assert.equal(skyBefore.author, snapshotSky.author);
  assert.equal(skyBefore.bpm, snapshotSky.bpm);
  assert.equal(skyBefore.src, snapshotSky.src);

  return windowObj.Wind;
}

const W = loadWind();

function searchSongs(q) {
  const c = W.songSearch.compile(q);
  return W.library
    .filter(s => c.match(s))
    .map((s, i) => ({ s, r: c.rank(s), i }))
    .sort((a, b) => b.r - a.r || a.i - b.i)
    .map(x => x.s);
}

function topArtist(q) {
  const fn = W.songSearch.artistQuery(q);
  return W.artists
    .map(a => ({ a, s: fn(a) }))
    .filter(x => x.s > 0)
    .sort((x, y) => y.s - x.s || y.a.list.length - x.a.list.length)
    .map(x => x.a);
}

// 1. Match the instrumental by movie, composer, opening title or former search terms.
{
  const sky = W.library.find(s=>s.id==='sky');
  assert.equal(sky.author,'久石让');
  assert.equal(sky.vocalist,undefined);
  assert.match(sky.edition,/电影片头/);
  assert.ok(!W.artists.find(a=>a.title==='井上杏美')?.list.includes(sky));
  for(const query of ['宫崎骏 天空之城','久石譲 空から降ってきた少女','The Girl Who Fell From the Sky',
    '井上杏美天空之城','いのうえあずみ きみをのせて','Kimi o Nosete','Carrying You','天空の城ラピュタ'])
    assert.equal(searchSongs(query)[0]?.id,'sky',query);
  for(const query of ['Itsumo Nando Demo','木村弓 千と千尋の神隠し','Yumi Kimura いつもなんどでも'])
    assert.equal(searchSongs(query)[0]?.id,'always',query);
  assert.equal(topArtist('天空の城ラピュタ').length, 0);
  assert.equal(topArtist('君をのせて').length, 0);
  for (const q of ['井上あずみ 君をのせて', 'Azumi Inoue Carrying You', '井上杏美天空之城', 'jingshangxingmei Kimi wo Nosete'])
    assert.equal(searchSongs(q)[0]?.id, 'sky',q);
}

// 2. Wiz Khalifa feat. Charlie Puth ('song-see-you-again')
{
  const wiz = W.artists.find(a => a.title === 'Wiz Khalifa');
  const cp = W.artists.find(a => a.title === 'Charlie Puth');
  const duo = W.artists.find(a => a.title === 'Wiz Khalifa feat. Charlie Puth');
  assert.ok(wiz && wiz.list.some(s => s.id === 'song-see-you-again'));
  assert.ok(cp && cp.list.some(s => s.id === 'song-see-you-again'));
  assert.ok(duo && duo.list.some(s => s.id === 'song-see-you-again'));
  assert.equal(new Set(cp.list.map(s => s.id)).size, cp.list.length);
  assert.equal(new Set(wiz.list.map(s => s.id)).size, wiz.list.length);

  const song = W.library.find(s => s.id === 'song-see-you-again');
  assert.equal(song.author, 'Wiz Khalifa feat. Charlie Puth');

  // Searching Charlie Puth must NOT match Maroon 5 solo songs
  const cpRes = searchSongs('Charlie Puth');
  assert.ok(cpRes.some(s => s.id === 'song-see-you-again'));
  assert.ok(!cpRes.some(s => s.author === 'Maroon 5'), 'Charlie Puth must not match Maroon 5 solo');

  assert.ok(topArtist('断眉').some(a => a.title === 'Charlie Puth'));
  assert.ok(topArtist('维兹卡利法').some(a => a.title === 'Wiz Khalifa'));
}

// 3. Timbaland feat. OneRepublic ('song-apologize')
{
  const tim = W.artists.find(a => a.title === 'Timbaland');
  const one = W.artists.find(a => a.title === 'OneRepublic');
  const duo = W.artists.find(a => a.title === 'Timbaland feat. OneRepublic');
  assert.ok(tim && tim.list.some(s => s.id === 'song-apologize'));
  assert.ok(one && one.list.some(s => s.id === 'song-apologize'));
  assert.ok(duo && duo.list.some(s => s.id === 'song-apologize'));
  assert.equal(W.library.find(s => s.id === 'song-apologize').author, 'Timbaland feat. OneRepublic');
  assert.ok(topArtist('共和时代').some(a => a.title === 'OneRepublic'));
}

// 4. The Chainsmokers & Coldplay ('song-something-just-like-this')
{
  const cs = W.artists.find(a => a.title === 'The Chainsmokers');
  const cp = W.artists.find(a => a.title === 'Coldplay');
  const duo = W.artists.find(a => a.title === 'The Chainsmokers & Coldplay');
  assert.ok(cs && cs.list.some(s => s.id === 'song-something-just-like-this'));
  assert.ok(cp && cp.list.some(s => s.id === 'song-something-just-like-this'));
  assert.ok(duo && duo.list.some(s => s.id === 'song-something-just-like-this'));
  assert.equal(W.library.find(s => s.id === 'song-something-just-like-this').author, 'The Chainsmokers & Coldplay');
  assert.ok(topArtist('酷玩乐队').some(a => a.title === 'Coldplay'));
  assert.ok(searchSongs('酷玩乐队 Something Just Like This').some(s => s.id === 'song-something-just-like-this'));
}

// 5. 王菲、陈奕迅 ('song-yinweiaiqing') & Maroon 5 feat. Wiz Khalifa ('song-payphone')
{
  const eason = W.artists.find(a => a.title === '陈奕迅');
  const faye = W.artists.find(a => a.title === '王菲');
  assert.ok(eason && eason.list.some(s => s.id === 'song-yinweiaiqing'));
  assert.ok(faye && faye.list.some(s => s.id === 'song-yinweiaiqing'));
  assert.equal(new Set(eason.list.map(s => s.id)).size, eason.list.length);
  assert.equal(new Set(faye.list.map(s => s.id)).size, faye.list.length);
  assert.equal(W.library.find(s => s.id === 'song-yinweiaiqing')?.author, '王菲、陈奕迅');
  for (const q of ['陈奕迅 因为爱情', 'Eason Chan 因为爱情', '王菲 因为爱情', 'Faye Wong 因为爱情']) {
    assert.equal(searchSongs(q)[0]?.id, 'song-yinweiaiqing', q);
  }
  const fayeSongs = searchSongs('王菲');
  assert.ok(fayeSongs.some(s => s.id === 'song-yinweiaiqing'));
  assert.ok(!fayeSongs.some(s => s.author === '陈奕迅'), '王菲 search must not leak 陈奕迅 solo tracks');
  const easonSongs = searchSongs('陈奕迅');
  assert.ok(easonSongs.some(s => s.id === 'song-yinweiaiqing'));
  assert.ok(!easonSongs.some(s => s.author === '王菲'), '陈奕迅 search must not leak 王菲 solo tracks');

  const m5 = W.artists.find(a => a.title === 'Maroon 5');
  const wiz = W.artists.find(a => a.title === 'Wiz Khalifa');
  assert.ok(m5 && m5.list.some(s => s.id === 'song-payphone'));
  assert.ok(wiz && wiz.list.some(s => s.id === 'song-payphone'));
}

// 6. Band with '&' like Simon & Garfunkel must NOT be split into separate Simon / Garfunkel entries
{
  assert.ok(W.artists.some(a => a.title === 'Simon & Garfunkel'));
  assert.ok(!W.artists.some(a => a.title === 'Simon' || a.title === 'Garfunkel'));
}

// 6. Verify W.artists remains sorted by list.length desc, then title
for (let i = 1; i < W.artists.length; i++) {
  const prev = W.artists[i - 1], cur = W.artists[i];
  assert.ok(
    prev.list.length > cur.list.length ||
      (prev.list.length === cur.list.length && prev.title.localeCompare(cur.title, 'zh-CN') <= 0),
    `W.artists sort order broken at ${i}: ${prev.title}(${prev.list.length}) vs ${cur.title}(${cur.list.length})`
  );
}

console.log('artist_credits.js: all tests passed');
