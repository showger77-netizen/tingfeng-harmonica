/* Offline Node unit tests for Wind.recordings.search (no external network). */
'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const recordings = require('../recording-search.js');

const qMbPath = path.join(__dirname, 'results', 'q_mb.json');
const qMb = JSON.parse(fs.readFileSync(qMbPath, 'utf8'));

function makeResponse(body, { ok = true, status = 200, contentLength = null } = {}) {
  const text = typeof body === 'string' ? body : JSON.stringify(body);
  return {
    ok,
    status,
    headers: {
      get: k => (k.toLowerCase() === 'content-length' && contentLength != null ? String(contentLength) : null),
    },
    text: async () => text,
  };
}

async function run() {
  // 1. Lucene escaping & query building
  const esc = recordings._internal.escapeLucene('a+b-c(1):[2]/3?');
  assert.strictEqual(esc, 'a\\+b\\-c\\(1\\)\\:\\[2\\]\\/3\\?');
  const singleQ = recordings._internal.buildLuceneQuery('晴天');
  assert(singleQ.includes('recording:"晴天"') && singleQ.includes('artist:"晴天"'));
  const comboQ = recordings._internal.buildLuceneQuery('周杰伦 晴天');
  assert(comboQ.includes('artist:"周杰伦" AND recording:"晴天"'));

  // 2. Real MusicBrainz fixture filtering (live filtered out, studio kept, Simplified/Traditional dedup)
  const fromFixture = recordings._internal.processRecordings(qMb.recordings, '周杰伦 不爱我就拉倒');
  assert(fromFixture.length >= 1, 'Expected studio match from q_mb.json');
  assert(fromFixture.every(r => !/Time Machine|William Castle|Rain All Night/i.test(r.title)), 'Live recordings should be filtered out');
  assert.strictEqual(fromFixture.filter(r=>r.title.includes('拉倒')).length,1,'Same artist id, not a second cover');
  assert.match(fromFixture[0].title,/不[愛爱]我就拉倒/);
  assert.match(fromFixture[0].artist,/Jay Chou/);
  assert(fromFixture[0].aliases.includes('周杰伦'));
  assert.strictEqual(fromFixture[0].duration, 246);

  // 3. Preserve distinct credits for UI expansion, but deduplicate recordings of one version.
  const mockPayload = {
    recordings: [
      {
        id: '11111111-1111-1111-1111-111111111111',
        score: 99,
        title: 'Love Story (Karaoke Version)',
        length: 230000,
        'artist-credit': [{ name: 'Karaoke Band' }],
        releases: [{ title: 'Karaoke Hits', status: 'Official' }],
      },
      {
        id: '22222222-2222-2222-2222-222222222222',
        score: 95,
        title: 'Love Story',
        length: 235000,
        'artist-credit': [{ name: 'Taylor Swift', joinphrase: ' & ' }, { name: 'Guest' }],
        releases: [{ title: 'Fearless', status: 'Official' }],
      },
      {
        id: '33333333-3333-3333-3333-333333333333',
        score: 90,
        title: 'Love Story (Remastered)',
        length: 235000,
        'artist-credit': [{ name: 'Taylor Swift', joinphrase: ' & ' }, { name: 'Guest' }],
        releases: [{ title: 'Fearless', status: 'Bootleg' }],
      },
      {
        id: '44444444-4444-4444-4444-444444444444',
        score: 88,
        title: 'Love Story',
        length: 210000,
        'artist-credit': [{ name: 'Artist B' }],
        releases: [{ title: 'Album B', status: 'Official' }],
      },
      {
        id: '55555555-5555-5555-5555-555555555555',
        score: 85,
        title: 'Love Story',
        length: 200000,
        'artist-credit': [{ name: 'Artist C' }],
        releases: [{ title: 'Album C', status: 'Official' }],
      },
      {
        id: '66666666-6666-6666-6666-666666666666',
        score: 80,
        title: 'No Artist Track',
        length: 180000,
        'artist-credit': [],
      },
    ],
  };

  recordings.clearCache();
  let calls = [];
  const mockFetch = async (url, init) => {
    calls.push({ url, init, at: Date.now() });
    return makeResponse(mockPayload);
  };

  const res1 = await recordings.search('Love Story', undefined, { fetch: mockFetch });
  assert.strictEqual(calls.length, 1);
  assert(calls[0].url.startsWith('https://musicbrainz.org/ws/2/recording?fmt=json&limit=50&query='));
  assert.strictEqual(calls[0].init.credentials, 'omit');
  assert.strictEqual(calls[0].init.referrerPolicy, 'no-referrer');
  assert.deepStrictEqual(res1.map(r => r.artist), ['Taylor Swift & Guest', 'Artist B', 'Artist C']);
  assert.strictEqual(res1[0].artist, 'Taylor Swift & Guest');
  assert.strictEqual(res1[0].duration, 235);
  assert.strictEqual(res1[0].album, 'Fearless');
  assert.strictEqual(res1[0].id, '22222222-2222-2222-2222-222222222222');

  // 4. Cache hit does not re-fetch
  res1[0].aliases.push('temporary');
  const resCached = await recordings.search('love story', undefined, { fetch: mockFetch });
  res1[0].aliases.pop();
  assert.strictEqual(calls.length, 1);
  assert.deepStrictEqual(resCached, res1);

  // 5. Failure is recoverable and not cached
  recordings.clearCache();
  let failOnce = true;
  const flakyFetch = async (url, init) => {
    calls.push({ url, init, at: Date.now() });
    if (!url.startsWith('https://musicbrainz.org/')) throw new TypeError('blockedbyclient');
    if (failOnce) {
      failOnce = false;
      return makeResponse('Server busy', { ok: false, status: 503 });
    }
    return makeResponse(mockPayload);
  };
  await assert.rejects(() => recordings.search('Love Story', undefined, { fetch: flakyFetch }), /不可用 \(503\)/);
  assert.deepStrictEqual(calls.slice(-2).map(c => new URL(c.url).searchParams.get('country')), ['us', 'jp']);
  const recovered = await recordings.search('Love Story', undefined, { fetch: flakyFetch });
  assert.deepStrictEqual(recovered, res1);

  // 6. Oversized response rejected
  recordings.clearCache();
  await assert.rejects(
    () => recordings.search('Too Big', undefined, {
      fetch: async () => makeResponse('{}', { contentLength: 5 * 1024 * 1024 }),
    }),
    /过大/
  );

  // 7. AbortSignal cancels cleanly
  const ac = new AbortController();
  ac.abort();
  await assert.rejects(() => recordings.search('Aborted Query', ac.signal, { fetch: mockFetch }), err => err.name === 'AbortError');

  // 8. Empty query returns [] without calling fetch
  const beforeCalls = calls.length;
  assert.deepStrictEqual(await recordings.search('   ', undefined, { fetch: mockFetch }), []);
  assert.strictEqual(calls.length, beforeCalls);

  const { pickAppleCountries, processItunesResults, processRecordings } = recordings._internal;
  for (const q of ['宇多田ヒカル First Love', '米津玄師', '打上花火 DAOKO', 'さくら']) {
    assert.deepStrictEqual(pickAppleCountries(q), ['jp', 'us']);
  }
  assert.deepStrictEqual(pickAppleCountries('陈奕迅 十年'), ['hk', 'tw']);
  assert.deepStrictEqual(pickAppleCountries('Hello Lionel Richie'), ['us', 'jp']);
  const apple = [
    { trackId: 1, trackName: '打上花火', artistName: '米津玄師' },
    { trackId: 2, trackName: '打上花火', artistName: 'DAOKO×米津玄師', collectionName: 'Single', trackTimeMillis: 288560,
      get previewUrl() { throw Error('Unexpected media access'); },
      get artworkUrl100() { throw Error('Unexpected artwork access'); } },
    { trackId: 3, trackName: '打上花火 (Remastered)', artistName: 'DAOKO×米津玄師' },
    { trackId: 4, trackName: '打上花火', artistName: 'Unknown Artist' },
    { trackId: 5, trackName: '打上花火 (Live)', artistName: 'DAOKO' },
  ];
  const parsed = processItunesResults(apple, '打上花火 DAOKO');
  assert.strictEqual(parsed.length, 1);
  assert.deepStrictEqual(parsed[0], {
    id: 'apple-2', title: '打上花火', artist: 'DAOKO×米津玄師', album: 'Single', duration: 289,
    aliases: ['DAOKO', '米津玄師', 'DAOKO×米津玄師'],
  });
  assert.strictEqual(processItunesResults(apple, '打上花火').length, 2);

  const { processLrclibResults } = recordings._internal;
  const lrc = { id: 321, trackName: ' 拾风测试 ', artistName: '测试歌手', albumName: ' 唱片 ', duration: 186.75 };
  const clean = processLrclibResults([
    null, {}, { ...lrc, id: 0 }, { ...lrc, artistName: null },
    { ...lrc, trackName: '拾风测试 (Live)', artistName: '现场乐队' },
    { ...lrc, trackName: '拾风测试（伴奏）', artistName: '测试伴奏' },
    { ...lrc, get plainLyrics() { throw Error('unexpected lyrics access'); },
      get syncedLyrics() { throw Error('unexpected synced lyrics access'); } },
  ], '拾风测试');
  assert.deepStrictEqual(clean, [{ id: 'lrc-321', title: '拾风测试', artist: '测试歌手',
    album: '唱片', duration: 187, aliases: ['测试歌手'] }]);
  assert.deepStrictEqual(processLrclibResults({}, '拾风测试'), []);
  assert.strictEqual(processLrclibResults([{ ...lrc, trackName: '', name: '拾风测试', duration: -1 }],
    '拾风测试')[0].duration, null);
  for (const mode of ['503', 'empty', 'timeout']) {
    recordings.clearCache();
    const attempts = [];
    const found = await recordings.search('拾风测试 测试歌手', undefined, { timeoutMs: 35, fetch: async (url, init) => {
      attempts.push(new URL(url));
      if (attempts.length === 1) {
        if (mode === 'timeout') return new Promise((_, reject) =>
          init.signal.addEventListener('abort', () => reject(init.signal.reason), { once: true }));
        return mode === '503' ? makeResponse('', { ok: false, status: 503 }) : makeResponse({ recordings: [] });
      }
      assert.deepStrictEqual(init.headers, { Accept: 'application/json' });
      assert.strictEqual(init.credentials, 'omit');
      assert.strictEqual(init.referrerPolicy, 'no-referrer');
      assert.strictEqual(init.mode, 'cors');
      return makeResponse([lrc]);
    } });
    assert.deepStrictEqual(found, clean);
    assert.deepStrictEqual(attempts.map(u => u.hostname), ['musicbrainz.org', 'lrclib.net']);
    assert.strictEqual(attempts[1].href, 'https://lrclib.net/api/search?q=' + encodeURIComponent('拾风测试 测试歌手'));
  }
  // Both HTTP failure and a successful, irrelevant response trigger the same fallback.
  for (const status of [503, 200]) {
    recordings.clearCache();
    const urls = [];
    const found = await recordings.search('打上花火 DAOKO', undefined, { fetch: async (url, init) => {
      urls.push(new URL(url));
      assert.strictEqual(init.credentials, 'omit');
      assert.strictEqual(init.referrerPolicy, 'no-referrer');
      if (urls.length === 1) return makeResponse({ recordings: [
        { id: 'solo', title: '打上花火', 'artist-credit': [{ name: '米津玄師' }] },
      ] }, { ok: status === 200, status });
      if (urls.length === 2) return makeResponse([lrc]);
      return makeResponse({ results: apple.slice(0, 2).map(({ trackId, trackName, artistName }) =>
        ({ trackId, trackName, artistName })) });
    } });
    assert.strictEqual(found[0].id, 'apple-2');
    assert.deepStrictEqual(urls.map(u => u.hostname), ['musicbrainz.org', 'lrclib.net', 'itunes.apple.com']);
    assert.strictEqual(urls[2].pathname, '/search');
    assert.deepStrictEqual(Object.fromEntries(urls[2].searchParams),
      { media: 'music', entity: 'song', limit: '25', country: 'jp', term: '打上花火 DAOKO' });
  }

  recordings.clearCache();
  const regions = [];
  const tw = await recordings.search('周杰伦 晴天', undefined, { fetch: async url => {
    const country = new URL(url).searchParams.get('country');
    regions.push(country);
    return makeResponse(country ? { results: [{ trackId: 88, artistName: '周杰伦',
      trackName: country === 'tw' ? '晴天' : '七里香' }] } : { recordings: [] });
  } });
  assert.deepStrictEqual(regions, [null, null, 'hk', 'tw']);
  assert.strictEqual(tw[0].id, 'apple-88');

  for (const [q, title, artist] of [
    ['Adele Lemon', 'Lemon', '米津玄師'], ['周杰伦 十年', '十年', '陈奕迅'],
    ['陈奕迅 晴天', '晴天', '周杰伦'], ['Taylor Swift Hello', 'Hello', 'Adele'],
  ]) {
    assert.deepStrictEqual(processRecordings([{ id: 'wrong', title, 'artist-credit': [{ name: artist }] }], q), []);
    assert.deepStrictEqual(processItunesResults([{ trackId: 1, trackName: title, artistName: artist }], q), []);
  }
  const aliases = processRecordings([{ id: 'alias', title: 'Hello',
    'artist-credit': [{ name: '莱昂纳尔', artist: { aliases: [{ name: '[unknown]' }, { name: 'Lionel Richie' }] } }],
  }], 'Hello Lionel Richie');
  assert.deepStrictEqual(aliases[0].aliases, ['莱昂纳尔', 'Lionel Richie']);

  recordings.clearCache();
  const during = new AbortController();
  let attempts = 0;
  await assert.rejects(recordings.search('cancel', during.signal, { fetch: async () => {
    attempts++;
    during.abort();
    throw new TypeError('aborted');
  } }), err => err.name === 'AbortError');
  assert.strictEqual(attempts, 1);

  console.log('recording_search.js: all tests passed');
}

run().catch(err => {
  console.error(err);
  process.exit(1);
});
