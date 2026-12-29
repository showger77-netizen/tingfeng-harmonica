/* Node.js unit tests for Wind.sourceFollow with fake HTMLAudioElement & controlled rAF. */
'use strict';

global.window = global;
const assert = require('node:assert/strict');
require('../source-follow.js');

function createFakeEnv() {
  const listeners = new Map();
  let rafQueue = [];
  let nextRafId = 1;

  global.requestAnimationFrame = fn => {
    const id = nextRafId++;
    rafQueue.push({ id, fn });
    return id;
  };
  global.cancelAnimationFrame = id => {
    rafQueue = rafQueue.filter(item => item.id !== id);
  };

  const audio = {
    currentTime: 0,
    paused: true,
    ended: false,
    playbackRate: 1,
    pauseCalls: 0,
    playImpl: () => Promise.resolve(),
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    emit(type) {
      for (const fn of listeners.get(type) || []) fn();
    },
    play() {
      this.paused = false;
      this.ended = false;
      return this.playImpl();
    },
    pause() {
      this.pauseCalls++;
      this.paused = true;
      this.emit('pause');
    },
  };

  const stepRaf = () => {
    const batch = rafQueue;
    rafQueue = [];
    for (const item of batch) item.fn();
  };

  return { audio, stepRaf, pendingRafs: () => rafQueue.length };
}

