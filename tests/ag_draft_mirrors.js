/* Offline jianpu-db transport checks. All responses are synthetic. */
'use strict';
const assert = require('node:assert/strict');
global.window = global;
require('../core.js');
Wind.jpIndex = {revision: 'pinned'};
Wind.library = [];
require('../drafts.js');

const {url, urls, fetchScore} = Wind.drafts;
const record = {filename: '练习 #1', title: '练习', ordinal: 1};
const path = 'pinned/scores/' + encodeURIComponent(record.filename) + '.txt';
const sources = [
  'https://raw.githubusercontent.com/Francium-223/jianpu-db/' + path,
  'https://fastly.jsdelivr.net/gh/Francium-223/jianpu-db@' + path,
  'https://gcore.jsdelivr.net/gh/Francium-223/jianpu-db@' + path,
];
const exercise = 'title=练习\nbpm=80\n%---\n4/4 1 2 3 4 |\n%END';

async function run() {
  assert.deepEqual(urls(record), sources);
  assert.equal(url(record), sources[0]);
  assert.throws(() => urls({filename: '../bad'}), /文件名无效/);

  const attempts = [];
  const score = await fetchScore(record, new AbortController().signal, {
    async fetch(source, options) {
      attempts.push(source);
      assert.equal(options.credentials, 'omit');
      assert.equal(options.referrerPolicy, 'no-referrer');
      assert.equal(options.redirect, 'error');
      if (attempts.length === 1) throw new TypeError('offline');
      if (attempts.length === 2) return new Response(null, {status: 503});
      return new Response(exercise);
    },
  });
  assert.deepEqual(attempts, sources);
  assert.equal(score.title, record.title);
  assert.equal(score.tracks[0].bpm, 80);

  for (const [response, error] of [
    [new Response(null, {status: 404}), /404/],
    [new Response('<html>invalid</html>'), /分隔符/],
    [new Response(exercise.replace('练习', '其他')), /曲名与索引不符/],
  ]) {
    const calls = [];
    await assert.rejects(fetchScore(record, undefined, {
      fetch: async source => { calls.push(source); return response; },
    }), error);
    assert.deepEqual(calls, [sources[0]]);
  }

  // A pending body is still in flight, just like a request waiting for headers.
  for (const winner of [1, 2]) {
    const seen = [], signals = [], start = performance.now();
    const loaded = await fetchScore(record, undefined, {
      hedgeMs: 40, timeoutMs: 1500,
      async fetch(source, {signal}) {
        seen.push(source);
        signals.push(signal);
        if (source === sources[winner]) return new Response(exercise);
        const wait = () => new Promise((_, reject) => {
          signal.addEventListener('abort', () => reject(signal.reason), {once: true});
        });
        return source === sources[0] ? wait() : {ok: true, text: wait};
      },
    });
    const elapsed = performance.now() - start;
    assert(elapsed >= winner * 35 && elapsed < 1200, elapsed);
    assert.equal(loaded.title, record.title);
    assert.deepEqual(seen, sources.slice(0, winner + 1));
    assert(signals.slice(0, winner).every(s => s.aborted));
    assert(!signals[winner].aborted);
  }
  for (const [response, error] of [[new Response(null, {status: 404}), /404/],
    [new Response('bad body'), /分隔符/]]) {
    const signals = [];
    await assert.rejects(fetchScore(record, undefined, { hedgeMs: 10, async fetch(source, {signal}) {
      signals.push(signal);
      return source === sources[0] ? new Promise(() => {}) : response;
    }}), error);
    assert.equal(signals.length, 2);
    assert(signals[0].aborted);
  }
  const stalled = [];
  await assert.rejects(fetchScore(record, undefined, { timeoutMs: 20, hedgeMs: 100,
    fetch(source, {signal}) { stalled.push(signal); return new Promise(() => {}); }
  }), /无法从源站或镜像读取谱稿/);
  assert.equal(stalled.length, 3);
  assert(stalled.every(s => s.aborted));

  const controller = new AbortController();
  const calls = [];
  const deps = {
    fetch(source, {signal}) {
      calls.push(source);
      return new Promise((_, reject) => {
        signal.addEventListener('abort', () => reject(signal.reason), {once: true});
      });
    },
  };
  const pending = fetchScore(record, controller.signal, deps);
  controller.abort();
  await assert.rejects(pending, {name: 'AbortError'});
  await assert.rejects(fetchScore(record, controller.signal, deps), {name: 'AbortError'});
  assert.deepEqual(calls, [sources[0]]);
  const outer = new AbortController(), active = [];
  await assert.rejects(fetchScore(record, outer.signal, { hedgeMs: 10, fetch(source, {signal}) {
    active.push(signal);
    if (active.length === 2) outer.abort('stop');
    return new Promise(() => {});
  }}), {name: 'AbortError'});
  assert.equal(active.length, 2);
  assert(active.every(s => s.aborted));
  console.log('ag_draft_mirrors OK: priority, hedges, timeouts, terminal errors and cancellation');
}

run().catch(error => { console.error(error); process.exitCode = 1; });
