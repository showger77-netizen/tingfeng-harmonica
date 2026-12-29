/* Main practice room. All durable data stays in this browser. */
(() => {
  'use strict';
  const W=window.Wind, {$,esc,icon,clamp,pc,keys,pitchName,fingering}=W;
  W.icons();
  const unique=()=> 'u-'+(crypto.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2));
  let toastId,storeError=false,memOnly=false;
  function toast(msg,time=3200){
    $('toast').textContent=msg;$('toast').hidden=false;
    clearTimeout(toastId);toastId=setTimeout(()=>$('toast').hidden=true,time);
  }
  function dateKey(){
    const d=new Date();
    return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
  }
  const defaults={zoom:100,mode:'all',autoScroll:true,showChords:false,sound:'reed',lead:88,backing:55,mixVersion:3,expressive:true,volume:62,countIn:0,highD:false,pref:'low',metro:false,goal:10};
  function normalizeSong(song,forceID=false) {
    const {name,src,meter='4/4',root,bpm,author,source,edition}=song;
    if(!Number.isInteger(root)||root<36||root>107||typeof name!=='string'||!name.trim()||!/^([1-9]|10|12)\/[248]$/.test(meter))throw Error('曲目信息不完整。');
    const ns=W.parse(src,root,meter);
    const pickup=W.hasPickup(ns,meter);
    return {...W.picture.extra(song,ns,pickup),name:name.trim().slice(0,80),author:String(author||'我的曲谱').slice(0,80),src,root,bpm:W.timing.speed(bpm),meter,pickup,
      ...(edition?{edition:String(edition).slice(0,40)}:{}),
      id:(!forceID && /^u-[a-zA-Z0-9-]{5,90}$/.test(song.id))?song.id:unique(),user:true,category:'我的',art:'lake',
      source:String(source||'在本机创建的曲谱。').slice(0,600)};
  }
  const storageName='wind12.studio.v2',recoveryName=storageName+'.recovery';
  let db={mine:[],fav:[],sessions:{},history:{},prefs:{...defaults},last:'sky'};
  let writeLocked=false,readDenied=false,recoverySaved=false,recoveryFailed=false;
  function saveRecovery(raw){
    try{
      const keys=recoveryKeys();
      if(!keys.some(k=>localStorage.getItem(k)===raw)){
        const key=localStorage.getItem(recoveryName)===null?recoveryName:recoveryName+'.'+unique();
        localStorage.setItem(key,raw);
      }
      recoverySaved=true;
    }catch{
      recoveryFailed=true;writeLocked=true;memOnly=true;
    }
  }
  function recoveryKeys(){
    const keys=[];
    try{
      for(let i=0;i<localStorage.length;i++){
        const k=localStorage.key(i);
        if(k===recoveryName||k?.startsWith(recoveryName+'.'))keys.push(k);
      }
    }catch{}
    return keys.sort();
  }
  let raw=null;
  try{
    raw=localStorage.getItem(storageName);
    if(raw!==null) {
      const record=v=>v&&typeof v==='object'&&!Array.isArray(v);
      const data=JSON.parse(raw);
      if(!record(data))throw Error('invalid');
      for(const k of ['mine','fav','sessions','history','prefs']){
        if(!(k in data))continue;
        if(k==='mine'||k==='fav'?Array.isArray(data[k]):record(data[k]))continue;
        storeError=true;delete data[k];
      }
      for(const [id,st] of Object.entries(data.sessions||{})){
        if(!record(st)){storeError=true;delete data.sessions[id];continue;}
        for(const k of ['pos','shift','index','a','b','when']){
          if(st[k]!=null&&(!Number.isFinite(st[k])||(k!=='pos'&&!Number.isInteger(st[k])))){
            storeError=true;delete st[k];
          }
        }
      }
      for(const [day,h] of Object.entries(data.history||{})){
        if(!Array.isArray(h?.songs)||!Number.isFinite(h.seconds)){storeError=true;delete data.history[day];}
      }
      W.upgradeCatalog(data);
      for(const item of data.mine||[])try{db.mine.push(normalizeSong(item));}catch{storeError=true;}
      db.fav=data.fav||[];
      db.sessions=data.sessions||{};
      db.history=data.history||{};
      db.last=data.last;
      for(const [k,v] of Object.entries(data.prefs||{})){
        if(!Object.hasOwn(defaults,k))continue;
        if(typeof defaults[k]!==typeof v){storeError=true;continue;}
        db.prefs[k]=v;
      }
      db.prefs.zoom=clamp(db.prefs.zoom,70,155);
      // Upgrade only the former default. Retain manual mixes, including muting a part.
      if(!data.prefs?.mixVersion&&db.prefs.lead===95&&db.prefs.backing===26){
        db.prefs.lead=defaults.lead;db.prefs.backing=defaults.backing;
      }
      delete db.prefs.arrangement;
      db.prefs.mixVersion=defaults.mixVersion;
      if(storeError)saveRecovery(raw);
    }else{
      const old=JSON.parse(localStorage.getItem('wind12')||'[]');
      for(const [name,k,bpm,src,author] of old){
        try{db.mine.push(normalizeSong({name,root:60+Number(k),bpm,src,author}));}catch{storeError=true;}
      }
    }
  }catch{
    if(raw===null){readDenied=true;writeLocked=true;memOnly=true;}
    else{storeError=true;saveRecovery(raw);}
  }
  if(!recoveryFailed)raw=null;
  const prefs=db.prefs;
  function writeStore(data){
    if(writeLocked)throw Error('当前页面已锁定本机写入以保护原有数据。');
    localStorage.setItem(storageName,JSON.stringify(data));
    memOnly=false;
  }
  function persist(){
    try{writeStore(db);return true;}
    catch{memOnly=true;return false;}
  }
  const songs=()=>[...W.library,...db.mine];
  const songBy=id=>songs().find(s=>s.id===W.catalogId(id));
  const fav=id=>db.fav.includes(id);
  let current,notes=[],rawNotes=[],groups=[],session,idx=0,mode='practice',filter='featured',day=dateKey(),choosing=null;
  let player,loop=false,locked=false,resizeTimer,countLast=0,activeTime=0;
  let rampLoop=false,rampLaps=0;
  const audio=W.sound;
  audio.volume(prefs.volume/100);
  const panel=$('panel'),body=$('panelBody');
  const tools=document.querySelector('.tools'),browse=document.querySelector('.browse-row');
  const rows=W.rowFollow($('score'),()=>({
    // Reserve the same toolbar space before and after it sticks.
    top:(getComputedStyle(tools).position==='sticky'?tools.offsetHeight:0)+browse.offsetHeight,
    bottom:$('player').getBoundingClientRect().top
  }));
  function openPanel(title,html,kind='') {
    rows.stop();
    if(panel.open)panel.close();
    $('panelTitle').textContent=title;body.innerHTML=html;
    panel.className=kind;
    W.icons(body);
    panel.showModal();body.scrollTop=0;
  }
  function setStatus(msg) {
    $('warning').hidden=!msg;
    $('warning').textContent=msg;
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-close]');
    if(b)b.closest('dialog').close();
  });
  panel.addEventListener('click',e=>{if(e.target===panel)panel.close();});
  function toggleShelf(v) {
    if(v)holdScroll();
    $('shelf').classList.toggle('opened',v);
    $('shade').hidden=!v;
    document.body.classList.toggle('shelf-open',v);
  }
  let reading=false,scrub=null;
  function syncFollow(){
    const held=reading&&prefs.autoScroll;
    const active=prefs.autoScroll&&!held;
    for(const b of [$('followScore'),$('followMobile')]){
      b.classList.toggle('active',active);
      b.classList.toggle('held',held);
      b.title=held?'回到当前音并继续跟谱':active?'停止自动滚动':'开启自动滚动，回到当前音';
      b.setAttribute('aria-pressed',String(active));
      b.innerHTML=icon(held?'restart':active?'wave':'down')+(held?'回到当前音':active?'跟谱中':'手动翻页');
    }
  }
  function holdScroll(){
    if(player?.playing&&prefs.autoScroll&&!reading){rows.stop();reading=true;syncFollow();}
  }
  function setFollow(on){
    rows.stop();
    prefs.autoScroll=on;reading=false;
    syncFollow();persist();
    if(on)requestAnimationFrame(()=>{if(canFollow())follow(player.current,true);});
  }
  $('followScore').onclick=$('followMobile').onclick=()=>setFollow(!prefs.autoScroll||reading);
  for(const event of ['wheel','touchmove']){
    window.addEventListener(event,e=>{
      // A wheel over the fixed player scrolls the document too. Scrubbing
      // the time slider and scrolling inside a dialog are independent.
      if(mode==='practice'&&!e.ctrlKey&&!e.target.closest?.('dialog')&&
         !(event==='touchmove'&&e.target.closest?.('#seek')))holdScroll();
    },{passive:true,capture:true});
  }
  window.addEventListener('keydown',e=>{
    if(!e.target.closest?.('input,select,textarea,dialog,#player')&&
       ['PageDown','PageUp','End','ArrowUp','ArrowDown'].includes(e.key))holdScroll();
  },true);
  window.addEventListener('pointerdown',e=>{
    if(e.target!==$('seek')&&(e.clientX>=document.documentElement.clientWidth-2||e.target.closest?.('#shelf,.browse-row #openShelf')))holdScroll();
  },true);
  $('shelf').addEventListener('focusin',holdScroll);
  $('songs').addEventListener('wheel',holdScroll,{passive:true});
  $('openShelf').onclick=()=>toggleShelf(true);
  $('closeShelf').onclick=$('shade').onclick=()=>toggleShelf(false);
  const normal=W.search.normal;
  const genreNames=[...new Set(W.library.map(s=>s.category))];
  genreNames.forEach(name=>$('genre').add(new Option(name,name)));
  let page=0,collection=null,featuredLang='';
  const curated=id=>W.collections.find(x=>x.id===id);
  const featuredSet=new Set(W.featured);
  const batch=40;
  const durationCache=new Map();
  function songDuration(s){
    const key=[s.src,s.root,s.meter,s.bpm,s.pickup?1:0,s.repeat?.join(',')||''].join('\0');
    const hit=durationCache.get(s.id);
    if(hit&&hit[0]===key)return hit[1];
    let total=0;
    try{
      const rec=W.timing.record(s);
      if(rec&&!s.repeat&&s.bpm===W.timing.base(s)){
        total=rec[2].at(-1)[1];
      }else{
        const ns=W.parse(s.src,s.root,s.meter);
        const offsets=s.pickup?1:0;
        const restart=s.repeat?ns.findIndex(n=>n.measure-offsets===s.repeat[0]):-1;
        const seq=[];
        let end=0,second=false;
        for(let i=0;i<ns.length;i++){
          const n=ns[i];
          seq.push({i,n,beat:end});
          end+=n.len;
          if(restart>=0&&n.measure-offsets===s.repeat[1]&&n.bar&&!second){
            second=true;i=restart-1;
          }else if(second&&s.repeat&&n.measure-offsets===s.repeat[1]-1&&n.bar){
            while(ns[i+1]&&ns[i+1].measure-offsets===s.repeat[1])i++;
          }
        }
        total=W.timing.make(seq,end,{song:s,bpm:s.bpm}).total;
      }
    }catch{}
    durationCache.set(s.id,[key,total]);
    return total;
  }
  function orderScore(s){return W.profile(s).rank;}
  function shelf(){
    const term=$('query').value,q=normal(term);
    const featured=filter==='featured'&&!term.trim();
    const scope=filter==='featured'&&!featured?'all':filter;
    const all=featured?W.featured:songs();
    const lang=featured?featuredLang:$('language').value,genre=featured?'':$('genre').value;
    const level=featured?'':$('level').value,sort=featured?'top':$('sort').value;
    const {match,rank}=W.songSearch.compile(term);
    let visible=all.filter(s=>(!collection||collection.ranks.has(s.id))&&(featured||scope==='all'||(scope==='fav'&&fav(s.id))||(scope==='mine'&&s.user)||(scope==='recent'&&db.sessions[s.id]?.when))
      && (!genre||genre===s.category)&&(!lang||lang===s.lang)
      && (!level||(level==='无按键'?W.profile(s).presses===0:W.profile(s).level===level))
      && match(s));
    if(filter==='recent')visible.sort((a,b)=>db.sessions[b.id].when-db.sessions[a.id].when);
    else if(sort==='name')visible.sort((a,b)=>a.name.localeCompare(b.name,'zh-CN'));
    else if(sort==='easy')visible.sort((a,b)=>orderScore(a)-orderScore(b));
    else if(collection)visible.sort((a,b)=>collection.ranks.get(a.id)-collection.ranks.get(b.id));
    if(q && sort==='top'&&filter!=='recent'){
      const prioritize=scope==='all'&&!collection;
      visible.sort((a,b)=>rank(b)-rank(a)||(prioritize?Number(featuredSet.has(b))-Number(featuredSet.has(a))||Number(!b.user)-Number(!a.user):0));
    }
    const count=visible.length;
    $('total').textContent=count;
    page=clamp(page,0,Math.max(0,Math.ceil(count/batch)-1));
    visible=visible.slice(page*batch,(page+1)*batch);
    const list=$('songs');
    $('filters').querySelectorAll('button').forEach(b=>{
      const selected=b.dataset.filter===scope;
      b.classList.toggle('active',selected);b.setAttribute('aria-pressed',String(selected));
    });
    $('query').placeholder=scope==='all'&&!collection||featured?'搜全库 · 歌名、歌手或拼音':'在当前列表中搜索';
    $('featuredLang').hidden=!featured;$('fullFilters').hidden=featured;
    for(const b of $('featuredLang').children)b.setAttribute('aria-pressed',String(b.dataset.lang===featuredLang));
    $('collectionBar').hidden=!collection;
    if(collection){
      $('collectionBar').innerHTML='<button class="link" id="swapCollection">'+icon('music')+esc(collection.title)+'</button><button class="icon" id="quitCollection" title="退出歌单">'+icon('x')+'</button>';
      $('quitCollection').onclick=()=>applyFilter('all');
      $('swapCollection').onclick=collection.id.startsWith('artist-')?singers:discover;
    }
    list.innerHTML=visible.map(s=>{
      const on=s.id===current?.id;
      const selected=on?' active':'';
      const credit=[s.author,s.versionLabel||s.vocalist].filter(Boolean).join(' · ');
      const profile=W.profile(s),exercise=s.category==='练习';
      const duration=exercise?'':W.toClock(Math.round(songDuration(s)));
      const caption=duration?' · 1× 主谱 '+duration:'';
      const level=s.pop||s.id.startsWith('jay-')?profile.level:s.category;
      const tag=exercise?'<small class="song-tag">练习</small>':
        '<small class="song-tag duration">'+duration+'<span>'+esc(level)+'</span></small>';
      const markIcon=on?icon('wave'):fav(s.id)?icon('heart',true):'';
      const row='<button class="song'+selected+'" data-song="'+esc(s.id)+'" aria-current="'+on+'" title="'+esc(s.name+' · '+credit+caption+' · '+profile.level+' · 按键 '+profile.presses+' 次')+'">'
        +'<span class="jacket">'+W.artwork(s.art)+'</span>'
        +'<span class="song-info"><b>'+esc(s.name)+'</b><small>'+esc(credit)+'</small></span>'
        +'<span class="song-side">'+markIcon+tag+'</span></button>';
      if(!s.user)return row;
      return '<div class="song-row'+selected+'">'+row+'<button type="button" class="icon song-delete" data-delete="'+esc(s.id)+'" aria-label="'+esc('删除《'+s.name+'》')+'" title="'+esc('删除《'+s.name+'》 · '+credit)+'">'+icon('trash')+'</button></div>';
    }).join('');
    const globalSearch=!!q&&scope==='all'&&!collection&&!genre&&!lang&&!level;
    if(!count){
      const limited=!!(collection||scope!=='all'||level||genre||lang);
      const heading=q?(limited?'此范围内没有匹配曲目':'曲库与「我的」暂未收录'):filter==='fav'?'还没有收藏':filter==='mine'?'还没有自建曲谱':'没有符合条件的曲谱';
      list.innerHTML='<div class="empty">'+icon('music')+'<b>'+heading+'</b>'+
        (q?'<button class="outline" id="lookOnline">去扩展搜索查找</button>':'<p>'+(filter==='fav'?'点曲名边的爱心即可收藏。':'可以导入现成曲谱、图片或音频。')+'</p>')+
        (limited?'<button class="link" id="allAgain">清除筛选</button>':'')+
        '<button class="link" id="emptyImport">导入转谱</button></div>';
      if(limited)$('allAgain').onclick=()=>applyFilter('all',$('query').value);
      const more=$('lookOnline');
      if(more)more.onclick=()=>$('online').click();
    }
    if(count>batch)list.insertAdjacentHTML('beforeend','<div class="pager"><button data-page="-1" '+(!page?'disabled':'')+'>上一页</button><small>'+(page+1)+' / '+Math.ceil(count/batch)+'</small><button data-page="1" '+((page+1)*batch>=count?'disabled':'')+'>下一页</button></div>');
    if($('emptyImport'))$('emptyImport').onclick=()=>{if(W.studio.open(null,'image',$('query').value))toggleShelf(false);};
    if(count&&globalSearch){
      list.insertAdjacentHTML('beforeend','<button type="button" class="finder-more" id="finderMore"><span>没找到想练的版本？扩展搜索</span>'+icon('right')+'</button>');
      $('finderMore').onclick=()=>{holdScroll();toggleShelf(false);W.studio.online($('query').value);};
    }
  }
  function applyFilter(value,term='',group=null){
    page=0;collection=group;filter=value;
    if(value==='featured')featuredLang='';
    $('level').value='';$('genre').value='';$('language').value='';$('sort').value='top';$('query').value=term;
    shelf();$('songs').scrollTop=0;
  }
  function discover(){
    openPanel('精选歌单','<p>挑一个歌单，在曲谱库里逐首练习。也可以再按难度筛选。</p><div id="picks">'+
      W.collections.map(c=>'<button data-collection="'+c.id+'"><span class="jacket">'+W.artwork(c.art)+'</span><span class="pick-title"><b>'+esc(c.title)+'</b><small>'+esc(c.list.slice(0,3).map(s=>s.name).join(' · '))+'</small></span><small>'+c.list.length+' 首</small></button>').join('')+
      '</div>','wide');
    body.querySelectorAll('[data-collection]').forEach(b=>b.onclick=()=>{
      const group=curated(b.dataset.collection);panel.close();applyFilter('all','',group);
    });
  }
  $('discover').onclick=discover;
  function singers(){
    holdScroll();
    openPanel('按歌手找歌',
      '<div class="inline artist-query"><input id="who" type="search" maxlength="72" placeholder="歌手、作曲者、拼音或别名" aria-label="搜索歌手"><select id="artistLang" aria-label="筛选歌手"><option value="">全部</option><option>华语</option><option>英语</option><option>日语</option><option>其他</option></select></div>'+
      '<div id="hotArtists" class="presets">'+['周杰伦','陈奕迅','Taylor Swift','The Beatles','米津玄师','久石让'].map(x=>'<button data-who="'+x+'">'+x+'</button>').join('')+'</div>'+
      '<div class="between"><small id="whoCount"></small><small>点名字查看曲谱</small></div><div id="whoList"></div><div id="artistPage" class="pager"></div>','wide');
    const input=$('who'),dest=$('whoList'),limit=12;
    let p=0,rows=[];
    function show(){
      const q=normal(input.value),lang=$('artistLang').value;
      const rank=W.songSearch.artistQuery(input.value);
      rows=W.artists.filter(a=>(!lang||lang===a.lang)&&rank(a));
      if(q)rows.sort((a,b)=>rank(b)-rank(a));
      if(q)rows.sort((a,b)=>Number(normal(b.title)===q)-Number(normal(a.title)===q));
      $('whoCount').textContent=rows.length+' 位歌手或作曲者';
      for(const b of $('hotArtists').children)b.hidden=!!lang&&!W.artists.some(a=>a.title===b.dataset.who&&a.lang===lang);
      $('hotArtists').hidden=!!q||![...$('hotArtists').children].some(b=>!b.hidden);
      dest.innerHTML=rows.slice(p*limit,p*limit+limit).map((a,i)=>'<button data-artist="'+(p*limit+i)+'">'+
        '<span class="artist-letter">'+esc([...a.title][0])+'</span><span class="song-info"><b>'+esc(a.title)+'</b><small>'+esc(a.list.slice(0,2).map(s=>s.name).join(' · '))+'</small></span><small>'+a.list.length+' 首</small></button>').join('')||
        '<p class="hint">暂未找到，试试歌手的姓氏、原文或拼音。</p>';
      $('artistPage').innerHTML=rows.length>limit?'<button data-step="-1" '+(!p?'disabled':'')+'>上一页</button><small>'+(p+1)+' / '+Math.ceil(rows.length/limit)+'</small><button data-step="1" '+((p+1)*limit>=rows.length?'disabled':'')+'>下一页</button>':'';
    }
    const choose=artist=>{
      if(!artist)return;
      panel.close();applyFilter('all','',artist);
    };
    input.oninput=$('artistLang').onchange=()=>{p=0;show();};
    input.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)choose(rows[0]);};
    $('hotArtists').onclick=e=>{
      if(e.target.dataset.who)choose(W.artists.find(a=>a.title===e.target.dataset.who));
    };
    dest.onclick=e=>{const b=e.target.closest('[data-artist]');if(b)choose(rows[+b.dataset.artist]);};
    $('artistPage').onclick=e=>{if(e.target.dataset.step){p+=Number(e.target.dataset.step);show();body.scrollTop=0;}};
    show();if(innerWidth>700)input.focus();
  }
  $('singers').onclick=singers;
  $('filters').onclick=e=>{if(e.target.dataset.filter)applyFilter(e.target.dataset.filter);};
  function refreshShelf(){page=0;shelf();$('songs').scrollTop=0;}
  $('featuredLang').onclick=e=>{
    const b=e.target.closest('[data-lang]');if(!b)return;
    featuredLang=b.dataset.lang;refreshShelf();
  };
  $('language').onchange=$('level').onchange=$('genre').onchange=$('sort').onchange=refreshShelf;
  $('query').oninput=()=>{
    if(filter==='featured'&&!$('query').value.trim()){
      $('level').value='';$('genre').value='';$('language').value='';$('sort').value='top';
    }
    refreshShelf();
  };
  $('query').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){
    const opt=$('songs').querySelector('.song');
    if(opt)opt.click();else $('online').click();
  }};
  $('songs').onclick=e=>{
    const del=e.target.closest('[data-delete]');
    if(del){confirmRemove(del.dataset.delete);return;}
    const step=e.target.closest('[data-page]');
    if(step){page+=+step.dataset.page;shelf();$('songs').scrollTop=0;return;}
    const b=e.target.closest('[data-song]');
    if(!b)return;
    const playing=player.playing;
    toggleShelf(false);
    if(b.dataset.song===current.id&&playing){
      if(prefs.autoScroll){reading=false;syncFollow();follow(idx,true);}
      return;
    }
    const target=b.dataset.song,saved=db.sessions[target];
    const returning=prefs.autoScroll&&(saved?.pos>0||saved?.a>0);
    selectSong(target,!returning);
    if(playing){
      player.play();deck();
    }
  };
  function favorite(){
    const active=fav(current.id);
    $('fav').innerHTML=icon('heart',active);
    $('fav').classList.toggle('active',active);$('fav').title=active?'取消收藏':'收藏曲谱';
    $('fav').setAttribute('aria-pressed',active);
  }
  $('fav').onclick=()=>{
    if(current?.temp){keepTrial(true);return;}
    if(fav(current.id))db.fav=db.fav.filter(k=>k!==current.id);
    else db.fav.push(current.id);
    favorite();shelf();persist();
    toast(fav(current.id)?'已加入收藏':'已移出收藏');
  };
  function remember() {
    if(!session||current?.temp)return;
    session.index=idx;
    session.pos=player.beat;
    session.region=session.a==null?null:beatRange(session.a,session.b);
    if(activeTime>=1){
      day=dateKey();
      const rec=db.history[day]??={seconds:0,songs:[]};
      const n=Math.floor(activeTime);rec.seconds+=n;activeTime-=n;
      if(!rec.songs.includes(current.id))rec.songs.push(current.id);
    }
    persist();
  }
  const instrument=()=>current?.instrument||prefs;
  function opts() {
    return {mode:session.displayMode??prefs.mode,gentle:current.id==='sky'||current.reference==='sky',pref:instrument().pref,highD:instrument().highD,root:current.root+session.shift,meter:current.meter,zoom:prefs.zoom,
      a:session.a,b:session.b,pickup:current.pickup,repeat:session.repeat?current.repeat:null,chords:!session.shift?current.chords:null,showChords:prefs.showChords};
  }
  function plan(keep=true) {
    cancelScrub();
    const beat=player.beat;
    const o=opts();
    player.set(notes,{...o,song:current,shift:session.shift,loop:loop||o.a!=null,onLap,metro:prefs.metro,bpm:session.bpm,countIn:prefs.countIn,sound:prefs.sound,lead:prefs.lead,backing:prefs.backing,expressive:prefs.expressive});
    if(keep)player.pos=clamp(beat,0,player.plan.end-.0001);
    $('seek').max=player.plan.clock.total;
  }
  // Earlier releases allowed two other timing maps. On first open, carry the
  // cursor and any A–B region to the matching written bar of the practice score.
  function migratePosition(old){
    if(current.id!=='sky'||old.take==='gentle')return;
    const prior=old.take==='photo'||old.original?current.original:old.take==='even'||old.a!=null?current.even:null;
    if(!prior)return;
    const original=W.parse(prior,current.root,current.meter);
    const matching=(n,local)=>{
      const row=notes.filter(s=>s.measure===n.measure);
      return row.find(s=>s.local+s.len>local+.00001)||row.at(-1);
    };
    const a=original[old.a],b=original[old.b];
    const absolute=(a?.beat||0)+session.pos;
    const oldNote=original.find(n=>n.beat+n.len>absolute+.00001)||original.at(-1);
    const within=oldNote.local+absolute-oldNote.beat;
    const here=matching(oldNote,within);
    if(a&&b){
      session.a=notes.indexOf(matching(a,a.local));
      session.b=Math.max(session.a,notes.indexOf(matching(b,b.local+b.len-.0005)));
    }
    session.pos=Math.max(0,here.beat+clamp(within-here.local,0,here.len-.0001)-(notes[session.a]?.beat||0));
  }
  function updateHeading(){
    const root=current.root+session.shift;
    const pace=W.timing.info(current),base=W.timing.base(current),manual=session.bpm!==base;
    const adjustment=session.bpm===current.bpm?'保存速度':session.bpm<base?'慢练':'手动加速';
    const uncertain=pace.type==='estimate'||pace.type==='related';
    const label=manual?adjustment+(uncertain?' · '+pace.name:''):pace.name;
    $('title').textContent=current.name;
    const presses=pressCount(notes);
    const stage=W.profile(current);
    const level=session.shift?'已移调':stage.level;
    $('subtitle').textContent=current.author+'  /  '+(current.edition||(current.user?'自建曲谱':'口琴练习谱'))+' · '+level;
    $('landscape').innerHTML=W.artwork(current.art,true);
    $('meta').innerHTML='<span title="简谱 1 的实际音高为 '+pitchName(root)+'">1 = '+keys[pc(root)]+'</span><span>'+(notes[0].meter||current.meter)+'</span><span title="'+esc(pace.note)+'">'+icon('note')+session.bpm+' · '+label+'</span><span>'+(notes.at(-1).measure-(current.pickup?1:0))+' 小节</span><span title="每个独立起音统计一次">'+(presses?presses+' 个按键音':'无按键')+'</span>';
    $('shift').textContent=(session.shift>0?'+':'')+session.shift;
    $('bpm').innerHTML=(+session.bpm.toFixed(2))+' <small>BPM</small>';
    $('tempo').title='调整速度 · '+(manual?label+'，':'')+pace.name+' '+base+' BPM';
    $('mode').value=session.displayMode??prefs.mode;
    $('zoom').textContent=prefs.zoom+'%';
    $('source').textContent=(current.source||'听风 · 单旋律练习版')+'　'+pace.note+'　1 = '+pitchName(root)+'，速度按四分音符计。';
    const out=notes.filter(n=>n.m!==null&&!n.f);
    setStatus(out.length?'有 '+out.length+' 个音超出当前音域，点「移调」适配到这把口琴。':memOnly?'浏览器无法保存进度，请导出备份。':'');
    favorite();
  }
  function render(){
    if(!current||mode!=='practice')return;
    rows.stop(true);
    updateHeading();
    showTrial();showEasyKey();
    groups=W.score.render($('score'),notes,opts());
    showLoop();
    mark(idx,true);deck();
  }
  function prepare(){
    rawNotes=W.parse(current.src,current.root,current.meter);
    notes=W.arrange(rawNotes,session.shift,instrument().highD,instrument().pref);
    if(session.a!=null&&!(session.a>=0&&session.a<=session.b&&session.b<notes.length))session.a=session.b=null;
  }
  function selectSong(id,top=true){
    resetRamp();
    if(player.playing)player.pause();
    reading=false;syncFollow();
    if(current)remember();
    current=songBy(id)||W.library[0];id=current.id;
    document.title=current.name+' · 听风口琴';
    const old=db.sessions[id]||{};
    current=W.calibration.adjust(current,old.calibration);
    const take=id==='sky'?'gentle':null;
    // Always re-read the source clock. Only a deliberate slower practice setting
    // persists. In particular a stale default or earlier speed-up cannot make
    // the next visit play faster than the recording.
    const bpm=W.timing.resume(current,old);
    session=db.sessions[id]={bpm,tempoSet:bpm!==current.bpm,calibration:current.calibration,take,a:old.a??null,b:old.b??null,shift:old.shift||0,
      repeat:old.repeat!==false,index:old.index||0,pos:old.pos||0,when:Date.now(),voiceVersion:1,meterVersion:1};
    db.last=id;loop=false;choosing=null;
    if(old.clips)session.clips=cleanClips(old.clips);
    prepare();migratePosition(old);
    const range=resolveRange(old.region);
    if(range)[session.a,session.b]=range;
    session.region=session.a==null?null:beatRange(session.a,session.b);
    plan(false);
    player.pos=clamp(session.pos,0,player.plan.end-.0001);
    idx=player.current;
    shelf();render();persist();
    if(top)window.scrollTo({top:0,behavior:'instant'});
    if(!top&&prefs.autoScroll)requestAnimationFrame(()=>{if(canFollow()&&(idx>0||player.playing))follow(idx);});
  }
  function canFollow(){
    return mode==='practice'&&!scrub&&prefs.autoScroll&&!reading&&!panel.open&&!$('importer').open&&$('shade').hidden;
  }
  function follow(i,force=false){
    if(player.playing){
      if(canFollow())rows.center(groups[i]);
    }else rows.center(groups[i],{animate:false,highlight:false,onlyHidden:!force});
  }
  function beats(value){
    for(const [v,s] of [[1/3,'1/3'],[2/3,'2/3'],[4/3,'4/3'],[1/6,'1/6']])if(Math.abs(value-v)<.0001)return s;
    return String(+value.toFixed(3));
  }
  function gesture(s){
    if(!s?.n.f||s.continued||!prefs.expressive||!W.instruments.isHarp(prefs.sound))return '';
    const ph=s.phrase,accent=s.emphasis;
    if(accent?.name==='弱起')return '弱起';
    if(ph?.lightTongue)return '轻吐';
    if(ph?.turnBreath)return '换向';
    if(ph?.finish&&s.dur>=.5)return '收音';
    if(ph?.vibrato>=.55)return '轻颤';
    if(accent?.name==='切分')return '切分';
    if(accent?.db>=2)return '重音';
    if(accent?.db<=-1.6)return '轻奏';
    return ph?.peak?'强调':ph?.role||'';
  }
  function showGesture(s){
    const hint=gesture(s),el=$('feel');
    el.textContent=hint;el.hidden=!hint;
    $('currentNote').title=(s?.emphasis?(s.emphasis.name+(s.phrase?' · '+s.phrase.role:'')+'，'):'')+'点此查看技巧、指法和短句示范';
  }
  function auditionNote(full=false){
    const seq=player.plan.sequence;
    let j=player.index;
    while(j>0&&seq[j].continued)j--;
    const s=seq[j];
    const style=prefs.expressive?W.instruments.expression(seq,j,player.opts.gentle):null;
    const length=clamp(s.seconds,full?.2:.15,full?6:1.4);
    audio.testTone(s.n.m,prefs.sound,length,style);
  }
  function mark(i,force=false){
    if(!notes[i]||(!force&&i===idx))return;
    groups[idx]?.classList.remove('selected');idx=i;
    groups[idx]?.classList.add('selected');
    const n=notes[i],f=n.f;
    const bar=n.measure-(current.pickup?1:0);
    $('goto').textContent=bar?bar+' / '+(notes.at(-1).measure-(current.pickup?1:0)):'弱起';
    const played=player.plan.sequence[player.index],tied=played?.i===i&&!played.continued&&played.dur-n.len>.0001;
    $('cue').textContent=f?(played?.continued?'保持':f.d?'吸气':'吹气')+(f.p?'按键':''):n.m===null?'休止':'音域外';
    showGesture(played);
    $('pitch').textContent=(n.m!==null?pitchName(n.m)+' · ':'')+(tied?'共'+beats(played.dur):beats(n.len))+' 拍';
    $('liveMark').className=(f?.d?'circle ':'')+(f?.p?'press':'');
    $('liveMark').textContent=f?f.h:n.m===null?'–':'×';
    for(const [k,b] of [...$('holes').children].entries()){
      b.classList.toggle('lit',f?.h===k+1);
      b.classList.toggle('slide',f?.h===k+1&&f?.p);
    }
  }
  $('holes').innerHTML=Array.from({length:12},(_,i)=>'<span>'+(i+1)+'</span>').join('');
  const seek=$('seek'),hint=$('seekHint');
  function clock(beat){
    if(scrub&&scrub.plan===player.plan)return;
    if(scrub)cancelScrub();
    showTime(player.plan.clock.at(beat),beat);
  }
  function showTime(t,beat){
    const total=player.plan.clock.total;
    if(+seek.max!==total)seek.max=total;
    seek.value=t;
    const seconds=Math.round(total);
    const elapsed=W.toClock(t>=total-.0001?seconds:t),duration=W.toClock(seconds);
    const str=elapsed+' / '+duration;
    if($('time').textContent!==str){
      $('time').textContent=str;
      $('mobileTime').textContent=elapsed+'/'+duration;
    }
    const percent=(t/total*100)+'%',bar=barLabel(player.eventAt(beat).n);
    $('played').style.width=percent;
    const label=str+'，'+bar;
    if(seek.getAttribute('aria-valuetext')!==label)seek.setAttribute('aria-valuetext',label);
    if(scrub){
      hint.textContent=elapsed+' · '+bar;
      hint.style.left='clamp(84px,'+percent+',100% - 84px)';
    }
  }
  function deck(){
    $('play').innerHTML=icon(player.playing?'pause':'play');
    $('play').setAttribute('aria-label',player.playing?'暂停':'播放');
    $('loop').classList.toggle('active',loop||session.a!=null);
    $('metro').classList.toggle('active',prefs.metro);
    $('ab').classList.toggle('active',session.a!=null||!!choosing);
    $('loop').title=session.a!=null?'关闭分段循环':loop?'关闭单曲循环':'开启单曲循环';
    const muted=!prefs.volume||(!prefs.lead&&!prefs.backing);
    const label=muted?'静音':!prefs.backing?'伴奏关':!prefs.lead?'纯伴奏':'伴奏 '+prefs.backing+'%';
    $('volume').classList.toggle('active',!muted&&prefs.backing>0);
    $('volume').classList.toggle('muted',muted||!prefs.backing);
    $('mixLabel').textContent=label;
    $('volume').title=label+' · '+bandLabel()+' · 调节音量';
    $('volume').setAttribute('aria-label','伴奏与音量，当前'+label);
    if(!player.playing)updateLevels();
    if(!player.remainingPre)showGesture(player.plan.sequence[player.index]);
    if($('mixPlay'))$('mixPlay').innerHTML=icon(player.playing?'pause':'play')+(player.playing?'暂停':'播放');
    clock(player.beat);
  }
  function updateLevels(){
    if(!panel.open||!$('leadMeter'))return;
    for(const [i,id]of ['leadMeter','bandMeter'].entries()){
      const amount=player.playing?player.meters?.[i]?.()*prefs.volume/100:0;
      const strength=clamp((20*Math.log10(amount||1e-6)+58)/50,0,1);
      $(id).style.transform='scaleX('+strength.toFixed(3)+')';
    }
  }
  function actionTick(i,beat,count){
    if(player.playing&&$('play').getAttribute('aria-label')!=='暂停')deck();
    mark(i);
    // Playing, resuming and looping can start on the already selected note.
    // The follower skips all layout work while we stay in the same row.
    if(player.playing)follow(i);
    if(count){
      $('feel').hidden=true;
      $('cue').textContent=(player.inIntro?'前奏 ':'预备 ')+count;
      const from=player.index;
      const f=player.plan.sequence.find((s,j)=>j>=from&&s.n.f)?.n.f;
      if(f)$('pitch').textContent='准备 '+f.h+' 孔'+(f.d?'吸':'吹')+(f.p?'按键':'');
    }
    if(countLast && !count)mark(i,true);
    if(!count&&notes[i]?.m===null){
      const r=player.plan.breaks.find(s=>beat>=s.start-.00001&&beat<s.end-.00001);
      if(r){
        $('cue').textContent=prefs.backing&&prefs.volume?r.kind:'口琴休止';
        $('pitch').textContent='还剩 '+player.pulsesLeft(beat,r.end)+' 拍';
      }
    }
    countLast=count;clock(beat);updateLevels();
  }
  player=new audio.Player(actionTick,end=>{
    rows.stop();
    mark(end?player.current:idx,true);deck();remember();
  });
  function togglePlay(){
    if(player.playing)player.pause();
    else {
      if(choosing){toast('请先在谱上点选循环的起点和终点。');return;}
      player.play();
    }
    deck();
  }
  function jump(i,preview=false,followIt=false) {
    if(session.a!=null&&(i<session.a||i>session.b))clearAB(false);
    player.go(i,false);
    if(preview)auditionNote();
    if(followIt)follow(i);
    deck();remember();
  }
  function step(n) {
    const j=clamp(player.index+n,0,player.plan.sequence.length-1);
    const v=player.plan.sequence[j];
    const was=player.playing;
    player.goIndex(j,was);
    if(!was)auditionNote();
    follow(v.i);remember();deck();
  }
  $('prev').onclick=()=>step(-1);$('next').onclick=()=>step(1);
  $('mobileBack').onclick=$('back').onclick=()=>{cancelScrub();player.seek(0,false);follow(player.current);remember();deck();};
  $('play').onclick=togglePlay;
  // Let the original audio run while scrubbing. Only releasing the pointer
  // replaces the playing voice, even if the drag crosses hundreds of notes.
  function seekSeconds(seconds){
    player.seek(player.plan.clock.beat(clamp(seconds,0,player.plan.clock.total)));
    follow(player.current);deck();remember();
  }
  function previewScrub(e){
    if(!scrub||e.pointerId!==scrub.id)return;
    if(player.plan!==scrub.plan)return cancelScrub();
    const {left,width}=seek.getBoundingClientRect(),clock=scrub.plan.clock;
    scrub.seconds=clock.total*clamp((e.clientX-left)/width,0,1);
    showTime(scrub.seconds,clock.beat(scrub.seconds));
  }
  function cancelScrub(){
    if(!scrub)return;
    const id=scrub.id;
    scrub=null;hint.hidden=true;
    $('seekWrap').classList.remove('dragging');
    if(seek.hasPointerCapture(id))seek.releasePointerCapture(id);
    clock(player.beat);
  }
  seek.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0||scrub)return;
    rows.stop();
    e.preventDefault();
    seek.setPointerCapture(e.pointerId);
    scrub={id:e.pointerId,plan:player.plan};
    hint.hidden=false;$('seekWrap').classList.add('dragging');
    previewScrub(e);
  };
  seek.onpointermove=previewScrub;
  seek.onpointerup=e=>{
    if(!scrub||e.pointerId!==scrub.id)return;
    previewScrub(e);
    if(!scrub)return;
    const t=scrub.seconds;
    cancelScrub();seekSeconds(t);
  };
  seek.onpointercancel=seek.onlostpointercapture=e=>{if(scrub?.id===e.pointerId)cancelScrub();};
  window.addEventListener('blur',cancelScrub);
  seek.oninput=()=>{if(!scrub)seekSeconds(+seek.value);};
  seek.onkeydown=e=>{
    if(e.altKey||e.metaKey||e.ctrlKey||scrub)return;
    const delta={ArrowRight:5,ArrowUp:5,ArrowLeft:-5,ArrowDown:-5}[e.key];
    if(delta){e.preventDefault();seekSeconds(+seek.value+delta);}
    if(e.code==='Space'){e.preventDefault();if(!e.repeat)togglePlay();}
  };
  $('metro').onclick=()=>{player.opts.metro=prefs.metro=!prefs.metro;persist();deck();toast(prefs.metro?'节拍器已打开':'节拍器已关闭');};
  $('loop').onclick=()=>{
    if(session.a!=null)return clearAB(true);
    player.opts.loop=loop=!loop;deck();toast(loop?'单曲循环已开启':'单曲循环已关闭');
  };
  $('score').onclick=e=>{
    const v=e.target.closest('[data-i]');if(!v)return;
    const i=+v.dataset.i;
    if(choosing){
      if(choosing.a===undefined){choosing.a=i;jump(i);showLoop();}
      else setAB(choosing.a,i);
    }else jump(i,true);
  };
  $('currentNote').onclick=()=>{
    player.pause();
    const n=notes[idx],data=W.lesson.phrase(player.plan.sequence,player.index,session.bpm);
    const groupLength=data.notes[data.selected].len;
    const length=groupLength>n.len+.0001?'连音共 '+beats(groupLength)+' 拍（本格 '+beats(n.len)+' 拍）':beats(n.len)+' 拍';
    const labels=(n.opts||[]).map(f=>'<span class="choice">'+f.h+' 孔'+(f.d?'吸气':'吹气')+(f.p?' · 按键':' · 松键')+'</span>').join('');
    openPanel('当前音 · '+barLabel(n),
      '<div class="now-note"><b>'+pitchName(n.m)+'</b><span>'+(n.m===null?'休止符':fingering(n.f))+'　'+length+'</span></div>'+
      '<p>'+(n.m===null?'这段时间不吹奏，准备下一个音。':!n.f?'音高不在当前口琴音域内，试试移调。':(n.hold?'连音期间保持上一个音的气流。':'')+(n.f.p?'按住变音键，':'松开变音键，')+'对准第 '+n.f.h+' 孔，'+(n.f.d?'轻轻向内吸气。':'平稳地向外吹气。'))+'</p>'+
      W.lesson.markup(data)+
      (labels&&n.opts.length>1?'<h3>这个音的所有指法</h3><div class="inline options note-choices">'+labels+'</div>':'')+
      '<div class="actions"><button id="locate">回到谱面</button>'+(W.lesson.hardspot(player.plan.sequence)?'<button id="practiceHardspot">一键练本曲难点</button>':'')+(n.m!=null?'<button class="primary" id="oneSound">'+icon('play')+'单音试听</button>':'')+'</div>');
    $('locate').onclick=()=>{panel.close();follow(idx);};
    const stop=W.lesson.bind(data,session.bpm,setAB,player.opts.gentle);
    if($('practiceHardspot'))$('practiceHardspot').onclick=()=>{
      stop();panel.close();
      const spot=W.lesson.hardspot(player.plan.sequence);
      if(!spot)return;
      setAB(spot.a,spot.b);
      const base=W.timing.base(current);
      if(session.bpm>base*.85)rampSpeed(Math.max(40,Math.round(base*.75)),true);
      toast('已框选本曲难点（'+spot.reason+'），已进入循环练习');
    };
    if($('oneSound'))$('oneSound').onclick=()=>{stop();auditionNote(true);};
  };
  $('goto').onclick=()=>{
    player.pause();
    const bars=notes.map((n,i)=>({n,i})).filter(({i})=>!i||notes[i-1].bar);
    const start=notes[idx].measure;
    const counts=Array(bars.length+1).fill(0);
    for(const n of notes)if(n.f?.p&&!n.hold)counts[n.measure]++;
    const next=notes.findIndex((n,i)=>i>idx&&n.f?.p&&!n.hold);
    const first=notes.findIndex(n=>n.f?.p&&!n.hold);
    openPanel('跳转小节','<p>当前在'+barLabel(notes[idx])+'。带橙点的小节用到变音键。</p><div class="jump-grid">'+bars.map(({n,i})=>'<button class="'+(n.measure===start?'chosen ':'')+(counts[n.measure]?'keyed':'')+'" data-note="'+i+'">'+(n.measure-(current.pickup?1:0)||'弱起')+'</button>').join('')+'</div><div class="actions"><button id="goCurrent">当前音</button>'+(first>=0?'<button class="primary" id="goSharp">下一个按键音</button>':'')+'</div>');
    body.querySelectorAll('[data-note]').forEach(b=>b.onclick=()=>{panel.close();jump(+b.dataset.note,false,true);});
    $('goCurrent').onclick=()=>{panel.close();follow(idx);};
    if($('goSharp'))$('goSharp').onclick=()=>{panel.close();jump(next<0?first:next,true,true);};
    const grid=body.querySelector('.jump-grid'),target=grid.querySelector('.chosen');
    if(target)grid.scrollTop=target.offsetTop-grid.clientHeight/2;
  };
  function reflowScore(){
    render();persist();
    if(canFollow()&&(player.playing||idx>0))follow(idx);
  }
  $('mode').onchange=()=>{
    if(session.displayMode)session.displayMode=$('mode').value;
    else prefs.mode=$('mode').value;
    reflowScore();
  };
  function zoom(n){prefs.zoom=clamp(n,70,155);reflowScore();}
  $('smaller').onclick=()=>zoom(prefs.zoom-10);
  $('bigger').onclick=()=>zoom(prefs.zoom+10);
  $('zoom').onclick=()=>zoom(100);
  $('focus').onclick=()=>{
    const on=document.body.classList.toggle('focus');
    $('focus').innerHTML=icon(on?'collapse':'expand');$('focus').title=on?'退出专注':'专注练习';
    render();follow(idx);
  };
  function resetRamp(){rampLoop=false;rampLaps=0;}
  function rampSpeed(bpm,starting=false){
    session.bpm=bpm;session.tempoSet=starting||bpm!==current.bpm;
    player.retime(bpm);
    updateHeading();deck();showLoop();
    if(!current.temp)persist();
  }
  function onLap(){
    if(!rampLoop||session.a==null||++rampLaps%2)return;
    const target=W.timing.base(current);
    const next=Math.min(target,Math.max(session.bpm+1,W.timing.speed(session.bpm+target*.05)));
    if(next>=target)resetRamp();
    rampSpeed(next);
    if(next>=target)toast('已渐进达到 1× 原速（'+target+' BPM）！');
  }
  function toggleRamp(){
    if(rampLoop){resetRamp();showLoop();return;}
    const target=W.timing.base(current);
    rampLoop=true;rampLaps=0;
    if(session.bpm>=target){
      rampSpeed(W.timing.speed(target*.7),true);
      toast('已开启渐进提速：从 70% 慢速开始，每 2 遍 +5% 直至原速');
    }else{
      showLoop();toast('已开启渐进提速：从当前速度开始，每 2 遍 +5% 直至原速');
    }
  }
  function showLoop(){
    const el=$('loopBar');el.hidden=!choosing&&session.a==null;
    if(el.hidden){el.replaceChildren();return;}
    let s=choosing?(choosing.a==null?'点击谱面上的起始音 A':'已选 A，再点结束音 B'):'A–B 循环　'+barLabel(notes[session.a])+' 至 '+barLabel(notes[session.b])+' · '+(session.b-session.a+1)+' 个音';
    const speed=rampLoop?'渐进提速 '+Math.round(session.bpm/W.timing.base(current)*100)+'% → 100%':'渐进提速';
    el.innerHTML='<span>'+esc(s)+'</span><div class="loop-actions">'+
      (choosing?'':'<button type="button" class="link step-speed" id="stepSpeed" title="慢速起步，每循环 2 遍自动提速 5% 直至 1× 原速" aria-pressed="'+rampLoop+'">'+speed+'</button>')+
      '<button type="button" class="link" id="clearAB">'+(choosing?'取消选择':'退出循环')+'</button></div>';
    if(!choosing)$('stepSpeed').onclick=toggleRamp;
    $('clearAB').onclick=()=>clearAB(true);
  }
  function barLabel(n){
    const bar=n.measure-(current.pickup?1:0);
    return bar?'第 '+bar+' 小节':'弱起';
  }
  function setAB(a,b){
    resetRamp();
    player.pause();choosing=null;
    session.a=Math.min(a,b);session.b=Math.max(a,b);
    loop=false;plan(false);idx=player.current;render();remember();follow(idx);
  }
  function clearAB(display){
    resetRamp();
    const i=idx,was=player.playing;player.pause();choosing=null;session.a=session.b=null;
    loop=false;plan(false);player.go(i,false);render();remember();
    if(was&&display){player.play(false);deck();}
  }
  // Written beats survive changes to ties, zoom, tempo and transposition.
  function beatRange(a,b){
    return {start:notes[a].beat,end:notes[b].beat+notes[b].len};
  }
  function validRange(r){
    return Number.isFinite(r?.start)&&Number.isFinite(r.end)&&r.start>=0&&r.start<r.end;
  }
  function resolveRange(r){
    if(!validRange(r)||r.end>notes.at(-1).beat+notes.at(-1).len+.00001)return null;
    const a=notes.findIndex(n=>n.beat+n.len>r.start+.00001);
    const b=notes.findLastIndex(n=>n.beat<r.end-.00001);
    return a>=0&&b>=a?[a,b]:null;
  }
  function cleanClips(list){
    const seen=new Set(),out=[];
    for(const r of Array.isArray(list)?list:[]){
      if(!validRange(r)||typeof r.name!=='string')continue;
      const name=r.name.trim().slice(0,32),key=r.start+'-'+r.end;
      if(!name||seen.has(key))continue;
      seen.add(key);out.push({name,start:r.start,end:r.end});
    }
    return out;
  }
  $('ab').onclick=()=>{
    player.pause();
    if(choosing){clearAB(true);return;}

    const bars=notes.filter((n,i)=>i===0||notes[i-1].bar);
    const options=bars.map(n=>'<option value="'+n.measure+'">'+barLabel(n)+'</option>').join('');
    openPanel('分段循环','<p>选择要反复练习的小节，或直接在谱面上点两个音。</p><div class="form-row"><label>从<select id="aSel">'+options+'</select></label><label>到<select id="bSel">'+options+'</select></label></div><div class="actions"><button id="chooseAB">谱上选点</button><button class="primary" id="setAB">循环该段</button></div>');
    $('aSel').value=notes[session.a??idx].measure;
    $('bSel').value=notes[session.b??idx].measure;
    $('setAB').onclick=()=>{
      const a=+$('aSel').value,b=+$('bSel').value;
      panel.close();setAB(notes.findIndex(n=>n.measure===Math.min(a,b)),notes.findLastIndex(n=>n.measure===Math.max(a,b)));
    };
    $('chooseAB').onclick=()=>{panel.close();clearAB(false);choosing={};showLoop();deck();};
  };
  function slider(id,min,max,step,val,label) {
    return '<label class="range"><span>'+label+'</span><input aria-label="'+label+'" type="range" id="'+id+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+val+'"></label>';
  }
  $('tempo').onclick=()=>{
    const original=songBy(current.id)||current;
    const pace=W.timing.info(current),base=W.timing.base(current),timing=W.timing.record(current);
    const saved=base!==current.bpm;
    const rate=W.rhythm.analyze(notes,current.meter,base,timing);
    const review=W.tempoReview.inspect(notes,current.meter,timing,current.pickup);
    const bars=[];
    notes.forEach((n,i)=>{if(!i||notes[i-1].bar)bars[n.measure]=i;});
    const dense=rate.dense.map(m=>bars[m]);
    const denseIndex=dense.find(k=>k>idx)??dense[0];
    const location=denseIndex!=null?barLabel(notes[denseIndex]):'';
    openPanel('跟练速度',
      '<div class="tempo-source"><div><b>'+esc(pace.name)+'</b><span>1× · '+base+' BPM'+(pace.variable?' · 随曲变化':'')+'</span></div><p>'+esc(pace.note)+
      (pace.url?' <a target="_blank" rel="noopener noreferrer" href="'+esc(pace.url)+'">查看速度资料 ↗</a>':'')+'</p>'+
      (saved?'<button id="savedTempo" data-speed="'+current.bpm+'">用保存速度 '+current.bpm+' BPM</button>':'')+'</div>'+
      '<div id="tempoControls"><div class="spinner"><button id="slower" title="减速">'+icon('minus')+'</button><strong id="tNum"></strong><button id="faster" title="加速">'+icon('plus')+'</button></div>'+
      slider('tempoRange',15,240,'any',session.bpm,'练习速度')+
      '<div class="presets tempo-choices">'+[.5,.75,.9,1].map(v=>'<button data-rate="'+v+'">'+(v===1?'恢复 1×':v+'×')+'</button>').join('')+'</div>'+
      '<div id="rateNote" role="status"></div>'+
      (review.length?'<div class="tempo-review">'+review.map(({index,ratio},j)=>{
        const measure=notes[index].measure;
        const rest=notes.slice(index,bars[measure+1]).reduce((sum,n)=>sum+(n.m==null?n.len:0),0);
        return '<div><p><b>'+barLabel(notes[index])+'</b> 均速比前后快约 '+Math.round((ratio-1)*100)+'%。'+
          (rest>=W.meterLength(notes[index].meter||current.meter)/2?'这小节以休止为主，留意下一句的入口。':'可听前后衔接，确认是否需要调整。')+'</p>'+
          '<button data-hear-tempo="'+j+'">试听前后</button><button data-go-tempo="'+index+'">定位小节</button></div>';
      }).join('')+'</div>':'')+
      '<div class="tempo-extra"><p>'+
        (rate.fast?'有 '+dense.length+' 个小节的短音较密。可以放慢练习，再按 1× 跟吹。':'可以先放慢练习，吹顺后再恢复 1×。')+'</p>'+
      '<div class="presets"><button id="slowPractice" data-speed="'+rate.suggested+'">建议慢练 '+rate.suggested+' BPM</button>'+
        (location?'<button id="nextDense">跳到'+location+'</button>':'')+'</div></div></div>'+
      W.calibration.markup(current,original));
    if(location)$('nextDense').onclick=()=>{panel.close();jump(denseIndex,false,true);};
    let demo;
    const stopRecording=W.calibration.bind(original,notes,player,()=>demo?.pause(),value=>{
      player.pause();demo?.pause();
      if(current.temp){
        resetRamp();
        current=W.calibration.adjust({...original,calibration:undefined},value||undefined);
        session.calibration=current.calibration;session.tempoSet=false;
        session.bpm=W.timing.base(current);
        panel.close();prepare();plan(false);render();
        toast(value?'已设为本次试练 1× · '+value.bpm+' BPM':'已还原谱面速度');
        return;
      }
      session.calibration=value||undefined;session.tempoSet=false;
      panel.close();selectSong(current.id,false);
      toast(value?'已设为本曲 1× · '+value.bpm+' BPM，可在调速中还原。':'已还原谱面速度');
    });
    if(review.length){
      let playing;
      demo=new audio.Player(()=>{},()=>{if(playing)playing.textContent='试听前后';});
      panel.addEventListener('close',()=>demo.pause(),{once:true});
      for(const button of body.querySelectorAll('[data-go-tempo]'))button.onclick=()=>{
        demo.pause();panel.close();jump(+button.dataset.goTempo,false,true);
      };
      for(const button of body.querySelectorAll('[data-hear-tempo]'))button.onclick=()=>{
        if(playing===button&&demo.playing){demo.pause();return;}
        player.pause();demo.pause();stopRecording();
        const m=notes[review[+button.dataset.hearTempo].index].measure;
        demo.set(notes,{...player.opts,a:bars[m-1],b:(bars[m+2]??notes.length)-1,
          countIn:0,repeat:null,loop:false,metro:false});
        playing=button;button.textContent='停止试听';demo.play(false);
      };
    }
    const sync=v=>{
      $('tNum').textContent=v+' BPM';
      $('rateNote').textContent=v>base?(v===current.bpm?'保存速度高于原谱基准，可点恢复 1×。':'正在手动加速，换歌后自动恢复 1×。'):
        v<base?'慢练约 '+Math.round(v/base*100)+'%，只为这首歌保留。':
        pace.variable?'按原有的速度变化播放，数字为全段参考速度。':'当前为 1×，不会自动加速。';
      $('rateNote').classList.toggle('faster',v>base);
      if(saved)$('savedTempo').disabled=v===current.bpm;
      for(const b of body.querySelectorAll('[data-rate]')){
        const val=+b.dataset.rate*base;
        b.disabled=val<15;b.setAttribute('aria-pressed',String(!b.disabled&&v===W.timing.speed(val)));
      }
      $('slower').disabled=v<=15;$('faster').disabled=v>=240;
    };
    const set=v=>{
      if(rampLoop&&v>=base)resetRamp();
      session.bpm=W.timing.speed(v);session.tempoSet=session.bpm!==current.bpm;player.retime(session.bpm);
      if(demo?.playing)demo.retime(session.bpm);
      sync(session.bpm);$('tempoRange').value=session.bpm;
      updateHeading();deck();showLoop();persist();
    };
    sync(session.bpm);
    $('tempoRange').oninput=e=>sync(Math.round(+e.target.value));
    $('tempoRange').onchange=e=>set(Math.round(+e.target.value));
    $('tempoRange').onkeydown=e=>{
      if(['ArrowLeft','ArrowRight','ArrowDown','ArrowUp'].includes(e.key)){
        e.preventDefault();set(session.bpm+(['ArrowRight','ArrowUp'].includes(e.key)?1:-1));
      }
    };
    $('slower').onclick=()=>set(session.bpm-1);$('faster').onclick=()=>set(session.bpm+1);
    body.querySelectorAll('[data-rate]').forEach(b=>b.onclick=()=>set(+b.dataset.rate*base));
    body.querySelectorAll('[data-speed]').forEach(b=>b.onclick=()=>set(+b.dataset.speed));
  };
  const pressCount=ns=>ns.filter(n=>!n.hold&&n.m!==null&&n.f?.p).length;
  function shiftStats(shift){
    const {highD,pref}=instrument();
    const ns=W.arrange(rawNotes,shift,highD,pref);
    return {shift,presses:pressCount(ns),outside:ns.filter(n=>n.m!==null&&!n.f).length};
  }
  let pitchOptions;
  function pitchPresets(){
    const {highD}=instrument();
    if(pitchOptions?.raw!==rawNotes||pitchOptions.highD!==highD){
      pitchOptions={raw:rawNotes,highD,original:shiftStats(0),
        octave:shiftStats(W.fit(rawNotes,highD,true)),easy:shiftStats(W.fit(rawNotes,highD,false,true))};
    }
    return pitchOptions;
  }
  function applyShift(shift){
    const resume=player.playing;
    player.pause();session.shift=shift;prepare();plan();render();remember();
    if(resume){player.play(false);deck();}
  }
  function showEasyKey(){
    const button=$('quickEasyKey'),{octave,easy}=pitchPresets();
    const simplify=session.shift!==easy.shift&&easy.presses<pressCount(notes);
    button.hidden=current.category==='练习'||(!session.shift&&!(easy.presses<octave.presses&&simplify));
    if(button.hidden)return;
    button.textContent=simplify?(easy.presses?'少按键':'变零按键'):'还原原调';
    button.setAttribute('aria-pressed',String(!simplify));
    button.onclick=()=>{
      applyShift(simplify?easy.shift:0);
      toast(simplify?'已切至最简指法（1 = '+pitchName(current.root+easy.shift)+'，按键 '+easy.presses+' 次），再点可还原原调':'已还原谱面原调');
    };
  }
  $('transpose').onclick=()=>{
    player.pause();
    const {original,octave,easy}=pitchPresets();
    const preset=(label,p,key='')=>'<button type="button" data-shift="'+p.shift+'">'+label+'（'+key+'按键 '+p.presses+'）</button>';
    openPanel('移调与音域','<p>口琴始终为 C 调。移调会同步更新五线谱、孔位和示范音，简谱的相对唱名不变。</p><div class="spinner"><button id="lower">'+icon('minus')+'</button><strong id="pitchKey"></strong><button id="raise">'+icon('plus')+'</button></div>'+slider('semi',-48,48,1,session.shift,'半音')+
      '<div class="presets pitch-presets">'+preset('原调',original)+preset('整八度适配',octave)+preset('少按键',easy,'1='+keys[pc(current.root+easy.shift)]+' · ')+
      '</div><p class="hint" id="rangeInfo"></p><button class="primary full" id="pitchDone">使用这个调</button>');
    const buttons=body.querySelectorAll('[data-shift]');
    const set=v=>{
      v=clamp(v,-48,48);$('semi').value=v;
      const {presses,outside}=shiftStats(v);
      for(const b of buttons)b.setAttribute('aria-pressed',String(+b.dataset.shift===v));
      $('pitchKey').textContent='1 = '+pitchName(current.root+v)+'  ('+(v>0?'+':'')+v+')';
      $('rangeInfo').textContent='需要按键 '+presses+' 个音，超音域 '+outside+' 个音。';
    };
    set(session.shift);$('semi').oninput=e=>set(+e.target.value);
    $('lower').onclick=()=>set(+$('semi').value-1);$('raise').onclick=()=>set(+$('semi').value+1);
    buttons.forEach(b=>b.onclick=()=>set(+b.dataset.shift));
    $('pitchDone').onclick=()=>{panel.close();applyShift(+$('semi').value);};
  };

  const check=(id,label,val)=>'<label class="check"><input type="checkbox" id="'+id+'" '+(val?'checked':'')+'>'+label+'</label>';
  function settings(title='练习设置'){
    const special=current.repeat?check('takeRepeat','按原谱反复，跳转一、二房',session.repeat):'';
    openPanel(title,
      '<div class="settings-grid"><section><h3>示范音与节拍</h3>'+slider('loudness',0,100,1,prefs.volume,'音量')+
      '<div class="form-row"><label>音色<select id="timbre"><option value="reed">口琴 · 温暖</option><option value="bright">口琴 · 明亮</option><option value="synth">合成簧片</option><option value="triangle">柔和三角波</option><option value="sine">纯音</option></select></label>'+
      '<label>预备拍<select id="countIn"><option value="0">关闭</option><option value="2">两拍</option><option value="3">三拍</option><option value="4">四拍</option></select></label></div>'+
      check('metronome','播放时打拍子',prefs.metro)+'<button class="link" id="goMixer">'+icon('volume')+'伴奏与演奏设置</button></section><section><h3>谱面</h3>'+
      slider('fontSize',70,155,5,prefs.zoom,'大小')+check('scrolling','跟随播放滚动',prefs.autoScroll)+check('chords','显示原谱和弦（有标注且未移调时）',prefs.showChords)+special+
      '</section><section><h3>我的 C 调口琴</h3><div class="form-row"><label>同音孔选择<select id="preference"><option value="low">优先 4 / 8 孔</option><option value="high">优先 5 / 9 孔</option><option value="near">就近换孔</option></select></label>'+
      '<label>12 孔按键吸音<select id="highNote"><option value="0">C7（常规 Solo）</option><option value="1">D7（部分型号）</option></select></label></div><p class="hint">'+(current.instrument?'这份导入谱单独保留了原图的选孔和琴型。调整只对这份谱生效。':'如果不确定，保留默认即可。调整前可查看琴盒上的音位表。')+'</p></section>'+
      '<section><h3>本机数据与声明</h3><p>曲谱、收藏和进度保存在当前浏览器，清除浏览数据或移动离线网页可能影响访问，请定期备份。本软件仅供个人口琴练习与非商业技术交流，严禁任何商业用途。</p><div class="inline options"><button id="backupSettings">备份与恢复</button><button id="guideHelp">使用说明</button></div></section></div><div class="actions"><button class="primary" data-close>完成</button></div>','wide');
    $('timbre').value=prefs.sound;$('countIn').value=prefs.countIn;$('preference').value=instrument().pref;
    $('highNote').value=+instrument().highD;
    $('loudness').oninput=e=>{prefs.volume=+e.target.value;audio.volume(prefs.volume/100);persist();deck();};
    $('timbre').onchange=e=>{prefs.sound=player.opts.sound=e.target.value;audio.testTone(67,prefs.sound);persist();deck();};
    $('countIn').onchange=e=>{prefs.countIn=player.opts.countIn=+e.target.value;persist();};
    $('metronome').onchange=e=>{player.opts.metro=prefs.metro=e.target.checked;persist();deck();};
    $('fontSize').oninput=e=>zoom(+e.target.value);
    $('scrolling').onchange=e=>setFollow(e.target.checked);
    $('chords').onchange=e=>{prefs.showChords=e.target.checked;render();persist();};
    $('preference').onchange=$('highNote').onchange=()=>{
      instrument().pref=$('preference').value;instrument().highD=!!+$('highNote').value;
      player.pause();prepare();plan();render();guide();remember();
    };
    if($('takeRepeat'))$('takeRepeat').onchange=e=>{session.repeat=e.target.checked;plan(false);idx=player.current;render();remember();};
    $('goMixer').onclick=mixer;
    $('backupSettings').onclick=backup;$('guideHelp').onclick=help;
  }
  let labeledPart,bandName;
  function bandLabel(){
    if(labeledPart===player.part)return bandName;
    labeledPart=player.part;
    const parts=new Set(player.part.map(e=>e.voice||'piano'));
    return bandName=Object.entries({piano:'钢琴',strings:'弦乐',guitar:'木吉他',bass:'贝斯',drums:'轻鼓'}).filter(([k])=>parts.has(k)).map(([,s])=>s).join(' · ');
  }
  function mixer(){
    const channel=(id,key,label)=>'<div class="mix-slider">'+slider(id,0,100,1,prefs[key],label)+'<output id="'+id+'Out" for="'+id+'">'+prefs[key]+'%</output></div>';
    const bars=player.plan.breaks.filter(r=>r.kind==='间奏');
    const samples=W.instruments.status();
    const meter=(id,label)=>'<span>'+label+'<span class="meter" aria-hidden="true"><i id="'+id+'"></i></span></span>';
    openPanel('伴奏与音量',
      '<div class="mix-song"><span class="jacket">'+W.artwork(current.art)+'</span><span class="song-info"><b>'+esc(current.name)+'</b><small>'+esc(W.ensemble.info(current))+'</small></span><button class="primary" id="mixPlay">播放</button></div>'+
      '<div id="mixModes" class="presets"><button data-mix="light">推荐合奏</button><button data-mix="band">只听伴奏</button><button data-mix="solo">只听口琴</button></div>'+
      '<div class="meters" title="播放时显示两路声音的实时电平">'+meter('leadMeter','口琴')+meter('bandMeter','伴奏')+'</div>'+
      channel('mixLead','lead','示范音')+channel('mixBacking','backing','伴奏')+channel('mixMaster','volume','总音量')+
      '<div class="band-label">'+esc(bandLabel())+'</div><div class="form-row sound-picker">'+
      '<label>示范音色<select id="mixTone"><option value="reed">口琴 · 温暖</option><option value="bright">口琴 · 明亮</option><option value="synth">合成簧片</option><option value="triangle">柔和三角波</option><option value="sine">纯音</option></select></label>'+
      '<label>演奏方式<select id="expression"><option value="1">自然演奏</option><option value="0">平稳练音</option></select></label></div>'+
      (samples.ok?'':'<p class="sample-fault" role="alert">部分录音缺失，已使用备用音色。请打开最新单文件版，或将 assets 文件夹放回首页旁边。</p>')+
      '<p class="hint" id="mixHelp"></p>'+
      (bars.length?'<div class="mix-break"><span id="mixBreakText"></span><button class="link" id="hearBreak">'+icon('play')+'听间奏</button></div>':'')+
      '<div class="actions"><button id="mixReset">恢复默认</button><button class="primary" data-close>完成</button></div>','sound-panel');
    const inputs={mixLead:'lead',mixBacking:'backing',mixMaster:'volume'};
    const labelBreak=r=>{
      if(!r)return;
      const item=player.plan.sequence.find(s=>s.beat>=r.start-.0001);
      $('mixBreakText').textContent=(item?barLabel(item.n)+' · ':'')+'口琴休息 '+beats(r.end-r.start)+' 拍';
    };
    let nextBreak=Math.max(0,bars.findIndex(r=>r.end>player.beat));
    labelBreak(bars[nextBreak]);
    function sync(){
      for(const [id,k]of Object.entries(inputs)){
        $(id).value=prefs[k];$(id+'Out').textContent=prefs[k]+'%';
      }
      const harp=W.instruments.isHarp(prefs.sound);
      $('mixTone').value=prefs.sound;$('expression').value=prefs.expressive?'1':'0';$('expression').disabled=!harp;
      $('mixHelp').textContent=!prefs.volume||(!prefs.lead&&!prefs.backing)?'当前静音。点「推荐合奏」恢复声音。':
        !prefs.backing?'伴奏已关闭，口琴休止时会安静。点「推荐合奏」恢复伴奏。':
        !prefs.lead?'只播放伴奏。你可以按高亮的孔位自己吹，间奏时留意下一次起音。':
        !harp?'当前是合成示范音。点「推荐合奏」换回实录口琴采样。':
        prefs.expressive?'口琴由实录单音合成。强弱跟随拍子和乐句，句尾逐渐收音。前奏后口琴进入，间奏时伴奏继续。':'平稳练音保留清晰的起音。切换「自然演奏」可听连奏和长音轻颤。';
      const mode=prefs.backing===0?'solo':prefs.lead===0?'band':'light';
      $('mixModes').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mix===mode)));
      player.mix(prefs.lead,prefs.backing,prefs.expressive);
      player.opts.sound=prefs.sound;audio.volume(prefs.volume/100);persist();deck();
    }
    for(const [id,k]of Object.entries(inputs))$(id).oninput=e=>{prefs[k]=+e.target.value;sync();};
    const recommended=()=>{
      for(const k of ['lead','backing','sound','expressive'])prefs[k]=defaults[k];
      if(!prefs.volume)prefs.volume=defaults.volume;
    };
    $('mixModes').onclick=e=>{
      const mode=e.target.dataset.mix;if(!mode)return;
      if(mode==='light')recommended();
      if(mode==='solo'){
        prefs.lead=defaults.lead;prefs.backing=0;
        if(!W.instruments.isHarp(prefs.sound))prefs.sound='reed';
      }
      if(mode==='band'){prefs.lead=0;prefs.backing=70;}
      if(!prefs.volume)prefs.volume=defaults.volume;
      sync();
    };
    if(bars.length)$('hearBreak').onclick=()=>{
      const r=bars[nextBreak];
      if(!prefs.backing)prefs.backing=defaults.backing;
      if(!prefs.volume)prefs.volume=defaults.volume;
      sync();player.seek(Math.max(0,r.start-1.5),true);deck();
      nextBreak=(nextBreak+1)%bars.length;
      if(bars.length>1){
        labelBreak(bars[nextBreak]);
        $('hearBreak').textContent='下一段间奏';
      }
    };
    $('mixPlay').onclick=togglePlay;
    $('mixReset').onclick=()=>{recommended();prefs.volume=defaults.volume;sync();};
    $('mixTone').onchange=e=>{prefs.sound=e.target.value;sync();if(!player.playing)audio.testTone(69,prefs.sound);};
    $('expression').onchange=e=>{prefs.expressive=e.target.value==='1';sync();};
    sync();
  }
  $('volume').onclick=mixer;
  $('settings').onclick=()=>settings();
  $('more').onclick=()=>settings('谱面选项');
  function help(){
    openPanel('第一次看口琴谱',
      '<div class="how"><div id="example"></div><p>从左往右看。上面是五线谱，中间是简谱，最下面是你要用的孔位。点任意一列可以试听。</p>'+
      '<p><b>先看最下面的数字。</b>3 表示第 3 孔吹气，③ 表示第 3 孔吸气。数字正下方有向上箭头时，按住侧面的变音键再吹或吸，没有箭头就松开。</p>'+
      '<p><b>再看节奏。</b>0 要休息，短横线表示延长，数字下方每多一条线时值减半。右边的点延长一半时值，上下方的点表示高低八度。弧线连接相同音高时持续气流，浅色孔位不重新起音。</p>'+
      '<p>在 C 调 12 孔琴上，C5 可用 4 或 5 孔吹，C6 可用 8 或 9 孔吹。默认优先松键和较小孔号。「孔位对照」里可以听每个孔的四种声音。</p>'+
      '<p><b>听吹法。</b>自然演奏时跟着左下角提示练习。重音稍加气流，轻奏时保持气息稳定，收音时逐渐减弱。点左下角的孔位，能看到当前音的演奏建议。用「平稳练音」和「自然演奏」对照听前后几个音，也可以循环练这段。</p>'+
      '<p><b>翻谱和找歌。</b>播放时手动滚动会临时停止跟随。点「回到当前音」恢复，点「跟谱中」可切成手动翻页。换歌时会继续播放。拖动进度条预览时间和小节，松开跳转，按 Esc 取消。</p>'+
      '<p><b>速度与跟练。</b>点播放器上的速度数字可以查看依据。1× 按曲目的时间线播放，保留已标出的速度变化。慢练会单独记住，手动加速只在本次有效。可以用 A–B 循环练两小节，麦克风按钮能检查音高。</p>'+
      '<p><b>导入校对。</b>点预览里的音符，听口琴、原声片段或前后几个音。用升降半音和八度按钮改音，连音会一起改。调整时值后请重新核对节奏。</p>'+
      '<p><b>存成图片。</b>点曲名旁的「导出」，选择「下载曲谱图片」。可只存 A–B 选段，多页谱可一次打包下载。导入任意一页听风原始 PNG 能恢复所保存的整份谱。压缩图需要重新识别。</p>'+
      '<p class="hint">空格播放 / 暂停，← → 逐音，Home 回到开头，/ 搜曲，Esc 退出专注。浅橙色背景指示当前音，橙色 × 表示超音域。可通过移调调整音域。</p></div><div class="actions"><button type="button" class="primary" id="openCourse">系统入门八课</button><button type="button" data-close>知道了</button></div>');
    const example=W.arrange(W.parse('5 6 #5 b7',60),0);
    W.score.render($('example'),example,{root:60,meter:'4/4',mode:'all',width:365,zoom:100});
    $('example').onclick=e=>{let cell=e.target.closest('[data-i]');if(cell)audio.testTone(example[+cell.dataset.i].m,prefs.sound);};
    if($('openCourse'))$('openCourse').onclick=()=>{
      openPanel('半音阶口琴 · 系统入门八课',
        '<p>从零基础单音、呼吸换气到变音键与完整伴奏合练，按顺序逐步过关。点「开始本课」直接加载对应练习谱。</p><div class="stack">'+
        W.lesson.curriculum.map(c=>'<div class="between" style="gap:.75rem;padding:.65rem 0;border-bottom:1px solid var(--line,rgba(0,0,0,.08))"><div><b>'+esc(c.title)+'</b><div class="hint">'+esc(c.goal)+'<br>'+esc(c.focus)+'</div></div><button type="button" class="primary" data-lesson-song="'+esc(c.songId)+'">开始本课</button></div>').join('')+
        '</div><div class="actions"><button type="button" id="backHelp">返回指南</button><button type="button" data-close>关闭</button></div>','wide');
      $('backHelp').onclick=help;
      body.querySelectorAll('[data-lesson-song]').forEach(b=>b.onclick=()=>{
        const id=b.dataset.lessonSong;panel.close();selectSong(id);
        const lessonItem=W.lesson.curriculum.find(c=>c.songId===id);
        if(lessonItem)toast(lessonItem.title+'：'+lessonItem.focus);
      });
    };
  }
  $('learn').onclick=help;
  function backup(){
    const recs=recoveryKeys();
    if(recoveryFailed)recs.unshift(storageName);
    openPanel('备份与恢复','<p>备份包含自建曲谱、收藏、进度和练习记录。恢复时合并到当前曲库，跳过重复曲目并保留已有进度。</p><div class="stack">'+
      '<button class="primary" id="backup">'+icon('download')+'下载备份（JSON）</button>'+
      '<label class="drop">'+icon('folder')+'<span><b>从备份恢复</b><small>选择听风备份文件</small></span><input id="restore" type="file" accept=".json"></label>'+
      recs.map((k,i)=>'<button data-recovery="'+esc(k)+'">'+icon('download')+'下载异常原始数据'+(recs.length>1?'（'+(i+1)+'）':'')+'</button>').join('')+
      '</div><p class="hint" id="restoreState">'+(writeLocked?'当前页面已锁定本机写入以保护原有数据，请先导出备份。':'当前浏览器有 '+db.mine.length+' 首自建曲谱和 '+db.fav.length+' 首收藏。')+'</p>');
    for(const btn of body.querySelectorAll('[data-recovery]'))btn.onclick=()=>{
      try{
        const rawText=btn.dataset.recovery===storageName?raw:localStorage.getItem(btn.dataset.recovery);
        if(rawText==null)throw Error();
        W.files.download('听风异常原始数据-'+dateKey()+'.txt',rawText,'text/plain;charset=utf-8');
      }catch{$('restoreState').textContent='无法读取原始数据，请检查浏览器存储权限。';}
    };
    // Compare normalized scores once, including saved tempo and performance.
    const scoreKey=s=>JSON.stringify([s.name,s.author,s.src,s.root,s.meter,s.bpm,
      s.edition,s.reference,s.repeat,s.timing,s.instrument,s.velocities]);
    $('backup').onclick=()=>{
      remember();
      W.files.download('听风备份-'+dateKey()+'.json',JSON.stringify({format:'wind12',version:2,...db},null,2),'application/json');
    };
    $('restore').onchange=async e=>{
      const input=e.target,file=input.files[0];
      if(!file)return;
      const status=$('restoreState');
      const active=()=>panel.open&&input.isConnected;
      input.disabled=true;
      status.textContent='正在读取备份…';
      try{
        if(file.size>12e6)throw Error('备份超过 12 MB。');
        const text=await file.text();
        if(!active())return;
        const data=JSON.parse(text);
        if(data.format!=='wind12'||!Array.isArray(data.mine)||data.version!==2)throw Error('请选择听风 2 版 JSON 备份。');
        if(data.fav!=null&&!Array.isArray(data.fav))throw Error('备份收藏格式无效。');
        if(data.sessions!=null&&(typeof data.sessions!=='object'||Array.isArray(data.sessions)))throw Error('备份进度格式无效。');
        if(data.history!=null&&(typeof data.history!=='object'||Array.isArray(data.history)))throw Error('备份记录格式无效。');
        W.upgradeCatalog(data);
        const items=data.mine.map(s=>normalizeSong(s));
        const next=structuredClone(db),ids=new Map();
        const existing=new Map(next.mine.map(s=>[scoreKey(s),s.id]));
        const used=new Set(next.mine.map(s=>s.id));
        for(const s of items){
          const key=scoreKey(s),old=existing.get(key);
          const id=s.id;
          if(old){ids.set(id,old);continue;}
          if(used.has(id))s.id=unique();
          existing.set(key,s.id);used.add(s.id);
          ids.set(id,s.id);next.mine.push(s);
        }
        const valid=new Set([...W.library,...next.mine].map(s=>s.id));
        const keep=id=>typeof id==='string'&&id&&(!id.startsWith('u-')||valid.has(id));
        // A new profile gets a session just by opening the home score.
        // Don't let this empty placeholder hide the player's real progress.
        const fresh=current.id==='sky'&&!player.playing&&!player.beat&&!activeTime&&
          session.a==null&&!session.shift&&!session.tempoSet&&!session.calibration&&!session.clips?.length&&
          !db.mine.length&&!db.fav.length&&!Object.keys(db.history).length&&Object.keys(db.sessions).length===1;
        if(fresh)delete next.sessions.sky;
        for(const old of data.fav||[]){
          const id=ids.get(old)||old;if(keep(id)&&!next.fav.includes(id))next.fav.push(id);
        }
        for(const [old,st] of Object.entries(data.sessions||{})){
          const id=ids.get(old)||old;
          if(!keep(id)||!st||typeof st!=='object'||Object.hasOwn(Object.prototype,id))continue;
          if(next.sessions[id]){
            if(st.clips)next.sessions[id].clips=cleanClips([...cleanClips(next.sessions[id].clips),...cleanClips(st.clips)]);
            continue;
          }
          next.sessions[id]={pos:W.limit(st.pos,0,0,1e6),when:W.limit(st.when,Date.now(),0,Date.now()),shift:Math.round(W.limit(st.shift,0,-48,48)),bpm:W.timing.speed(st.bpm),original:!!st.original,take:['gentle','even','photo'].includes(st.take)?st.take:null,tempoSet:!!st.tempoSet,repeat:st.repeat!==false};
          next.sessions[id].calibration=W.calibration.valid(st.calibration);
          if(st.clips)next.sessions[id].clips=cleanClips(st.clips);
          if(validRange(st.region))next.sessions[id].region={start:st.region.start,end:st.region.end};
          if(st.voiceVersion===1)next.sessions[id].voiceVersion=1;
          if(st.meterVersion===1)next.sessions[id].meterVersion=1;
          if(Number.isInteger(st.a)&&Number.isInteger(st.b)){next.sessions[id].a=st.a;next.sessions[id].b=st.b;}
        }
        for(let [day,rec] of Object.entries(data.history||{})){
          if(!/^\d{4}-\d{2}-\d{2}$/.test(day)||!Array.isArray(rec.songs))continue;
          const h=next.history[day]??={seconds:0,songs:[]};
          h.seconds=Math.max(h.seconds,W.limit(rec.seconds,0,0,86400));
          h.songs=[...new Set([...h.songs,...rec.songs.map(s=>ids.get(s)||s).filter(keep)])];
        }
        const count=next.mine.length-db.mine.length;
        const last=ids.get(data.last)||data.last;
        if(fresh&&valid.has(last)&&next.sessions[last])next.last=last;
        writeStore(next);
        Object.assign(db,{mine:next.mine,history:next.history,fav:next.fav});
        if(fresh){
          db.sessions=next.sessions;
          current=null;selectSong(next.last,false);
        }else for(const [id,st] of Object.entries(next.sessions)){
          if(!db.sessions[id])db.sessions[id]=st;
          else if(st.clips)db.sessions[id].clips=st.clips;
        }
        favorite();shelf();if(mode==='stats')stats();
        status.textContent='已恢复，新增 '+count+' 首曲谱。收藏和记录已合并。';
      }catch(err){
        if(!active())return;
        const reason=err instanceof SyntaxError?'文件内容无法识别，请选择听风下载的 JSON 备份。':
          err.name==='QuotaExceededError'?'浏览器剩余空间不足。':err.message;
        status.textContent='恢复失败，原曲库未改动。'+reason;
      }finally{
        input.value='';input.disabled=false;
      }
    };
  }
  $('libraryTools').onclick=backup;
  function confirmRemove(id){
    const target=db.mine.find(s=>s.id===id);
    if(!target)return;
    const credit=target.vocalist?target.author+' · '+target.vocalist:(target.author||'我的曲谱');
    openPanel('删除曲谱','<p>将从这个浏览器移除「<b>'+esc(target.name)+'</b>」（'+esc(credit)+'）。如需保留，请先备份曲库。</p><p id="deleteError" class="warn" role="alert" hidden></p><div class="actions"><button data-close>取消</button><button class="danger" id="confirmDelete">确认删除</button></div>');
    $('confirmDelete').onclick=()=>{
      const removingCurrent=current?.id===id;
      if(removingCurrent){player.pause();remember();}
      const nextMine=db.mine.filter(s=>s.id!==id);
      const nextFav=db.fav.filter(k=>k!==id);
      const nextSessions={...db.sessions};
      delete nextSessions[id];
      const nextIdx=removingCurrent?db.mine.findIndex(s=>s.id===id):-1;
      const fallback=removingCurrent?(nextMine[nextIdx]||nextMine[nextIdx-1]||W.library[0]):null;
      const nextDb={...db,mine:nextMine,fav:nextFav,sessions:nextSessions,last:removingCurrent?fallback.id:db.last};
      try{
        writeStore(nextDb);
      }catch{
        memOnly=true;
        $('deleteError').hidden=false;
        $('deleteError').textContent=writeLocked?'当前页面已锁定本机写入以保护原有数据，未删除该曲谱。':'无法写入浏览器存储，未删除该曲谱。';
        return;
      }
      db.mine=nextMine;db.fav=nextFav;db.sessions=nextSessions;db.last=nextDb.last;
      panel.close();
      if(removingCurrent){current=null;selectSong(fallback.id,false);}
      else shelf();
      toast('已移除自建曲谱');
    };
  }
  function exports(){
    player.pause();
    W.exportPanel.open(current,notes,{...player.opts,...opts(),bpm:session.bpm,volume:prefs.volume},player,backup,()=>confirmRemove(current.id));
  }
  $('output').onclick=exports;
  let printState=false;
  window.addEventListener('beforeprint',()=>{
    if(mode!=='practice')return;
    printState=true;player.pause();
    W.score.render($('score'),notes,{...opts(),width:notes.length<=140?773:880,zoom:Math.max(90,prefs.zoom)});
  });
  window.addEventListener('afterprint',()=>{if(printState){printState=false;render();}});
  function guide(){
    const {byHole,byPitch}=W.holes(instrument().highD);
    $('guide').innerHTML='<div class="extra-head"><div><h1>孔位对照</h1><p>12 孔半音阶口琴 · C 调 Solo 排列。点音名可以试听。</p></div><button id="guideOptions">'+icon('settings')+'调音布局</button></div>'+
      '<div class="card"><div class="between"><h2>从低音到高音</h2><span class="hint">左低右高</span></div>'+
      '<div class="note-chart"><table><thead><tr><th>孔位</th>'+byHole.map((a,j)=>'<th>'+(j+1)+'</th>').join('')+'</tr></thead><tbody>'+
      ['吹气','吸气','按键吹','按键吸'].map((name,k)=>'<tr><th>'+name+'</th>'+byHole.map(a=>'<td><button data-midi="'+a[k].midi+'" data-hole="'+a[k].h+'" data-tech="'+k+'">'+pitchName(a[k].midi)+'</button></td>').join('')+'</tr>').join('')+'</tbody></table></div>'+
      '<div id="alternatives">例：C5 可以用 4 孔或 5 孔吹出，也可以按键吸第 4 孔。</div></div>'+
      '<div class="card"><h2>随手查孔位</h2><p>选一个实际音高，查看所有可用指法。</p><div class="inline options"><select id="lookPitch" aria-label="实际音高">'+Object.keys(byPitch).map(n=>'<option value="'+n+'">'+pitchName(+n)+'</option>').join('')+'</select><button id="hearPitch">'+icon('play')+'试听</button><span id="ways"></span></div></div>'+
      '<div class="card"><h2>从练习开始</h2><div class="inline options">'+W.library.filter(s=>s.category==='练习').map(s=>'<button data-practice="'+s.id+'">'+icon('music')+s.name+'</button>').join('')+'</div></div>';
    const update=m=>{
      const f=byPitch[m];$('lookPitch').value=m;
      $('ways').textContent=f.map(fingering).join('　/　');
      $('guide').querySelectorAll('[data-midi]').forEach(b=>b.classList.toggle('lit',+b.dataset.midi===m));
    };
    $('guide').querySelectorAll('[data-midi]').forEach(b=>b.onclick=()=>{
      const m=+b.dataset.midi;audio.testTone(m,prefs.sound);update(m);
      $('alternatives').textContent=pitchName(m)+' 可用 '+byPitch[m].map(fingering).join(' 或 ')+'。';
    });
    $('guide').querySelectorAll('[data-practice]').forEach(b=>b.onclick=()=>{view('practice');selectSong(b.dataset.practice);});
    $('guideOptions').onclick=()=>settings('口琴设置');
    $('lookPitch').onchange=e=>update(+e.target.value);
    $('hearPitch').onclick=()=>audio.testTone(+$('lookPitch').value,prefs.sound);
    update(72);
  }
  function stats(){
    remember();
    const dates=Array.from({length:7},(_,j)=>{
      const d=new Date();d.setDate(d.getDate()+j-6);
      let key=[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
      return {key,minutes:(db.history[key]?.seconds||0)/60};
    });
    const mx=Math.max(prefs.goal,...dates.map(g=>g.minutes));
    const total=dates.reduce((v,g)=>v+g.minutes,0);
    const recent=songs().filter(s=>db.sessions[s.id]?.when).sort((a,b)=>db.sessions[b.id].when-db.sessions[a.id].when).slice(0,8);
    const position=s=>{
      const st=db.sessions[s.id];
      s=W.calibration.adjust(s,st.calibration);
      const bpm=W.timing.resume(s,st);
      const ns=W.parse(s.src,s.root,s.meter),plan=W.sound.timeline(ns,{song:s,bpm,meter:s.meter,pickup:s.pickup,
        a:ns[st.a]&&ns[st.b]?st.a:null,b:st.b,repeat:st.repeat?s.repeat:null});
      return W.toClock(plan.clock.at(clamp(st.pos||0,0,plan.end)))+'　·　'+bpm+' BPM';
    };
    $('stats').innerHTML='<div class="extra-head"><div><h1>练习记录</h1><p>统计本机网页里的播放和识音跟练时长，暂停时不计时。</p></div><button id="statsBackup">'+icon('folder')+'备份与恢复</button></div>'+
      '<div class="card"><div class="between"><h2>今天练了 '+dates.at(-1).minutes.toFixed(1)+' 分钟</h2><label>每日目标 <select id="goal">'+[5,10,15,20,30,45,60].map(n=>'<option value="'+n+'">'+n+' 分钟</option>').join('')+'</select></label></div>'+
      '<p>最近 7 天累计 '+total.toFixed(1)+' 分钟，练习了 '+dates.filter(d=>d.minutes>0).length+' 天。</p>'+
      '<div class="chart">'+dates.map(g=>'<div><small>'+g.minutes.toFixed(1)+'</small><i style="height:'+Math.max(2,g.minutes/mx*120)+'px"></i><span>'+g.key.slice(5)+'</span></div>').join('')+'</div></div>'+
      '<div class="card"><h2>继续上次的练习</h2><div class="recent-list">'+recent.map(s=>'<button data-resume="'+s.id+'"><span class="jacket">'+W.artwork(s.art)+'</span><span><b>'+esc(s.name)+'</b><small>'+position(s)+'</small></span>'+icon('right')+'</button>').join('')+'</div></div>';
    $('goal').value=prefs.goal;$('goal').onchange=e=>{prefs.goal=+e.target.value;persist();stats();};
    $('statsBackup').onclick=backup;
    $('stats').querySelectorAll('[data-resume]').forEach(b=>b.onclick=()=>{view('practice');selectSong(b.dataset.resume,false);follow(idx);});
  }
  function view(name){
    cancelScrub();toggleShelf(false);player.pause();mode=name;
    document.body.classList.remove('focus');
    $('focus').innerHTML=icon('expand');
    for(const id of ['practice','stats','guide']) {
      $(id).hidden=name!==id;$(id+'Tab').classList.toggle('active',name===id);
    }
    $('player').hidden=name!=='practice';
    if(name==='stats')stats();if(name==='guide')guide();if(name==='practice')render();
    window.scrollTo(0,0);
    if(name==='practice'&&idx>0&&canFollow())follow(idx);
  }
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>view(b.dataset.view));
  document.querySelector('.brand').onclick=e=>{e.preventDefault();view('practice');};

  let mic=null;
  function stopListen(){
    if(!mic)return;
    cancelAnimationFrame(mic.frame);
    mic.source?.disconnect();mic.stream?.getTracks().forEach(t=>t.stop());
    mic=null;remember();
  }
  panel.addEventListener('close',()=>{if(!panel.open)stopListen();});
  $('listen').onclick=()=>{
    player.pause();audio.stopPreview();
    openPanel('听我吹 · 识音跟练',
      '<p>开启后，请对着麦克风吹出目标音。稳定命中后自动前进，休止符会跳过。这里检查音高，不判断吹吸方式和节奏。</p>'+
      '<div class="tuner"><small id="listenPos"></small><strong id="expect"></strong><div id="heard">等待麦克风</div><div class="tuning"><b id="needle"></b></div><small>偏低　　　音准　　　偏高</small></div>'+
      '<div class="actions"><button id="skip">下一音</button><button class="primary" id="micStart">'+icon('mic')+'开启麦克风</button></div><p class="hint" id="micMsg">声音只在本机分析，不录音。关闭窗口即停止使用麦克风。</p>');
    const seq=player.plan.sequence;
    const possible=seq.map((v,i)=>({v,i})).filter(({v})=>v.n.f&&!v.n.hold);
    if(!possible.length){$('micMsg').textContent='这一段没有可吹的音。';$('micStart').disabled=true;return;}
    let pos=possible.findIndex(p=>p.i>=player.index);if(pos<0)pos=0;
    let matched=0,wait=0,last=null,since=0;
    const next=()=>{
      if(pos>=possible.length){
        stopListen();$('heard').textContent='完成！本轮命中 '+matched+' 个音。';
        $('expect').textContent='练习结束';$('micStart').hidden=true;$('skip').hidden=true;return;
      }
      const {v}=possible[pos];
      player.seek(v.beat,false);$('listenPos').textContent=barLabel(v.n)+' · '+(pos+1)+' / '+possible.length;
      $('expect').textContent=fingering(v.n.f)+'　'+pitchName(v.n.m);
    };
    next();$('skip').onclick=()=>{pos++;since=0;last=null;next();};
    $('micStart').onclick=async ()=>{
      if(mic){stopListen();$('micStart').textContent='开启麦克风';$('heard').textContent='已暂停';return;}
      const token=mic={};
      try{
        if(!navigator.mediaDevices?.getUserMedia)throw Error('当前浏览器不支持麦克风。请用新版 Chrome 或 Edge 打开。');
        const c=audio.init();
        const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});
        if(token!==mic||!panel.open){stream.getTracks().forEach(t=>t.stop());return;}
        token.stream=stream;token.source=c.createMediaStreamSource(stream);
        const ana=c.createAnalyser();ana.fftSize=2048;token.source.connect(ana);
        const buf=new Float32Array(ana.fftSize);
        $('micStart').textContent='暂停听音';
        let t=0;
        function draw(now){
          if(mic!==token)return;
          token.frame=requestAnimationFrame(draw);
          if(now-t<65)return;t=now;
          ana.getFloatTimeDomainData(buf);
          const p=W.audio.fundamental(buf,c.sampleRate,150,2600);
          const v=possible[pos].v;
          if(!p){since=0;last=null;$('heard').textContent='正在听…';$('needle').style.left='50%';return;}
          const cents=Math.round((p.midi-v.n.m)*100);
          $('heard').textContent=pitchName(Math.round(p.midi))+' · '+Math.round(p.hz)+' Hz　'+(cents>0?'+':'')+cents+' 音分';
          $('needle').style.left=clamp(50+cents*.5,1,99)+'%';
          if(Math.abs(cents)>38){since=0;last=null;return;}
          if(now<wait||last===v.n.m)return;
          since||=now;
          if(now-since>210){
            matched++;last=v.n.m;pos++;since=0;wait=now+230;
            $('heard').textContent='音准正确 · '+matched+' 次';next();
          }
        }
        token.frame=requestAnimationFrame(draw);
      }catch(e){
        if(mic===token){stopListen();$('micMsg').textContent=e.name==='NotAllowedError'?'未获麦克风权限，可在浏览器的网站权限中开启。':e.message;}
      }
    };
  };
  function showTrial(){
    const bar=$('trialBar');
    bar.hidden=!current.temp;
    if(bar.hidden){bar.replaceChildren();return;}
    const back=typeof current.returnToSearch==='function';
    bar.innerHTML='<span>正在试吹'+(current.unverified?'参考谱':'公版老谱')+'（未存入曲库）</span>'+
      '<div class="trial-actions">'+(back?'<button type="button" class="link" id="backToPlaza">‹ 返回淘谱</button>':'')+
      '<button type="button" class="outline" id="keepTrial">＋ 收入「我的」</button></div>';
    if(back)$('backToPlaza').onclick=()=>{player.pause();current.returnToSearch();};
    $('keepTrial').onclick=()=>keepTrial(false);
  }
  function keepTrial(collect){
    if(!current.temp)return;
    const saved=normalizeSong({...current,src:W.serialize(rawNotes),
      bpm:session.calibration?current.bpm:session.bpm,
      edition:current.unverified?'自存参考谱':'公版老谱'},true);
    // Adopt the live session without stopping the audio bus or moving the reader.
    current=saved;player.opts.song=saved;
    db.mine.unshift(saved);db.last=saved.id;
    session.tempoSet=session.bpm!==saved.bpm;
    db.sessions[saved.id]=session;
    if(collect)db.fav.push(saved.id);
    remember();applyFilter('mine');showTrial();updateHeading();
    if(memOnly)toast('当前浏览器无法持久保存，请立即导出备份。',6500);
    else toast(collect?'已存入「我的」并加入收藏':'已保存到「我的」');
  }
  function commit(song){
    let s=normalizeSong(song);
    const j=db.mine.findIndex(x=>x.id===s.id);
    if(j<0)db.mine.unshift(s);else db.mine[j]=s;
    if(current.id===s.id){remember();current=null;}
    const saved=cleanClips(db.sessions[s.id]?.clips);
    if(saved.length)db.sessions[s.id]={clips:saved};else delete db.sessions[s.id];
    if(current)view('practice');applyFilter('mine');selectSong(s.id);
    if(persist())toast('已保存到「我的」');else toast('当前浏览器无法持久保存，请立即导出备份。',6500);
  }
  function previewSong(song,{unverified=true,returnToSearch=null,displayMode}={}){
    const s={...normalizeSong(song,true),id:'temp-preview',user:false,temp:true,
      category:'参考试练',unverified,returnToSearch,edition:(unverified?'未校对参考谱':'公版老谱')+' · 仅本次试练'};
    if(player.playing)player.pause();
    reading=false;syncFollow();
    if(current&&!current.temp)remember();
    resetRamp();
    current=s;
    document.title=current.name+' · 听风口琴';
    session={bpm:current.bpm,tempoSet:false,calibration:undefined,take:null,a:null,b:null,shift:0,displayMode,
      repeat:current.repeat!==false,index:0,pos:0,when:Date.now(),voiceVersion:1};
    loop=false;choosing=null;
    prepare();plan(false);
    player.pos=0;idx=player.current;
    view('practice');shelf();
    window.scrollTo({top:0,behavior:'instant'});
    toast('正在试吹，可直接收入「我的」或点爱心收藏',3200);
  }
  function openMatch(id,index){
    view('practice');toggleShelf(false);selectSong(id);
    if(session.a!=null && (index<session.a||index>session.b)){
      follow(idx);toast('本曲已有 A–B 循环，保留原来的练习位置。');
      return;
    }
    if(session.a==null&&!notes.slice(0,index).some(n=>n.m!=null))index=0;
    jump(index,false,true);
    toast('已打开曲库谱，点「返回识别稿」可继续校对。');
  }
  $('add').onclick=()=>{player.pause();if(!W.studio.resume())W.studio.open();};
  $('edit').onclick=()=>W.studio.open({...current,bpm:session.bpm,src:W.serialize(rawNotes)},'text');
  $('online').onclick=()=>{holdScroll();toggleShelf(false);W.studio.online($('query').value);};
  $('plazaTab').onclick=()=>{holdScroll();toggleShelf(false);W.studio.online('','jp',{tier:'rough'});};
  document.addEventListener('keydown',e=>{
    if(panel.open||$('importer').open||e.altKey||e.metaKey||e.ctrlKey||e.isComposing)return;
    if(e.key==='Escape'){
      if(scrub)cancelScrub();
      else if(!$('shade').hidden)toggleShelf(false);
      else if(choosing)clearAB(true);
      else if(document.body.classList.contains('focus'))$('focus').click();
      return;
    }
    if(e.target.matches('input,textarea,select')||mode!=='practice')return;
    if(e.code==='Space'){e.preventDefault();if(!e.repeat)togglePlay();}
    if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();step(e.key==='ArrowRight'?1:-1);}
    if(e.key==='Home'){e.preventDefault();$('back').click();}
    if(e.key==='/'){
      e.preventDefault();if(window.innerWidth<=900)toggleShelf(true);
      $('query').focus();
    }
  });
  let width=0;
  function recenter(){
    if(!printState&&player.playing&&canFollow()){
      rows.stop();
      rows.center(groups[idx],{animate:false});
    }
  }
  window.addEventListener('resize',recenter);
  const ro=new ResizeObserver(entries=>{
    let px=entries[0].contentRect.width;
    if(!px||Math.abs(width-px)<2||printState)return;
    width=px;clearTimeout(resizeTimer);
    resizeTimer=setTimeout(()=>{
      if(printState)return;
      render();
      if(window.innerWidth>900)toggleShelf(false);
      if(player.playing)recenter();
      else if(idx>0&&canFollow())follow(idx);
    },100);
  });
  let lastTime=performance.now();
  setInterval(()=>{
    const now=performance.now();
    if(player.playing||mic?.stream)activeTime+=Math.min((now-lastTime)/1000,2);
    lastTime=now;
    if(activeTime>=4)remember();
  },500);
  window.addEventListener('pagehide',()=>{player.pause();stopListen();remember();});
  document.addEventListener('visibilitychange',()=>{if(document.hidden){stopListen();remember();}});
  W.app={openPanel,toast,commit,previewSong,player,stopListen,prefs,get mine(){return db.mine.slice();},get song(){return current;},get notes(){return notes;},get session(){return session;},selectSong,view,openMatch};
  selectSong(db.last,false);
  W.songSearch.warm();
  ro.observe($('score'));
  if(readDenied)toast('无法读取本机存储，本次仅临时练习，不会覆盖原有数据。',6500);
  else if(recoveryFailed)toast('本机数据异常且无法保存恢复副本，已禁止覆盖原数据，本次仅临时练习。',6500);
  else if(recoverySaved)toast('本机曲库数据异常，已将原始数据保存到恢复副本，可从曲库备份面板导出。',6500);
  else if(storeError)toast('部分旧曲谱无法读取，原版数据仍保留在原存储位置。');
  else if(!W.instruments.status().ok)toast('部分音色未加载，请打开最新的单文件版。',6500);
  else if(!prefs.volume||!prefs.backing||!W.instruments.isHarp(prefs.sound))toast('保留了上次的声音设置。点右下角音量，选「推荐合奏」可恢复口琴和伴奏。',6000);
  if(!memOnly)persist();
  if((location.protocol==='https:'||location.hostname==='localhost'||location.hostname==='127.0.0.1')&&
      'serviceWorker' in navigator&&document.querySelector('link[rel="manifest"]')){
    navigator.serviceWorker.register('./sw.js').catch(()=>{});
  }
})();