async function run() {
  // 1. Mid-note start, offset, inter-note gap retention, deduped onIndex, end auto-pause
  {
    const { audio, stepRaf } = createFakeEnv();
    const indices = [], states = [], errors = [];
    const ctrl = Wind.sourceFollow.create({
      audio,
      onIndex: i => indices.push(i),
      onState: s => states.push(s),
      onError: e => errors.push(e),
    });

    assert.equal(ctrl.state, 'idle');
    assert.equal(ctrl.index, -1);

    // Ranges with short gaps (e.g. 0.45..0.50, 0.95..1.00) and offset = 10.0s
    const ranges = [[0.0, 0.45], [0.50, 0.95], [1.00, 1.45], [1.50, 2.00]];
    assert.equal(ctrl.load(ranges, 10.0), true);
    assert.equal(ctrl.play(1), true);
    assert.equal(audio.currentTime, 10.50);
    assert.equal(audio.playbackRate, 1);
    assert.equal(ctrl.state, 'playing');
    assert.equal(ctrl.index, 1);

    // Advance within range 1 -> no duplicate onIndex
    audio.currentTime = 10.70;
    stepRaf();
    assert.deepEqual(indices, [1]);

    // Advance into short gap between range 1 (ends 0.95) and range 2 (starts 1.00) -> holds 1
    audio.currentTime = 10.97;
    stepRaf();
    assert.equal(ctrl.index, 1);
    assert.deepEqual(indices, [1]);

    // Advance into range 2 -> fires 2
    audio.currentTime = 11.10;
    stepRaf();
    assert.deepEqual(indices, [1, 2]);

    // Seek backward to range 0 & forward to range 3
    audio.currentTime = 10.20;
    audio.emit('seeked');
    assert.deepEqual(indices, [1, 2, 0]);
    audio.currentTime = 11.60;
    stepRaf();
    assert.deepEqual(indices, [1, 2, 0, 3]);

    // Reach end of last range -> immediately pauses & resets to idle / -1
    audio.currentTime = 12.00;
    stepRaf();
    assert.equal(audio.paused, true);
    assert.equal(ctrl.state, 'idle');
    assert.equal(ctrl.index, -1);
    assert.deepEqual(states, ['playing', 'idle']);
    assert.deepEqual(indices, [1, 2, 0, 3, -1]);
    assert.deepEqual(errors, []);
  }

  // 2. Repeated pause/resume preserves index & resumes from paused position; play() from idle starts at 0
  {
    const { audio, stepRaf } = createFakeEnv();
    const indices = [], states = [];
    const ctrl = Wind.sourceFollow.create({
      audio,
      onIndex: i => indices.push(i),
      onState: s => states.push(s),
    });
    ctrl.load([[0.0, 0.5], [0.5, 1.0], [1.0, 1.5]], 2.0);

    ctrl.play();
    assert.equal(audio.currentTime, 2.0);
    assert.equal(ctrl.index, 0);

    audio.currentTime = 2.75;
    stepRaf();
    assert.equal(ctrl.index, 1);

    ctrl.pause();
    assert.equal(ctrl.state, 'paused');
    assert.equal(ctrl.index, 1);
    assert.equal(audio.paused, true);

    // Resume keeps currentTime (2.75) and index (1)
    ctrl.play();
    assert.equal(ctrl.state, 'playing');
    assert.equal(audio.currentTime, 2.75);
    assert.equal(ctrl.index, 1);

    // Stop resets to idle & -1
    ctrl.stop();
    assert.equal(ctrl.state, 'idle');
    assert.equal(ctrl.index, -1);
    assert.deepEqual(states, ['playing', 'paused', 'playing', 'idle']);
  }

  // 3. Seek out of range & idle non-interference
  {
    const { audio } = createFakeEnv();
    const ctrl = Wind.sourceFollow.create({ audio });
    ctrl.load([[1.0, 1.5], [1.5, 2.0]], 5.0);

    // Idle must NOT interfere with external audio play/pause
    audio.paused = false;
    audio.currentTime = 0.2;
    audio.emit('pause');
    audio.emit('seeked');
    audio.emit('ended');
    assert.equal(audio.pauseCalls, 0);
    assert.equal(ctrl.state, 'idle');

    // Seek outside range while playing clears state & pauses
    ctrl.play(0);
    audio.currentTime = 7.5;
    audio.emit('seeked');
    assert.equal(ctrl.state, 'idle');
    assert.equal(ctrl.index, -1);
    assert.equal(audio.paused, true);
  }

  // 4. Late play() rejection / events after load(null) or source switch must NOT affect new playback
  {
    const { audio } = createFakeEnv();
    const errors = [], states = [];
    const ctrl = Wind.sourceFollow.create({
      audio,
      onState: s => states.push(s),
      onError: e => errors.push(e),
    });

    let rejectOld;
    audio.playImpl = () => new Promise((_res, rej) => { rejectOld = rej; });
    ctrl.load([[0, 1], [1, 2]], 0);
    ctrl.play(0);

    // Switch source before old play() promise rejects
    audio.playImpl = () => Promise.resolve();
    ctrl.load([[0, 0.8], [0.8, 1.6]], 3.0);
    ctrl.play(1);
    assert.equal(ctrl.state, 'playing');
    assert.equal(ctrl.index, 1);

    // Old play() rejects now -> must NOT affect new playback or emit error
    rejectOld(new Error('late abort'));
    audio.emit('pause');
    audio.emit('ended');
    audio.emit('error');
    await Promise.resolve();
    await Promise.resolve();
    assert.equal(ctrl.state, 'playing');
    assert.equal(ctrl.index, 1);
    assert.deepEqual(errors, []);

    audio.pause();
    assert.equal(ctrl.state,'paused');
    audio.paused=false;
    audio.emit('play');
    assert.equal(ctrl.state,'playing');
    audio.currentTime=4.7;
    audio.emit('timeupdate');
    assert.equal(ctrl.state,'idle');
    assert.equal(audio.paused,true);

    // Real play() rejection while active -> resets to idle and reports Chinese error
    audio.playImpl = () => Promise.reject(new Error('decode err'));
    ctrl.load([[0, 1]], 0);
    ctrl.play(0);
    await Promise.resolve();
    await Promise.resolve();
    assert.equal(ctrl.state, 'idle');
    assert.equal(ctrl.index, -1);
    assert.equal(errors.length, 1);
  }

  // 5. Invalid timing / offset / index safely rejected
  {
    const { audio } = createFakeEnv();
    const errors = [];
    const ctrl = Wind.sourceFollow.create({ audio, onError: e => errors.push(e) });
    assert.equal(ctrl.load([], 0), false);
    assert.equal(ctrl.load([[0, 1]], -1), false);
    assert.equal(ctrl.load([[1, 0.5]], 0), false);
    assert.equal(ctrl.load([[NaN, 1]], 0), false);
    assert.equal(ctrl.load([[1, 2], [0.5, 1.5]], 0), false);
    assert.equal(ctrl.load([[0,1], [0.5,1.5]],0),false);
    assert.equal(ctrl.load([[0,0], [0.5,1.5]],0),false);
    assert.equal(ctrl.play(0), false); // nothing loaded
    ctrl.load([[0, 1], [1, 2]], 0);
    assert.equal(ctrl.play(5), false); // index out of bounds
    assert.ok(errors.length >= 6);
  }

  console.log('source_follow.js: all tests passed');
}

run().catch(err => {
  console.error(err);
  process.exit(1);
});
