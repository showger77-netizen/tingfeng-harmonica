/* Offline Node tests for Wind.midiCatalog using real MIDI files and mocked fetch. */
'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

globalThis.window = globalThis;
globalThis.Wind = {};

require('../core.js');
require('../timing.js');
require('../formats.js');
const midiCatalog = require('../midi-catalog.js');

async function run() {
  // 1. URL validation & fixed endpoints
  assert.strictEqual(
    midiCatalog.url({ mid: 'pop-330' }),
    'https://raw.githubusercontent.com/music-x-lab/POP909-Dataset/d83e6edba6872a704f5d3b8b32f5cb540088dae6/POP909/330/330.mid'
  );
  assert.strictEqual(
    midiCatalog.url({ mid: 'bb-2009-5' }),
    'https://raw.githubusercontent.com/madelinehamilton/BiMMuDa/d9b2222f723432ab1b6474cf059d9c9c1e1f73fe/bimmuda_dataset/2009/5/2009_05_full.mid'
  );
  for (const bad of ['pop-000', 'pop-910', 'bb-1949-1', 'bb-2026-1', 'bb-2009-6', '../etc/passwd', '']) {
    assert.throws(() => midiCatalog.url({ mid: bad }), /不支持/);
  }

  // 2. Real BiMMuDa MIDI file: tests/results/bb2009_5.mid
  const bbBuf = fs.readFileSync(path.join(__dirname, 'results', 'bb2009_5.mid'));
  const bbTrack = midiCatalog.read(bbBuf.buffer.slice(bbBuf.byteOffset, bbBuf.byteOffset + bbBuf.byteLength), {
    mid: 'bb-2009-5',
    bpm: 120,
    meter: '4/4',
  });
  assert(bbTrack.text && bbTrack.text.length > 20, 'Expected parsed notation');
  assert(bbTrack.bpm >= 30 && bbTrack.bpm <= 240);
  assert(bbTrack.source.includes('BiMMuDa') && bbTrack.source.includes('bb-2009-5'));
  const parsedNotes = globalThis.Wind.parse(bbTrack.text, bbTrack.root, bbTrack.meter);
  const pitched = parsedNotes.filter(n => n.m !== null);
  assert.strictEqual(pitched.filter(n=>!n.hold).length,457);
  assert(Math.abs(bbTrack.timing[2].at(-1)[1]-424.45*60/119)<.035);
  assert(pitched.every(n => n.m >= 60 && n.m <= 97), 'Should fit C 12-hole range 60..97');

  // 3. Synthetic multi-tempo POP909-like MIDI via fetchScore mock (credentials: omit, redirect: error, no-referrer)
  const synthBuf = globalThis.Wind.files.midiFile(
    globalThis.Wind.parse('0 1 2 3 | 4 5 6 7 |', 60, '4/4'),
    108,
    '4/4',
    [[0, 0], [4, 2.222222], [8, 4.0]],
    108
  );
  // Rename track in synthBuf? Actually bb-2010-1 works on any track name; test fetchScore security flags
  const fetchCalls = [];
  const res = await midiCatalog.fetchScore({ mid: 'bb-2010-1', bpm: 108, meter: '4/4' }, undefined, {
    fetch: async (u, init) => {
      fetchCalls.push({ u, init });
      return {
        ok: true,
        status: 200,
        headers: { get: () => String(synthBuf.byteLength) },
        arrayBuffer: async () => synthBuf.buffer.slice(synthBuf.byteOffset, synthBuf.byteOffset + synthBuf.byteLength),
      };
    },
  });
  assert.strictEqual(fetchCalls.length, 1);
  assert.strictEqual(fetchCalls[0].init.credentials, 'omit');
  assert.strictEqual(fetchCalls[0].init.redirect, 'error');
  assert.strictEqual(fetchCalls[0].init.referrerPolicy, 'no-referrer');
  assert.strictEqual(res.velocities, undefined, 'Uniform velocity must omit velocities array');
  assert(res.timing && res.timing[2].length >= 2, 'Expected valid timing');

  const row = { mid: 'bb-2010-1', bpm: 108, meter: '4/4' };
  const sources = midiCatalog.urls(row);
  const suffix = 'madelinehamilton/BiMMuDa@d9b2222f723432ab1b6474cf059d9c9c1e1f73fe/bimmuda_dataset/2010/1/2010_01_full.mid';
  assert.deepStrictEqual(sources, [midiCatalog.url(row),
    'https://fastly.jsdelivr.net/gh/' + suffix, 'https://gcore.jsdelivr.net/gh/' + suffix]);
  const tried = [];
  const viaMirror = await midiCatalog.fetchScore(row, undefined, { fetch: async (url, init) => {
    tried.push(url);
    assert.strictEqual(init.credentials, 'omit');
    assert.strictEqual(init.redirect, 'error');
    assert.strictEqual(init.referrerPolicy, 'no-referrer');
    if (url === sources[0]) throw new TypeError('blocked');
    if (url === sources[1]) return new Response(null, {status: 503});
    return new Response(synthBuf);
  } });
  assert.deepStrictEqual(tried, sources);
  assert.deepStrictEqual(viaMirror, res);
  for (const [response, expected, target = row] of [
    [new Response(null, {status: 404}), /404/],
    [new Response('invalid'), /MIDI/],
    [new Response(null, {headers: {'content-length': '3000000'}}), /2 MB/],
    [new Response(synthBuf), /不完整/, {...row, size: 1}],
  ]) {
    let calls = 0;
    await assert.rejects(midiCatalog.fetchScore(target,
      undefined, {fetch: async () => { calls++; return response; }}), expected);
    assert.strictEqual(calls, 1);
  }
  const cancel = new AbortController();
  let count = 0;
  await assert.rejects(midiCatalog.fetchScore(row, cancel.signal, {fetch: async () => {
    count++;
    cancel.abort();
    throw new TypeError('stopped');
  }}), {name: 'AbortError'});
  assert.strictEqual(count, 1);
  const timed = [];
  await midiCatalog.fetchScore(row, undefined, {timeoutMs: 25, fetch: (source, {signal}) => {
    timed.push(source);
    if (source !== sources[0]) return new Response(synthBuf);
    return new Promise((_, reject) => signal.addEventListener('abort', () => reject(signal.reason)));
  }});
  assert.deepStrictEqual(timed, sources.slice(0, 2));

  // 4. Reject >2MB response and AbortSignal
  await assert.rejects(
    () => midiCatalog.fetchScore({ mid: 'bb-2010-1' }, undefined, {
      fetch: async () => ({
        ok: true,
        status: 200,
        headers: { get: () => String(3 * 1024 * 1024) },
        arrayBuffer: async () => new ArrayBuffer(8),
      }),
    }),
    /2 MB/
  );
  const ac = new AbortController();
  ac.abort();
  await assert.rejects(
    () => midiCatalog.fetchScore({ mid: 'bb-2010-1' }, ac.signal, { fetch: async () => ({}) }),
    err => err.name === 'AbortError'
  );

  console.log('midi_catalog.js: all tests passed');
}

run().catch(err => {
  console.error(err);
  process.exit(1);
});
