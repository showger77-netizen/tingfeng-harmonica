/* Import, preview and correct before saving. No upload endpoint is used. */
(() => {
  'use strict';
  const W=window.Wind,{$,esc,icon,keys,clamp,pc}=W,app=W.app;
  const box=$('importer'),editor=$('src'),inputNames=['image','audio','file','text'];
  let objectURL=null,active='image',edited=null,credit='',fileData=null;
  let details={};
  const instrument=()=>details.instrument||app.prefs;
  function musicalData(ns){
    const root=draftRoot(),meter=$('meter').value;
    const pickup=W.hasPickup(ns,meter);
    const score={...details,root,meter};
    if(score.shape&&score.shape!==clockShape(ns))delete score.timing;
    if(parsedAudio&&syncMap?.kind==='audio'&&syncMap.shape===sourceShape(ns)){
      score.velocities=W.audioReview.dynamics(parsedAudio.notes,ns,syncMap.data,syncMap.restSpans);
    }
    return {pickup,...W.picture.extra(score,ns,pickup)};
  }
  let picture=null,selection=null,photoResult=null,rotated=0,trace=null,audioData=null,parsedAudio=null,task=null,cutTimer;
  let matchJob=null,held=false,heldScroll=0,baseline='',trackIndex=0,importCredit=null,onlineSelection=null,reloadTask=null,unverifiedOnline=false;
  const matchPanel=$('melodyMatch'),addLabel=$('add').innerHTML;
  function draftSnapshot(title=$('name').value,author=$('author').value){
    return JSON.stringify([title,author,$('key').selectedIndex,$('octave').value,$('meter').value,$('speed').value,editor.value]);
  }
  const isDirty=()=>box.open&&draftSnapshot()!==baseline;
  function resetMatch(){
    matchJob?.abort();matchJob=null;
    matchPanel.hidden=true;matchPanel.replaceChildren();matchPanel.classList.remove('found');
  }
  // Keep the current editor, original audio and undo history in memory only.
  // A new import or a normal close releases the object URL in clear().
  function holdDraft(value){
    held=value;
    $('add').innerHTML=held?icon('wave')+'返回识别稿':addLabel;
  }
  function resume(){
    if(!held)return false;
    holdDraft(false);box.showModal();
    box.querySelector('.dialog-body').scrollTop=heldScroll;
    drawWave();return true;
  }
  async function findMelody(notes){
    resetMatch();
    if(notes.length<14||notes.at(-1).start-notes[0].start<8)return;
    const job=matchJob=new AbortController();
    matchPanel.hidden=false;
    matchPanel.textContent='正在本地曲库里比对旋律…';
    try{
      const match=await W.melodySearch.find(notes.map(n=>({time:n.start,m:n.m})),{signal:job.signal});
      if(job!==matchJob||!box.open)return;
      const song=match&&W.library.find(s=>s.id===match.id);
      if(!song){
        matchPanel.textContent='本地曲库里没有找到足够相似的旋律。可直接校对下方识别稿。';
        return;
      }
      const n=W.parse(song.src,song.root,song.meter)[match.index];
      const bar=n.measure-Number(!!song.pickup);
      const where=bar>0?'第 '+bar+' 小节':'弱起';
      const kind='曲库谱';
      matchPanel.classList.add('found');
      matchPanel.innerHTML='<div><b>'+kind+' · '+esc(song.name)+'</b>　'+esc(song.author)+
        '<small>'+match.matches+' 个音吻合，约 '+Math.round(match.span)+' 秒 · '+where+' · 保留曲库速度</small>'+
        '<small>打开后可返回识别稿。刷新页面会丢失未保存的修改。</small></div>'+
        '<button id="openMelody" class="primary">打开曲库谱 '+icon('right')+'</button>';
      $('openMelody').onclick=()=>{
        stopClips();heldScroll=box.querySelector('.dialog-body').scrollTop;
        holdDraft(true);box.close();app.openMatch(song.id,match.index);
      };
      return match;
    }catch{
      if(job===matchJob)matchPanel.textContent='暂时无法比对曲库。可继续校对下方识别稿。';
    }finally{if(job===matchJob)matchJob=null;}
  }
  let stack=[],previous='',preview=[],previewCells=[],reviewTimer,tokenPositions=[],generation=0;
  let selected=-1,syncMap=null,localPhrase=false,draftWidth=0,resizePreview;
  const sound=new W.sound.Player(i=>{
    if(!sound.playing&&selected>=0)i=selected;
    previewCells.forEach((el,k)=>el.classList.toggle('selected',k===i));
    const el=previewCells[i];if(!el)return;
    const p=$('draftScore'),r=el.getBoundingClientRect(),b=p.getBoundingClientRect();
    if(r.top<b.top||r.bottom>b.bottom)p.scrollTop+=r.top-b.top-18;
  },()=>{
    $('audition').innerHTML=icon('play')+'试听';
    if(localPhrase){
      localPhrase=false;phraseState(false);
      previewCells.forEach((el,k)=>el.classList.toggle('selected',k===selected));
    }
  });
  const sourceBar=$('sourceRead'),readScroll=$('readScroll'),scorePane=$('draftScore');
  const sourceRows=W.rowFollow(scorePane);
  const reader=W.sourceFollow.create({
    audio:$('original'),onIndex:showSourceNote,onState:sourceControls,
    onError:msg=>{$('readPosition').textContent=msg;}
  });
  function sourceControls(state=reader.state){
    const playing=state==='playing',paused=state==='paused';
    if(!playing)sourceRows.stop(!paused);
    else if(reader.index>=0)scrollInScore(previewCells[reader.index]);
    $('readPlay').innerHTML=icon(playing?'pause':'play')+(playing?'暂停原声':paused?'继续原声':'原声跟谱');
    $('readPlay').setAttribute('aria-pressed',String(playing));
    if(!playing&&!paused)$('readPosition').textContent=selected<0?'跟录音读谱 · 点音可选起点':'从选中的音开始听';
  }
  function scrollInScore(cell){
    if(!readScroll.checked){sourceRows.stop();return;}
    if(!cell)return;
    if(reader.state==='playing')sourceRows.center(cell);
    else if(reader.state==='paused')sourceRows.center(cell,{animate:false,highlight:false});
  }
  function showSourceNote(i){
    scorePane.querySelector('.selected')?.classList.remove('selected');
    const cell=previewCells[i],n=preview[i];
    if(!cell||!n)return;
    cell.classList.add('selected');scrollInScore(cell);
    const tenths=Math.round((syncMap.offset+syncMap.data[i][0])*10);
    $('readPosition').textContent=W.toClock(tenths/10)+'.'+tenths%10+'　'+
      (n.m==null?'休止':W.fingering(n.f)+(n.hold?' · 延音':''));
  }
  function attachSource(){
    const ok=active==='audio'&&audioData&&syncMap?.kind==='audio'&&preview.length&&
      syncMap.data.length===preview.length&&syncMap.shape===sourceShape(preview);
    sourceBar.hidden=!ok;
    if(!ok){reader.load(null);return;}
    sourceControls('idle');
    sourceBar.hidden=!reader.load(syncMap.data,syncMap.offset);
  }
  function followTake(fromStart){
    if(sourceBar.hidden)return;
    if(!fromStart&&reader.state==='playing'){reader.pause();return;}
    const start=fromStart?0:reader.state==='paused'?undefined:Math.max(0,selected);
    sound.pause();W.sound.stopPreview();clearInterval(cutTimer);
    selected=-1;$('noteTools').hidden=true;
    if(readScroll.checked&&reader.state==='idle')sourceBar.scrollIntoView({block:'nearest'});
    reader.play(start);
  }
  $('readPlay').onclick=()=>followTake(false);
  $('readStart').onclick=()=>followTake(true);
  readScroll.onchange=()=>scrollInScore(previewCells[reader.index]);
  for(const type of ['wheel','touchmove'])scorePane.addEventListener(type,()=>{
    if(reader.state==='playing'){sourceRows.stop();readScroll.checked=false;}
  },{passive:true});
  keys.forEach(k=>$('key').add(new Option(k)));
  for(let d of [4,8,2])for(let n of [1,2,3,4,5,6,7,8,9,10,12])$('meter').add(new Option(n+'/'+d));
  const draftRoot=()=>60+$('key').selectedIndex+12*+$('octave').value;
  const setRoot=m=>{$('key').selectedIndex=pc(m);$('octave').value=clamp(Math.floor((m-60)/12),-2,3);};
  const nameFrom=file=>file.name.replace(/\.[^.]+$/,'').slice(0,80);
  function speed(){return W.timing.speed($('speed').value);}
  function status(msg,bad=false) {
    $('importStatus').hidden=!msg;
    $('importStatus').classList.toggle('bad',bad);
    $('importStatus').textContent=msg||'';
  }
  function err(msg=''){$('err').textContent=msg;}
  function stopAudioTask(msg=''){
    if(!task)return;
    const t=task;task=null;t.abort();
    if(matchJob)resetMatch();
    $('audioProgress').hidden=true;
    $('analyzeAudio').textContent='开始识别';
    $('remap').disabled=false;
    if(msg)status(msg);
  }
  // Editing while an older take is still being processed must not throw
  // away the correction when the model returns.
  function stopForEdit(){
    stopAudioTask('内容已改，已停止识别。可继续校对或重新识别。');
  }
  for(const id of ['src','meter','octave','key','speed','from','to','grid','engine','estimate'])
    $(id).addEventListener('input',stopForEdit);
  for(const id of ['keypad','undoText','undoPitch','restDraft','fitDraft','fitOutside','rhythmHelp','fullAudio'])
    $(id).addEventListener('click',stopForEdit,true);
  box.querySelector('.draft-actions').addEventListener('click',stopForEdit,true);
  function tab(n) {
    if(active!==n){
      releaseMic();
      generation++;W.scanning=false;
      if(task)stopAudioTask();
      if(matchJob)resetMatch();
    }
    active=n;
    for(const b of $('importTabs').querySelectorAll('button'))b.classList.toggle('active',n===b.dataset.tab);
    for(const name of inputNames)$(name+'Tab').hidden=n!==name;
    if(n!=='audio')$('original').pause();
    $('chooseTrack').hidden=n!=='file'||!fileData||fileData.tracks.length<2;
    $('remap').hidden=!(n==='audio'&&parsedAudio);
    $('dropzone').hidden=n==='file'&&fileData?.online;
    status('');
    updateBassHelp();attachSource();
  }
  $('importTabs').onclick=e=>{const b=e.target.closest('[data-tab]');if(b)tab(b.dataset.tab);};
  function setText(t,remember=true){
    if(remember && previous && t!==previous)stack.push(previous);
    stack=stack.slice(-50);
    previous=editor.value=t;
    review();
  }
  function saveArrangement(){
    if(!previous)return;
    // The source recording stays in one shared buffer. Keep only the
    // notation and its time map, so undo also restores the correct clip.
    stack.push({text:previous,root:draftRoot(),details,credit,syncMap,parsedAudio,
      bpm:parsedAudio?.bpm??speed(),meter:parsedAudio?.meter??$('meter').value,
      grid:parsedAudio?.grid??$('grid').value,selected});
    stack=stack.slice(-50);
  }
  function qualityReview(ns,meter,timing,pickup,rhythm){
    const help=$('qualityHelp');
    function hint(message,id,label,indices){
      const row=document.createElement('div'),msg=document.createElement('span');
      msg.textContent=message;row.append(msg);
      if(indices?.length){
        let next=0;
        const button=document.createElement('button');
        button.type='button';button.id=id;button.textContent=label;
        button.onclick=()=>{
          if(reviewTimer)return;
          const i=indices[next++%indices.length];
          selectCell(i,false);
          previewCells[i]?.scrollIntoView({block:'nearest'});
        };
        row.append(button);
      }
      help.append(row);help.hidden=false;
    }
    const [peak]=W.tempoReview.inspect(ns,meter,timing,pickup);
    if(peak)hint('第 '+peak.number+' 小节速度明显突快（约 '+Math.round(peak.bpm)+' BPM）',
      'locateTempoSpike','定位第 '+peak.number+' 小节',[peak.index]);
    const attacks=ns.filter(n=>n.m!=null&&!n.hold);
    if(rhythm.dense.length&&rhythm.fast>=3){
      const dense=new Set(rhythm.dense),indices=[];
      ns.forEach((n,i)=>{if(n.m!=null&&!n.hold&&dense.delete(n.measure))indices.push(i);});
      hint('有 '+indices.length+' 个小节音符较密，建议先从 '+rhythm.suggested+' BPM 慢练','locateDense','定位快音',indices);
    }
    // Sum fractions of the local bar across meter changes. Only a following
    // pitched note can close an internal rest, so trailing silence is ignored.
    let sounded=false,bars=0,rest=-1,pairs=0,fragment=-1,longRest=-1,emptyBars=0;
    for(let i=0;i<ns.length;i++){
      const n=ns[i];
      if(n.m!=null){
        if(longRest<0&&bars>=4-1e-6){longRest=rest;emptyBars=Math.floor(bars+1e-6);}
        sounded=true;bars=0;
      }else if(sounded){
        if(!bars)rest=i;
        bars+=n.len/W.meterLength(n.meter||meter);
      }
      if(n.m==null){
        const prior=ns[i-1];
        pairs=n.len<=.25&&prior?.m!=null&&!prior.hold&&prior.len<=.25?pairs+1:0;
        if(pairs===4&&fragment<0)fragment=i-7;
      }else if(ns[i-1]?.m!=null)pairs=0;
    }
    if(longRest>=0)hint('中段有连续 '+emptyBars+' 小节长休止（可能是器乐间奏或分轨空白）','locateLongRest','查看休止',[longRest]);
    if(fragment>=0)hint('检测到连续短促断音，若原曲连贯可试听核对或调整节奏精度','locateStaccato','定位断音',[fragment]);
    if(unverifiedOnline&&attacks.length&&attacks.length<16)
      hint('当前谱稿仅 '+attacks.length+' 个音，可能是片段或选段，请试听确认完整度。');
  }
  function review(){
    if(!box.open)return;
    reader.load(null);sourceBar.hidden=true;
    clearTimeout(reviewTimer);reviewTimer=null;
    sound.pause();
    $('noteTools').hidden=true;selected=-1;
    $('draftScore').replaceChildren();preview=[];previewCells=[];err();
    $('reviewInfo').textContent='';
    const help=$('rhythmHelp'),bass=$('bassHelp');
    $('qualityHelp').hidden=true;$('qualityHelp').replaceChildren();
    $('rangeHelp').hidden=true;$('fitDraft').textContent='适配音域';
    help.hidden=true;help.replaceChildren();
    if(bass){bass.hidden=true;bass.replaceChildren();}
    $('undoText').disabled=!stack.length;
    if(!editor.value.trim())return;
    try{
      const root=draftRoot(),meter=$('meter').value;
      const reviewed=editor.value,ns=W.parse(reviewed,root,meter,true);
      const musical=musicalData(ns),{pickup,repeat,velocities}=musical;
      const timing=W.timing.record(musical);
      const rhythm=W.rhythm.analyze(ns,meter,speed(),timing);
      preview=W.arrange(ns,0,instrument().highD,instrument().pref);
      const out=preview.filter(n=>n.m!==null&&!n.f&&!n.hold).length;
      if(out){
        $('rangeHelp').hidden=false;
        const allShift=wholeOctave();
        const lead=allShift?'点「整谱移八度」可保留音程。也可':'整谱移动仍会有 ×，可以';
        $('rangeHint').textContent=lead+'只把超出的 '+out+' 个音移到可吹的八度，节拍不变。';
        $('fitDraft').textContent=allShift?'整谱移八度':'查看音域';
      }
      const items=[ns.length+' 个音符与休止符','1 = '+W.pitchName(root),out?'超音域 '+out+' 个音':'均在音域内'];
      if(pickup)items.push('保留弱起');
      if(velocities)items.push(syncMap?.kind==='audio'?'按录音强弱演奏':'保留逐音力度');
      if(timing)items.push(timing[1]==='source'?'跟随原声时间':timing[2].length>2?'保留曲中变速':W.timing.info({timing}).name);
      else if(details.timing)items.push('节奏已改，按上方速度播放');
      if(rhythm.fast)items.push('快音可从 '+rhythm.suggested+' BPM 练起');
      if(rhythm.issues.length){
        const [measure,len]=rhythm.issues[0],signature=ns.find(n=>n.measure===measure)?.meter||meter;
        const target=W.meterLength(signature);
        const fix=W.rhythm.correction(ns,meter,measure,root);
        const label='第 '+(measure-Number(pickup))+' 小节';
        help.hidden=false;
        const msg=document.createElement('span');
        msg.textContent=label+' 有 '+len+' 拍，按 '+signature+' 应为 '+target+' 拍。'+(rhythm.issues.length>1?'共 '+rhythm.issues.length+' 处待核对。':'')+'变拍可在小节开头标注，如 [2/4]。';
        help.append(msg);
        if(fix){
          const action=document.createElement('button');action.type='button';
          action.textContent=fix.detail;action.title='只改这一个小节，可撤销';
          action.onclick=()=>{
            if(!box.open||editor.value!==reviewed)return;
            setText(fix.src);status('已调整'+label+'，可以试听或撤销。');
            const at=preview.findIndex(n=>n.measure===measure);
            const el=previewCells[at];if(el)el.scrollIntoView({block:'nearest'});
          };
          help.append(action);
        }
      }
      items.push('点下方音符试听和校对');
      $('reviewInfo').textContent=items.join(' · ');
      tokenPositions=ns.map(n=>n.span);
      draftWidth=$('draftScore').clientWidth;
      previewCells=W.score.render($('draftScore'),preview,{root,mode:'number',meter,zoom:94,pickup,repeat});
      qualityReview(ns,meter,timing,pickup,rhythm);
      $('draftScore').scrollTop=0;
      updateBassHelp();attachSource();
    }catch(e){err(e.message);}
  }
  // Match each note to the audio or the scanned row. Pitch-only corrections
  // keep this map. Structural edits never play an unrelated part of a song.
  function clockShape(ns){return ns.map(n=>W.formatLen(n.len)+(n.bar?'|':'')).join(' ');}
  function sourceShape(ns){
    return clockShape(ns)+'/'+ns.map(n=>n.m===null?'r':n.hold?'t':'n').join('');
  }
  function updateBassHelp(){
    const el=$('bassHelp');
    if(!el)return;
    el.hidden=true;el.replaceChildren();
    if(active!=='audio'||!parsedAudio||parsedAudio.mode==='solo')return;
    if(!syncMap||syncMap.kind!=='audio'||syncMap.shape!==sourceShape(preview))return;
    const candidates=W.audioReview.reviewCandidates(parsedAudio.notes,preview,syncMap.data,syncMap.restSpans)
      .filter(c=>parsedAudio.mode!=='low'||!c.bass);
    const suspects=candidates.map(c=>c.k);
    if(!suspects.length)return;
    el.hidden=false;
    const msg=document.createElement('span');
    const bass=candidates.filter(c=>c.bass).length,soft=suspects.length-bass;
    msg.textContent=(bass?'有 '+bass+' 处低音跳进，也可能是正常低音。':'')+
      (soft?'有 '+soft+' 个较轻的单音，可能来自伴奏。':'')+'听原声确认是伴奏后，可点「改为休止」。';
    const btn=document.createElement('button');
    btn.type='button';btn.id='checkBass';
    btn.textContent='逐个核对';
    btn.onclick=()=>{
      if(!box.open||!suspects.length)return;
      const cur=selected>=0?spanAt(selected).a:-1;
      const next=suspects.find(k=>k>cur)??suspects[0];
      selectCell(next);
    };
    el.append(msg,btn);
  }
  function rememberSource(kind,data,offset=0,restSpans){
    syncMap=preview.length&&Array.isArray(data)&&preview.length===data.length?
      {kind,data,offset,restSpans,shape:sourceShape(preview)}:null;
    attachSource();
  }
  function spanAt(index){
    if(preview[index]?.m===null&&syncMap?.restSpans?.size&&syncMap.shape===sourceShape(preview)){
      for(const [a,b] of syncMap.restSpans)if(a<=index&&index<=b)return {a,b};
    }
    let a=index,b=index;
    while(a>0&&preview[a].hold)a--;
    while(b+1<preview.length&&preview[b].tie)b++;
    return {a,b};
  }
  function photoDetail(item){
    const frame=$('originalNote'),photo=$('photo');
    frame.hidden=!item;
    if(!item)return;
    const h=clamp((item.h||photo.width*.022)*4.4,30,photo.height);
    const w=h*frame.width/frame.height;
    const x=item.x+photoResult.crop.x,y=item.y+photoResult.crop.y;
    const g=frame.getContext('2d');
    g.fillStyle='white';g.fillRect(0,0,frame.width,frame.height);
    g.drawImage(photo,x-w/2,y-h/2,w,h,0,0,frame.width,frame.height);
    g.strokeStyle='#db5a19';g.lineWidth=4;
    g.strokeRect(259,34,42,46);
  }
  function phraseState(on){
    $('draftPhrase').innerHTML=icon(on?'pause':'play')+(on?'停止':'听这一句');
    $('draftPhrase').setAttribute('aria-pressed',String(on));
  }
  function stopClips(){
    reader.stop();sound.pause();$('original').pause();clearInterval(cutTimer);W.sound.stopPreview();
  }
  function selectCell(j,listen=true){
    const n=preview[j],cell=previewCells[j];if(!n||!cell)return;
    stopClips();selected=j;
    if(!sourceBar.hidden)sourceControls();
    if(listen&&n.m!=null)W.sound.testTone(n.m,app.prefs.sound);
    previewCells.forEach(el=>el.classList.toggle('selected',el===cell));
    if(tokenPositions[j]){
      const [a,b]=tokenPositions[j];
      editor.setSelectionRange(a,b);
      editor.scrollTop=editor.scrollHeight*a/Math.max(editor.value.length,1)-editor.clientHeight*.5;
    }
    const {a,b}=spanAt(j);
    const measure=n.measure-Number(W.hasPickup(preview,$('meter').value));
    const bar=measure?'第 '+measure+' 小节':'弱起';
    const label=n.m===null?'休止':W.pitchName(n.m)+' · '+W.fingering(n.f);
    const length=preview[b].beat+preview[b].len-preview[a].beat;
    $('noteTools').hidden=false;
    $('draftPitch').textContent=bar+'　'+label;
    $('priorDraft').disabled=j===0;$('nextDraft').disabled=j+1===preview.length;
    $('draftTone').disabled=n.m===null;
    $('undoPitch').disabled=!stack.length;
    const matching=syncMap&&syncMap.shape===sourceShape(preview);
    const audio=matching&&audioData&&syncMap.kind==='audio';
    $('sourceTone').hidden=!audio;
    $('restDraft').hidden=!audio;
    $('restDraft').disabled=n.m===null||!preview.some((x,i)=>x.m!=null&&(i<a||i>b));
    photoDetail(matching&&photoResult&&syncMap.kind==='photo'?syncMap.data[j]:null);
    const tenth=audio?Math.round((syncMap.offset+syncMap.data[a][0])*10):0;
    const hint=$('draftHint');
    hint.textContent=(a===b?'':n.m===null?'跨小节休止，共 ':'连音一起调整，共 ')+(+length.toFixed(3))+' 拍';
    if(audio){
      const stamp=document.createElement('span');
      stamp.textContent='原声 '+W.toClock(tenth/10)+'.'+tenth%10;
      hint.append(stamp);
    }
    for(const btn of $('noteTools').querySelectorAll('[data-correct]')){
      const next=n.m+Number(btn.dataset.correct);
      btn.disabled=n.m===null||next<0||next>127||Math.abs(Math.floor((next-draftRoot())/12))>6;
    }
    phraseState(false);
    revealDraft(j);
  }
  function revealDraft(index){
    const cell=previewCells[index];if(!cell)return;
    const pane=$('draftScore'),top=pane.getBoundingClientRect(),r=cell.getBoundingClientRect();
    if(r.top<top.top||r.bottom>top.bottom)pane.scrollTop+=r.top-top.top-18;
    const scroll=box.querySelector('.import-body'),viewport=scroll.getBoundingClientRect();
    const bottom=$('noteTools').hidden?cell.getBoundingClientRect().bottom:$('noteTools').getBoundingClientRect().bottom;
    const first=cell.getBoundingClientRect().top;
    if(bottom>viewport.bottom-3)scroll.scrollTop+=bottom-viewport.bottom+3;
    else if(first<viewport.top&&bottom-first<viewport.height-6)scroll.scrollTop+=first-viewport.top-3;
  }
  // Rotate or resize while comparing a note. Reflow without restarting audio,
  // changing the imported notation, losing the highlighted cell or re-scanning.
  const watchDraft=new ResizeObserver(()=>{
    const width=$('draftScore').clientWidth;
    if(!box.open||!preview.length||!width||Math.abs(width-draftWidth)<2)return;
    clearTimeout(resizePreview);
    resizePreview=setTimeout(()=>{
      if(!box.open||!preview.length||reviewTimer)return;
      const area=$('draftScore'),width=area.clientWidth;
      if(!width||Math.abs(width-draftWidth)<2)return;
      draftWidth=width;
      const {pickup,repeat}=musicalData(preview);
      sourceRows.stop(true);
      previewCells=W.score.render(area,preview,{root:draftRoot(),mode:'number',meter:$('meter').value,zoom:94,pickup,repeat});
      if(reader.index>=0){showSourceNote(reader.index);return;}
      const current=sound.playing?sound.current:selected;
      if(previewCells[current]){
        previewCells[current].classList.add('selected');revealDraft(current);
      }
    },65);
  });
  watchDraft.observe($('draftScore'));
  $('draftScore').onclick=e=>{
    const cell=e.target.closest('[data-i]');if(!cell)return;
    const next=+cell.dataset.i;
    if(reviewTimer)review();
    selectCell(next);
  };
  $('priorDraft').onclick=()=>selectCell(selected-1);
  $('nextDraft').onclick=()=>selectCell(selected+1);
  $('draftTone').onclick=()=>selectCell(selected);
  $('restDraft').onclick=()=>{
    if(selected<0||$('restDraft').disabled||!audioData||syncMap?.kind!=='audio'||
       syncMap.shape!==sourceShape(preview)||preview[selected]?.m==null)return;
    const j=selected,{a,b}=spanAt(j);
    const text=W.serialize(preview.map((n,i)=>i>=a&&i<=b?{...n,degree:'0',tie:false}:n));
    let ns;
    try{ns=W.parse(text,draftRoot(),$('meter').value);}catch(e){err(e.message);return;}
    // Preserve the per-cell time ranges and bar lines. A tied note may
    // occupy multiple cells, but has only one attack in the original take.
    const restSpans=new Map(syncMap.restSpans);
    restSpans.set(a,b);
    stopClips();saveArrangement();
    syncMap={...syncMap,shape:sourceShape(ns),restSpans};
    setText(text,false);selectCell(j,false);
    status('已改为等长休止，后面的音仍对齐原声。可点「撤销修改」恢复。');
  };
  $('sourceTone').onclick=()=>{
    if(!audioData||syncMap?.kind!=='audio'||selected<0||syncMap.shape!==sourceShape(preview))return;
    stopClips();
    const {a,b}=spanAt(selected),start=syncMap.offset+syncMap.data[a][0],end=syncMap.offset+syncMap.data[b][1];
    const margin=clamp((.55-end+start)/2,.03,.25);
    W.sound.testClip(audioData,Math.max(syncMap.offset,start-margin),Math.min(end+margin,start+8));
  };
  $('draftPhrase').onclick=()=>{
    if(selected<0)return;
    if(localPhrase){sound.pause();return;}
    stopClips();
    const center=spanAt(selected);
    const a=spanAt(Math.max(0,center.a-2)).a,b=spanAt(Math.min(preview.length-1,center.b+2)).b;
    const p=app.prefs,song=musicalData(preview);
    sound.set(preview,{a,b,bpm:speed(),song,pickup:song.pickup,sound:p.sound,expressive:p.expressive,
      lead:p.lead||88,backing:0,metro:false,meter:$('meter').value,root:draftRoot()});
    sound.seek(0,false);localPhrase=true;phraseState(true);sound.play(false);
  };
  $('noteTools').querySelector('.draft-actions').onclick=e=>{
    const btn=e.target.closest('[data-correct]');if(!btn||selected<0||btn.disabled)return;
    const j=selected,{a,b}=spanAt(j),root=draftRoot(),shift=Number(btn.dataset.correct);
    const revised=preview.map((n,i)=>i>=a&&i<=b?{...n,degree:W.degree(n.m+shift,root)}:n);
    const text=W.serialize(revised);
    try{W.parse(text,root,$('meter').value);}catch(e){err(e.message);return;}
    setText(text);selectCell(j);
  };
  $('audition').onclick=()=>{
    if(sound.playing){sound.pause();return;}
    review();if(!preview.length)return err($('err').textContent||'请先输入旋律。');
    $('original').pause();W.sound.stopPreview();
    const p=app.prefs;
    const song=musicalData(preview);
    sound.set(preview,{bpm:speed(),song,pickup:song.pickup,repeat:song.repeat,gentle:song.reference==='sky',sound:p.sound,expressive:p.expressive,lead:p.lead,backing:p.backing,metro:false,meter:$('meter').value,root:draftRoot()});
    sound.seek(0,false);sound.play();$('audition').innerHTML=icon('pause')+'暂停';
  };
  $('undoText').onclick=$('undoPitch').onclick=()=>{
    if(!stack.length)return;
    let j=selected;
    const last=stack.pop();
    if(typeof last==='string')setText(last,false);
    else{
      const oldNotes=parsedAudio?.notes;
      j=last.selected;
      ({details,credit,syncMap,parsedAudio}=last);
      setRoot(last.root);
      $('meter').value=last.meter;$('speed').value=last.bpm;$('grid').value=last.grid;
      $('remap').hidden=!(active==='audio'&&parsedAudio);
      setText(last.text,false);
      if(oldNotes!==parsedAudio?.notes){
        resetMatch();
        if(parsedAudio&&active==='audio'){
          $('from').value=parsedAudio.startOffset;$('to').value=parsedAudio.endOffset;
          $('engine').value=parsedAudio.mode;drawWave();
          findMelody(parsedAudio.notes);
        }
      }
      status('已撤销，恢复到上一次排谱。');
    }
    if(j>=0&&preview.length)selectCell(Math.min(j,preview.length-1),false);
  };
  editor.oninput=()=>{if(editor.value!==previous){stack.push(previous);previous=editor.value;stack=stack.slice(-50);}
    reader.load(null);sourceBar.hidden=true;
    selected=-1;$('noteTools').hidden=true;
    clearTimeout(reviewTimer);sound.pause();reviewTimer=setTimeout(review,200);};
  for(const k of ['meter','octave','key','speed'])$(k).onchange=review;
  const pad=[...'12345670','|','-','#','b',"' ",',','/','.','~','退格'];
  $('keypad').innerHTML=pad.map((k,i)=>'<button class="'+(i>9?'wide-key':'')+'" data-index="'+i+'">'+esc(['升 ♯','降 ♭','高音','低音','减时','附点','连音','退格'][i-10]||k)+'</button>').join('');
  $('keypad').onclick=e=>{
    let b=e.target.closest('button');if(!b)return;
    let k=pad[+b.dataset.index].trim(),l=editor.selectionStart,r=editor.selectionEnd;
    const left=editor.value.slice(0,l),right=editor.value.slice(r);
    let a=left.trimEnd();
    if(k==='退格')a=l===r?a.replace(/[^\s]*$/,'').trimEnd():a;
    else if("' , / . ~".split(' ').includes(k)){
      if(l!==r)a+=editor.value.slice(l,r);
      if(!a)return;
      if(k==="'"||k===',')a=a.replace(/(\d[',]*)([./~]*)$/,(_,head,end)=>head+k+end);
      else a+=k;
    }else a+=(!a||/[#b]$/.test(a)?'':' ')+k;
    const m=a.length;
    setText(a+(right?' '+right.trimStart():''));
    editor.focus({preventScroll:true});editor.setSelectionRange(m,m);
  };
  function wholeOctave(){
    const {highD}=instrument(),{byPitch}=W.holes(highD);
    const d=W.fit(preview,highD,true);
    return preview.every(n=>n.m==null||byPitch[n.m+d])?d:0;
  }
  $('findOutside').onclick=()=>{
    if(reviewTimer)review();
    const out=preview.map((n,i)=>n.m!==null&&!n.f&&!n.hold?i:-1).filter(i=>i>=0);
    if(out.length)selectCell(out.find(i=>i>selected)??out[0]);
  };
  $('fitOutside').onclick=()=>{
    if(reviewTimer)review();
    const {pitches,changes}=W.octaveFit.plan(preview,instrument().highD);
    if(!changes.length)return;
    const root=draftRoot();
    const text=W.serialize(preview.map((n,i)=>n.m===pitches[i]?n:{...n,degree:W.degree(pitches[i],root)}));
    try{W.parse(text,root,$('meter').value);}catch(e){err(e.message);return;}
    stopClips();saveArrangement();setText(text,false);
    selectCell(changes[0].index,false);
    status('已单独调整 '+changes.length+' 个音的八度。可试听或撤销。');
  };
  function fitDraft(){
    if(reviewTimer)review();
    if(!preview.length)return;
    const m=draftRoot(),diff=wholeOctave();
    if(!diff){
      if(!$('rangeHelp').hidden)$('rangeHelp').scrollIntoView({block:'nearest'});
      else status('所有音都能在这把口琴上吹奏。');
      return;
    }
    stopClips();saveArrangement();
    if(m+diff>=36&&m+diff<=107){setRoot(m+diff);review();}
    else {
      const shifted=preview.map(n=>({...n,degree:W.degree(n.m===null?null:n.m+diff,60)}));
      setRoot(60);setText(W.serialize(shifted),false);
    }
    status('整谱已移'+(diff>0?'高':'低')+Math.abs(diff/12)+' 个八度，保留原调。可撤销。');
  }
  $('fitDraft').onclick=fitDraft;
  function commit(copy=false) {
    if(task||W.scanning){err('请等识别结束或先停止识别。');return;}
    review();if(!preview.length){err($('err').textContent||'请先输入或导入曲谱。');return;}
    const edition=unverifiedOnline?'自存参考谱':fileData?.edition||details.edition;
    const data={...musicalData(preview),...(edition?{edition}:{}),name:$('name').value.trim()||'我的练习曲',author:$('author').value.trim(),src:editor.value.trim(),root:draftRoot(),bpm:speed(),meter:$('meter').value,source:credit};
    if(edited?.user&&!copy)data.id=edited.id;
    else if(edited?.name===data.name)data.name+=' · 副本';
    try{app.commit(data);baseline=draftSnapshot();box.close();}catch(e){err(e.message);}
  }
  $('save').onclick=()=>commit(false);$('copySong').onclick=()=>commit(true);
  $('tryDraft').onclick=()=>{
    if(task||W.scanning){err('请等识别结束或先停止识别。');return;}
    review();if(!preview.length){err($('err').textContent||'请先输入或导入曲谱。');return;}
    const data={...musicalData(preview),name:$('name').value.trim()||'参考练习曲',author:$('author').value.trim(),src:editor.value.trim(),root:draftRoot(),bpm:speed(),meter:$('meter').value,source:credit};
    const back=$('reselectOnline');
    try{
      baseline=draftSnapshot();box.close();
      app.previewSong(data,{unverified:unverifiedOnline,returnToSearch:back.hidden?null:back.onclick});
    }catch(e){err(e.message);}
  };
  function resetSources(){
    releaseMic();resetMatch();stopAudioTask();
    reloadTask?.abort();reloadTask=null;onlineSelection=null;unverifiedOnline=false;
    $('chooseEdition').hidden=true;$('editionSelect').replaceChildren();
    $('editionSelect').onchange=null;$('editionSelect').disabled=false;
    if($('reloadMidi')){$('reloadMidi').hidden=true;$('reloadMidi').textContent='从源站重读';}
    if($('tryDraft'))$('tryDraft').hidden=true;
    reader.load(null);sourceBar.hidden=true;
    details={};syncMap=null;credit='';fileData=null;
    sound.pause();W.sound.stopPreview();
    clearTimeout(resizePreview);clearTimeout(reviewTimer);reviewTimer=null;
    selected=-1;
    $('original').pause();$('original').removeAttribute('src');$('original').load();
    if(objectURL)URL.revokeObjectURL(objectURL);objectURL=null;
    picture?.close?.();picture=selection=photoResult=audioData=parsedAudio=null;
    $('photo').width=$('photo').height=1;
    W.scanning=false;clearInterval(cutTimer);
    for(const id of ['photoTools','audioTools','chooseTrack','remap','audioProgress'])$(id).hidden=true;
    if($('bassHelp')){$('bassHelp').hidden=true;$('bassHelp').replaceChildren();}
    $('imageLabel').textContent='选择、拖入或粘贴谱图';$('audioLabel').textContent='选择或拖入一段音频';
    trace=photoStart=waveStart=null;rotated=0;W.lastImage=null;
    $('track').replaceChildren();
  }
  function clear(){
    importCredit=null;
    if(held)holdDraft(false);
    generation++;draftWidth=0;preview=[];previewCells=[];tokenPositions=[];
    resetSources();
    for(const id of ['file','imageFile','audioFile'])$(id).value='';
    $('ocrMode').value='auto';$('estimate').checked=true;
    editor.value='';previous='';stack=[];status('');err();
    baseline=draftSnapshot();
  }
  box.addEventListener('cancel',e=>{
    if(!confirmDiscard('关闭将放弃当前修改。确定放弃吗？'))e.preventDefault();
  });
  box.addEventListener('click',e=>{
    if(e.target.closest('[data-close]')&&!confirmDiscard('关闭将放弃当前修改。确定放弃吗？')){
      e.preventDefault();e.stopPropagation();
    }
  },true);
  box.addEventListener('close',()=>{if(!box.open){releaseMic();if(!held)clear();}});
  window.addEventListener('pagehide',releaseMic);
  window.addEventListener('beforeunload',e=>{
    if(held||isDirty()||(box.open&&parsedAudio)){e.preventDefault();e.returnValue='';}
  });
  function confirmDiscard(msg='当前有未保存的识别稿或修改，确定放弃吗？',defer=false){
    if(!held&&!isDirty())return true;
    if(!confirm(msg))return false;
    if(defer)return true;
    baseline=draftSnapshot();
    if(held)holdDraft(false);
    return true;
  }
  function open(song=null,which='image',title='') {
    if(!confirmDiscard())return false;
    app.player.pause();clear();
    const fromTrial=!!(song?.temp||song?.unverified);
    edited=fromTrial?null:song;
    unverifiedOnline=!!song?.unverified;
    credit=song?.source||'';
    readScroll.checked=app.prefs.autoScroll!==false;
    if(song)details={...song,id:fromTrial?undefined:song.id,timing:W.timing.record(song),
      edition:fromTrial&&!unverifiedOnline?'公版老谱':song.edition,
      reference:fromTrial?undefined:(song.user?song.reference:song.id),
      shape:clockShape(W.parse(song.src,song.root,song.meter))};
    $('importTitle').textContent=fromTrial?(unverifiedOnline?'参考谱校对（未校对）':'公版老谱校对'):song?'编辑曲谱':'导入转谱';
    $('name').value=song?.name||title;$('author').value=song?.author||'';
    $('speed').value=song?.bpm||90;$('meter').value=song?.meter||'4/4';setRoot(song?.root??60);
    $('save').textContent=fromTrial?'确认存入「我的」':song?.user?'保存修改':song?'另存并练习':'保存并练习';
    $('tryDraft').hidden=!fromTrial;
    $('copySong').hidden=!song?.user;
    $('importTabs').hidden=!!song;$('reselectOnline').hidden=true;$('reloadMidi').hidden=true;
    if(fromTrial&&song.returnToSearch){
      $('reselectOnline').onclick=song.returnToSearch;$('reselectOnline').hidden=false;
    }
    tab(which);box.showModal();
    setText(song?.src||'',false);
    if(song?.repeat)status('保留一、二房反复。若改动小节，请核对反复位置。');
    box.querySelector('.dialog-body').scrollTop=0;
    baseline=draftSnapshot();
    return true;
  }
  function pickTrack() {
    if(!fileData)return;
    trackIndex=$('track').selectedIndex;
    syncMap=null;
    const t=fileData.tracks[$('track').selectedIndex]||fileData.tracks[0];
    details={velocities:t.velocities,reference:t.reference,repeat:t.repeat,instrument:t.instrument,timing:t.timing};
    if(t.timing)details.shape=clockShape(W.parse(t.text,t.root,t.meter));
    $('meter').value=t.meter;setRoot(t.root);$('speed').value=t.bpm;
    const rawSource=t.source||'';
    credit=unverifiedOnline&&!/仅供参考/.test(rawSource)?'未校对参考谱，仅供参考。'+rawSource:rawSource;
    $('author').value=fileData.author||'';
    setText(t.text);status(credit);
    baseline=draftSnapshot();
  }
  function loadTracks(data,fallback) {
    fileData=data;tab('file');
    $('name').value=data.title||fallback||'我的乐谱';
    $('track').replaceChildren(...data.tracks.map(t=>new Option(t.name)));
    $('chooseTrack').hidden=data.tracks.length<2;pickTrack();
  }
  $('track').onchange=()=>{
    if(!confirmDiscard('切换音轨将放弃手动修改。确定切换吗？')){
      $('track').selectedIndex=trackIndex;return;
    }
    pickTrack();
  };
  function drawPhoto(){
    if(!picture)return;
    const c=$('photo'),ctx=c.getContext('2d',{willReadFrequently:true});
    const w=rotated%2?picture.height:picture.width,h=rotated%2?picture.width:picture.height;
    // Tall phone screenshots need their horizontal resolution for octave dots
    // and beams. Budget by area, with a separate browser canvas side limit.
    const k=Math.min(1,2300/w,15000/h,Math.sqrt(12000000/(w*h)));
    c.width=Math.max(1,Math.round(w*k));c.height=Math.max(1,Math.round(h*k));
    ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);
    ctx.save();ctx.translate(c.width/2,c.height/2);ctx.rotate(rotated*Math.PI/2);ctx.scale(k,k);
    ctx.drawImage(picture,-picture.width/2,-picture.height/2);ctx.restore();
    if(photoResult){
      const offset=photoResult.crop;
      ctx.lineWidth=Math.max(1,c.width/950);
      for(const row of photoResult.rows)for(const d of row) {
        if(d.c==='-')continue;
        ctx.strokeStyle=d.q<.75?'#e48326':'#1b9964';
        const w=d.w||c.width*.012,h=d.h||w;
        ctx.strokeRect(d.x-w*.5-3+offset.x,d.y-h*.5-3+offset.y,w+6,h+6);
      }
    }
    const sel=trace||selection;
    if(sel){
      const {x,y,w,h}=sel;
      ctx.fillStyle='#123a3740';ctx.beginPath();ctx.rect(0,0,c.width,c.height);ctx.rect(x,y,w,h);ctx.fill('evenodd');
      ctx.lineWidth=Math.max(2,c.width*.002);ctx.strokeStyle='#df721e';ctx.strokeRect(x,y,w,h);
    }
  }
  function suggestCatalog(message){
    const name=$('name').value.replace(/(\.jpe?g|\.png)$/i,'').replace(/[\s_.《》-]+/g,'').toLowerCase();
    const alternatives=name.length<2?[]:W.library.filter(s=>s.name.replace(/[\s_.《》-]+/g,'').toLowerCase()===name);
    status(message,true);
    if(!alternatives.length)return;
    $('importStatus').insertAdjacentHTML('beforeend','<p>曲库有同名谱。以下按文件名匹配，未从此图读取音符。</p><div id="suggestions" class="inline options"></div>');
    for(const song of alternatives){
      const b=document.createElement('button');
      b.textContent='打开《'+song.name+'》 · '+song.author;
      b.onclick=()=>{if(!confirmDiscard())return;box.close();app.view('practice');app.selectSong(song.id);};
      $('suggestions').append(b);
    }
  }
  async function scan(auto=false) {
    if(!picture)return;
    if(!auto&&!confirmDiscard('重新识别会替换手改的曲谱。确定继续吗？'))return;
    W.scanning=true;photoResult=W.lastImage=syncMap=null;
    const id=generation;
    drawPhoto();status('正在定位谱行和音符…');
    await new Promise(r=>setTimeout(r,32));
    if(id!==generation||!box.open||active!=='image')return;
    if(isDirty()){W.scanning=false;review();status('已保留手动修改，未替换曲谱。');return;}
    try{
      const c=$('photo'),g=c.getContext('2d',{willReadFrequently:true});
      const cut=selection||{x:0,y:0,w:c.width,h:c.height};
      const keptSelection=selection;
      selection=null;drawPhoto();selection=keptSelection;
      if(cut.w<150||cut.h<36){
        const message='当前图片区域仅 '+cut.w+' × '+cut.h+' 像素，无法可靠识别。请选原图，建议谱面宽度 800 像素以上。';
        W.lastImage={error:message};suggestCatalog(message);return;
      }
      const image=g.getImageData(cut.x,cut.y,cut.w,cut.h);
      const mode=$('ocrMode').value;
      const r=W.vision.analyze(image,{mode,key:!auto&&mode==='staff'?$('key').selectedIndex:undefined});
      if(!r.text.trim())throw Error('没有找到清晰的音符。请截取谱行，或选择另一种识别方式。');
      r.crop=cut;
      W.lastImage=photoResult=r;drawPhoto();
      setRoot(60+(r.key??$('key').selectedIndex)+12*r.base);
      if(r.meter&&[...$('meter').options].some(x=>x.value===r.meter))$('meter').value=r.meter;
      let check=r.rows.flat().filter(n=>n.c!=='-'&&n.q<.75).length;
      let count=r.rows.flat().filter(n=>n.c!=='-').length;
      let s='已读 '+r.rows.length+' 行，'+count+' 个音符与休止符。';
      if(check)s+='请重点核对 '+check+' 个橙框。';
      if(r.key==null)s+='请确认调号。';
      if(!r.staves.length)s+='没有五线谱参照，需确认八度。';
      if(r.mode==='staff')s+='纯五线谱为初稿，请核对调号、时值、连音与休止。';
      const canonical=safeCanonical(r.text);
      // Matching is only a convenience for a complete, note-for-note read.
      // Never substitute notes on the basis of an image filename.
      details={};
      const same=canonical&&W.library.find(song=>{
        if(song.root!==draftRoot()||r.meter&&song.meter!==r.meter)return false;
        return W.serialize(W.parse(song.src,song.root,song.meter))===canonical;
      });
      const match=same||canonical&&W.library.find(song=>song.original&&song.root===draftRoot()&&
        W.serialize(W.parse(song.original,song.root,song.meter))===canonical);
      if(match){
        $('name').value=match.name;$('author').value=match.author;$('speed').value=match.bpm;
        if(!r.meter)$('meter').value=match.meter;
        s+='旋律与《'+match.name+'》谱图一致。';
        if(same){
          details={id:same.id,reference:same.id,repeat:same.repeat};
          s+=same.repeat?'已匹配曲库伴奏和一、二房反复。':'已匹配曲库伴奏。';
        }
      }
      credit=(r.mode==='staff'?'五线谱':'简谱')+'图片识别稿 · 保存前请校对。';
      setText(r.text);rememberSource('photo',r.rows.flat().filter(n=>n.c!=='-'));status(s);
      baseline=draftSnapshot();
    }catch(e){if(id===generation&&box.open&&active==='image'){suggestCatalog(e.message);W.lastImage={error:e.message};}}
    finally{if(id===generation)W.scanning=false;}
  }
  function safeCanonical(s){try{return W.serialize(W.parse(s,draftRoot(),$('meter').value));}catch{return '';}}
  const photoPoint=e=>{
    const c=$('photo'),r=c.getBoundingClientRect();
    return {x:Math.round(clamp((e.clientX-r.left)/r.width,0,1)*c.width),y:Math.round(clamp((e.clientY-r.top)/r.height,0,1)*c.height)};
  };
  let photoStart;
  $('photo').onpointerdown=e=>{
    if(W.scanning)return;photoStart=photoPoint(e);$('photo').setPointerCapture(e.pointerId);
  };
  $('photo').onpointermove=e=>{
    if(!photoStart)return;let cur=photoPoint(e);
    trace={x:Math.min(cur.x,photoStart.x),y:Math.min(cur.y,photoStart.y),w:Math.abs(cur.x-photoStart.x),h:Math.abs(cur.y-photoStart.y)};
    drawPhoto();
  };
  $('photo').onpointerup=$('photo').onpointercancel=()=>{
    if(trace&&trace.w>42&&trace.h>22)selection=trace;
    photoStart=trace=null;drawPhoto();
  };
  $('rotate').onclick=()=>{rotated=(rotated+1)%4;selection=photoResult=null;drawPhoto();};
  $('uncrop').onclick=()=>{selection=photoResult=null;drawPhoto();};
  $('rescan').onclick=()=>scan();

  function audioRange(){
    const dur=(audioData?.length||0)/22050;
    const from=clamp(Number($('from').value)||0,0,dur),to=clamp(Number($('to').value)||dur,0,dur);
    return [from,to,dur];
  }
  function drawWave(){
    if(!audioData)return;
    const c=$('waveform'),g=c.getContext('2d'),w=c.width,h=c.height;
    const [a,b,dur]=audioRange();g.clearRect(0,0,w,h);
    g.fillStyle='#dbece2';g.fillRect(a/dur*w,0,(b-a)/dur*w,h);
    const col=audioData.length/w;
    for(let x=0;x<w;x++){
      let max=0;
      for(let j=Math.floor(x*col);j<(x+1)*col;j+=Math.max(1,Math.floor(col/100)))max=Math.max(max,Math.abs(audioData[j]||0));
      g.fillStyle=x/w*dur>=a&&x/w*dur<=b?'#246d57':'#a1aca3';
      const size=clamp(Math.sqrt(max),.03,1)*h*.9;
      g.fillRect(x,(h-size)/2,1,size);
    }
    g.fillStyle='#e7793a';g.fillRect($('original').currentTime/dur*w,0,2,h);
  }
  let waveStart=null;
  function seconds(e){
    const c=$('waveform'),r=c.getBoundingClientRect();return Math.round(clamp((e.clientX-r.left)/r.width,0,1)*audioRange()[2]*10)/10;
  }
  $('waveform').onpointerdown=e=>{waveStart=seconds(e);$('waveform').setPointerCapture(e.pointerId);};
  $('waveform').onpointermove=e=>{
    if(waveStart==null)return;
    stopForEdit();
    const sec=seconds(e);
    $('from').value=Math.min(waveStart,sec);$('to').value=Math.max(waveStart,sec);
    drawWave();
  };
  $('waveform').onpointerup=$('waveform').onpointercancel=()=>waveStart=null;
  $('from').oninput=$('to').oninput=$('original').ontimeupdate=drawWave;
  $('original').onplay=()=>{sound.pause();W.sound.stopPreview();};
  $('fullAudio').onclick=()=>{$('from').value=0;$('to').value=Math.ceil(audioRange()[2]*10)/10;drawWave();};
  $('slice').onclick=()=>{
    const [a,b]=audioRange(),el=$('original');
    if(reader.state!=='idle'){reader.stop();return;}
    if(!el.paused){el.pause();return;}
    clearInterval(cutTimer);el.currentTime=a;
    el.play().catch(()=>status('浏览器无法试听该格式。',true));
    cutTimer=setInterval(()=>{if(el.currentTime>=b)el.pause();if(el.paused)clearInterval(cutTimer);},40);
  };
  function useAudio(data,take,kept=null) {
    const root=kept?draftRoot():60,text=kept?.text??data.text;
    const ns=W.parse(text,root,$('meter').value);
    const remapping=take.notes===parsedAudio?.notes;
    if(previous&&(text!==previous||!remapping||parsedAudio.bpm!==data.bpm||
      parsedAudio.meter!==$('meter').value||parsedAudio.grid!==$('grid').value))saveArrangement();
    parsedAudio={...take,bpm:data.bpm,meter:$('meter').value,grid:$('grid').value};
    details={timing:data.timing,shape:clockShape(ns)};
    syncMap={kind:'audio',data:data.ranges,offset:parsedAudio.startOffset||0,
      restSpans:kept?.restSpans,shape:sourceShape(ns)};
    $('speed').value=data.bpm;setRoot(root);setText(text,false);
    $('remap').hidden=false;
    credit='音频提取的单声部旋律。';
    status('提取到 '+parsedAudio.notes.length+' 个音，'+
      (data.estimatedBpm?'对照曲库谱测得录音约 ':'当前 ')+data.bpm+' BPM。'+
      (data.timing?'按录音中的起音时间播放。':'')+
      (parsedAudio.notes[0]?.velocity!=null?'已估算逐音强弱。':'')+
      (kept?.restSpans?.size?'已保留 '+kept.restSpans.size+' 处手动休止。':'')+
      (kept?.changes?'已保留 '+kept.changes+' 个音的音高调整。':
        remapping&&!kept?'音符结构有变，已按识别结果重排，可点「撤销」还原。':
        data.shift?'已整体移'+(data.shift>0?'高':'低')+' '+Math.abs(data.shift/12)+' 个八度。':'')+
      '点预览里的音符可对照原声，检查音高和节奏。');
    if(!remapping){
      // The analyzer supplies pitches and rhythm, never a title or performer.
      // A rename made before (or during) recognition is still a user edit.
      const [title,author]=JSON.parse(baseline);
      baseline=draftSnapshot(title,author);
    }
  }
  $('remap').onclick=()=>{
    if(!parsedAudio||task)return;
    try{
      if(reviewTimer)review();
      const ns=parsedAudio.notes,meter=$('meter').value;
      const data=W.audio.quantize(ns,speed(),meter,+$('grid').value);
      const kept=syncMap?.kind==='audio'&&syncMap.shape===sourceShape(preview)
        ?W.audioReview.revoice(ns,preview,syncMap.data,data,meter,draftRoot(),syncMap.restSpans):null;
      useAudio(data,parsedAudio,kept);
    }
    catch(e){status(e.message,true);}
  };
  async function analyzeAudio(){
    if(task){stopAudioTask('已停止识别。');return;}
    if(!audioData)return;
    const [start,end]=audioRange();
    if(end-start<.15){status('请检查起止时间，片段至少长 0.15 秒。',true);return;}
    resetMatch();
    stopClips();
    const work=task=new AbortController(),pb=$('audioProgress');
    const mode=$('engine').value,auto=$('estimate').checked,meter=$('meter').value,division=+$('grid').value;
    pb.hidden=false;pb.value=0;$('analyzeAudio').textContent='停止识别';$('remap').disabled=true;
    status(mode==='solo'?'正在分析独奏音高…':'正在加载本机 Basic Pitch 模型…');
    try {
      const data=await W.audio.transcribe(audioData.slice(Math.round(start*22050),Math.round(end*22050)),{
        mode,bpm:auto?0:speed(),meter,division,signal:work.signal,
        progress:v=>{if(work!==task||work.signal.aborted)return;pb.value=v;status('正在提取主旋律 '+Math.floor(v*100)+'% · 可以随时停止。');}
      });
      if(work!==task||work.signal.aborted||!box.open||active!=='audio')return;
      // Present one stable draft. Once the editor is available, a late
      // lookup must never reflow the score under a correction in progress.
      const match=await findMelody(data.notes);
      if(work!==task||work.signal.aborted||!box.open||active!=='audio')return;
      const draft=auto?W.audio.followPulse(data,match,meter,division):data;
      useAudio(draft,{notes:data.notes,startOffset:start,endOffset:end,mode});
    }catch(e){if(work===task&&!work.signal.aborted&&box.open)status(e.message,true);}
    finally{if(work===task){task=null;pb.hidden=true;$('analyzeAudio').textContent='开始识别';$('remap').disabled=false;}}
  }
  $('analyzeAudio').onclick=analyzeAudio;

  // Each request owns its stream, including streams granted after cancellation.
  const recorder=$('micRecorder'),level=$('recordMeter').firstElementChild;
  const micUnavailable='未获得麦克风权限或未检测到麦克风，仍可选择本地音频文件导入。';
  let take=null;
  function micState(pending,live){
    recorder.classList.toggle('recording',live);
    recorder.querySelector('.mic-intro').hidden=live;
    recorder.querySelector('.mic-live').hidden=!live;
    recorder.querySelector('.mic-actions').hidden=!(pending||live);
    $('recordMic').hidden=pending||live;
    $('stopMic').hidden=!live;
    for(const el of box.querySelectorAll('#audioTools,#sourceRead,#draftScore,#noteTools,#audition'))
      el.inert=pending||live;
    $('recordClock').textContent='00:00';level.style.width='0%';
  }
  function releaseMic(){
    const t=take;if(!t)return;
    take=null;clearTimeout(t.timer);
    t.stream?.getTracks().forEach(track=>track.stop());
    if(t.node){t.node.onaudioprocess=null;t.node.disconnect();}
    t.input?.disconnect();
    t.ctx?.close().catch(()=>{});
    micState(false,false);
  }
  function micFile({chunks,count,rate}){
    const bytes=count*2,pcm=new DataView(new ArrayBuffer(44+bytes));
    function tag(i,s){for(const c of s)pcm.setUint8(i++,c.charCodeAt(0));}
    const word=(i,x)=>pcm.setUint16(i,x,true),dword=(i,x)=>pcm.setUint32(i,x,true);
    tag(0,'RIFF');dword(4,36+bytes);tag(8,'WAVEfmt ');dword(16,16);
    word(20,1);word(22,1);dword(24,rate);dword(28,rate*2);
    word(32,2);word(34,16);tag(36,'data');dword(40,bytes);
    let offset=44;
    for(const chunk of chunks)for(const v of chunk){
      pcm.setInt16(offset,clamp(Math.round(v*32768),-32768,32767),true);offset+=2;
    }
    return new File([pcm],'麦克风录音.wav',{type:'audio/wav'});
  }
  function finishMic(){
    const t=take;if(!t?.node)return;
    releaseMic();
    if(t.count<t.rate*.5){status('录音时间太短，请至少哼唱或吹奏 1 秒以上。');return;}
    if(!box.open||active!=='audio')return;
    receive(micFile(t),'audio',t.snapshot);
  }
  $('stopMic').onclick=finishMic;
  $('cancelMic').onclick=()=>{releaseMic();status('已取消录音。');};
  $('recordMic').onclick=async()=>{
    if(take||!confirmDiscard('使用新录音将放弃当前修改。确定开始录音吗？',true))return;
    app.player.pause();app.stopListen();stopClips();stopAudioTask();generation++;
    const t=take={chunks:[],count:0,snapshot:draftSnapshot()};
    micState(true,false);status('正在请求麦克风权限…');
    try{
      const devices=navigator.mediaDevices;
      let stream;
      try{
        stream=await devices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});
      }catch(e){
        if(t!==take||!devices?.getUserMedia||!['OverconstrainedError','ConstraintNotSatisfiedError','TypeError','NotSupportedError'].includes(e.name))throw e;
        stream=await devices.getUserMedia({audio:true});
      }
      if(t!==take){stream.getTracks().forEach(track=>track.stop());return;}
      t.stream=stream;
      for(const track of stream.getAudioTracks())track.onended=()=>{
        if(t===take){releaseMic();status(micUnavailable);}
      };
      const ctx=t.ctx=new (window.AudioContext||window.webkitAudioContext)();
      if(ctx.state==='suspended')await ctx.resume();
      if(t!==take)return;
      t.rate=ctx.sampleRate;
      t.input=ctx.createMediaStreamSource(stream);
      // One input channel downmixes stereo. Leave the output buffer silent.
      const node=t.node=ctx.createScriptProcessor(1024,1,1),max=t.rate*120;
      node.onaudioprocess=e=>{
        if(t!==take)return;
        const samples=e.inputBuffer.getChannelData(0).slice(0,max-t.count);
        t.chunks.push(samples);t.count+=samples.length;
        let sum=0;
        for(const v of samples)sum+=v*v;
        level.style.width=Math.min(100,Math.round(300*Math.sqrt(sum/samples.length)))+'%';
        const sec=Math.floor(t.count/t.rate);
        $('recordClock').textContent=[Math.floor(sec/60),sec%60].map(x=>String(x).padStart(2,'0')).join(':');
        if(t.count>=max)finishMic();
      };
      t.input.connect(node);node.connect(ctx.destination);
      t.timer=setTimeout(()=>{if(t===take)finishMic();},120000);
      micState(false,true);status('');
    }catch(e){
      if(t===take){releaseMic();status(micUnavailable);}
    }
  };
  async function receive(file,n,recordedSnapshot=null){
    if(!file)return;
    if(!box.open){if(!open(null,n))return;}
    else {
      const creditOnly=n==='audio'&&importCredit&&!editor.value&&!parsedAudio&&
        draftSnapshot(importCredit.title,importCredit.artist)===baseline;
      const approved=recordedSnapshot&&recordedSnapshot===draftSnapshot();
      if(!creditOnly&&!approved&&!confirmDiscard('打开新文件将放弃当前修改。确定放弃吗？'))return;
    }
    const keptCredit=importCredit;
    const preserve=n==='audio'&&(keptCredit||recordedSnapshot);
    const prevName=$('name').value,prevAuthor=$('author').value;
    resetSources();
    if(n==='audio')importCredit=keptCredit;
    tab(n);const id=++generation;
    if(recordedSnapshot)$('engine').value='solo';
    status('正在读取文件…');err();
    $('name').value=preserve?prevName:keptCredit?.title||nameFrom(file);$('author').value=preserve?prevAuthor:keptCredit?.artist||'';
    stack=[];setText('',false);baseline=draftSnapshot();
    function reading(){
      if(id!==generation||!box.open||active!==n)return false;
      if(!isDirty())return true;
      W.scanning=false;review();
      status('已保留你刚才的修改，未替换曲谱。');
      return false;
    }
    try{
      if(n==='file'){
        const data=await W.files.readFile(file);
        if(reading()){
            if(importCredit){data.author||=importCredit.artist;data.title||=importCredit.title;}
            loadTracks(data,nameFrom(file));
          }
          return;
      }
      if(n==='image'){
        if(file.size>32*1024*1024)throw Error('请选择小于 32 MB 的图片。');
        $('imageLabel').textContent='更换图片 · '+file.name;
        W.scanning=true;
        const score=await W.picture.read(file);
        if(!reading())return;
        if(score){
          details={...score,shape:clockShape(W.parse(score.src,score.root,score.meter))};
          W.lastImage={mode:'embedded',text:score.src,count:score.count};
          $('name').value=score.name;$('author').value=score.author;
          $('meter').value=score.meter;$('speed').value=score.bpm;setRoot(score.root);
          credit='由听风谱图还原的曲谱。';
          setText(score.src);
          status('从原图还原整首，共 '+score.count+' 个音符与休止符。'+
            (score.pageCount>1?'包含全部 '+score.pageCount+' 页。':'')+(score.reference?'已匹配原曲伴奏。':'')+'可以试听后保存。');
          baseline=draftSnapshot();
          W.scanning=false;return;
        }
        const img=await createImageBitmap(file);
        if(!reading()){img.close();return;}
        picture=img;$('photoTools').hidden=false;
        setRoot(60);$('meter').value='4/4';$('speed').value=90;baseline=draftSnapshot();
        await scan(true);return;
      }
      const audio=await W.audio.decode(file);
      if(id!==generation||!box.open||active!=='audio')return;
      audioData=audio;
      if(objectURL)URL.revokeObjectURL(objectURL);
      objectURL=URL.createObjectURL(file);
      $('original').src=objectURL;
      $('audioTools').hidden=false;$('audioLabel').textContent='更换音频 · '+file.name;
      const dur=audioData.length/22050;
      $('from').value=0;$('to').value=dur<=600||importCredit?Math.ceil(dur*10)/10:30;
      $('from').max=$('to').max=String(Math.ceil(dur*10)/10);
      drawWave();status('音频长 '+W.toClock(dur)+'，'+(+$('to').value>=dur?'已选整首。':'已选前 30 秒。')+'可拖动波形调整范围，点击「开始识别」。');
      if(recordedSnapshot&&reading())await analyzeAudio();
    }catch(e){if(id===generation){W.scanning=false;status('读取失败。'+e.message,true);}}
  }
  for(const id of ['imageFile','audioFile','file']){
    $(id).onchange=e=>{receive(e.target.files[0],id==='file'?'file':id.replace('File',''));e.target.value='';};
  }
  const route=file=>file.type.startsWith('image/')||/\.(png|bmp|jpg|jpeg|webp)$/i.test(file.name)?'image':file.type.startsWith('audio/')&&!/\.midi?$/i.test(file.name)?'audio':'file';
  window.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files')){e.preventDefault();box.classList.add('is-dragging');}});
  window.addEventListener('dragleave',()=>box.classList.remove('is-dragging'));
  window.addEventListener('drop',e=>{
    const f=e.dataTransfer.files[0];if(!f)return;
    e.preventDefault();box.classList.remove('is-dragging');if($('panel').open||edited&&box.open)return;
    receive(f,route(f));
  });
  window.addEventListener('paste',e=>{
    const f=e.clipboardData.files[0];
    if(f?.type.startsWith('image/')&&!$('panel').open&&!(edited&&box.open)){e.preventDefault();receive(f,'image');}
  });
  const categories={featured:'精选必吹',cn:'华语金曲',screen:'影视动漫',folk:'怀旧民谣',west:'欧美经典',classic:'古典民歌'};
  function plazaRows(picks,drafts){
    const {titleKey,credit}=W.finder;
    const local=new Set(W.library.map(s=>titleKey(s.name))),pairHeat=new Map(),titleStats=new Map();
    for(const [title,artist,plays,flag] of W.recordingIndex.hits){
      const key=titleKey(title),by=credit(artist).by;
      if(!key)continue;
      const score=(plays||0)+(flag>=2?50000:0);
      if(by)pairHeat.set(key+'|'+by,Math.max(pairHeat.get(key+'|'+by)||0,score));
      const st=titleStats.get(key)||{heat:0,count:0};
      st.heat=Math.max(st.heat,score);st.count++;
      titleStats.set(key,st);
    }
    const rows=[];
    for(const [title,artist,mid,bpm,meter,duration,size] of W.recordingIndex.tracks){
      if(W.cachedTracks?.[mid])rows.push({kind:'midi',title,artist,mid,bpm,meter,duration,size});
    }
    for(const draft of drafts){
      if(W.drafts.hasOffline(draft.filename))rows.push({kind:'draft',title:draft.title,artist:draft.artist,draft});
    }
    for(const r of rows){
      r.key=titleKey(r.title);
      r.by=credit(r.artist).by;
      const ts=titleStats.get(r.key);
      // Unsigned 1–2 char manuscripts must not borrow unrelated chart heat.
      r.heat=r.by?(pairHeat.get(r.key+'|'+r.by)??(ts?.count===1?ts.heat:0)):
        (r.key.length>=3&&ts?.count===1?ts.heat:0);
      r.signed=r.by?1:0;
      r.notes=r.draft?.notes||(r.duration?260:180);
    }
    rows.sort((a,b)=>b.signed-a.signed||b.heat-a.heat||Number(b.kind==='midi')-Number(a.kind==='midi')||b.notes-a.notes);
    const versions=new Map();
    for(const r of rows){
      // Give distinct titles a turn before filling pages with alternate editions.
      r.version=versions.get(r.key)||0;
      versions.set(r.key,r.version+1);
    }
    rows.sort((a,b)=>a.version-b.version||b.signed-a.signed||b.heat-a.heat||Number(b.kind==='midi')-Number(a.kind==='midi')||b.notes-a.notes);
    const ids=new Set(picks.map(r=>r.mid));
    const result={featured:[...picks],cn:[],screen:[],folk:[],west:[],classic:[]};
    for(const r of rows){
      const {screen,folk,classic,harmonica,cn,west}=W.finder.plazaTags(r);
      r.harmonica=harmonica;
      if(!ids.has(r.mid))result.featured.push(r);
      if(screen)result.screen.push(r);
      if(folk)result.folk.push(r);
      if(classic)result.classic.push(r);
      if(cn&&(r.mid||!local.has(r.key)))result.cn.push(r);
      if(west)result.west.push(r);
    }
    result.classic.sort((a,b)=>Number(b.harmonica)-Number(a.harmonica)||a.version-b.version||b.signed-a.signed||b.heat-a.heat||Number(b.kind==='midi')-Number(a.kind==='midi')||b.notes-a.notes);
    return result;
  }
  // Search locally while typing. Contact the named service only after a deliberate action.
  // Verified playable songs stay separated from unverified machine/community drafts and metadata.
  function online(query='',source='jp',restore=null){
    app.openPanel('淘谱广场 · 扩展找歌',
      '<div class="import-tabs provider"><button type="button" id="jpTab">歌曲与谱源</button><button type="button" id="folkTab">公版与传统器乐</button></div>'+
      '<div class="inline remoteQuery"><input type="search" id="remote" maxlength="80" aria-label="曲名或歌手"><button type="button" class="primary" id="remoteGo">搜索</button></div>'+
      '<div class="presets" id="examples"></div>'+
      '<div class="between onlineOptions" id="onlineOptions">'+
        '<div class="tier-tabs" id="onlineTiers" role="tablist" aria-label="结果分类">'+
          '<button type="button" role="tab" data-tier="ready" aria-selected="true">可练曲谱 <small id="countReady"></small></button>'+
          '<button type="button" role="tab" data-tier="rough" aria-selected="false">未校对谱稿 <small id="countRough"></small></button>'+
          '<button type="button" role="tab" data-tier="info" aria-selected="false">歌曲资料 <small id="countInfo"></small></button>'+
        '</div>'+
        '<button type="button" class="zero-filter" id="noSlideRough" aria-pressed="false" hidden>只看零按键</button>'+
        '<button type="button" class="link" id="moreArtists">联网补搜歌名</button>'+
      '</div>'+
      '<p class="hint" id="onlineDesc"></p><div id="onlineState" class="hint" role="status"></div>'+
      '<div id="roughCats" role="tablist" aria-label="离线参考谱分类" hidden>'+
        Object.entries(categories).map(([key,label])=>'<button type="button" role="tab" data-cat="'+key+'">'+label+'</button>').join('')+
      '</div><div id="onlineList" class="remoteList" aria-live="polite"></div>'+
      '<div class="actions"><button type="button" id="noMatch">导入谱图或整首音频</button></div>','wide');
    const el=$('remote'),list=$('onlineList'),panel=$('panel'),body=$('panelBody'),notice=$('onlineState');
    const limit=10;
    let cancel,debounce,provider,tier='ready',groups={ready:[],rough:[],info:[]},folkRows=[],remote=[],page=0;
    let finderRows=null,expandVariants=false,addedInfo=[],supplemented=false;
    let featuredDrafts,finishLoading,plaza=restore?.plaza,warming=false,category=restore?.category||'featured';
    const cats=$('roughCats');
    const zeroFilter=$('noSlideRough');
    let onlyZeroSlide=restore?.onlyZeroSlide??false;
    const zeroRow=r=>W.drafts.isZeroSlide(r.mid||r.draft?.filename);
    const roughRows=rows=>onlyZeroSlide?rows.filter(zeroRow):rows;
    const browsing=()=>provider==='jp'&&tier==='rough'&&!el.value.trim();
    el.value=query.trim();
    const rowKey=r=>r.key||W.finder.titleKey(r.title);
    const rowArtist=r=>r.by??W.finder.credit(r.artist).by;
    const pairKey=r=>rowKey(r)+'|'+rowArtist(r);
    function partition(q,finderRows){
      const {match,rank}=W.songSearch.compile(q);
      // A complete title takes precedence over longer titles containing it,
      // without letting an unverified single-word hit wipe out built-in prefix matches.
      const qLen=W.finder.norm(q).length;
      const exact=new Set(finderRows.filter(r=>r.priority===0).map(rowKey));
      const rows=finderRows.filter(r=>r.priority<10&&(qLen<2||!exact.size||exact.has(rowKey(r))));
      const locals=new Map(rows.filter(r=>r.kind==='local'&&r.song).map(r=>[r.song.id,r]));
      // When the plaza has an exact English title, a fragment inside a
      // different word (Stay / Stayin') is not another edition of that title.
      // Keep whole-word matches (Love Story), artist queries and personal scores.
      const word=q.trim().toLowerCase();
      const exactWord=/^[a-z]{3,}$/.test(word)&&exact.has(word);
      const matchedLocal=[...W.library,...(app.mine||[])].filter(song=>{
        if(!match(song))return false;
        if(!exactWord||song.user||!song.name.toLowerCase().includes(word))return true;
        return [song.name,song.author,song.aliases].join(' ').toLowerCase().split(/[^a-z]+/).includes(word);
      });
      const localExact=new Set(matchedLocal.map(s=>W.finder.titleKey(s.name)).filter(k=>exact.has(k)));
      const localPool=localExact.size&&qLen>=2?matchedLocal.filter(song=>song.user===true||localExact.has(W.finder.titleKey(song.name))):matchedLocal;
      localPool.sort((a,b)=>rank(b)-rank(a)||Number(!b.user)-Number(!a.user));
      const ready=[],seenIds=new Set();
      for(const song of localPool){
        seenIds.add(song.id);
        ready.push(locals.get(song.id)||{kind:'local',title:song.name,artist:song.author,song});
      }
      for(const [id,r] of locals)if(!seenIds.has(id))ready.push(r);
      const readyPairs=new Set();
      for(const r of ready){
        const k=rowKey(r);
        readyPairs.add(pairKey(r));
        if(r.artist){
          for(const part of r.artist.split(/\s*×\s*|\s+(?:feat\.?|featuring|ft\.?|&|and|with|\/)\s+|[、，]/i)){
            const by=W.finder.credit(part).by;
            if(by)readyPairs.add(k+'|'+by);
          }
        }
      }
      const rough=[],roughPairs=new Set();
      for(const r of rows){
        if(r.kind!=='midi'&&r.kind!=='draft')continue;
        const pk=pairKey(r);
        if(readyPairs.has(pk)||roughPairs.has(pk))continue;
        roughPairs.add(pk);rough.push(r);
      }
      const info=[],infoPairs=new Set();
      for(const r of rows){
        if(r.kind!=='info')continue;
        const pk=pairKey(r);
        if(readyPairs.has(pk)||roughPairs.has(pk)||infoPairs.has(pk))continue;
        infoPairs.add(pk);info.push(r);
      }
      const tiers={ready,rough,info},slots=new Map(),hidden=new Set();
      const order={local:0,midi:1,draft:1,info:2};
      const ranked=[...ready,...rough,...info].filter(r=>r.song?.user!==true);
      ranked.sort((a,b)=>(a.priority??0)-(b.priority??0)||(b.aScore||0)-(a.aScore||0)||
        order[a.kind]-order[b.kind]||(b.heat||0)-(a.heat||0));
      for(const r of ranked){
        const key=rowKey(r),by=rowArtist(r);
        if(!slots.has(key))slots.set(key,new Set());
        const artists=slots.get(key);
        if(artists.size<2||artists.has(by))artists.add(by);
        else hidden.add(r);
      }
      const foldedTiers=new Set();
      if(!expandVariants)for(const [name,items] of Object.entries(tiers)){
        tiers[name]=items.filter(r=>!hidden.has(r));
        if(items.length>tiers[name].length)foldedTiers.add(name);
      }
      return {...tiers,hidden,foldedTiers,allInfo:info};
    }
    function variantBar(){
      if(!groups.hidden?.size)return '';
      const names=[...new Set([...groups.hidden].map(r=>r.artist||'未署名'))].slice(0,2).join('、');
      const label=expandVariants?'收起为每曲最多 2 位':'展开其余 '+groups.hidden.size+' 个同名版本（'+names+'）';
      return '<div class="variant-more"><span>'+(expandVariants?'已展开全部同名歌手版本':'同名曲目默认精选前 2 位歌手')+
        '</span><button type="button" class="link" id="toggleVariants" aria-expanded="'+expandVariants+'">'+esc(label)+'</button></div>';
    }
    function stop(){
      clearTimeout(debounce);cancel?.abort();cancel=null;
      finishLoading?.();
      $('moreArtists')?.removeAttribute('disabled');
    }
    function startLoading(button,title){
      const badge=button.querySelector('.draft-badge'),label=badge.textContent;
      const others=[...list.querySelectorAll('button:enabled')].filter(b=>b!==button);
      for(const b of others)b.disabled=true;
      button.classList.add('is-loading');
      button.setAttribute('aria-busy','true');
      badge.textContent='正在读取…';
      notice.innerHTML='正在读取《'+esc(title)+'》参考谱稿… <button type="button" class="link" id="cancelOnlineLoad">取消</button>';
      $('cancelOnlineLoad').onclick=()=>{
        stop();notice.innerHTML='<span class="load-canceled">已取消读取谱稿。</span>';
      };
      finishLoading=()=>{
        for(const b of others)b.disabled=false;
        button.classList.remove('is-loading');
        button.removeAttribute('aria-busy');
        badge.textContent=label;
        notice.textContent='';
        finishLoading=null;
      };
    }
    function loadError(message){
      finishLoading?.();
      notice.textContent=message;
      notice.scrollIntoView({block:'nearest'});
      // The modal is in the browser's top layer, above the normal page toast.
      const toast=$('toast');
      if(toast.parentNode!==panel){
        const parent=toast.parentNode;
        panel.append(toast);
        panel.addEventListener('close',()=>parent.append(toast),{once:true});
      }
      app.toast(message);
    }
    function valid(work){return cancel===work&&panel.open&&list.isConnected;}
    panel.addEventListener('close',stop,{once:true});
    function syncDesc(){
      if(provider!=='jp'){
        $('onlineDesc').textContent='可直接打开已核实年代的公版老谱（实时由 ABC 原谱转为 12 孔谱），或联网向 The Session 检索传统器乐谱稿。';
        return;
      }
      $('onlineDesc').textContent=tier==='ready'?'默认仅显示已收录曲库与「我的」曲谱，不混入未校对谱稿。':
        tier==='rough'?'以下由 MIDI 自动转换或取自网络简谱稿，未经校对，仅供参考；点选可先预览试听。':
        '以下仅含歌名与歌手资料，无现成曲谱；点选可预填信息并导入音频转谱。';
    }
    function syncTierTabs(hasQuery){
      for(const b of $('onlineTiers').querySelectorAll('[data-tier]')){
        const on=b.dataset.tier===tier;
        b.classList.toggle('active',on);
        b.setAttribute('aria-selected',String(on));
      }
      $('countReady').textContent=hasQuery?groups.ready.length:'';
      $('countRough').textContent=hasQuery?roughRows(groups.rough).length:'';
      $('countInfo').textContent=hasQuery?groups.info.length:'';
      syncDesc();
    }
    function switchTier(next){
      if(!['ready','rough','info'].includes(next))return;
      const wasLoading=!!finishLoading;
      if(wasLoading)stop();
      if(notice.querySelector('.load-canceled'))notice.textContent='';
      tier=next;page=0;render();body.scrollTop=0;
      if(wasLoading)notice.textContent='已取消读取谱稿。';
    }
    function publicRows(){
      const key=W.finder.norm(el.value);
      return W.files.publicScores.filter(r=>W.finder.norm(r.title+' '+r.composer).includes(key))
        .map(r=>({...r,kind:'public'}));
    }
    function offlineDrafts(){
      const picks=['Heal the World','Stay','Hero','My Love','亲亲我的宝贝','亲密爱人','三寸日光','今天','一吻之间','不分手的恋爱'];
      const seen=new Set(W.library.map(song=>W.finder.titleKey(song.name)));
      const available=new Map();
      for(const [title,artist,mid,bpm,meter,duration,size] of W.recordingIndex.tracks){
        if(!W.cachedTracks?.[mid])continue;
        const key=W.finder.titleKey(title);
        if(!key||seen.has(key))continue;
        seen.add(key);
        available.set(key,{kind:'midi',title,artist,mid,bpm,meter,duration,size});
      }
      const rows=[];
      for(const name of picks){
        const key=W.finder.titleKey(name);
        if(available.has(key)){rows.push(available.get(key));available.delete(key);}
      }
      for(const row of available.values()){
        if(rows.length>=limit)break;
        rows.push(row);
      }
      return rows;
    }
    function warmPlaza(){
      if(warming||plaza)return;
      warming=true;
      Promise.all([W.drafts.offlineScores(),W.drafts.index()]).catch(()=>[null,[]]).then(([,drafts])=>{
        if(!list.isConnected||!panel.open)return;
        plaza=plazaRows(featuredDrafts,drafts);
        if(browsing()&&!finishLoading)render();
      });
    }
    function currentRows(){
      if(provider!=='jp')return [...publicRows(),...folkRows];
      if(!el.value.trim()){
        if(tier==='rough'){
          featuredDrafts??=offlineDrafts();
          warmPlaza();
          return roughRows(plaza?.[category]??(category==='featured'?featuredDrafts:[]));
        }
        return tier==='ready'?(W.featured?.length?W.featured:W.library).slice(0,limit).map(song=>({kind:'local',title:song.name,artist:song.author,song})):[];
      }
      return tier==='rough'?roughRows(groups.rough):groups[tier]||[];
    }
    function renderRow(r,index){
      const {kind,title,artist,song}=r;
      let sub=artist,label,tag='',attr='data-draft="'+index+'"';
      if(kind==='local'){
        const who=[artist,song.versionLabel||song.vocalist].filter(Boolean).join(' · ');
        sub=who+' · '+(song.user?(song.edition||'我的曲谱'):(song.edition||'内置可练'));
        label=song.user?'我的曲谱':'内置可练';
      }else if(kind==='midi'){
        const src=r.mid.startsWith('lm-')?'Lakh':r.mid.startsWith('pop-')?'POP909':'BiMMuDa';
        sub=artist+' · MIDI 自动转谱（'+src+'）'+(r.duration?' · '+W.toClock(Math.round(r.duration)):'')+
          (zeroRow(r)?' · 零按键':'')+(W.cachedTracks?.[r.mid]?' · 离线秒开':'')+' · 仅供参考';
        tag=' caution';label='MIDI 参考谱';
      }else if(kind==='draft'){
        const d=r.draft;
        sub=(r.inferred?'参考演唱 '+artist:artist||'未署名')+' · 民间简谱稿 · 约 '+d.notes+' 音 · 可能缺段'+
          (zeroRow(r)?' · 零按键':'')+(W.drafts.hasOffline(d.filename)?' · 离线秒开':'')+' · 仅供参考';
        tag=' caution';label=W.drafts.hasOffline(d.filename)?'离线谱稿':'网络谱稿';
      }else if(kind==='public'){
        sub=r.year+' · '+r.publication+' · '+r.composer;
        label='公版老谱';
      }else if(kind==='folk'){
        attr='data-online="'+r.id+'"';sub='传统器乐 · '+r.type+' · 仅供参考';
        tag=' caution';label='器乐谱稿 · 仅供参考';
      }else{
        sub=artist+' · '+(r.album?r.album+' · ':'')+(r.duration?W.toClock(r.duration)+' · ':'')+'仅歌曲资料，需自备音频';
        tag=' reference';label='导入录音';
      }
      const main='<button type="button" '+attr+' data-kind="'+kind+'">'+icon(kind==='info'?'wave':'music')+
        '<span class="onlineTitle"><b>'+esc(title)+'</b><small>'+esc(sub)+'</small></span>'+
        '<span class="draft-badge'+tag+'">'+label+'</span>'+icon('right')+'</button>';
      if(kind==='info'||kind==='local')return main;
      const action=kind==='folk'?'data-try-online="'+r.id+'"':'data-try="'+index+'"';
      return '<div class="remote-item">'+main+'<button type="button" class="quick-try" '+action+
        ' title="跳过编辑器，直接进练习室跟吹" aria-label="试吹《'+esc(title)+'》">试吹</button></div>';
    }
    function render(){
      const q=el.value.trim(),songs=provider==='jp';
      zeroFilter.hidden=!songs||tier!=='rough';
      zeroFilter.setAttribute('aria-pressed',String(onlyZeroSlide));
      cats.hidden=!browsing();
      if(!cats.hidden)for(const b of cats.children)b.setAttribute('aria-selected',String(b.dataset.cat===category));
      if(songs)syncTierTabs(!!q);else syncDesc();
      if(addedInfo.length){
        notice.textContent=tier==='info'?'已补搜到歌曲资料。点选可预填曲名歌手并导入你的录音。':
          '已补搜到 '+addedInfo.length+' 条歌曲资料，可切换至「歌曲资料」查看。';
        if(!expandVariants&&addedInfo.some(r=>groups.hidden.has(r)))notice.textContent+='可展开同名版本查看。';
      }
      const activeRows=currentRows();
      const count=activeRows.length;
      const roughCount=roughRows(groups.rough).length;
      if(browsing()&&plaza)$('countRough').textContent=count;
      page=clamp(page,0,Math.max(0,Math.ceil(count/limit)-1));
      const start=page*limit;
      if(!count){
        if(!zeroFilter.hidden&&onlyZeroSlide&&(q||plaza)){
          list.innerHTML='<p>暂无匹配的零按键谱稿，可关闭「只看零按键」查看其他版本。</p>'+variantBar();
          return;
        }
        if(browsing()){
          list.innerHTML=plaza?'<p>此分类暂无离线谱稿。</p>':'<p>正在整理离线谱稿…</p>';
          return;
        }
        if(!songs){
          list.innerHTML='<div class="online-empty"><b>没有匹配的公版老谱</b><p>可输入英文曲名并点击「搜索」向 The Session 查找传统器乐谱稿，或查看本地已核实的公版老谱。</p>'+
            (q?'<div class="empty-actions"><button type="button" class="outline" id="showPublic">查看 '+W.files.publicScores.length+' 份核准公版老谱</button></div>':'')+'</div>';
          return;
        }
        if(!q){
          list.innerHTML='<div class="online-empty">'+(tier==='info'?
            '<p>输入歌名或歌手查找曲目资料，也可点「联网补搜歌名」查询更多歌曲。</p>'+
            '<div class="empty-actions">'+quickButtons(['First Love','打上花火','Cruel Summer','アイドル'])+'</div>':
            '<p>输入歌名或歌手，查找未校对的 MIDI 转谱或民间简谱稿（仅供参考）。</p>')+'</div>';
          return;
        }
        const actions=[];
        if(tier!=='ready'&&groups.ready.length)
          actions.push('<button type="button" class="outline" id="showReady" data-switch-tier="ready">查看 '+groups.ready.length+' 首可练曲谱</button>');
        if(tier!=='rough'&&roughCount)
          actions.push('<button type="button" class="outline" id="showRough" data-switch-tier="rough">查看 '+roughCount+' 份未校对谱稿（仅供参考）</button>');
        if(tier!=='info'&&groups.info.length)
          actions.push('<button type="button" class="'+(actions.length?'link':'outline')+'" id="showInfo" data-switch-tier="info">查看 '+groups.info.length+' 条歌曲资料（自备音频转谱）</button>');
        const folded=groups.foldedTiers?.has(tier);
        const title=folded?'本栏的同名版本已折叠':tier==='ready'?'内置与「我的」暂无匹配曲谱':tier==='info'?'暂无额外歌曲资料':
          groups.ready.length?'该曲目已在「可练曲谱」提供校对版，无需使用未校对谱稿':'暂无未校对参考谱稿';
        const fallback=tier==='rough'&&supplemented&&groups.info.length?
          '<p>联网补搜仅查询歌名与歌手资料（在「歌曲资料」栏），不含现成乐谱；点选歌曲资料可直接录哼唱或导入音频转谱。</p>':
          actions.length?'':'<p>可点上方「联网补搜歌名」补充歌手曲名，或直接导入手头的谱图与音频。</p>';
        list.innerHTML='<div class="online-empty"><b>'+title+'</b>'+fallback+
          (actions.length?'<div class="empty-actions">'+actions.join('')+'</div>':'')+variantBar()+'</div>';
        return;
      }
      const featuredRough=browsing()&&category==='featured';
      const headLeft=featuredRough?'精选参考谱稿（离线秒开预览）':browsing()?'共 '+count+' 份离线秒开参考谱':!songs?(folkRows.length?'共 '+count+' 份曲谱':'核准公版老谱（离线直转）'):!q?'精选可练曲谱':
        '共 '+count.toLocaleString('zh-CN')+(tier==='rough'?' 份参考谱稿':tier==='info'?' 条歌曲资料':' 首可练曲谱');
      const headRight=featuredRough?'输入歌名可搜 3.8 万份参考谱':browsing()?'断网可用 · 点「试吹」直达练习室':!q&&songs?'输入歌名、歌手或拼音搜全库':songs?(tier==='ready'?'内置与我的':tier==='rough'?'仅供参考':'需自备音频'):(folkRows.length?'含 The Session':'');
      let tail='';
      if(songs&&q&&tier==='ready'&&(roughCount||groups.info.length)){
        tail='<div class="tier-foot">'+
          (roughCount?'<button type="button" class="link" data-switch-tier="rough">展开未校对谱稿（'+roughCount+'）›</button>':'')+
          (groups.info.length?'<button type="button" class="link" data-switch-tier="info">歌曲资料（'+groups.info.length+'）›</button>':'')+
          '</div>';
      }
      list.innerHTML='<div class="between resultCount"><small>'+headLeft+'</small><small>'+headRight+'</small></div>'+
        activeRows.slice(start,start+limit).map((r,i)=>renderRow(r,start+i)).join('')+
        (count>limit?'<div class="pager"><button type="button" data-draft-page="-1" '+(!page?'disabled':'')+'>上一页</button><small>'+(page+1)+' / '+Math.ceil(count/limit)+'</small><button type="button" data-draft-page="1" '+((page+1)*limit>=count?'disabled':'')+'>下一页</button></div>':'')+
        (songs&&q?variantBar():'')+tail;
    }
    function quickButtons(picks){
      return picks.map(s=>'<button type="button" data-quick="'+esc(s)+'">'+esc(s)+'</button>').join('');
    }
    function quickSearch(button){
      el.value=button.dataset.quick;
      if(provider==='jp'){
        remote=[];finderRows=null;expandVariants=false;
        run();
      }else el.dispatchEvent(new Event('input'));
    }
    function showProvider(next){
      stop();provider=next;list.replaceChildren();notice.textContent='';remote=[];
      finderRows=null;expandVariants=false;addedInfo=[];supplemented=false;
      tier=restore?.tier||'ready';groups={ready:[],rough:[],info:[]};folkRows=[];page=0;
      const songs=next==='jp';
      for(const [id,on] of [['jpTab',songs],['folkTab',!songs]]){
        $(id).classList.toggle('active',on);$(id).setAttribute('aria-pressed',String(on));
      }
      $('onlineOptions').hidden=!songs;
      el.placeholder=songs?'输入歌名、歌手或拼音':'输入中文或英文曲名';
      const picks=songs?['陈奕迅','周杰伦','七里香','Taylor Swift','Heal the World','米津玄师']:['Scarborough Fair','Greensleeves','Danny Boy'];
      $('examples').innerHTML=quickButtons(picks);
      $('examples').querySelectorAll('button').forEach(b=>b.onclick=()=>quickSearch(b));
      if(restore?.groups){
        ({groups,folkRows,remote,tier,page,finderRows,expandVariants,supplemented}=restore);
        const st=restore.scrollTop||0;restore=null;render();
        requestAnimationFrame(()=>{body.scrollTop=st;});
      }else{
        restore=null;
        if(songs&&el.value.trim())run();else render();
      }
    }
    function returnHandler(){
      const q=el.value,state={groups,folkRows,remote,tier,page,finderRows,expandVariants,supplemented,category,plaza,onlyZeroSlide,scrollTop:body.scrollTop},prev=provider;
      return ()=>{
        if(!confirmDiscard())return;
        reloadTask?.abort();reloadTask=null;
        box.close();online(q,prev,state);
      };
    }
    function back(){
      $('reselectOnline').hidden=false;
      $('reselectOnline').onclick=returnHandler();
    }
    function recording(title,artist,mode){
      if(!open(null,mode,title))return;
      if(title||artist){importCredit={title:title||'',artist:artist||''};if(artist)$('author').value=artist;baseline=draftSnapshot();}
      back();panel.close();
    }
    async function run(selection=null,extra=false,button=null,explicit=false,directTry=false){
      stop();notice.textContent='';addedInfo=[];
      const q=el.value.trim(),songs=provider==='jp';
      if(!selection)supplemented=false;
      if(!selection&&!q){
        el.focus();
        notice.textContent='请先在上方输入歌名或歌手，再点击「'+(extra?'联网补搜歌名':'搜索')+'」。';
        return;
      }
      if(selection?.kind==='local'){
        const wasPlaying=app.player.playing;
        panel.close();app.view('practice');app.selectSong(selection.song.id);
        if(wasPlaying)app.player.play();
        return;
      }
      if(selection?.kind==='info'){recording(selection.title,selection.artist,'audio');return;}
      const historical=selection?.kind==='public';
      const work=cancel=new AbortController();
      const timeout=setTimeout(()=>work.abort('timeout'),21500);
      if(extra){$('moreArtists').disabled=true;notice.textContent='正在联网补搜歌名与歌手资料…';}
      else if(!songs&&!selection){folkRows=[];page=0;render();notice.textContent='正在向 The Session 搜索…';}
      else if(!selection){cats.hidden=true;list.innerHTML='<p>正在查询…</p>';}
      else if(!historical)startLoading(button,selection.title);
      try{
        if(selection){
          let result;
          if(historical){
            const {title,composer,year,publication,abc}=selection;
            result=W.files.readABC(abc);
            Object.assign(result,{title,author:composer,edition:'公版老谱'});
            result.tracks[0].source=title+' · '+composer+' · '+year+' 年 · '+publication+'。公版老谱，按原刊单旋律由 ABC 转写为 C 调 12 孔口琴谱，未展开反复和装饰音。'+(selection.arrangement||'');
          }else result=songs?await W.finder.load(selection,work.signal):await W.files.lookup(selection.id,work.signal);
          if(!valid(work))return;
          if(directTry){
            if(!confirmDiscard())return;
            const t=result.tracks[0],rawSource=t.source||'';
            const builtSong={...t,name:result.title||selection.title,author:result.author||selection.artist||'未署名',src:t.text,
              source:!historical&&!/仅供参考/.test(rawSource)?'未校对参考谱，仅供参考。'+rawSource:rawSource};
            app.previewSong(builtSong,{unverified:!historical,returnToSearch:returnHandler(),displayMode:'all'});
            panel.close();
            return;
          }
          if(!open(null,'file'))return;
          panel.close();
          unverifiedOnline=!historical;
          loadTracks({...result,online:true});
          $('importTitle').textContent=historical?'公版老谱预览':'参考谱预览（未校对）';
          $('save').textContent='确认存入「我的」';
          $('tryDraft').hidden=false;
          $('importTabs').hidden=true;back();
          if(selection.kind==='midi'||selection.kind==='draft'){
            onlineSelection=selection;
            $('reloadMidi').hidden=false;$('reloadMidi').textContent='从源站重读';
            if(selection.kind==='draft')showEditions(selection);
          }
          return;
        }
        if(songs){
          if(extra){
            // Clicking before the input debounce fires must still preserve offline hits on failure.
            if(!finderRows){
              const local=await W.finder.search(q);
              if(!valid(work))return;
              finderRows=local;groups=partition(q,local);render();
            }
            const data=await W.recordings.search(q,work.signal);
            if(!valid(work))return;
            remote=data;
          }
          const rows=await W.finder.search(q,{remote});
          if(!valid(work))return;
          const previous=extra?new Set(groups.allInfo.map(pairKey)):null;
          finderRows=rows;groups=partition(q,rows);page=0;
          if(explicit&&!groups.ready.length){
            if(!groups.rough.length){
              render();
              return run(null,true);
            }
            if(tier==='ready')tier='rough';
          }
          if(!extra&&!groups[tier].length&&groups.ready.length)tier='ready';
          if(extra){
            supplemented=true;
            addedInfo=groups.allInfo.filter(r=>!previous.has(pairKey(r)));
            if(addedInfo.length){
              if(!groups[tier].length&&groups.info.length)tier='info';
            }else if(remote.length)notice.textContent='已核对联网资料，当前结果已包含匹配版本。';
            else notice.textContent=rows.length||groups.ready.length?'未查到更多录音资料。':
              '未查到符合「'+q+'」的歌曲资料，请核对歌手与歌名。';
          }
        }else{
          const titles=new Set();
          const tunes=await W.files.findOnline(q,work.signal);
          if(!valid(work))return;
          folkRows=tunes.filter(t=>{
            const key=W.finder.norm(t.name);
            if(!key||titles.has(key))return false;
            titles.add(key);return true;
          }).map(t=>({kind:'folk',id:+t.id,title:t.name,type:t.type}));
          notice.textContent=folkRows.length?'':'The Session 未找到匹配的器乐谱稿。';page=0;
        }
        render();
      }catch(e){
        if(!valid(work))return;
        const message=work.signal.aborted?(selection?'读取谱稿超时，请稍后再试。':'查询超时，可稍后再试。'):
          e instanceof TypeError?'当前网络不可用。内置谱和已收录的参考谱仍能打开。':e.message;
        if(selection){loadError(message);return;}
        notice.textContent=message;
        if(extra||!songs)render();
        else list.replaceChildren();
      }finally{
        clearTimeout(timeout);
        if(cancel===work){
          finishLoading?.();
          if(valid(work))$('moreArtists').disabled=false;
          cancel=null;
        }
      }
    }
    zeroFilter.onclick=()=>{
      if(finishLoading)stop();
      onlyZeroSlide=!onlyZeroSlide;page=0;render();
    };
    cats.onclick=e=>{
      const b=e.target.closest('[data-cat]');
      if(!b||!browsing()||category===b.dataset.cat)return;
      stop();category=b.dataset.cat;page=0;notice.textContent='';render();
    };
    $('onlineTiers').onclick=e=>{
      const b=e.target.closest('[data-tier]');
      if(b)switchTier(b.dataset.tier);
    };
    list.onclick=e=>{
      if(finishLoading)return;
      const sw=e.target.closest('[data-switch-tier]');
      if(sw){switchTier(sw.dataset.switchTier);return;}
      const b=e.target.closest('button');if(!b)return;
      if(b.dataset.quick){quickSearch(b);return;}
      if(b.id==='showPublic'){
        stop();el.value='';folkRows=[];page=0;notice.textContent='';
        render();body.scrollTop=0;return;
      }
      if(b.id==='toggleVariants'){
        expandVariants=!expandVariants;page=0;
        groups=partition(el.value.trim(),finderRows);
        render();body.scrollTop=0;return;
      }
      const activeRows=currentRows();
      if(b.classList.contains('quick-try')){
        const row=b.dataset.tryOnline?activeRows.find(r=>r.id===+b.dataset.tryOnline):activeRows[+b.dataset.try];
        run(row,false,b.parentNode.querySelector('[data-kind]'),false,true);
      }else if(b.dataset.draft!=null)run(activeRows[+b.dataset.draft],false,b);
      else if(b.dataset.online)run(activeRows.find(r=>r.id===+b.dataset.online),false,b);
      else if(b.dataset.draftPage){stop();page+=+b.dataset.draftPage;render();body.scrollTop=0;}
    };
    $('jpTab').onclick=()=>showProvider('jp');
    $('folkTab').onclick=()=>showProvider('folk');
    $('remoteGo').onclick=()=>run(null,false,null,true);
    $('moreArtists').onclick=()=>run(null,true);
    el.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();run(null,false,null,true);}};
    el.oninput=e=>{
      stop();list.replaceChildren();notice.textContent='';remote=[];
      finderRows=null;expandVariants=false;addedInfo=[];supplemented=false;
      groups={ready:[],rough:[],info:[]};folkRows=[];page=0;
      if(provider!=='jp'){render();return;}
      cats.hidden=true;syncTierTabs(false);
      if(!e.isComposing){
        if(el.value.trim())debounce=setTimeout(()=>run(),180);
        else render();
      }
    };
    $('noMatch').onclick=()=>recording(el.value,'','image');
    showProvider(source);
    el.focus({preventScroll:true});
  }
  async function showEditions(selection){
    const id=generation,select=$('editionSelect');
    const eds=await W.drafts.editions(selection.draft?.title||selection.title);
    if(id!==generation||!box.open||onlineSelection!==selection)return;
    if(!eds.some(d=>d.filename===selection.draft.filename))eds.unshift(selection.draft);
    if(eds.length<2)return;
    select.replaceChildren(...eds.map((d,i)=>new Option('版本 '+(i+1)+' · 约 '+d.notes+' 音'+
      (d.artist?' · '+d.artist:'')+(W.drafts.hasOffline(d.filename)?'（离线）':''),d.filename)));
    select.value=selection.draft.filename;
    $('chooseEdition').hidden=false;
    select.onchange=()=>{
      const draft=eds[select.selectedIndex];
      if(!draft||!onlineSelection||generation!==id||!box.open)return;
      if(reloadTask||!confirmDiscard('切换版本将放弃手动修改。确定切换吗？',true)){
        select.value=onlineSelection.draft.filename;return;
      }
      const row=draft.filename===selection.draft.filename?selection:
        {kind:'draft',draft,title:selection.title,artist:draft.artist};
      readOnlineVersion(row,true);
    };
  }
  function resetReload(){
    reloadTask=null;
    $('reloadMidi').textContent='从源站重读';
    $('editionSelect').disabled=false;
    if(onlineSelection?.draft)$('editionSelect').value=onlineSelection.draft.filename;
  }
  $('reloadMidi').onclick=()=>{
    if(reloadTask){
      reloadTask.abort('cancel');
      resetReload();
      status('已取消读取，保留当前预览。');
      return;
    }
    if(onlineSelection&&box.open)readOnlineVersion(onlineSelection,false);
  };
  async function readOnlineVersion(row,switching){
    const id=generation,work=reloadTask=new AbortController();
    const before=draftSnapshot(),dirty=isDirty();
    $('editionSelect').disabled=true;
    $('reloadMidi').textContent=switching?'取消切换':'取消重读';
    status(switching?'正在切换谱稿版本…':row.kind==='draft'?'正在从源站重读谱稿…':'正在从源站重读 MIDI…');
    const timer=setTimeout(()=>work.abort('timeout'),15000);
    try{
      const result=await W.finder.load(row,work.signal,!switching);
      if(work!==reloadTask||work.signal.aborted||id!==generation||!box.open)return;
      if(before!==draftSnapshot()||(!switching&&dirty)){
        status('你已修改当前草稿，未覆盖你的编辑。');
        return;
      }
      stopClips();
      selected=-1;
      if(switching){stack=[];previous='';}
      loadTracks({...result,online:true},row.title);
      onlineSelection=row;
      if(!switching)status('已从源站重读并更新旋律。');
    }catch(e){
      if(work!==reloadTask||id!==generation||!box.open)return;
      const reason=work.signal.aborted?'读取超时':e instanceof TypeError?'当前网络不可用':e.message;
      status(reason+(switching?'，已保留当前版本。':'，已保留当前离线预览。'),true);
    }finally{
      clearTimeout(timer);
      if(work===reloadTask)resetReload();
    }
  }
  W.studio={open,online,receive,resume};
  W.ready=true;
  performance.mark?.('wind-ready');
})();
