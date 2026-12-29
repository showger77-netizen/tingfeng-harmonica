/* Follow quantized note ranges against an HTMLAudioElement's real currentTime. */
(() => {
  'use strict';
  const W = window.Wind || (window.Wind = {});

  function create({ audio, onIndex = () => {}, onState = () => {}, onError = () => {} } = {}) {
    let loaded = null;
    let curState = 'idle';
    let curIndex = -1;
    let rafId = 0;
    let gen = 0;
    let ignorePause = 0;

    const raf = fn => globalThis.requestAnimationFrame(fn);
    const caf = id => { if (id) globalThis.cancelAnimationFrame(id); };

    function setState(next) {
      if (next === curState) return;
      curState = next;
      onState(next);
    }

    function setIndex(next) {
      if (next === curIndex) return;
      curIndex = next;
      onIndex(next);
    }

    function stopRaf() {
      if (rafId) {
        caf(rafId);
        rafId = 0;
      }
    }

    function safePause() {
      if (!audio || typeof audio.pause !== 'function') return;
      if (!audio.paused) {
        ignorePause++;
        try { audio.pause(); } finally { ignorePause = Math.max(0, ignorePause - 1); }
      }
    }

    function clearToIdle() {
      gen++;
      stopRaf();
      if (curState !== 'idle') safePause();
      setIndex(-1);
      setState('idle');
    }

    function findIndexAt(rel) {
      if (!loaded) return -1;
      const { starts, ends } = loaded;
      const n = starts.length;
      if (rel < starts[0] - 0.03 || rel >= ends[n - 1]) return -1;
      if (rel < starts[0]) return 0;
      let lo = 0, hi = n - 1, ans = 0;
      while (lo <= hi) {
        const mid = (lo + hi) >> 1;
        if (starts[mid] <= rel + 1e-6) {
          ans = mid;
          lo = mid + 1;
        } else {
          hi = mid - 1;
        }
      }
      return ans;
    }

    function tick() {
      rafId = 0;
      if (curState !== 'playing' || !loaded || !audio) return;
      const rel = audio.currentTime - loaded.offset;
      if (audio.ended || rel >= loaded.ends[loaded.ends.length - 1] || rel < loaded.starts[0] - 0.05) {
        clearToIdle();
        return;
      }
      const nextIdx = findIndexAt(rel);
      if (nextIdx >= 0) setIndex(nextIdx);
      rafId = raf(tick);
    }

    function load(ranges, offsetSeconds = 0) {
      clearToIdle();
      if (ranges == null) {
        loaded = null;
        return true;
      }
      if (!Number.isFinite(offsetSeconds) || offsetSeconds < 0) {
        loaded = null;
        onError('原声偏移时间无效。');
        return false;
      }
      if (!Array.isArray(ranges) || !ranges.length) {
        loaded = null;
        onError('没有可用的原声时序。');
        return false;
      }
      const n = ranges.length;
      const starts = new Float64Array(n);
      const ends = new Float64Array(n);
      let prevStart = -1;
      for (let i = 0; i < n; i++) {
        const r = ranges[i];
        if (!Array.isArray(r) || r.length < 2) {
          loaded = null;
          onError('原声时序格式无效。');
          return false;
        }
        const a = r[0], b = r[1];
        if (!Number.isFinite(a) || !Number.isFinite(b) || a < 0 || b <= a ||
            a <= prevStart || (i && a < ends[i-1] - 1e-6)) {
          loaded = null;
          onError('原声时序范围无效。');
          return false;
        }
        starts[i] = a;
        ends[i] = b;
        prevStart = a;
      }
      if (ends[n - 1] <= starts[0]) {
        loaded = null;
        onError('原声时长过短，无法跟谱。');
        return false;
      }
      loaded = { starts, ends, offset: offsetSeconds };
      return true;
    }

    function play(index) {
      if (!audio || !loaded) {
        onError('请先加载原声时序。');
        return false;
      }
      const n = loaded.starts.length;
      let targetIdx;
      if (index !== undefined && index !== null) {
        if (!Number.isInteger(index) || index < 0 || index >= n) {
          onError('音符位置超出范围。');
          return false;
        }
        targetIdx = index;
        audio.currentTime = loaded.offset + loaded.starts[targetIdx];
      } else if (curState === 'paused' && curIndex >= 0 && curIndex < n) {
        const rel = audio.currentTime - loaded.offset;
        if (rel < loaded.starts[0] - 0.03 || rel >= loaded.ends[n - 1]) {
          audio.currentTime = loaded.offset + loaded.starts[curIndex];
          targetIdx = curIndex;
        } else {
          targetIdx = findIndexAt(rel);
          if (targetIdx < 0) targetIdx = curIndex;
        }
      } else {
        targetIdx = 0;
        audio.currentTime = loaded.offset + loaded.starts[0];
      }

      const myGen = ++gen;
      stopRaf();
      setState('playing');
      setIndex(targetIdx);
      rafId = raf(tick);

      try {
        const res = typeof audio.play === 'function' ? audio.play() : null;
        if (res && typeof res.then === 'function') {
          res.catch(() => {
            if (myGen !== gen || curState !== 'playing') return;
            stopRaf();
            setIndex(-1);
            setState('idle');
            onError('无法播放原声，请检查音频。');
          });
        }
      } catch {
        if (myGen === gen) {
          stopRaf();
          setIndex(-1);
          setState('idle');
          onError('无法播放原声，请检查音频。');
        }
        return false;
      }
      return true;
    }

    function pause() {
      if (curState !== 'playing') return;
      gen++;
      stopRaf();
      safePause();
      setState('paused');
    }

    function stop() {
      if (curState === 'idle') return;
      clearToIdle();
    }

    if (audio && typeof audio.addEventListener === 'function') {
      // HTMLMediaElement queues events. When switching takes, "pause" or
      // "ended" from the previous source may run after the next play().
      audio.addEventListener('ended', () => {
        if (curState === 'idle' || !audio.ended) return;
        clearToIdle();
      });
      audio.addEventListener('pause', () => {
        if (curState === 'idle' || ignorePause > 0 || !audio.paused) return;
        if (curState === 'playing') {
          gen++;
          stopRaf();
          setState('paused');
        }
      });
      audio.addEventListener('play', () => {
        if (curState !== 'paused' || audio.paused || !loaded) return;
        setState('playing');
        stopRaf();
        rafId = raf(tick);
      });
      function syncFromAudio() {
        if (curState === 'idle' || !loaded) return;
        const rel = audio.currentTime - loaded.offset;
        if (rel < loaded.starts[0] - 0.05 || rel >= loaded.ends[loaded.ends.length - 1]) {
          clearToIdle();
          return;
        }
        const nextIdx = findIndexAt(rel);
        if (nextIdx >= 0) setIndex(nextIdx);
      }
      audio.addEventListener('seeked', syncFromAudio);
      // Background tabs can suspend animation frames during playback.
      audio.addEventListener('timeupdate', syncFromAudio);
      audio.addEventListener('error', () => {
        if (curState === 'idle' || !audio.error) return;
        clearToIdle();
        onError('原声加载或播放失败。');
      });
    }

    return {
      load,
      play,
      pause,
      stop,
      get state() { return curState; },
      get index() { return curIndex; },
    };
  }

  W.sourceFollow = { create };
})();
