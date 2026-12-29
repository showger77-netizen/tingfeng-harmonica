/* Structured song search with multilingual normalization and artist/title ranking. */
(() => {
  'use strict';
  const W = window.Wind;
  if (!W) return;

  const SEP_RE = /[\s,，。:：_\-·《》、!！?？（）()【】&/×*★~〜～]+/g;
  const PUNCT_RE = /[‘’'“”".,，。:：\s_\-·《》、!！?？（）()【】&/×*★~〜～]+/g;
  const FEAT_RE = /\s+(?:feat\.?|featuring|ft\.?|vs\.?)\s+/gi;
  const COLLAB_RE = /[&/×]|\s+(?:feat\.?|featuring|ft\.?|vs\.?)\s+/gi;

  function toHiragana(str) {
    let out = '';
    for (let i = 0; i < str.length; i++) {
      const c = str.charCodeAt(i);
      out += c >= 0x30a1 && c <= 0x30f6 ? String.fromCharCode(c - 0x60) : str[i];
    }
    return out;
  }

  function baseNorm(str) {
    const s = String(str ?? '')
      .normalize('NFKC')
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .normalize('NFC');
    return toHiragana(s);
  }

  const compact = str => baseNorm(str).replace(PUNCT_RE, '');

  function tokenize(str) {
    const prepared = baseNorm(str)
      .replace(FEAT_RE, ' ')
      .replace(/[‘’'“”".]/g, '');
    return prepared.split(SEP_RE).filter(Boolean);
  }

  function splitScripts(str) {
    const out = [];
    let cur = '', prevAscii = null;
    for (const ch of str) {
      const ascii = /[a-z0-9]/.test(ch);
      if (prevAscii !== null && ascii !== prevAscii && cur) {
        out.push(cur);
        cur = '';
      }
      cur += ch;
      prevAscii = ascii;
    }
    if (cur) out.push(cur);
    return out;
  }

  function isShortAscii(t) {
    return t.length <= 3 && /^[a-z0-9]+$/.test(t);
  }

  function matchTokenList(term, list) {
    const short = isShortAscii(term);
    let best = 0; // 3: exact, 2: prefix, 1: substring
    for (let i = 0; i < list.length; i++) {
      const tok = list[i];
      if (tok === term) return 3;
      if (short) {
        if (term.length >= 2 && tok.startsWith(term) && best < 2) best = 2;
      } else {
        if (tok.startsWith(term) && best < 2) best = 2;
        else if (tok.includes(term) && best < 1) best = 1;
      }
    }
    return best;
  }

  // Build artist-alias lookup from W.artists so title aliases are never treated as artists.
  const artistTermsMap = new Map();
  const knownArtistTokens = new Set();

  function ensureArtistRegistry() {
    if (artistTermsMap.size || !Array.isArray(W.artists)) return;
    for (const a of W.artists) {
      if (!a || !a.title) continue;
      const nTitle = compact(a.title);
      const nTerms = (a.terms || a.title).split(/\s+/).map(compact).filter(Boolean);
      artistTermsMap.set(a.title, nTerms);
      if (nTitle.length >= 2) knownArtistTokens.add(nTitle);
    }
    for (const s of W.library || []) {
      if (!s) continue;
      if (s.author) {
        for (const p of splitCollab(s.author)) {
          if (p.length >= 2) knownArtistTokens.add(p);
        }
      }
      if (s.artistTags) {
        for (const t of tokenize(s.artistTags)) {
          if (t.length >= 2) knownArtistTokens.add(t);
        }
      }
    }
  }

  function splitCollab(author) {
    return String(author ?? '')
      .split(COLLAB_RE)
      .map(compact)
      .filter(Boolean);
  }

  const cache = new WeakMap();
  // A missing character rules out a hit even if the user swapped title and
  // artist or omitted the space. Tokenize only the remaining candidates.
  const keys = new WeakMap();
  function quickKey(song) {
    let key=keys.get(song);
    if(key===undefined){
      key=baseNorm([song.name,song.author,song.aliases,song.artistTags,song.category,song.lang].join(' '));
      keys.set(song,key);
    }
    return key;
  }

  function indexSong(song) {
    const cached = cache.get(song);
    if (cached) return cached;
    ensureArtistRegistry();

    const titleExact = compact(song.name);
    const titleTokens = tokenize(song.name);
    if (titleExact && !titleTokens.includes(titleExact)) titleTokens.push(titleExact);

    const authorFull = compact(song.author);
    const authorParts = splitCollab(song.author);
    const authorTokens = tokenize(song.author);
    if (authorFull && !authorTokens.includes(authorFull)) authorTokens.push(authorFull);

    const primaryArtistTokens = new Set(authorParts.length === 1 ? [authorFull, ...authorTokens] : [authorParts[0]].filter(Boolean));
    const artistTerms = artistTermsMap.get(song.author) || [];
    const artistTagTokens = tokenize(song.artistTags || '');
    for (const t of artistTagTokens) {
      if (t) primaryArtistTokens.add(t);
    }
    const rawAliasTokens = tokenize(song.aliases || '');
    const participatingArtistTokens = new Set(authorParts.slice(1));
    const nonArtistAliasTokens = [];

    for (const t of rawAliasTokens) {
      if (!t) continue;
      if (t.length >= 2 && artistTerms.some(s=>s.includes(t))) {
        primaryArtistTokens.add(t);
      } else if (knownArtistTokens.has(t) && !titleExact.includes(t)) {
        participatingArtistTokens.add(t);
      } else {
        nonArtistAliasTokens.push(t);
      }
    }
    if (authorParts.length > 1) {
      for (let i = 1; i < authorParts.length; i++) {
        for (const t of tokenize(authorParts[i])) participatingArtistTokens.add(t);
      }
    }

    const primaryArtistList = [...primaryArtistTokens];
    const partArtistList = [...participatingArtistTokens];
    const metaTokens = [...new Set([
      ...titleTokens, ...authorTokens, ...primaryArtistList, ...partArtistList,
      ...nonArtistAliasTokens, ...tokenize(song.category), ...tokenize(song.lang),
    ])];
    const metaCompact = [song.name, song.author, song.aliases, song.category, song.lang].map(compact).join(' ');
    const titleAliasCompact = nonArtistAliasTokens.join(' ');

    const entry = {
      titleExact,
      titleTokens,
      authorFull,
      authorParts,
      authorTokens,
      primaryArtistList,
      partArtistList,
      nonArtistAliasTokens,
      metaTokens,
      metaCompact,
      titleAliasCompact,
      catCompact: compact(song.category),
      langCompact: compact(song.lang),
    };
    cache.set(song, entry);
    return entry;
  }

  function matchTerm(term, idx) {
    const short = isShortAscii(term);
    // 1. Primary artist
    if (term === idx.authorFull || (idx.authorParts.length === 1 && idx.primaryArtistList.includes(term))) {
      return { kind: 'artistPrimaryExact', score: 7500 };
    }
    if (idx.authorParts.length > 1 && idx.authorParts[0] === term) {
      return { kind: 'artistPrimaryExact', score: 7000 };
    }
    const pArtHit = matchTokenList(term, idx.primaryArtistList);
    if (pArtHit === 3) return { kind: 'artistPrimaryExact', score: 7200 };

    // 2. Participating artist (collab / feat / cover)
    if (idx.partArtistList.includes(term)) {
      return { kind: 'artistPartExact', score: 4500 };
    }
    const partHit = matchTokenList(term, idx.partArtistList);
    if (partHit >= 2) return { kind: 'artistPart', score: 4200 };

    // 3. Title exact / prefix / substring
    if (term === idx.titleExact) {
      return { kind: 'titleExact', score: 10000 };
    }
    const tHit = matchTokenList(term, idx.titleTokens);
    if (tHit === 3) return { kind: 'titleToken', score: 2600 + Math.round(400 * term.length / Math.max(1, idx.titleExact.length)) };
    if (!short && idx.titleExact.startsWith(term)) {
      return { kind: 'titlePrefix', score: 2500 + Math.round(400 * term.length / Math.max(1, idx.titleExact.length)) };
    }
    if (tHit === 2) return { kind: 'titlePrefix', score: 2300 };
    if (!short && idx.titleExact.includes(term)) {
      return { kind: 'titleSub', score: 1800 + Math.round(300 * term.length / Math.max(1, idx.titleExact.length)) };
    }
    if (tHit === 1) return { kind: 'titleSub', score: 1700 };

    // 4. Primary artist partial
    if (pArtHit === 2) return { kind: 'artistPrimaryPart', score: 3800 };
    if (pArtHit === 1 || (!short && idx.authorFull.includes(term))) return { kind: 'artistPrimaryPart', score: 3400 };

    // 5. Non-artist aliases (title translations, pinyin, anime/movie tags)
    const aHit = matchTokenList(term, idx.nonArtistAliasTokens);
    if (aHit === 3) return { kind: 'aliasExact', score: 1500 };
    if (aHit === 2) return { kind: 'aliasPrefix', score: 1200 };
    if (!short && (aHit === 1 || idx.titleAliasCompact.includes(term))) return { kind: 'aliasSub', score: 900 };

    // 6. Category / Language / general meta
    if (term === idx.catCompact || term === idx.langCompact) return { kind: 'meta', score: 450 };
    const mHit = matchTokenList(term, idx.metaTokens);
    if (mHit >= 2 || (!short && idx.metaCompact.includes(term))) return { kind: 'meta', score: 350 };

    return null;
  }

  function matchCombinedSingle(q, idx) {
    // Handle unspaced same-script queries like "周董青花瓷" or "星野源恋"
    if(q.length<2)return 0;
    const candidates = new Set([...idx.primaryArtistList, ...idx.partArtistList]);
    for (const art of candidates) {
      if (!art || art.length >= q.length) continue;
      if (isShortAscii(art) && art.length < 2) continue;
      let rest = null;
      if (q.startsWith(art)) rest = q.slice(art.length);
      else if (q.endsWith(art)) rest = q.slice(0, q.length - art.length);
      if (!rest) continue;
      const artHit = matchTerm(art, idx);
      const restHit = matchTerm(rest, idx);
      if (artHit && restHit && (restHit.kind.startsWith('title') || restHit.kind.startsWith('alias'))) {
        const isPrimary = artHit.kind.startsWith('artistPrimary');
        const bonus = restHit.kind === 'titleExact' ? (isPrimary ? 13000 : 6500) : (isPrimary ? 8500 : 5200);
        return bonus + (restHit.score % 1000);
      }
    }
    // A director or a related vocal title can be a search term without being
    // a performer on this arrangement. Require a complete title and alias.
    const title=idx.titleExact;
    if(title&&q.length>=title.length+2){
      const alias=q.endsWith(title)?q.slice(0,-title.length):q.startsWith(title)?q.slice(title.length):'';
      if(alias&&idx.nonArtistAliasTokens.includes(alias))return 4800;
    }
    return 0;
  }

  function evaluate(compiled, song) {
    if (!song) return -1;
    const key=quickKey(song);
    for(const c of compiled.required)if(!key.includes(c))return -1;
    const idx = indexSong(song);
    const { fullCompact, terms } = compiled;
    // Resolve whole fields before splitting at punctuation or between scripts.
    // This keeps e.g. 恋爱ing, 恋曲1990 and a-ha retrievable by their exact names.
    if (fullCompact && fullCompact === idx.titleExact) return 16000;
    if (fullCompact === idx.authorFull + idx.titleExact || fullCompact === idx.titleExact + idx.authorFull) return 15000;
    if (fullCompact && fullCompact === idx.authorFull) return 14000;
    if (terms.length > 1 && fullCompact.length >= 4 && idx.nonArtistAliasTokens.includes(fullCompact)) return 1500;
    if (!terms.length) return 0;

    if (terms.length === 1) {
      const q = terms[0];
      const direct = matchTerm(q, idx);
      const combo = matchCombinedSingle(q, idx);
      if (!direct && !combo) return -1;
      return Math.max(direct ? direct.score : 0, combo);
    }

    // Multi-term query: all terms must match (supports out-of-order artist + title)
    let hasPrimaryArtist = false;
    let hasPartArtist = false;
    let hasExactTitle = false;
    let hasTitle = false;
    let sum = 0;

    for (let i = 0; i < terms.length; i++) {
      const h = matchTerm(terms[i], idx);
      if (!h) return -1;
      sum += h.score;
      if (h.kind === 'artistPrimaryExact' || h.kind === 'artistPrimaryPart') hasPrimaryArtist = true;
      else if (h.kind === 'artistPartExact' || h.kind === 'artistPart') hasPartArtist = true;
      else if (h.kind === 'titleExact') { hasExactTitle = true; hasTitle = true; }
      else if (h.kind.startsWith('title')) hasTitle = true;
    }

    const restTitleJoined = terms.filter(t => !idx.primaryArtistList.includes(t) && !idx.partArtistList.includes(t)).join('');
    if (restTitleJoined && restTitleJoined === idx.titleExact) {
      return hasPrimaryArtist ? 13000 : hasPartArtist ? 6500 : 10000;
    }
    if (hasExactTitle && hasPrimaryArtist) return 13000;
    if (hasTitle && hasPrimaryArtist) return 8500 + Math.round(sum / terms.length) % 1000;
    if (hasTitle && hasPartArtist) return 5500 + Math.round(sum / terms.length) % 1000;
    if (hasPrimaryArtist) return 7200;
    if (hasPartArtist) return 4500;
    return Math.round(sum / terms.length);
  }

  function compile(rawQuery) {
    const raw = String(rawQuery ?? '').trim();
    if (!raw) return { match: () => true, rank: () => 0 };

    const fullCompact = compact(raw);
    const rough = baseNorm(raw)
      .replace(COLLAB_RE, ' ')
      .replace(/[‘’'“”".]/g, '')
      .split(SEP_RE)
      .filter(Boolean);

    const terms = [];
    for (const part of rough) {
      for (const seg of splitScripts(part)) {
        if (seg) terms.push(seg);
      }
    }

    const compiled = { fullCompact, terms,required:[...new Set(terms.join(''))] };
    const scores = new WeakMap();
    const getScore = song => {
      let s = scores.get(song);
      if (s === undefined) {
        s = evaluate(compiled, song);
        scores.set(song, s);
      }
      return s;
    };

    return {
      match: song => getScore(song) >= 0,
      rank: song => {
        const s = getScore(song);
        return s >= 0 ? s : -1;
      },
    };
  }

  const artistIndex = new WeakMap();
  function artistQuery(input) {
    const q=compact(input);
    return artist=>{
      if(!q)return 1;
      if(!artistIndex.has(artist))artistIndex.set(artist,{
        name:compact(artist.title),
        terms:artist.terms.split(/\s+/).map(compact)
      });
      const {name,terms}=artistIndex.get(artist);
      return name===q?5:terms.includes(q)?4:name.startsWith(q)?3:name.includes(q)?2:terms.some(s=>s.includes(q))?1:0;
    };
  }
  // Build the same lookup table incrementally while the player is idle.
  // Queries stay synchronous, including immediately after page load.
  function warm() {
    if (!window.requestIdleCallback || !W.library) return;
    let i=0;
    function step(deadline) {
      if(!artistTermsMap.size && deadline.timeRemaining()>10)ensureArtistRegistry();
      const until=performance.now()+5;
      while(i<W.library.length && deadline.timeRemaining()>1 && performance.now()<until) {
        quickKey(W.library[i++]);
      }
      if(i<W.library.length)requestIdleCallback(step);
    }
    requestIdleCallback(step);
  }
  W.songSearch = { compile,artistQuery,warm };
})();
