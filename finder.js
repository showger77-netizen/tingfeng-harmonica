/* Blend playable editions and recording metadata without confusing a name with a score. */
(() => {
  'use strict';
  const W=window.Wind,db=W.recordingIndex;
  function simplify(text) {
    let out='';
    for(const c of String(text??''))out+=db.han[c]||c;
    return out;
  }
  const norm=s=>simplify(String(s??'').normalize('NFKC')).toLowerCase()
    .replace(/[À-ž]/gu,c=>c.normalize('NFD').replace(/\p{M}/gu,'')).replace(/[^\p{L}\p{N}]/gu,'');
  const latinWords=s=>String(s||'').normalize('NFKC').toLowerCase().normalize('NFD')
    .replace(/\p{M}/gu,'').match(/[a-z0-9]+/g)||[];
  const shortWord=t=>/^[a-z0-9]{1,4}$/.test(t);
  const tokens=query=>query.trim().split(/\s+/u).map(norm).filter(Boolean);
  const titleKey=s=>{
    let k=norm(String(s||'')
      .replace(/\s*(?:[（(【\[]|\s[-–—]\s)\s*(?:feat\.?|featuring\b|ft\.?|with\s|duet\s+with\b|prod\.?|produced\s+by\b|from\s|music\s+from\b|studio\s+recording\s+from\b|live\b|concert\b|(?:\d{4}\s*)?(?:remaster(?:ed)?|mix\b)|new\s+.*?\bmix\b|vocal\s*\/\s*remaster|bonus\s*track|taylor.s\s*version|original\s*mix|single\s*version|album\s*version|radio\s*(?:edit|mix)|deluxe\s*edition|演唱会|现场|电视剧|电影|《|主题曲|片[头尾]曲|钢琴版|伴奏版).*$/i,'')
      .replace(/\s+[-–—]\s+[^-–—]*?(?:\b(?:\d{4}\s*remaster(?:ed)?|\d{4}\s*mix|radio\s*mix|deluxe\s*edition|remastered\s*\d{4})\b|from\s+one\s+piece).*$/i,'')
      .replace(/\s*[（(\[][^()\[\]]*\b(?:feat\.?|featuring|ft\.?|prod\.?|remaster(?:ed)?|deluxe\s*edition)\b[^()\[\]]*[）)\]]\s*$/i,''));
    return k==='距离我不配'?'我不配':k;
  };
  // Some OCR headers contain the typesetter, an incomplete credit or the
  // instrumentation in the title field. Keep the untouched record for validation.
  const rejectDraft=/(?:伴奏|钢琴(?:谱|版|曲|独奏|简谱)?$|简易版|简单版|片段|选段|仅副歌|副歌版|剪辑版|节选|上传版|歌曲串烧|[词曲]编配|独奏谱|五线谱|练习版|试听版|串烧版|\.com\b|\.cn\b|翻唱版)/i;
  function draftTitle(d){
    if(rejectDraft.test(d.title))return '';
    let t=d.title.trim().replace(/^【(?:日|韩|英|美|中|粤|国|台|简谱|流行)】/,'')
      .replace(/(?:电视剧|电视连续剧|动画片|电影|动漫|游戏)、《?.+$/,'')
      .replace(/(?:电视剧|电视连续剧|动画片|电影|动漫|游戏)[_《「:：].*$/,'')
      .replace(/\s*[（(【\[][^()（）\]】]*$/,'')
      .replace(/\s*(?:男声独唱|女声独唱|歌曲类|彩色|版本?\s*\d+|片尾曲|片头曲|主题曲)$/,'').trim();
    if(d.artist){
      const pos=t.lastIndexOf(d.artist);
      if(pos>=2&&pos+d.artist.length===t.length)t=t.slice(0,pos).trim();
      if(t.startsWith(d.artist+'-'))t=t.slice(d.artist.length+1);
    }
    if(/[词曲].{1,8}[词曲]$/.test(t)||/演唱[：:]|【.*】|《.+》|[《「【]/.test(t)||t.length>60)return '';
    return t.replace(/[\s\-_.]+$/,'').trim();
  }
  const artistNames=new Map(),byArtist=new Map();
  function pinyin(word) {
    let full='',first='';
    for(const c of word){
      const s=db.py[c]||c;
      full+=s;first+=s[0];
    }
    return full===word?'':full+' '+first;
  }
  for(const [artist,aliases] of Object.entries(db.aliases)){
    const forms=[artist,...aliases].map(norm).filter(Boolean);
    const data={artist,by:forms[0],words:latinWords([artist,...aliases].join(' ')),
      terms:[...new Set([...forms,...pinyin(forms[0]).split(' ')])].filter(Boolean)};
    for(const k of forms)if(!artistNames.has(k))artistNames.set(k,data);
  }
  const unknownArtist=/^(?:unknown(?:\s+artist)?|various\s+artists?|\[unknown\]|未知(?:歌手)?|佚名|群星)$/i;
  const collabSplit=/\s*×\s*|\s+(?:feat\.?|featuring|ft\.?|&|and|with|\/)\s+|[、，]/i;
  function credit(artist){
    if(!artist||unknownArtist.test(artist.trim()))return {by:'',artist:'',terms:[],words:[]};
    if(byArtist.has(artist))return byArtist.get(artist);
    const bareName=s=>s.replace(/^the\s+(?=.{4,})/i,'');
    const name=artist.replace(/\s*[（(][^()（）]+[)）]\s*$/,'');
    const key=norm(artist),bareKey=norm(bareName(name));
    let c=artistNames.get(key)||artistNames.get(norm(name))||artistNames.get(bareKey);
    if(!c){
      const parts=artist.split(collabSplit).map(s=>s.trim()).filter(Boolean);
      const members=parts.map(p=>artistNames.get(norm(p))||artistNames.get(norm(bareName(p))));
      const firstBare=norm(bareName(parts[0]||''));
      const terms=[...new Set([key,bareKey,...pinyin(key).split(' '),...members.flatMap((m,i)=>m?.terms||[norm(parts[i]),norm(bareName(parts[i]))])])].filter(Boolean);
      c={artist,by:members[0]?.by||firstBare||key,terms,words:members.flatMap(m=>m?.words||[])};
    }
    byArtist.set(artist,c);
    return c;
  }
  const extra=new Map(Object.entries({
    '天空之城':'君をのせて 伴随着你 天空之城 井上杏美 laputa castleinthesky',
    'ブルーバード':'青鸟 火影忍者 bluebird', '群青':'gunjo gunjou', '雪の華':'雪之华 雪之花 yukinohana',
    '前前前世':'你的名字 君の名は zenzenzense','夜に駆ける':'夜に駆ける 夜游 向夜晚奔去 夜航 奔向黑夜 yoru ni kakeru',
    '恋愛サーキュレーション':'恋爱循环 renai circulation','アイドル':'偶像 推しの子 idol',
    '僕が死のうと思ったのは':'曾经我也想过一了百了', '永远常在':'いつも何度でも 千与千寻 alwayswithme',
    '打上花火':'打上花火 uchiagehanabi','One Last Kiss':'新世纪福音战士 EVA','Butter-Fly':'数码宝贝',
    '残酷な天使のテーゼ':'残酷天使的行动纲领 新世纪福音战士 EVA',
    'Lemon':'非自然死亡 unnatural','My Heart Will Go On':'我心永恒 泰坦尼克号',
    'Hotel California':'加州旅馆','Yesterday Once More':'昨日重现','Right Here Waiting':'此情可待',
    'Take Me Home, Country Roads':'乡村路带我回家','The Sound of Silence':'寂静之声',
    'Lemon Tree':'柠檬树','Let It Be':'顺其自然','Love Story':'爱情故事'
  }).map(([t,a])=>[titleKey(t),{key:norm(a),words:latinWords(a)}]));
  const correctedCredit=new Map([
    ['小小|周杰伦','容祖儿'],['夏天的风|周杰伦','温岚'],
    ['打上花火|Unknown Artist','DAOKO × 米津玄师'],
    ['ステップアップlove|Unknown Artist','DAOKO × 岡村靖幸']
  ]);
  const aliasTitle=new Map(Object.entries({
    '青鸟':'ブルーバード','恋爱循环':'恋愛サーキュレーション','偶像':'アイドル','我心永恒':'My Heart Will Go On',
    '加州旅馆':'Hotel California','雪之华':'雪の華','雪之花':'雪の華','数码宝贝':'Butter-Fly','团子大家族':'だんご大家族'
  }).map(([k,v])=>[norm(k),titleKey(v)]));
  let prepared;
  async function prepare(){
    const songs=new Map(),drafts=new Map(),records=[];
    function group(t){
      if(!songs.has(t))songs.set(t,new Map());
      return songs.get(t);
    }
    function put(row){
      const key=titleKey(row.title);
      if(!key)return;
      const fixedArtist=correctedCredit.get(key+'|'+row.artist)||row.artist;
      const c=credit(fixedArtist),by=c.by;
      if(row.kind==='info'&&!by)return;
      const variants=group(key),prev=variants.get(by);
      const merged={...prev,...row,key,artist:c.artist||fixedArtist,by,terms:c.terms};
      if(!by)merged.artist='';
      if(prev?.kind==='local'&&row.kind!=='local')return;
      if(prev?.kind==='midi'&&row.kind==='midi'&&!/^lm-/.test(prev.mid)&&/^lm-/.test(row.mid))return;
      if(prev?.kind==='info'&&row.kind==='info'){
        merged.heat=Math.max(prev.heat||0,row.heat||0);
        merged.flag=Math.max(prev.flag||0,row.flag||0);
        if(prev.title.length<=row.title.length)merged.title=prev.title;
      }
      variants.set(by,merged);
    }
    for(const [title,artist,heat,flag] of db.hits)put({title,artist,heat,flag,kind:'info'});
    for(const [title,artist,mid,bpm,meter,duration,size] of db.tracks)put({title,artist,mid,bpm,meter,duration,size,kind:'midi'});
    for(const song of W.library)put({title:song.name,artist:song.author,kind:'local',song,tag:norm(song.aliases)});
    const [rows]=await Promise.all([W.drafts.index(),W.drafts.offlineScores()]);
    for(const d of rows){
      const title=draftTitle(d),key=titleKey(title);
      if(!key)continue;
      const correction=correctedCredit.get(key+'|'+d.artist);
      const singer=credit(correction||d.artist);
      const pair=key+'|'+singer.by;
      // Prefer a usable complete reading over a short, clean chorus, and prefer offline-cached editions.
      const usable=d.grade<=1&&d.notes>=70&&d.notes<=750;
      const cached=W.drafts.hasOffline(d.filename);
      const quality=(usable?1200:0)+(cached?400:0)+(d.notes>=150?40:d.notes>=80?16:0)-d.grade*16+Math.min(d.notes,500)*.06+(title===d.title?4:0);
      if(!drafts.has(pair)||quality>drafts.get(pair).quality)drafts.set(pair,{d,key,singer,quality,title,correction});
    }
    // Signed manuscripts have first refusal. An unsigned score never borrows
    // a performer solely from a chart, where unrelated titles routinely collide.
    for(const signed of [true,false])for(const {d,key,singer,quality,title,correction} of drafts.values()){
      if(!!singer.by!==signed)continue;
      const variants=group(key);
      let ref=variants.get(singer.by);
      if(!signed){
        const ranked=[...variants.values()];
        if(ranked.some(x=>x.kind!=='info'))continue;
        const known=ranked.filter(x=>x.flag===2);
        if(known.length===1&&ranked.length===1&&/[一-鿿ぁ-んァ-ン]/.test(title)&&key.length>=3)
          ref=known[0];
      }
      if(ref&&ref.kind!=='info')continue;
      const artist=correction||d.artist||ref?.artist||'';
      const c=credit(artist);
      const specTag=harmonicaSpec.test(title)?('口琴专项'+(/口琴[一二三四五六七八九十\d]+级/.test(title)?'口琴考级':'')):'';
      variants.set(c.by,{...ref,key,kind:'draft',draft:d,title,artist,by:c.by,terms:c.terms,
        inferred:!!artist&&!d.artist,correction,quality,tag:(artist?'':norm(d.tag))+specTag,latin:correction?pinyin(key):d.latin});
    }
    for(const [key,map] of songs){
      for(const item of map.values()){
        const hints=extra.get(key);
        item.extra=hints?.key||'';
        item.latin||=pinyin(key);
        item.words=[...latinWords(item.title+' '+item.artist),...credit(item.artist).words,...(hints?.words||[])];
        records.push(item);
      }
    }
    return {songs,records};
  }
  function byHeat(x,y){return (y.heat||0)-(x.heat||0)||(y.flag||0)-(x.flag||0);}
  const sourceRank={local:0,midi:1,draft:2,info:3};
  function isArtistSpan(tokens,alias){
    if(!tokens.length||tokens.length>6)return false;
    if(alias.includes(tokens.join('')))return true;
    for(let i=1;i<tokens.length;i++)if(alias.includes(tokens.slice(0,i).join(''))&&isArtistSpan(tokens.slice(i),alias))return true;
    return false;
  }
  function match(r,q,words){
    const alias=r.terms,tMatch=t=>r.key===t||aliasTitle.get(t)===r.key;
    if(tMatch(q)||alias.some(a=>a+r.key===q||r.key+a===q))return 0;
    if(words.length>=2&&words.length<=8){
      for(let i=1;i<words.length;i++){
        const left=words.slice(0,i),right=words.slice(i);
        if(isArtistSpan(left,alias)&&tMatch(right.join(''))||tMatch(left.join(''))&&isArtistSpan(right,alias))return 0;
      }
    }
    if(alias.includes(q)||words.length>=2&&isArtistSpan(words,alias))return 1;
    if(r.latin?.split(' ').includes(q))return 2;
    // Compacted text and generated pinyin lose the word boundaries needed by short tokens.
    if(words.some(t=>shortWord(t)&&!r.words.some(w=>w.startsWith(t))))return 10;
    if(r.key.startsWith(q))return 3;
    if(r.key.includes(q)||r.extra?.includes(q))return 4;
    if(alias.some(a=>a.includes(q)))return 5;
    if(words.every(t=>shortWord(t)||r.key.includes(t)||alias.some(a=>a.includes(t))||r.extra?.includes(t)||r.latin?.includes(t)))return 6;
    if(words.length===1&&q.length>=2&&(r.tag?.includes(q)||r.latin?.includes(q)))return 7;
    return 10;
  }
  function artistOverlap(r,words){
    if(!words.length||!r.terms?.length)return 0;
    let hits=0;
    for(let i=0;i<words.length;i++){
      const w=words[i];
      if(w.length<2&&!/[^\x00-\x7f]/.test(w))continue;
      if(r.terms.includes(w))hits+=2;
      else if(i+1<words.length&&r.terms.includes(w+words[i+1]))hits+=2;
      else if(!r.key.includes(w)&&(/[^\x00-\x7f]/.test(w)?w.length>=2:w.length>=3)&&r.terms.some(a=>a.includes(w)))hits+=1;
    }
    return hits;
  }
  function dedup(input,query,onlyScores=false){
    const q=norm(query),words=tokens(query);
    if(!q||!words.length)return [];
    const matches=[];
    for(const r of input){
      if(onlyScores&&r.kind==='info')continue;
      const priority=match(r,q,words);
      if(priority<10)matches.push({...r,priority,aScore:artistOverlap(r,words)});
    }
    const exact=matches.some(r=>r.priority===0);
    const byTitle=new Map();
    for(const r of matches){
      if(exact&&r.kind==='info'&&r.priority>=6&&!words.some(t=>!shortWord(t)&&r.key.includes(t)))continue;
      let group=byTitle.get(r.key);
      if(!group)byTitle.set(r.key,group=new Map());
      const winner=group.get(r.by);
      if(!winner||r.priority<winner.priority||r.priority===winner.priority&&sourceRank[r.kind]<sourceRank[winner.kind])group.set(r.by,r);
    }
    // The UI selects singers across tiers. Keep every distinct title/credit here.
    const found=[...byTitle.values()].flatMap(group=>[...group.values()]);
    return found.sort((a,b)=>a.priority-b.priority||
      (a.key===b.key?b.aScore-a.aScore||Number(!a.artist)-Number(!b.artist)||(a.kind==='info')-(b.kind==='info')||byHeat(a,b):0)||
      b.aScore-a.aScore||
      (a.key===aliasTitle.get(q)?-1:0)-(b.key===aliasTitle.get(q)?-1:0)||
      (a.kind==='info')-(b.kind==='info')||byHeat(a,b)||sourceRank[a.kind]-sourceRank[b.kind]||
      (b.quality||0)-(a.quality||0)||a.title.length-b.title.length);
  }
  function remoteRow(r,songs){
    const c=credit(r.artist),key=titleKey(r.title);
    if(!key||!c.by)return null;
    const local=songs?.get(key)?.get(c.by);
    const aliases=Array.isArray(r.aliases)?r.aliases.filter(a=>typeof a==='string'&&!unknownArtist.test(a.trim())):[];
    const row=local||{...r,artist:c.artist,by:c.by,key,kind:'info'};
    // Never write a provider's aliases into the cached credit or offline row.
    return {...row,remote:true,terms:[...new Set([...(row.terms||[]),...c.terms,...aliases.map(norm).filter(Boolean)])],
      words:[...(row.words||[]),...latinWords([r.title,r.artist,...aliases].join(' ')),...c.words]};
  }
  function matchesRecording(r,query){
    const row=remoteRow(r),q=norm(query);
    return !!(row&&q&&match(row,q,tokens(query))<10);
  }
  const catalog=()=>prepared??=prepare().catch(e=>{prepared=null;throw e;});
  // The offline build must cache the same edition the search result opens.
  async function draftEntries(){
    return (await catalog()).records.filter(r=>r.kind==='draft').map(r=>r.draft);
  }
  async function search(query,options={}){
    const text=String(query||'').trim();
    if(!norm(text))return [];
    const {records,songs}=await catalog();
    let list=records;
    if(options.remote?.length){
      const more=options.remote.map(r=>remoteRow(r,songs)).filter(Boolean);
      list=records.concat(more);
    }
    return dedup(list,text,options.onlyScores);
  }
  async function load(row,signal,fresh=false){
    if(row.kind==='draft'){
      const data=await W.drafts.fetchScore(row.draft,signal,{fresh});
      data.title=row.title;
      if(row.correction){
        data.author=row.correction;
        for(const t of data.tracks)t.source='演唱者按作品资料更正，原稿标注 '+row.draft.artist+'。'+t.source;
      }
      if(row.inferred&&row.artist&&!data.author){
        data.author=row.artist+'（参考演唱）';
        for(const t of data.tracks)t.source='谱稿未署名，演唱者按同名歌曲提示，请核对旋律。'+t.source;
      }
      return data;
    }
    if(row.kind!=='midi')throw Error('请选择有音符的曲目。');
    const encoded=W.cachedTracks?.[row.mid];
    let track;
    if(encoded&&!fresh&&window.DecompressionStream){
      const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
      track=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      const attribution=row.mid.startsWith('lm-')?'Lakh MIDI Dataset · Colin Raffel（CC BY 4.0） · '+db.lakh[row.mid][0].slice(11):
        row.mid.startsWith('bb-')?'BiMMuDa · Madeline Hamilton · '+row.mid:'POP909 · Music X Lab · '+row.mid;
      track.source=attribution+'。已按 MIDI 速度和旋律音轨转为 12 孔谱，省略首尾空拍。'+(track.folded?'已调整 '+track.folded+' 个音的八度。':'');
    }else track=await W.midiCatalog.fetchScore(row,signal);
    if(signal?.aborted)throw new DOMException('已取消','AbortError');
    track.name='主旋律';
    return {title:row.title,author:row.artist,tracks:[track]};
  }
  const screen=/千与千寻|天空之城|幽灵公主|魔女宅急便|起风了|小幸运|那些年|大鱼|你的名字|犬夜叉|钢之炼金|名侦探|哆啦|海绵宝宝|圣斗士|美少女战士|樱桃小丸子|光之美少女|机动战士|宝可梦|高达|葫芦娃|黑猫警长|蓝精灵|聪明的一休|熊出没|喜羊羊|白蛇|冰雪奇缘|菊次郎|哈尔的移动城堡|穿越时空|神话情话|难念的经|一生所爱|倩女幽魂|东邪西毒|射雕|神雕|笑傲江湖|天龙八部|还珠格格|甄嬛|琅琊榜|三国演义|滚滚长江东逝水|历史的天空|好汉歌|水浒|红梅赞|绒花|花儿为什么这样红|我的祖国|映山红|弹起我心爱的土琵琶|西游|牧羊曲|少林寺|渴望|篱笆墙|泰坦尼克|影视|电影|电视|动画|动漫|游戏|吉卜力|久石[让譲]|宫崎骏|龙猫|风之甬道|故乡的原风景|风居住的街道|数码|灌篮|火影|海贼|柯南|\bEVA\b|初音|YOASOBI|Aimer|米津玄[师師]|主题曲|片头曲|片尾曲|插曲|红高粱|铁血丹心|上海滩|沧海一声笑|追光者|如愿|体面|梅花三弄|新白娘子传奇|千年等一回|仙剑|西游记|女儿情|敢问路在何方|红楼梦|枉凝眉|雪落下的声音|隐形的翅膀|月光爱人|My Heart Will Go On|Let It Go|See You Again|Spider-Man|Soundtrack|A Whole New World|Shallow|Skyfall|Moon River|Do Re Mi|Eye of the Tiger|I Will Always Love You|Stayin.? Alive|Unchained Melody|Take My Breath Away|Footloose|Ghostbusters|The Power of Love|Flashdance/i;
  const nostalgia=/校园|民谣|粤曲|广东歌|叶倩文|林子祥|陈奕迅|王菲|张学友|刘德华|林忆莲|张雨生|叶丽仪|孟庭苇|费玉清|姜育恒|姜育恆|黄品源|许茹芸|邰正宵|张明敏|费翔|李谷一|蒋大为|刘欢|毛阿敏|韩宝仪|张清芳|高胜美|卓依婷|周传雄|许美静|齐豫|陈淑桦|苏芮|小虎队|潘美辰|林志炫|邓紫棋.*粤|红日|一生何求|真的爱你|漫步人生路|偏偏喜欢你|万水千山总是情|风继续吹|夕阳之歌|一生不变|似是故人来|讲不出再见|遥远的她|铁血丹心|上海滩|月半小夜曲|沧海一声笑|怀旧|粤语|Beyond|黄家驹|罗大佑|李宗盛|邓丽君|周华健|伍佰|蔡琴|王杰|陈慧娴|齐秦|赵雷|宋冬野|老狼|朴树|许巍|郑智化|潘安邦|童安格|谭咏麟|张国荣|梅艳芳|李克勤|陈百强|许冠杰|凤飞飞|刘文正|外婆的澎湖湾|同桌的你|光阴的故事|橄榄树|千千阙歌|海阔天空|光辉岁月|漠河舞厅/i;
  const classical=/古典|民歌|奏鸣曲|交响曲|变奏曲|前奏曲|练习曲|小步舞曲|波尔卡|华尔兹|随想曲|交响诗|钢琴曲|小提琴|口琴曲|萨克斯|二胡|葫芦丝|古筝|扬琴|琵琶曲|笛子|笛曲|唢呐|古琴|民族器乐|巴赫|舒伯特|施特劳斯|柴可夫斯基|舒曼|李斯特|海顿|德彪西|维瓦尔第|帕赫贝尔|勃拉姆斯|门德尔松|天鹅湖|致爱丽丝|土耳其进行曲|欢乐颂|绿袖子|友谊地久天长|斯卡布罗集市|红河谷|故乡的亲人|我的太阳|桑塔露琪亚|美丽的梭罗河|山楂树|红莓花儿开|三套车|伏尔加|田野静悄悄|康定|凤阳花鼓|绣荷包|走西口|紫竹调|十送红军|绣红旗|小白菜|兰花花|浏阳河|沂蒙山|山丹丹|茉莉花|掀起你的盖头来|嘎达梅林|草原上升起不落的太阳|达坂城|采茶|牧歌|花鼓调|采花调|小调|信天游|黄河船夫|山歌|平湖秋月|旱天雷|雨打芭蕉|汉宫秋月|十面埋伏|阳春白雪|梅花三弄|良宵|空山鸟语|平沙落雁|寒鸦戏水|彝族舞曲|姑苏行|扬鞭催马|牧民新歌|春到湘江|丰收锣鼓|花好月圆|民乐|民间乐曲|卡农|Canon in D|梁祝|茉莉花|喀秋莎|莫斯科|彩云追月|步步高|赛马|渔舟唱晚|金蛇狂舞|喜洋洋|百鸟朝凤|蓝色多瑙河|(?<!月半)小夜曲|进行曲|圆舞曲|协奏曲|贝多芬|肖邦|莫扎特|二泉映月|瑶族舞曲|春江花月夜|高山流水|康定情歌|小河淌水|在那遥远的地方|半个月亮爬上来|送别|雪绒花|南泥湾|草原之夜|敖包相会|美丽的草原我的家/i;
  const harmonicaSpec=/^口琴(?:[一二三四五六七八九十\d]+级|[-—：:]|摇篮曲)|口琴曲/;
  // Use identical metadata filters when selecting the offline pack and browsing it.
  function plazaTags({title,artist,mid,draft}){
    const text=simplify([title,artist,draft?.tag].filter(Boolean).join(' ')).replaceAll('_',' ');
    const harmonica=harmonicaSpec.test(title);
    const classic=classical.test(text)||harmonica;
    return {screen:screen.test(text),folk:nostalgia.test(text),classic,harmonica,
      cn:mid?.startsWith('pop-')||!!draft&&/[一-鿿]/.test(text)&&!/[ぁ-ヿ가-힣]/.test(text)&&!classic,
      west:/^(bb|lm)-/.test(mid)||!!draft&&/[a-z]/i.test(title)&&!/[一-鿿ぁ-ヿ]/.test(text)};
  }
  W.finder={plazaTags,norm,credit,search,load,titleKey,matchesRecording,draftEntries};
})();
