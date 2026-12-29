/* Supplement missing catalog titles via MusicBrainz, LRCLIB and Apple Search.
   Returns metadata only; never fabricates playable notation. */
(() => {
  'use strict';
  const W = globalThis.Wind || (globalThis.Wind = {});

  const ENDPOINT = 'https://musicbrainz.org/ws/2/recording';
  const MIN_INTERVAL_MS = 1000;
  const TIMEOUT_MS = 3600;
  const MAX_BYTES = 2 * 1024 * 1024;
  const CACHE_LIMIT = 64;
  const CACHE_TTL_MS = 5 * 60 * 1000;

  // The full character table is supplied by the offline title index.
  const T2S = W.recordingIndex?.han || {倫:'伦',傑:'杰',愛:'爱',風:'风',張:'张',華:'华',陳:'陈',師:'师',聽:'听'};

  function toSimp(str) {
    let out = '';
    for (const ch of String(str || '')) out += T2S[ch] || ch;
    return out;
  }

  function norm(str) {
    return toSimp(String(str || '').normalize('NFKC'))
      .toLowerCase()
      .replace(/[\u0300-\u036f’‘“”]/g, '')
      .replace(/[\s._\-·•/\\|,:;!?'"`~@#$%^&*()[\]{}<>《》「」『』【】（）—–、，。！？：；]+/g, '');
  }

  function normTitleKey(str) {
    const stripped = String(str || '')
      .replace(/\s*[\(\[（【][^()\[\]（）】]*\b(?:remaster(?:ed)?|explicit|clean|album\s*version|single\s*version|radio\s*(?:edit|mix)|mono|stereo|deluxe\s*edition|prod\.?|produced\s+by|\d{4}\s*(?:remaster(?:ed)?|mix))[^()\[\]（）】]*[\)\]）】]\s*$/i, '')
      .replace(/\s*-\s*(?:[^-]*?\b)?(?:\d{4}\s*(?:remaster(?:ed)?|mix)|remaster(?:ed)?(?:\s*\d{4})?|radio\s*mix|original\s*mix)\s*$/i, '');
    return norm(stripped);
  }

  const escapeLucene = s => String(s || '').replace(/([+\-!(){}[\]^"~*?:\\/]|&&|\|\|)/g, '\\$1');

  function buildLuceneQuery(raw) {
    const cleaned = String(raw || '').trim().replace(/\s+/g, ' ');
    if (!cleaned) return '';
    const quote = s => `"${escapeLucene(s)}"`;
    const parts = cleaned.split(/(?:\s+[-–—/]\s+|\s+)/).filter(Boolean);
    if (parts.length === 1) {
      const q = quote(parts[0]);
      return `recording:${q} OR artist:${q}`;
    }
    const full = quote(cleaned);
    const clauses = [`recording:${full}`, `artist:${full}`];
    if (parts.length >= 2 && parts.length <= 6) {
      const first = quote(parts[0]);
      const rest = quote(parts.slice(1).join(' '));
      const init = quote(parts.slice(0, -1).join(' '));
      const last = quote(parts.at(-1));
      clauses.push(`(artist:${first} AND recording:${rest})`);
      clauses.push(`(recording:${init} AND artist:${last})`);
      const allTerms = parts.map(p => `(recording:${quote(p)} OR artist:${quote(p)})`).join(' AND ');
      clauses.push(`(${allTerms})`);
    }
    return clauses.join(' OR ');
  }

  const LOW_PRIORITY_RE = /\b(karaoke|instrumental|backing\s*track|off\s*vocal|minus\s*one|tribute|cover\s*version|live|concert|unplugged)\b|伴奏|纯音乐|純音樂|卡拉\s*ok|翻唱|演唱会|演唱會|現場|现场/i;
  const UNKNOWN_ARTIST_RE = /^(?:unknown(?:\s+artist)?|various\s+artists?|\[unknown\]|未知(?:歌手)?|佚名|群星)$/i;
  const COLLAB_SPLIT_RE = /\s*×\s*|\s+(?:feat\.?|featuring|ft\.?|&|and|with|\/)\s+|[、，]/i;

  function isLowPriority(rec, rawQuery) {
    if (LOW_PRIORITY_RE.test(rawQuery)) return false;
    const title = String(rec.title || '');
    const disamb = String(rec.disambiguation || '');
    if (LOW_PRIORITY_RE.test(title) || LOW_PRIORITY_RE.test(disamb)) return true;
    const releases = Array.isArray(rec.releases) ? rec.releases : [];
    if (!releases.length) return false;
    // Reject only if every listed release is Live/Compilation-karaoke etc., or disambig/title matched above.
    const allLive = releases.every(r => {
      const sec = r?.['release-group']?.['secondary-types'];
      return Array.isArray(sec) && sec.some(t => /^live$/i.test(t));
    });
    return allLive;
  }

  function formatArtist(credits) {
    if (!Array.isArray(credits) || !credits.length) return '';
    let out = '';
    for (let i = 0; i < credits.length; i++) {
      const c = credits[i];
      const name = String(c?.name || c?.artist?.name || '').trim();
      if (!name) continue;
      out += name;
      if (typeof c.joinphrase === 'string') out += c.joinphrase;
      else if (i + 1 < credits.length) out += ' & ';
    }
    return out.trim();
  }

  function collectArtistNames(credits) {
    const names = [];
    const addName = raw => {
      const s = String(raw || '').trim();
      if (!s || UNKNOWN_ARTIST_RE.test(s)) return;
      const parts = s.split(COLLAB_SPLIT_RE).map(p => p.trim()).filter(p => p && !UNKNOWN_ARTIST_RE.test(p));
      if (parts.length > 1) {
        for (const p of parts) names.push(p);
      }
      names.push(s);
    };
    if (!Array.isArray(credits)) return names;
    for (const c of credits) {
      if (c?.name) addName(c.name);
      if (c?.artist?.name) addName(c.artist.name);
      for (const aliases of [c?.aliases, c?.artist?.aliases]) {
        if (Array.isArray(aliases)) for (const a of aliases) addName(typeof a === 'string' ? a : a?.name);
      }
    }
    return names;
  }

  function pickAlbum(releases) {
    if (!Array.isArray(releases) || !releases.length) return '';
    const official = releases.find(r => r?.status === 'Official' && r?.title) || releases.find(r => r?.title);
    return official ? String(official.title).trim() : '';
  }

  function hasOfficialRelease(releases) {
    return Array.isArray(releases) && releases.some(r => r?.status === 'Official');
  }

  function extractDuration(rec) {
    if (Number.isFinite(rec.length) && rec.length > 0) return Math.round(rec.length / 1000);
    const releases = Array.isArray(rec.releases) ? rec.releases : [];
    for (const r of releases) {
      const media = Array.isArray(r?.media) ? r.media : [];
      for (const m of media) {
        const tracks = Array.isArray(m?.track) ? m.track : [];
        for (const t of tracks) {
          if (Number.isFinite(t?.length) && t.length > 0) return Math.round(t.length / 1000);
        }
      }
    }
    return null;
  }

  function scoreRecord(rec, title, artist, queryNorm, queryTokens, aliases) {
    let pts = Number(rec.score) || 0;
    const tKey = normTitleKey(title);
    const aNames = [...new Set(aliases.map(norm).filter(Boolean))];
    const aKey = norm(artist);
    if (aKey && !aNames.includes(aKey)) aNames.push(aKey);
    const primary = aNames[0] || '';

    if (tKey === queryNorm) pts += 120;
    else if (tKey.startsWith(queryNorm) || queryNorm.includes(tKey) && tKey.length >= 2) pts += 60;
    if (aNames.some(a => a === queryNorm)) pts += primary === queryNorm ? 115 : 95;
    else if (queryTokens.length === 1 && aNames.some(a => a.includes(queryNorm))) pts += 55;
    else if (queryTokens.length === 1 && !tKey.includes(queryNorm)) pts -= 80;

    if (queryTokens.length >= 2) {
      const titleHit = queryTokens.some(tok => tok.length >= 1 && tKey.includes(tok));
      const matchedArtists = queryTokens.filter(tok => tok.length >= 1 && aNames.some(a => a.includes(tok)));
      const artistHit = matchedArtists.length > 0;
      const allMatched = queryTokens.every(tok => tKey.includes(tok) || aNames.some(a => a.includes(tok)));
      if (titleHit && artistHit && allMatched) {
        pts += 160 + matchedArtists.length * 30 + (queryTokens.some(tok => tok === primary) ? 20 : 0);
      } else if (titleHit && artistHit) {
        pts += 140;
      } else if (titleHit || artistHit) {
        pts += 40;
      }
    }

    if (hasOfficialRelease(rec.releases)) pts += 35;
    if (extractDuration(rec) !== null) pts += 10;
    return pts;
  }

  function relevant(item, rawQuery, q, tokens) {
    if (W.finder) return W.finder.matchesRecording(item, rawQuery);
    // Standalone callers may not have loaded the offline artist dictionary.
    const fields = [item.title, item.artist, ...item.aliases];
    const keys = fields.map(norm);
    if (keys.includes(q)) return true;
    const words = fields.join(' ').normalize('NFKC').toLowerCase().match(/[a-z0-9]+/g) || [];
    return tokens.every(t => /^[a-z0-9]{1,4}$/.test(t)
      ? words.some(w => w.startsWith(t)) : keys.some(k => k.includes(t)));
  }

  function processRecordings(recordings, rawQuery) {
    if (!Array.isArray(recordings)) return [];
    const queryNorm = norm(rawQuery);
    const queryTokens = String(rawQuery || '').trim().split(/\s+/).map(norm).filter(Boolean);
    if (!queryTokens.length) return [];

    const candidates = [];
    for (const rec of recordings) {
      if (!rec || typeof rec !== 'object') continue;
      const id = typeof rec.id === 'string' ? rec.id.trim() : '';
      const title = typeof rec.title === 'string' ? rec.title.trim() : '';
      const artist = formatArtist(rec['artist-credit']);
      if (!id || !title || !artist || UNKNOWN_ARTIST_RE.test(artist)) continue;
      if (isLowPriority(rec, rawQuery)) continue;
      const duration = extractDuration(rec);
      const album = pickAlbum(rec.releases);
      const aliases = [...new Set(collectArtistNames(rec['artist-credit']))];
      const item = { title, artist, duration, album, id, aliases };
      if (!relevant(item, rawQuery, queryNorm, queryTokens)) continue;
      const pts = scoreRecord(rec, title, artist, queryNorm, queryTokens, aliases);
      candidates.push({
        item,
        tKey: normTitleKey(title) || norm(title),
        aKey: rec['artist-credit'].map(c => c?.artist?.id || norm(c?.artist?.name || c?.name)).join('|'),
        pts,
      });
    }

    candidates.sort((a, b) => b.pts - a.pts);

    const seenPair = new Set();
    const results = [];
    for (const c of candidates) {
      const pairKey = `${c.tKey}::${c.aKey}`;
      if (seenPair.has(pairKey)) continue;
      seenPair.add(pairKey);
      results.push(c.item);
      if (results.length >= 20) break;
    }
    return results;
  }

  function pickAppleCountries(raw) {
    if (/[\u3040-\u30ff]|米津玄[师師]|宇多田|打上花火|椎名林檎|久石[譲让讓]|中[島岛]美[嘉雪]|\b(?:daoko|yoasobi|yonezu|utada|radwimps)\b/i.test(raw)) return ['jp', 'us'];
    return /[\u4e00-\u9fff]/.test(raw) ? ['hk', 'tw'] : ['us', 'jp'];
  }

  function processLrclibResults(items, rawQuery) {
    if (!Array.isArray(items)) return [];
    const rows = items.filter(r => r?.id && typeof r.artistName === 'string' && (r.trackName || r.name)).map(r => ({
      id: 'lrc-' + r.id,
      title: String(r.trackName || r.name).trim(),
      'artist-credit': [{ name: r.artistName }],
      length: Number.isFinite(r.duration) && r.duration > 0 ? Math.round(r.duration * 1000) : undefined,
      releases: r.albumName ? [{ title: String(r.albumName).trim() }] : [],
    }));
    return processRecordings(rows, rawQuery);
  }

  function processItunesResults(results, rawQuery) {
    if (!Array.isArray(results)) return [];
    // Only map text metadata and duration. Do not retain provider media assets.
    const rows = results.filter(r => r?.trackId && typeof r.artistName === 'string').map(r => ({
      id: 'apple-' + r.trackId,
      title: r.trackName,
      'artist-credit': [{ name: r.artistName }],
      length: r.trackTimeMillis,
      releases: [{ title: r.collectionName }],
    }));
    return processRecordings(rows, rawQuery);
  }

  const cache = new Map();
  let lastRequestAt = 0;
  let queue = Promise.resolve();

  function abortError() {
    if (typeof DOMException !== 'undefined') return new DOMException('Aborted', 'AbortError');
    const e = new Error('Aborted');
    e.name = 'AbortError';
    return e;
  }

  function waitWithSignal(ms, signal) {
    if (ms <= 0) return Promise.resolve();
    return new Promise((resolve, reject) => {
      if (signal?.aborted) { reject(abortError()); return; }
      const timer = setTimeout(() => {
        signal?.removeEventListener('abort', onAbort);
        resolve();
      }, ms);
      function onAbort() {
        clearTimeout(timer);
        reject(abortError());
      }
      signal?.addEventListener('abort', onAbort, { once: true });
    });
  }

  function setCache(key, value) {
    if (cache.has(key)) cache.delete(key);
    cache.set(key, { value, at: Date.now() });
    while (cache.size > CACHE_LIMIT) {
      const oldest = cache.keys().next().value;
      cache.delete(oldest);
    }
  }

  const copyResults = list => list.map(x => ({ ...x, aliases: [...x.aliases] }));

  async function search(query, signalOrOpts, deps = {}) {
    const signal = signalOrOpts && typeof signalOrOpts === 'object' && 'aborted' in signalOrOpts
      ? signalOrOpts
      : signalOrOpts?.signal;
    if (signal?.aborted) throw abortError();

    const raw = String(query || '').trim().slice(0,80);
    if (!norm(raw)) return [];
    const cacheKey = raw.normalize('NFKC').toLowerCase();
    const cached = cache.get(cacheKey);
    if (cached && Date.now() - cached.at < CACHE_TTL_MS) {
      return copyResults(cached.value);
    }

    const lucene = buildLuceneQuery(raw);
    if (!lucene) return [];
    const url = `${ENDPOINT}?fmt=json&limit=50&query=${encodeURIComponent(lucene)}`;
    const fetchFn = deps.fetch || globalThis.fetch;
    if (typeof fetchFn !== 'function') throw Error('当前环境不支持网络请求。');

    const request = async url => {
      if (signal?.aborted) throw abortError();

      const ctrl = new AbortController();
      const onOuterAbort = () => ctrl.abort(signal.reason);
      signal?.addEventListener('abort', onOuterAbort, { once: true });
      const timer = setTimeout(() => ctrl.abort(new Error('请求超时')), deps.timeoutMs ?? TIMEOUT_MS);

      try {
        const res = await fetchFn(url, {
          method: 'GET',
          mode: 'cors',
          credentials: 'omit',
          redirect: 'error',
          referrerPolicy: 'no-referrer',
          cache: 'no-store',
          headers: { Accept: 'application/json' },
          signal: ctrl.signal,
        });
        if (!res.ok) throw Error(`检索服务暂时不可用 (${res.status})`);
        const lenHeader = Number(res.headers?.get?.('content-length') || 0);
        if (lenHeader > MAX_BYTES) throw Error('响应数据过大。');
        const reader = res.body?.getReader?.();
        let text;
        if (reader) {
          const utf8 = new TextDecoder();
          let size = 0;
          text = '';
          while (true) {
            const chunk = await reader.read();
            if (chunk.done) break;
            size += chunk.value.byteLength;
            if (size > MAX_BYTES) {
              await reader.cancel();
              throw Error('响应数据过大。');
            }
            text += utf8.decode(chunk.value,{stream:true});
          }
          text += utf8.decode();
        } else {
          text = await res.text();
          if (new TextEncoder().encode(text).length > MAX_BYTES) throw Error('响应数据过大。');
        }
        if (ctrl.signal.aborted) throw abortError();
        return JSON.parse(text);
      } catch (e) {
        if (signal?.aborted) throw abortError();
        if (ctrl.signal.aborted) throw Error('请求超时，可稍后再试。');
        throw e;
      } finally {
        clearTimeout(timer);
        signal?.removeEventListener('abort', onOuterAbort);
      }
    };

    const run = async () => {
      await waitWithSignal(Math.max(0, lastRequestAt + MIN_INTERVAL_MS - Date.now()), signal);
      if (signal?.aborted) throw abortError();
      lastRequestAt = Date.now();
      let list = [], primaryError, completed = false;
      try {
        const data = await request(url);
        if (!Array.isArray(data?.recordings)) throw Error('检索服务返回的数据格式异常。');
        list = processRecordings(data.recordings, raw);
        completed = true;
      } catch (e) {
        if (signal?.aborted) throw abortError();
        primaryError = e;
      }
      if (!list.length) {
        try {
          const data = await request('https://lrclib.net/api/search?q=' + encodeURIComponent(raw));
          if (!Array.isArray(data)) throw Error('检索服务返回的数据格式异常。');
          list = processLrclibResults(data, raw);
          completed = true;
        } catch (e) {
          if (signal?.aborted) throw abortError();
        }
      }
      for (const country of pickAppleCountries(raw)) {
        if (list.length) break;
        try {
          const data = await request('https://itunes.apple.com/search?media=music&entity=song&limit=25&country=' +
            country + '&term=' + encodeURIComponent(raw));
          if (!Array.isArray(data?.results)) throw Error('检索服务返回的数据格式异常。');
          list = processItunesResults(data.results, raw);
          completed = true;
        } catch (e) {
          if (signal?.aborted) throw abortError();
          // A blocked fallback must not mask the primary service's HTTP status.
        }
      }
      if (!completed) throw primaryError;
      if (list.length) setCache(cacheKey, list);
      return copyResults(list);
    };

    const ticket = queue.then(run, run);
    queue = ticket.catch(() => {});
    return ticket;
  }

  function clearCache() {
    cache.clear();
    lastRequestAt = 0;
  }

  const api = { search, clearCache, _internal: {
    escapeLucene, buildLuceneQuery, processRecordings, processLrclibResults, processItunesResults, pickAppleCountries, norm,
  } };
  W.recordings = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
