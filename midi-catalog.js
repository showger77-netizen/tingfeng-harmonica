/* Read-only MIDI catalog fetcher & converter for POP909 and BiMMuDa datasets. */
(() => {
  'use strict';
  const W = globalThis.Wind || (globalThis.Wind = {});

  const POP_PREFIX = 'https://raw.githubusercontent.com/music-x-lab/POP909-Dataset/d83e6edba6872a704f5d3b8b32f5cb540088dae6/POP909/';
  const BB_PREFIX = 'https://raw.githubusercontent.com/madelinehamilton/BiMMuDa/d9b2222f723432ab1b6474cf059d9c9c1e1f73fe/bimmuda_dataset/';
  const MAX_BYTES = 2 * 1024 * 1024;
  const TIMEOUT_MS = 4200;
  const GRID = 24;

  function primaryUrl(record) {
    const mid = String(record?.mid || '').trim();
    let m = /^pop-(\d{3})$/.exec(mid);
    if (m) {
      const n = Number(m[1]);
      if (n >= 1 && n <= 909) return `${POP_PREFIX}${m[1]}/${m[1]}.mid`;
    }
    m = /^bb-(\d{4})-([1-5][ab]?)$/.exec(mid);
    if (m) {
      const y = Number(m[1]);
      if (y >= 1950 && y <= 2025) {
        const rank = '0' + m[2];
        return `${BB_PREFIX}${m[1]}/${m[2]}/${m[1]}_${rank}_full.mid`;
      }
    }
    const lakh=W.recordingIndex?.lakh?.[mid];
    if (/^lm-\d{1,4}$/.test(mid) && Array.isArray(lakh)) {
      const parts=String(lakh[0]).split('/');
      if (parts.length===3 && parts[0]==='clean_midi' && parts.every(s=>s&&!/^\.{1,2}$|[\\\x00-\x1f]/.test(s)) && /\.mid$/i.test(parts[2])) {
        return 'https://raw.githubusercontent.com/ryohey/lakh-midi/d8f63a9e15551e038e09117c0a263214ea6cf8d1/'+parts.map(encodeURIComponent).join('/');
      }
    }
    throw Error('不支持的曲库 MIDI 编号。');
  }

  function urls(record) {
    const raw = primaryUrl(record);
    const [, owner, repo, rev, ...parts] = new URL(raw).pathname.split('/');
    const path = parts.join('/');
    return [raw, ...['fastly', 'gcore'].map(host =>
      `https://${host}.jsdelivr.net/gh/${owner}/${repo}@${rev}/${path}`)];
  }
  const url = record => urls(record)[0];

  function buildTempoClock(tempos, fallbackBpm) {
    const marks = [{ at: 0, bpm: fallbackBpm }];
    const sorted = [...(tempos || [])].sort((a, b) => a.at - b.at || (a.priority || 0) - (b.priority || 0));
    for (const c of sorted) {
      if (!Number.isFinite(c?.at) || !Number.isFinite(c?.bpm) || c.bpm < 5 || c.bpm > 2400) continue;
      const last = marks.at(-1);
      if (c.at <= last.at + 1e-8) last.bpm = c.bpm;
      else marks.push({ at: c.at, bpm: c.bpm });
    }
    const steps = marks.filter((c, i) => !i || Math.abs(c.bpm - marks[i - 1].bpm) > 1e-8);
    const sec = [0];
    for (let i = 1; i < steps.length; i++) {
      sec.push(sec[i - 1] + (steps[i].at - steps[i - 1].at) * 60 / steps[i - 1].bpm);
    }
    const indexAt = beat => {
      let lo = 0, hi = steps.length - 1;
      while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        if (steps[mid].at <= beat) lo = mid;
        else hi = mid - 1;
      }
      return lo;
    };
    const at = beat => {
      const k = indexAt(beat);
      return sec[k] + (beat - steps[k].at) * 60 / steps[k].bpm;
    };
    const bpmAt = beat => steps[indexAt(beat)].bpm;
    return { steps, at, bpmAt };
  }

  function pickTrack(parts, mid) {
    if (!Array.isArray(parts) || !parts.length) throw Error('MIDI 中没有可用音轨。');
    if (mid.startsWith('lm-')) {
      const part=parts[W.recordingIndex.lakh[mid][1]];
      if (!part) throw Error('这份编配的旋律轨与目录不匹配。');
      return part;
    }
    if (mid.startsWith('pop-')) {
      const melodyParts = parts.filter(p => /^melody\b/i.test(String(p.name || '').split(' · ')[0].trim()));
      if (!melodyParts.length) throw Error('未找到 MELODY 音轨。');
      return melodyParts.reduce((a, b) => (b.ns.length > a.ns.length ? b : a));
    }
    return parts.reduce((a, b) => {
      if (b.ns.length !== a.ns.length) return b.ns.length > a.ns.length ? b : a;
      const spanA = a.ns.at(-1).end - a.ns[0].t;
      const spanB = b.ns.at(-1).end - b.ns[0].t;
      return spanB > spanA ? b : a;
    });
  }

  function read(arrayBuffer, record = {}) {
    const mid = String(record?.mid || '').trim();
    primaryUrl({ mid });
    return W.files.readMIDI(arrayBuffer, ({ parts, meter: midiMeter, tempos }) => {
      const part = pickTrack(parts, mid);
      const sorted = [...part.ns].sort((a, b) => a.t - b.t || b.m - a.m);
      const mel = [];
      for (const n of sorted) {
        const last = mel.at(-1);
        if (last && n.t < last.end && n.t - last.t < 0.055) {
          if (n.m > last.m) mel[mel.length - 1] = n;
        } else {
          mel.push(n);
        }
      }
      if (!mel.length) throw Error('选定音轨没有有效音符。');

      const refBpm = Number.isFinite(record?.bpm) && record.bpm >= 15 && record.bpm <= 240 ? record.bpm : 120;
      const clock = buildTempoClock(tempos, refBpm);
      const meter = /^(?:[1-9]|1[02])\/[248]$/.test(record?.meter || '') ? record.meter : midiMeter;
      const barLen = W.meterLength(meter);

      const firstBeat = mel[0].t;
      const q = b => Math.round(b * GRID) / GRID;
      const origin = q(firstBeat);
      const rem = ((origin % barLen) + barLen) % barLen;
      const pickupLen = rem > 1e-4 && barLen - rem > 1e-4 ? q(barLen - rem) : 0;
      const pickup = pickupLen > 1e-4;

      const rawEvents = [];
      let cur = 0;
      for (let j = 0; j < mel.length; j++) {
        const start = Math.max(cur, q(mel[j].t - origin));
        let end = Math.max(start + 1 / GRID, q(mel[j].end - origin));
        if (j + 1 < mel.length) {
          const nextStart = Math.max(start + 1 / GRID, q(mel[j + 1].t - origin));
          if (end > nextStart) end = nextStart;
          const gapSec = clock.at(origin + nextStart) - clock.at(origin + end);
          if (gapSec > 0 && gapSec < 0.09) end = nextStart;
        }
        if (start - cur >= 1 / GRID - 1e-7) rawEvents.push({ m: null, len: start - cur });
        rawEvents.push({ m: mel[j].m, len: end - start, velocity: mel[j].velocity });
        cur = end;
      }

      const shift = W.fit(rawEvents, false);
      let folded=0;
      const root = 60 + W.pc(shift);
      const events = rawEvents.map(e => (e.m === null ? e : { ...e, m: e.m + shift }));
      if (events.some(n=>n.m!=null&&(n.m<60||n.m>97))) {
        if (!W.octaveFit) throw Error('这条旋律超出十二孔音域。');
        const plan=W.octaveFit.plan(events);
        for (const {index,to} of plan.changes) events[index].m=to;
        folded=plan.changes.length;
      }
      const text = W.fromEvents(events, root, meter, pickupLen);
      const ns = W.parse(text, root, meter);
      const totalBeats = W.timing.count(ns);

      const t0 = clock.at(origin);
      const points = [[0, 0]];
      for (const s of clock.steps) {
        if (s.at > origin + 1e-6 && s.at < origin + totalBeats - 1e-6) {
          points.push([+(s.at - origin).toFixed(6), +(clock.at(s.at) - t0).toFixed(6)]);
        }
      }
      const totalSec = Math.max(0.05, clock.at(origin + totalBeats) - t0);
      points.push([+totalBeats.toFixed(6), +totalSec.toFixed(6)]);

      const bpm = W.timing.speed(60 * totalBeats / totalSec);
      const timing = W.timing.validate([bpm, 'midi', points], ns);
      if (!timing) throw Error('曲谱的速度数据有误，请核实来源。');

      const vels = rawEvents.filter(e => e.m !== null).map(e => e.velocity).filter(v => Number.isFinite(v));
      const velocities = vels.length && new Set(vels).size > 1 ? vels : undefined;

      if (mid.startsWith('lm-') && mel.length!==W.recordingIndex.lakh[mid][2]) throw Error('旋律音符数与目录不匹配。');
      const source = mid.startsWith('lm-')
        ? 'Lakh MIDI Dataset · Colin Raffel（CC BY 4.0）。'+W.recordingIndex.lakh[mid][0].slice(11)+'，取标有主唱或旋律的音轨，已适配 C 调 12 孔。编配速度和演唱细节可能与原版有差异。'
        : mid.startsWith('pop-')
        ? `来源：POP909 数据集（${mid}，MELODY 轨），按原 MIDI 速度事件换算；已适配 C 调 12 孔音域，部分曲目含分段变速。`
        : `来源：BiMMuDa 数据集（${mid}，最长旋律轨），按原 MIDI 速度事件换算；已适配 C 调 12 孔音域，单轨提取可能含装饰音或未标注速度变化。`;

      return { text, root, meter, pickup, bpm, timing, velocities, folded, source:source+(folded?' 已将 '+folded+' 个超出音域的音移至邻近八度。':'') };
    });
  }

  function abortError() {
    if (typeof DOMException !== 'undefined') return new DOMException('Aborted', 'AbortError');
    const e = new Error('Aborted');
    e.name = 'AbortError';
    return e;
  }

  async function readBoundedBuffer(res) {
    const lenHeader = Number(res.headers?.get?.('content-length') || 0);
    if (lenHeader > MAX_BYTES) throw new RangeError('MIDI 文件超过 2 MB 上限。');
    if (res.body && typeof res.body.getReader === 'function') {
      const reader = res.body.getReader();
      const chunks = [];
      let total = 0;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        total += value.byteLength;
        if (total > MAX_BYTES) {
          await reader.cancel().catch(() => {});
          throw new RangeError('MIDI 文件超过 2 MB 上限。');
        }
        chunks.push(value);
      }
      const out = new Uint8Array(total);
      let offset = 0;
      for (const c of chunks) {
        out.set(c, offset);
        offset += c.byteLength;
      }
      return out.buffer;
    }
    const buf = await res.arrayBuffer();
    if (buf.byteLength > MAX_BYTES) throw new RangeError('MIDI 文件超过 2 MB 上限。');
    return buf;
  }

  async function fetchScore(record, signal, deps = {}) {
    if (signal?.aborted) throw abortError();
    const fetchFn = deps.fetch || globalThis.fetch;
    if (typeof fetchFn !== 'function') throw Error('当前环境不支持网络请求。');
    let lastError;
    for (const targetUrl of urls(record)) {
      const ctrl = new AbortController();
      const onAbort = () => ctrl.abort(signal.reason);
      signal?.addEventListener('abort', onAbort, { once: true });
      const timer = setTimeout(() => ctrl.abort(new Error('请求超时')), deps.timeoutMs ?? TIMEOUT_MS);
      let res, buf;
      try {
        res = await fetchFn(targetUrl, {
          method: 'GET', mode: 'cors', credentials: 'omit', referrerPolicy: 'no-referrer',
          redirect: 'error', cache: 'no-store', signal: ctrl.signal,
        });
        if (res.ok) buf = await readBoundedBuffer(res);
      } catch (error) {
        if (signal?.aborted) throw abortError();
        if (error instanceof RangeError) throw error;
        lastError = error;
        continue;
      } finally {
        clearTimeout(timer);
        signal?.removeEventListener('abort', onAbort);
      }
      if (signal?.aborted) throw abortError();
      if (!res.ok || ctrl.signal.aborted) {
        lastError = ctrl.signal.reason || Error(`无法读取曲库 MIDI (${res.status})`);
        if (res.status === 404) throw lastError;
        continue;
      }
      if (record.size && buf.byteLength!==record.size) throw Error('下载的 MIDI 不完整，请重新读取。');
      return read(buf, record);
    }
    throw lastError;
  }

  const api = { read, fetchScore, url, urls };
  W.midiCatalog = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
