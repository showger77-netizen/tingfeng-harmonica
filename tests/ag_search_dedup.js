/* Offline Node regression test for finder/recording-search identity, suffix normalization, dirty Unknown Artist cleanup, collaborator re-ranking, and cross-tier ranking. */
'use strict';
global.window = global;
const assert = require('node:assert/strict');

for (const f of [
  'core', 'library', 'assets/pop', 'catalog', 'assets/jay', 'easybook', 'assets/world',
  'assets/editions', 'collections', 'artist-credits', 'song-search',
  'assets/recordings', 'assets/jianpu-index', 'drafts', 'finder', 'recording-search'
]) {
  require('../' + f + '.js');
}

const W = Wind;

async function run() {
  // 1. Canonical titleKey strips mix/remaster/prod suffixes while keeping core subtitles
  assert.equal(W.finder.titleKey('First Love - 2022 Mix'), 'firstlove');
  assert.equal(W.finder.titleKey('Fly Me To The Moon (In Other Words) - 2007 MIX'), 'flymetothemooninotherwords');
  assert.equal(W.finder.titleKey('She Will Be Loved - Radio Mix'), 'shewillbeloved');
  assert.equal(W.finder.titleKey('Please Come Home for Christmas - Eagles 2013 Remaster'), 'pleasecomehomeforchristmas');

  // 2. Leading "The " artist normalization merges "The Kid LAROI" and "Kid Laroi and Justin Bieber"
  assert.equal(W.finder.credit('The Kid LAROI').by, W.finder.credit('Kid Laroi and Justin Bieber').by);
  assert.equal(W.finder.credit('The Carpenters').by, W.finder.credit('Carpenters').by);
  assert.equal(W.finder.credit('The Jackson 5').by, W.finder.credit('Jackson 5').by);
  assert.notEqual(W.finder.credit('The Who').by, 'who');

  // 3. Unspaced Japanese × collaborator splitting without breaking band names
  const daokoCollabJp = W.finder.credit('DAOKO×米津玄師');
  const daokoCollabCn = W.finder.credit('DAOKO × 米津玄师');
  assert.equal(daokoCollabJp.by, 'daoko');
  assert.equal(daokoCollabCn.by, 'daoko');
  assert(daokoCollabJp.terms.includes('daoko'));
  assert(daokoCollabJp.terms.includes('米津玄师'));
  assert(daokoCollabJp.terms.includes('kenshiyonezu'));
  assert.equal(W.finder.credit('AC/DC').by, 'acdc');
  assert.equal(W.finder.credit('K/DA').by, 'kda');
  assert.equal(W.finder.credit('C&K').by, 'ck');
  assert.equal(W.finder.credit('&TEAM').by, 'team');
  assert.equal(W.finder.credit('DISH//').by, 'dish');

  // 4. Placeholder artists ('Unknown Artist', 'Various Artists', '未知歌手') never leak into credit() or info results
  for (const bad of ['Unknown Artist', 'Various Artists', '[unknown]', '未知歌手', '佚名']) {
    assert.equal(W.finder.credit(bad).by, '');
  }
  const hanabi = await W.finder.search('打上花火');
  assert(hanabi.length >= 1);
  assert(hanabi.every(r => !/unknown|various|未知/i.test(r.artist || '')));
  const hanabiDaoko = hanabi.find(r => r.key === '打上花火' && r.by === 'daoko');
  assert(hanabiDaoko, 'Expected 打上花火 credited to DAOKO × 米津玄师');
  assert.equal(hanabiDaoko.artist, 'DAOKO × 米津玄师');

  // Searching 'DAOKO' or '米津玄师' or 'Kenshi Yonezu 打上花火' finds DAOKO × 米津玄师
  const byDaoko = await W.finder.search('DAOKO');
  assert(byDaoko.some(r => r.key === '打上花火' && r.artist === 'DAOKO × 米津玄师'));
  assert(byDaoko.some(r => r.key === 'ステップアップlove' && r.artist === 'DAOKO × 岡村靖幸'));
  const byMulti = await W.finder.search('DAOKO Kenshi Yonezu 打上花火');
  assert.equal(byMulti[0].key, '打上花火');
  assert.equal(byMulti[0].artist, 'DAOKO × 米津玄师');

  // Unknown-artist chart entries without correction are cleanly dropped from info
  const qfzy = await W.finder.search('Qian Fen Zhi Yi');
  assert(qfzy.every(r => !/unknown|various/i.test(r.artist || '')));

  // 5. First Love returns canonical 'First Love' (not duplicated with 'First Love - 2022 Mix')
  const firstLove = await W.finder.search('First Love');
  const utadaRows = firstLove.filter(r => r.key === 'firstlove' && r.by === '宇多田光');
  assert.equal(utadaRows.length, 1);
  assert.equal(utadaRows[0].title, 'First Love');

  // 6. Stay merges The Kid LAROI (info) into Kid Laroi (midi) and surfaces Zedd / Post Malone;
  //    specifying collaborator 'Justin Bieber Stay' ranks Kid Laroi and Justin Bieber #1
  const stay = await W.finder.search('Stay');
  const stayExact = stay.filter(r => r.key === 'stay');
  assert.equal(stayExact.filter(r => r.by === 'kidlaroi').length, 1);
  assert.equal(stayExact[0].kind, 'midi');
  assert(stayExact.some(r => r.kind === 'info' && r.by === 'zedd'));
  const jbStay = await W.finder.search('Justin Bieber Stay');
  assert.equal(jbStay[0].key, 'stay');
  assert.equal(jbStay[0].by, 'kidlaroi');

  // 7. Verified/playable results rank ahead of info-only hits for exact title matches
  const yesterday = await W.finder.search('Yesterday');
  assert.equal(yesterday[0].kind, 'local');
  assert.equal(yesterday[0].artist, 'The Beatles');

  const hero = await W.finder.search('Hero');
  assert.equal(hero[0].kind, 'midi');
  assert.equal(hero[0].artist, 'Mariah Carey');

  // 8. BiMMuDa MIDI (bb-1973-5) is not overwritten by Lakh (lm-501), and Westlife info remains visible
  const myLove = await W.finder.search('My Love');
  const myLoveExact = myLove.filter(r => r.key === 'mylove');
  const paul = myLoveExact.find(r => r.by === 'paulmccartney');
  assert(paul && paul.mid === 'bb-1973-5', paul);
  assert(myLoveExact.some(r => r.kind === 'info' && r.by === 'westlife'));

  // 9. Cross-tier preservation: local + info does not drop rough draft/midi
  const yueding = await W.finder.search('约定');
  const ydExact = yueding.filter(r => r.key === '约定');
  assert(ydExact.some(r => r.kind === 'local' && r.by === '周蕙'));
  assert(ydExact.some(r => r.kind === 'draft' && r.by === '陈奕迅'));
  assert(ydExact.some(r => r.kind === 'info'));
  assert.deepEqual(ydExact.filter(r => r.kind === 'info').map(r => r.by), ['王菲', '张靓颖', '光良']);
  assert(stayExact.length > 3 && stayExact.some(r => r.by === 'postmalone'));
  const unsigned = (await W.finder.search('遇见')).find(r => r.key === '遇见' && r.kind === 'draft');
  assert(unsigned && !unsigned.by && !unsigned.artist && !unsigned.inferred);

  // 10. MusicBrainz processRecordings:
  //     - deduplicates 2022 Mix against canonical title
  //     - drops Unknown Artist / Various Artists
  //     - ranks DAOKO×米津玄師 duet ahead of higher-raw-score 米津玄師 solo when query specifies DAOKO
  const mbFirstLove = W.recordings._internal.processRecordings([
    {
      id: 'a1', score: 100, title: 'First Love',
      'artist-credit': [{ name: '宇多田光', artist: { id: 'u1', name: '宇多田光' } }],
      releases: [{ status: 'Official', title: 'First Love' }],
    },
    {
      id: 'a2', score: 95, title: 'First Love - 2022 Mix',
      'artist-credit': [{ name: '宇多田光', artist: { id: 'u1', name: '宇多田光' } }],
      releases: [{ status: 'Official', title: 'First Love' }],
    },
  ], 'First Love');
  assert.equal(mbFirstLove.length, 1);

  const mbHanabiRaw = [
    {
      id: 'u0', score: 100, title: '打上花火',
      'artist-credit': [{ name: 'Unknown Artist', artist: { id: 'unk', name: '[unknown]' } }],
      releases: [{ status: 'Official', title: 'Comp' }],
    },
    {
      id: 's1', score: 100, title: '打上花火',
      'artist-credit': [{ name: '米津玄師', artist: { id: 'y1', name: '米津玄師' } }],
      releases: [{ status: 'Official', title: 'BOOTLEG' }],
    },
    {
      id: 'd1', score: 82, title: '打上花火',
      'artist-credit': [{ name: 'DAOKO×米津玄師', artist: { id: 'dy1', name: 'DAOKO×米津玄師' } }],
      releases: [{ status: 'Official', title: '打上花火' }],
    },
  ];
  for (const q of ['DAOKO', 'DAOKO 打上花火', '打上花火 DAOKO', 'DAOKO 米津玄师 打上花火']) {
    const processed = W.recordings._internal.processRecordings(mbHanabiRaw, q);
    assert(processed.every(r => !/unknown/i.test(r.artist)), `Unknown leaked for ${q}`);
    assert.equal(processed[0].artist, 'DAOKO×米津玄師', `Expected duet #1 in processRecordings for "${q}", got ${JSON.stringify(processed)}`);
    const merged = await W.finder.search(q, { remote: processed });
    const topHanabi = merged.filter(r => r.key === '打上花火');
    assert(topHanabi.length >= 1, `Expected 打上花火 in finder.search("${q}")`);
    assert.equal(topHanabi[0].by, 'daoko', `Expected DAOKO duet #1 in finder.search("${q}"), got ${JSON.stringify(topHanabi)}`);
    assert(topHanabi.every(r => r.by === 'daoko'), `Non-DAOKO solo should not remain when DAOKO was specified in "${q}": ${JSON.stringify(topHanabi)}`);
  }

  // Remote-to-local conversion must not bypass either part of a query.
  const remote = [
    ['Lemon', '米津玄師'], ['Rolling in the Deep', 'Adele'], ['Imagine', 'John Lennon'],
    ['晴天', '周杰伦'], ['十年', '陈奕迅'], ['Love Story', 'Taylor Swift'], ['Hello', 'Adele'],
  ].map(([title, artist]) => ({ title, artist }));
  for (const q of ['Adele Lemon', '周杰伦 十年', '陈奕迅 晴天', 'Taylor Swift Hello']) {
    assert.deepEqual(await W.finder.search(q, { remote }), [], q);
  }
  for (const [q, title, artist] of [
    ['陈奕迅 十年', '十年', '陈奕迅'], ['十年 陈奕迅', '十年', '陈奕迅'],
    ['周杰伦 晴天', '晴天', '周杰伦'], ['DAOKO 打上花火', '打上花火', 'DAOKO'],
    ['打上花火 DAOKO', '打上花火', 'DAOKO'], ['宇多田ヒカル First Love', 'First Love', '宇多田光'],
    ['王菲 因为爱情', '因为爱情', '王菲'], ['陈奕迅 因为爱情', '因为爱情', '陈奕迅'],
    ['张靓颖 约定', '约定', '张靓颖'], ['Post Malone Stay', 'Stay', 'Post Malone'],
    ['Hello Lionel Richie', 'Hello', 'Lionel Richie'],
  ]) {
    const [top] = await W.finder.search(q, { remote: [...remote, { title: 'Hello', artist: 'Lionel Richie' }] });
    assert(top && top.key === W.finder.titleKey(title) && top.artist.includes(artist), q);
    assert.equal(top.priority, 0, q);
  }
  for (const [title, artist, kind] of [
    ['Lemon', '米津玄師', 'local'], ['Stay', 'The Kid LAROI', 'midi'], ['约定', '陈奕迅', 'draft'],
    ['Remote Title', 'Remote Artist', 'info'],
  ]) {
    const q = 'Zephyr Name ' + title;
    const [hit] = await W.finder.search(q, { remote: [{ title, artist, aliases: ['Zephyr Name'] }] });
    assert.equal(hit?.kind, kind, q);
    assert.deepEqual(await W.finder.search(q), [], 'Alias leaked into offline cache: ' + q);
  }
  const numbered = Array.from({ length: 12 }, (_, i) => ({ title: 'Mock Remote Song ' + (i + 1), artist: 'Mock Singer' }));
  assert.equal((await W.finder.search('Mock Remote Song', { remote: numbered })).length, 12);
  const unrelated = ['能不能和我留在台北(陪我幾天)', 'BIG CITY RODEO', 'SHOOT IT OUT', 'O Little Town of Bethlehem'];
  const beatles = await W.finder.search('Let It Be');
  assert.equal(beatles[0].title, 'Let It Be');
  assert(!beatles.some(r => unrelated.includes(r.title)));
  // Also exercise short tokens without the exact-title cleanup as a safety net.
  for (const term of ['let', 'it', 'be', 'trib']) {
    const bad = { title: 'Zephyr Little Town', artist: 'EXILE TRIBE' };
    const matches = await W.finder.search('Zephyr ' + term, { remote: [bad] });
    assert.equal(matches.some(r => r.title === bad.title), term === 'trib', term);
  }
  console.log('ag_search_dedup.js: all tests passed');
}

run().catch(err => {
  console.error(err);
  process.exit(1);
});
