/* Match an excerpt locally. A confirmed reference belongs to one practice
   session. Its source file, samples, melody and file name are never persisted. */
(() => {
  'use strict';
  const W=window.Wind,{$}=W;
  function valid(v){
    if(!v||!Number.isFinite(v.bpm)||v.bpm<30||v.bpm>240||
        !Number.isInteger(v.matches)||v.matches<10||v.matches>600||
        !Number.isFinite(v.span)||v.span<6||v.span>91)return;
    return {bpm:+v.bpm.toFixed(2),matches:v.matches,span:+v.span.toFixed(2)};
  }
  function adjust(song,v){
    const saved=valid(v);
    if(!saved)return song;
    const {bpm}=saved,raw=W.timing.record(song);
    const ns=W.parse(song.src,song.root,song.meter),end=W.timing.count(ns);
    const pts=raw?raw[2].map(([x,t])=>[x,t*raw[0]/bpm]):[[0,0],[end,end*60/bpm]];
    // A new reference scales all of the original phrasing. Repeated
    // calibrations always start from the underlying, unmodified song.
    const timing=W.timing.validate([bpm,'matched',pts],ns);
    return timing?{...song,bpm,timing,calibration:saved}:song;
  }
  function scoreLine(song,ns){
    const bpm=W.timing.base(song);
    const plan=W.sound.timeline(ns,{song,meter:song.meter,pickup:song.pickup,repeat:song.repeat,bpm});
    return plan.sequence.filter(e=>e.n.m!=null&&!e.continued)
      .map(e=>({m:e.n.m,beat:e.time*bpm/60,end:(e.time+e.seconds)*bpm/60,index:e.i}));
  }
  function markup(current,original){
    const v=current.calibration;
    return '<details id="tuneClock"><summary>用录音校速'+(v?' · 已采用':'')+'<span>返回调速</span></summary>'+
      (v?'<p>上次匹配 '+v.matches+' 个音，横跨 '+v.span+' 秒。</p><button id="undoFit">还原谱面基准 '+W.timing.base(original)+' BPM</button>':'')+
      '<p>选同一首歌的录音，找一段主旋律清楚的片段。音频只在本机处理。</p>'+
      '<label class="tune-file"><span id="fitFileName">选择 MP3 或 WAV</span><input id="fitFile" type="file" accept="audio/*"></label>'+
      '<div id="fitControl" hidden><audio id="fitAudio" controls preload="metadata" aria-label="原录音"></audio>'+
      '<div class="form-row"><label>从第几秒开始<input type="number" id="fitStart" min="0" step="0.1" value="0"></label>'+
      '<label>录音类型<select id="fitVoice"><option value="mix">带伴奏</option><option value="solo">独奏 / 哼唱</option><option value="high">高声部</option><option value="low">低声部</option></select></label></div>'+
      '<button class="link" id="usePlayhead">从试听位置开始</button>'+
      '<button id="fitRun" class="full">匹配接下来 60 秒</button></div>'+
      '<p role="status" id="fitStatus"></p>'+
      '<div class="presets" id="fitResult" hidden><button id="tryFit">试听谱子</button><button id="applyFit" class="primary">设为本曲 1×</button></div>'+
      '</details>';
  }
  function bind(original,ns,player,stop,apply){
    const panel=$('panel'),box=$('tuneClock'),file=$('fitFile'),audio=$('fitAudio'),run=$('fitRun'),
      start=$('fitStart'),status=$('fitStatus'),mode=$('fitVoice'),result=$('fitResult'),control=$('fitControl'),
      listen=$('tryFit'),set=$('applyFit'),clear=$('undoFit');
    let task=null,url=null,matched=null,version=0,data=null;
    const demo=new W.sound.Player(()=>{},()=>{listen.textContent='试听谱子';});
    function silence(){audio.pause();demo.pause();}
    function cancel(){
      task?.abort();task=null;
      run.textContent='匹配接下来 60 秒';
    }
    function release(){
      silence();cancel();version++;
      if(url){URL.revokeObjectURL(url);url=null;}
      audio.removeAttribute('src');data=null;
    }
    const show=msg=>{
      status.textContent=msg;
      if(box.open&&msg)status.scrollIntoView({block:'nearest'});
    };
    const change=()=>{
      cancel();demo.pause();matched=null;result.hidden=true;show('');
    };
    panel.addEventListener('close',release,{once:true});
    box.ontoggle=()=>{
      if(box.open){stop();box.scrollIntoView({block:'nearest'});}
      else{if(task)show('已停止匹配。');cancel();silence();}
    };
    if(clear)clear.onclick=()=>{release();apply(null);};
    start.oninput=mode.onchange=change;
    audio.onplay=()=>{player.pause();stop();demo.pause();};
    $('usePlayhead').onclick=()=>{
      change();start.value=+audio.currentTime.toFixed(1);
    };
    file.onchange=async()=>{
      const chosen=file.files?.[0];if(!chosen)return;
      release();change();control.hidden=true;
      const key=version;
      $('fitFileName').textContent=chosen.name;
      show('正在读取录音…');
      try{
        const samples=await W.audio.decode(chosen);
        if(key!==version||!panel.open||!box.isConnected)return;
        if(samples.length<22050*6)throw Error('片段太短，请选一段至少 10 秒的旋律。');
        data=samples;audio.src=url=URL.createObjectURL(chosen);
        start.max=Math.floor(samples.length/2205)/10;start.value=0;
        control.hidden=false;show('可先试听，跳过人声或乐器进入前的长前奏。');
        run.scrollIntoView({block:'nearest'});
      }catch(e){if(key===version)show(e.message);}
    };
    run.onclick=async()=>{
      if(task){cancel();show('已停止匹配。');return;}
      if(!data)return;
      change();silence();player.pause();stop();
      const from=Math.round(Math.max(0,+start.value||0)*22050);
      const chunk=data.slice(from,from+60*22050);
      if(chunk.length<6*22050){show('选区太短，请把起点往前移一些。');return;}
      const work=task=new AbortController();
      run.textContent='停止匹配';show('正在提取旋律…');
      try{
        const heard=await W.audio.extract(chunk,{mode:mode.value,signal:work.signal,
          progress:v=>{if(task===work)status.textContent='正在提取旋律 '+Math.floor(v*100)+'%';}});
        if(work!==task)return;
        const line=scoreLine(original,ns);
        const found=W.matchTempo(line,heard.slice(0,600).map(n=>({time:n.start,m:n.m})));
        const fit=valid(found);
        if(!fit||!adjust(original,fit).calibration){
          show('没有足够的相同旋律，速度保持不变。请换一段主歌或副歌再试。');return;
        }
        const first=line[found.first]??line[0];
        matched={fit,first:first.index};
        result.hidden=false;
        const delta=fit.bpm/W.timing.base(original)-1;
        const relative=Math.abs(delta)<.005?'与原基准相近':'比原基准'+(delta>0?'快':'慢')+'约 '+Math.round(Math.abs(delta)*100)+'%';
        show('匹配 '+fit.matches+' 个音，横跨 '+fit.span+' 秒。估算 '+fit.bpm+' BPM，'+relative+'。'+
          (found.possibleShifts?'谱中有转调重复段，节奏一致。只校准速度，保留原调。':'')+
          (Math.abs(delta)>.25?'差异较大，请先试听是否同一段旋律。':'试听后可设为本曲 1×。'));
        result.scrollIntoView({block:'nearest'});
      }catch(e){if(work===task)show(e.message||'无法匹配，请换一段录音。');}
      finally{if(work===task)cancel();}
    };
    listen.onclick=()=>{
      if(!matched)return;
      if(demo.playing){demo.pause();return;}
      player.pause();stop();audio.pause();
      const {fit,first:a}=matched,song=adjust(original,fit);
      let b=a;
      while(b+1<ns.length&&ns[b+1].beat-ns[a].beat<fit.bpm/5)b++;
      demo.set(ns,{...player.opts,song,bpm:song.bpm,a,b,repeat:null,loop:false,metro:false,countIn:0});
      listen.textContent='停止试听';demo.play(false);
    };
    set.onclick=()=>{if(matched){release();apply(matched.fit);}};
    return silence;
  }
  W.calibration={valid,adjust,scoreLine,markup,bind};
})();
