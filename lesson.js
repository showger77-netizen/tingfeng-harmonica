/* A short, local A/B listening lesson around the selected note. */
(() => {
  'use strict';
  const W=window.Wind,{$,icon,esc}=W;
  function phrase(sequence,index,bpm){
    // Collapse the drawn parts of a tie. Keep repeat endings in playback order.
    let first=index;
    while(first>0&&sequence[first].continued)first--;
    const events=[];
    for(let i=0;i<sequence.length;i++){
      const s=sequence[i];
      if(s.continued)continue;
      events.push({s,pos:i});
    }
    const center=events.findIndex(v=>v.pos===first);
    let lo=center,hi=center,span=events[center].s.seconds;
    const limit=Math.max(4*60/bpm,6.5);
    for(let step=0;step<2;step++){
      for(const dir of [-1,1]){
        const j=dir<0?lo-1:hi+1,v=events[j];
        if(!v||v.s.n.m===null&&v.s.dur>=1.5||span+v.s.seconds>limit&&hi>lo)continue;
        if(dir<0)lo=j;else hi=j;
        span+=v.s.seconds;
      }
    }
    const chunk=events.slice(lo,hi+1);
    const from=events[lo].pos,to=(events[hi+1]?.pos??sequence.length)-1;
    const canLoop=sequence.slice(from,to+1).every((s,i)=>s.i===sequence[from].i+i);
    const points=[[0,0]];
    const notes=chunk.map(({s})=>{
      const [beat,t]=points.at(-1);
      points.push([beat+s.dur,t+s.seconds]);
      return {...s.n,beat,len:s.dur,hold:false,tie:false,performance:s.emphasis,shaping:s.phrase};
    });
    return {notes,timing:[bpm,'score',points],selected:center-lo,a:sequence[from].i,b:sequence[to].i,canLoop,
      style:W.instruments.expression(sequence,first),held:first!==index||sequence[first].n.tie,seconds:events[center].s.seconds};
  }
  function tip(data){
    const {notes,selected,held,style,seconds}=data,n=notes[selected],next=notes[selected+1],prev=notes[selected-1];
    if(n.m===null)return ['换气','按时值休息，放松嘴角。'+(next?.f?'下个音是 '+W.fingering(next.f)+'，提前把孔对准。':'等到下一拍再起音。')];
    if(!n.f)return ['调整音域','这个音超出了口琴音域。可先用「移调」里的「整八度适配」。'];
    const tips=[];
    if(held)tips.push(['保持气流','弧线里的音连成一口气，中间不用重新吐音。']);
    if(style.phrase?.lightTongue)tips.push(['快速同音','孔位和气流方向不变。试着轻念「嘟、咕」，第二个音稍轻些，两个音的间隔保持均匀。']);
    else if(style.entry==='slide')tips.push(['同孔换键','第 '+n.f.h+' 孔保持原来的气流方向，'+(n.f.p?'按下':'松开')+'变音键就能换音。']);
    else if(style.entry==='tongue')tips.push(['轻吐音','孔位不动，舌尖轻轻做一次「嘟」的动作，把两个同音分开。']);
    else if(style.entry==='link'&&prev?.f)tips.push(['连奏','从 '+prev.f.h+' 孔移到 '+n.f.h+' 孔，'+(n.f.d?'吸气':'吹气')+'不要断。手带着琴轻轻移动。']);
    else if(style.entry==='breath'&&prev?.f)tips.push(['吹吸转换','先轻收上一个音，再转为'+(n.f.d?'吸气':'吹气')+'。嘴唇保持贴合，换向时不用加力。']);
    else if(style.exit==='slide'&&next?.f)tips.push(['同孔换键','下个音还在第 '+n.f.h+' 孔，保持气流，'+(next.f.p?'按下':'松开')+'变音键。']);
    else if(style.exit==='link'&&next?.f)tips.push(['连奏','下一音仍然是'+(n.f.d?'吸气':'吹气')+'，气流保持连贯，从 '+n.f.h+' 孔轻轻移到 '+next.f.h+' 孔。']);
    else if(style.entry==='leap')tips.push(['跨孔','轻收前一个音，快速移琴对准第 '+n.f.h+' 孔，再起音。']);
    if(style.phrase?.vibrato>.35)tips.push(['长音轻颤','先把音吹稳，后半段让气流轻轻起伏，最后慢慢收住。']);
    else if(style.finish)tips.push(['收音','在音尾稍微收小气流，留出换气的空隙。']);
    if(!tips.length)tips.push(['轻起音','放松嘴唇，用轻而集中的气流'+(n.f.d?'吸响':'吹响')+'。把注意力放在起音的拍点上。']);
    return [tips.slice(0,2).map(t=>t[0]).join(' · '),tips.slice(0,2).map(t=>t[1]).join('')];
  }
  function markup(data){
    const [title,words]=tip(data);
    const cards=data.notes.map((n,i)=>{
      const f=n.f;
      return '<div class="lesson-key'+(data.selected===i?' target':'')+'"><b class="'+(f?.d?'circle ':'')+(f?.p?'press':'')+'">'+
        (f?f.h:n.m==null?'–':'×')+'</b><small>'+(f?(f.d?'吸':'吹')+(f.p?'·按键':''):n.m===null?'休':'超出')+'</small></div>';
    }).join('');
    const selected=data.notes[data.selected],ph=selected.shaping;
    const hint=ph&&selected.performance?'<div class="phrase-tip">'+esc(selected.performance.name)+' · '+esc(ph.role)+
      '　'+(ph.landing?'接着前一个音的力度吹奏，后半段慢慢收弱。':ph.turnBreath?'这一口气到这里，下一音顺势换方向。':
        ph.answer&&ph.begin?'旋律再次出现，起音比前一句轻一点。':
        data.style.turnIn?'嘴唇保持贴合，轻轻换向，不用逐音吐舌。':
        ph.lightTongue?'第二下吐音稍轻，拍点保持不变。':ph.finish?'气流逐渐收细，拍子数足再松开。':ph.peak?'气息更集中，别把下个音吹早。':
        ph.begin?'轻轻起音，给后面的音留些余力。':ph.forward?'顺着旋律，逐渐增加气流。':'减小气流，音高保持稳定。')+'</div>':'';
    return '<section class="lesson">'+hint+'<h3>'+esc(title)+'</h3><p>'+esc(words)+'</p>'+
      '<div id="phraseKeys" aria-label="前后几个音，绿色为所选音">'+cards+'</div>'+
      '<div class="listen-pair"><button data-demo="plain">'+icon('play')+'平稳练音</button><button data-demo="natural">'+icon('play')+'自然演奏</button></div>'+
      '<div class="lesson-foot"><small>同一小段，单听口琴</small>'+(data.canLoop&&data.a<data.b?'<button class="link" id="loopLesson">'+icon('repeat')+'循环练这段</button>':'')+'</div></section>';
  }
  function bind(data,bpm,onLoop,gentle=false){
    const panel=$('panel'),keys=Array.from($('phraseKeys').children);
    const buttons=panel.querySelectorAll('[data-demo]');
    const mark=i=>keys.forEach((el,k)=>el.classList.toggle('sounding',i===k));
    function sync(which){
      for(const b of buttons){
        const on=which===b.dataset.demo;
        b.setAttribute('aria-pressed',String(on));
        b.innerHTML=icon(on?'pause':'play')+(on?'停止试听':b.dataset.demo==='natural'?'自然演奏':'平稳练音');
      }
    }
    const demo=new W.sound.Player(i=>mark(demo.playing?i:-1),()=>{sync(null);mark(-1);});
    const stop=()=>{demo.pause();W.sound.stopPreview();};
    for(const b of buttons)b.onclick=()=>{
      const which=b.dataset.demo,again=b.getAttribute('aria-pressed')==='true';
      stop();
      if(again)return;
      demo.set(data.notes,{bpm,gentle,timing:data.timing,sound:W.app.prefs.sound==='bright'?'bright':'reed',expressive:which==='natural',lead:93,backing:0});
      demo.play(false);sync(which);
    };
    if($('loopLesson'))$('loopLesson').onclick=()=>{stop();panel.close();onLoop(data.a,data.b);};
    panel.addEventListener('close',stop,{once:true});
    return stop;
  }
  const curriculum=[
    {id:1,title:'第 1 课 · 持琴与干净单音',goal:'放松含琴、自然呼吸，吹响清晰不串孔的单音。',songId:'star',focus:'先用「慢练」稳住每个音的拍点，嘴唇轻轻包住单孔。'},
    {id:2,title:'第 2 课 · 长音稳定与换气',goal:'保持气息均匀平稳，利用休止符自然换气不憋气。',songId:'breath',focus:'长音尾巴不要突然掉音，换气时肩膀保持放松。'},
    {id:3,title:'第 3 课 · 中音区音阶与平移换孔',goal:'熟悉 4–7 孔中音区吹吸顺序，手带琴平滑移动。',songId:'scale',focus:'从 4 孔到 7 孔逐音走稳，先求准再提速。'},
    {id:4,title:'第 4 课 · 吹吸转换与连奏',goal:'在同一把位流畅切换吹气与吸气，不额外加力。',songId:'always',focus:'遇到弧线连音保持同一口气，吹吸换向时嘴唇贴合不松动。'},
    {id:5,title:'第 5 课 · 同音吐奏与节奏',goal:'用轻柔舌尖「嘟」分离连续同音，保持拍点稳定。',songId:'birthday',focus:'连续同音不要用喉咙憋断，第二下吐音稍轻。'},
    {id:6,title:'第 6 课 · 跨孔与低音区控制',goal:'练习跨孔定位与 1–3 孔低音共鸣，避免漏气或哑音。',songId:'book-redriver',focus:'低音吸气放宽口腔，跨孔时用余光或手感先对准孔位。'},
    {id:7,title:'第 7 课 · 变音键与同音替代',goal:'掌握侧面变音键按放时机，以及 C 音 4/5 孔、8/9 孔同音替代。',songId:'sky',focus:'先看橙色 ↑ 标记的按键音，用「循环练这段」单独攻克。'},
    {id:8,title:'第 8 课 · 完整乐曲与伴奏合练',goal:'跟随推荐合奏与只听伴奏，完整演奏一首经典旋律。',songId:'song-haojiubujian',focus:'先开示范跟吹一遍，再切「只听伴奏」并配合 A–B 渐进提速。'}
  ];
  function hardspot(sequence){
    if(!Array.isArray(sequence)||sequence.length<4)return null;
    const events=[];
    for(let i=0;i<sequence.length;i++){
      if(!sequence[i].continued)events.push({s:sequence[i],pos:i});
    }
    if(events.length<4)return null;
    let best=null;
    for(let lo=0;lo<events.length;lo++){
      let span=0,presses=0,leaps=0,fast=0,switches=0;
      for(let hi=lo;hi<events.length;hi++){
        const cur=events[hi].s,prev=hi>lo?events[hi-1].s:null;
        span+=cur.seconds;
        if(cur.n.m!==null&&cur.n.f){
          if(cur.n.f.p)presses++;
          if(cur.dur<.55)fast++;
          if(prev?.n?.f){
            if(Math.abs(cur.n.f.h-prev.n.f.h)>=3)leaps++;
            if(cur.n.f.d!==prev.n.f.d&&cur.dur<.75)switches++;
          }
        }
        if(hi-lo>=3&&span>=3.5){
          const from=events[lo].pos,to=(events[hi+1]?.pos??sequence.length)-1;
          const canLoop=sequence.slice(from,to+1).every((s,k)=>s.i===sequence[from].i+k);
          const a=sequence[from].i,b=sequence[to].i;
          if(canLoop&&a<b){
            const score=(presses*3+leaps*2.2+fast*1.4+switches*1.1)/Math.max(1,hi-lo+1)+presses*.35;
            if(!best||score>best.score)best={a,b,score,presses,leaps,fast,switches};
          }
          if(span>=7.5||hi-lo>=15)break;
        }
      }
    }
    if(!best)return null;
    const tags=[];
    if(best.presses)tags.push(best.presses+' 处变音键');
    if(best.leaps)tags.push(best.leaps+' 次跨孔');
    if(best.fast)tags.push(best.fast+' 个快音');
    if(!tags.length)tags.push('节奏与吹吸转换');
    return {...best,reason:tags.join('、')};
  }
  W.lesson={phrase,tip,markup,bind,curriculum,hardspot};
})();
