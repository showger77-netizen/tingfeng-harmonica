"""Time a full, unaccelerated browser performance against the written quarter notes."""
from pathlib import Path
import json,sys
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    exe=next((a for a in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",p.chromium.executable_path] if Path(a).is_file()),None)
    browser=p.chromium.launch(headless=True,executable_path=exe)
    page=browser.new_page(viewport={'width':1366,'height':850})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.context.set_offline(True)
    page.goto((ROOT/('听风口琴-单文件版.html' if 'pack' in sys.argv else 'index.html')).as_uri())
    page.wait_for_function('Wind.ready')
    song=next((v for v in sys.argv[1:] if v!='pack'),'sky')
    page.evaluate("id=>Wind.app.selectSong(id)",song)
    page.evaluate("""async()=>{
      const W=Wind,p=W.app.player;
      await W.instruments.prepare();
      const lead=[],back=[],marks=[];
      // Record the actual Web Audio source start calls on the playback clock.
      const start=AudioBufferSourceNode.prototype.start;
      const realReed=W.instruments.reed,realBand=W.instruments.accompaniment;
      let source=null;
      AudioBufferSourceNode.prototype.start=function(when,...rest){
        if(source)(source.lead?lead:back).push([source.m,when,this.context.currentTime,p.start]);
        return start.call(this,when,...rest)
      };
      W.instruments.reed=(...args)=>{
        source={lead:true,m:args[1]};try{return realReed(...args)}finally{source=null}
      };
      W.instruments.accompaniment=(...args)=>{
        source={lead:false,m:args[1].m};try{return realBand(...args)}finally{source=null}
      };
      const old=p.onTick;
      let last=-1;
      p.onTick=(i,beat,count)=>{
        old(i,beat,count);
        if(i===last||!p.playing)return;
        last=i;
        const a=p.plan.sequence[p.index],delta=beat-a.beat;
        marks.push([i,p.plan.clock.span(a.beat,delta),scrollY]);
      };
      window.timing={lead,back,marks};
    }""")
    page.click('#play')
    seconds=page.evaluate("Wind.app.player.plan.clock.total")
    page.wait_for_function("!Wind.app.player.playing", timeout=round((seconds+12)*1000))
    data=page.evaluate("""()=>{
      const p=Wind.app.player,clock=p.plan.clock;
      const check=(played,expected)=>{
        const diffs=played.map(([m,when,now,start],i)=>
            ({i,note:m,offset:1000*(when-start-clock.at(expected[i]?.beat)),remainingMs:1000*(when-now),ok:m===expected[i]?.m}));
        return {expected:expected.length,played:played.length,wrong:diffs.filter(d=>!d.ok),
          early:Math.min(...diffs.map(d=>d.offset)),late:Math.max(...diffs.map(d=>d.offset)),minLookahead:Math.min(...diffs.map(d=>d.remainingMs)),
          missed:diffs.filter(d=>Math.abs(d.offset)>2)};
      };
      const expected=p.plan.sequence.filter(e=>!e.continued&&e.n.m!=null).map(e=>({m:e.n.m,beat:e.beat}));
      return {song:Wind.app.song.name,bpm:p.opts.bpm,seconds:clock.total,
        melody:check(timing.lead,expected),band:check(timing.back,[...p.plan.intro.events,...p.part]),introBeats:p.plan.intro.beats,
        longestScreenDelayMs:Math.max(...timing.marks.map(t=>t[1]*1000)),marks:timing.marks.length,plan:p.plan.sequence.length,
        lastBeat:p.beat,highlights:document.querySelectorAll('.cell.selected').length};
    }""")
    print(data,flush=True)
    (ROOT/'tests/results'/('live-clock'+('' if song=='sky' else '-'+song)+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    browser.close()
    for part in ['melody','band']:
        row=data[part]
        assert row['expected']==row['played'] and not row['wrong'] and not row['missed']
    assert data['marks']==data['plan'] and not errors
