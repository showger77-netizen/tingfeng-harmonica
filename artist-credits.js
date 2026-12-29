/* Register verified vocalist and collaborator credits for existing catalog songs. */
(() => {
  'use strict';
  const W = window.Wind;
  if (!W || !Array.isArray(W.library) || !Array.isArray(W.artists)) return;

  const byId = new Map(W.library.map(s => [s.id, s]));
  const artistByTitle = new Map(W.artists.map(a => [a.title, a]));
  const norm = t => W.search?.normal ? W.search.normal(t) : String(t ?? '').toLowerCase().replace(/\s+/g, '');

  function mergeTerms(existing, additions) {
    const seen = new Set(String(existing || '').trim().split(/\s+/).filter(Boolean));
    for (const raw of additions) {
      const n = norm(raw);
      if (n) seen.add(n);
    }
    return [...seen].join(' ');
  }

  function appendWords(existing, text) {
    const cur = String(existing || '').trim();
    const seen = new Set(cur.split(/\s+/).filter(Boolean));
    const add = [];
    for (const w of String(text || '').trim().split(/\s+/)) {
      if (w && !seen.has(w)) {
        seen.add(w);
        add.push(w);
      }
    }
    return add.length ? (cur ? cur + ' ' + add.join(' ') : add.join(' ')) : cur;
  }

  function creditArtist(title, id, song, termList) {
    let entry = artistByTitle.get(title);
    if (!entry) {
      entry = {
        id,
        title,
        art: song.art,
        lang: song.lang,
        list: [song],
        ranks: new Map([[song.id, 0]]),
        terms: mergeTerms('', [title, ...termList]),
      };
      artistByTitle.set(title, entry);
      W.artists.push(entry);
      return;
    }
    if (!entry.list.some(s => s.id === song.id)) {
      entry.list.push(song);
      entry.ranks = new Map(entry.list.map((s, i) => [s.id, i]));
    }
    entry.terms = mergeTerms(entry.terms, [title, ...termList]);
  }

  function applyCredit(songId, expectedAuthor, titleAliases, artistSpecs) {
    const song = byId.get(songId);
    if (!song || song.author !== expectedAuthor) return;

    const allArtistWords = artistSpecs.flatMap(sp => [sp.title, ...sp.terms]);
    if (titleAliases) song.aliases = appendWords(song.aliases, titleAliases);
    song.aliases = appendWords(song.aliases, allArtistWords.join(' '));
    song.artistTags = appendWords(song.artistTags, allArtistWords.join(' '));

    for (const sp of artistSpecs) {
      creditArtist(sp.title, sp.id, song, sp.terms);
    }
  }

  // Keep older searches useful without crediting the ending's vocalist on the instrumental.
  applyCredit('sky','久石让',
    '伴随着你 君をのせて きみをのせて 君を乗せて Kimi wo Nosete KimiONosete Carrying You 井上杏美 井上あずみ いのうえあずみ Azumi Inoue Inoue Azumi jingshangxingmei',[]);

  applyCredit('song-yinweiaiqing', '王菲、陈奕迅', '因為愛情', [
    {title:'陈奕迅',id:'artist-credit-eason',terms:['陈奕迅','陳奕迅','Eason Chan','E神','chenyixun','cyx']},
    {title:'王菲',id:'artist-credit-faye',terms:['王菲','Faye Wong','王靖雯','wangfei','wf']},
  ]);

  applyCredit('song-city-of-stars', 'Ryan Gosling & Emma Stone', '樂來越愛你', [
    {title:'Ryan Gosling',id:'artist-credit-ryan-gosling',terms:['瑞恩高斯林','萊恩葛斯林']},
    {title:'Emma Stone',id:'artist-credit-emma-stone',terms:['艾玛斯通','艾瑪史東']},
  ]);

  applyCredit(
    'song-apologize',
    'Timbaland feat. OneRepublic',
    '',
    [
      { title: 'Timbaland', id: 'artist-credit-timbaland', terms: ['提姆巴兰'] },
      { title: 'OneRepublic', id: 'artist-credit-onerepublic', terms: ['共和时代'] },
    ]
  );

  applyCredit(
    'song-payphone',
    'Maroon 5 feat. Wiz Khalifa',
    '',
    [
      { title: 'Maroon 5', id: 'artist-credit-maroon-5', terms: ['魔力红'] },
      { title: 'Wiz Khalifa', id: 'artist-credit-wiz-khalifa', terms: ['维兹卡利法'] },
    ]
  );

  applyCredit(
    'song-see-you-again',
    'Wiz Khalifa feat. Charlie Puth',
    '',
    [
      { title: 'Wiz Khalifa', id: 'artist-credit-wiz-khalifa', terms: ['维兹卡利法'] },
      { title: 'Charlie Puth', id: 'artist-credit-charlie-puth', terms: ['断眉', '查理普斯'] },
    ]
  );

  applyCredit(
    'song-something-just-like-this',
    'The Chainsmokers & Coldplay',
    '',
    [
      { title: 'The Chainsmokers', id: 'artist-credit-the-chainsmokers', terms: ['烟鬼组合'] },
      { title: 'Coldplay', id: 'artist-credit-coldplay', terms: ['酷玩乐队'] },
    ]
  );

  applyCredit('pop-693','刘德华、吴宗宪、柯受良','笨小孩',[
    {title:'刘德华',id:'artist-credit-andy-lau',terms:['劉德華','Andy Lau','liudehua','ldh']},
    {title:'吴宗宪',id:'artist-credit-jacky-wu',terms:['吳宗憲','Jacky Wu','wuzongxian','wzx']},
    {title:'柯受良',id:'artist-credit-blackie-ko',terms:['Blackie Ko','keshouliang','ksl']},
  ]);
  applyCredit('song-endless-love','Diana Ross & Lionel Richie','无尽的爱',[
    {title:'Diana Ross',id:'artist-credit-diana-ross',terms:['黛安娜罗斯']},
    {title:'Lionel Richie',id:'artist-credit-lionel-richie',terms:['莱昂纳尔里奇','莱昂内尔里奇']},
  ]);
  applyCredit('song-umbrella','Rihanna feat. Jay-Z','',[
    {title:'Rihanna',id:'artist-credit-rihanna',terms:['蕾哈娜','leihana']},
    {title:'Jay-Z',id:'artist-credit-jay-z',terms:['杰斯','Jay Z']},
  ]);
  applyCredit('song-uptown-funk','Mark Ronson feat. Bruno Mars','',[
    {title:'Mark Ronson',id:'artist-credit-mark-ronson',terms:['马克朗森']},
    {title:'Bruno Mars',id:'artist-credit-bruno-mars',terms:['布鲁诺马尔斯','火星哥','huoxingge']},
  ]);

  W.artists.sort((a, b) => b.list.length - a.list.length || a.title.localeCompare(b.title, 'zh-CN'));
})();
