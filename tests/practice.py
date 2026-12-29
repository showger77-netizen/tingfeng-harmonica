"""Offline regression of the user's practice workflow, including legacy data.
The three cache files are previous OCR results, not substituted for a fresh scan.
"""
import json,sys
from browser_lab import OUT,lab
with lab() as p:
    p.set_default_timeout(12000)
    js,click,wait=p.evaluate,p.click,p.wait_for_function
    def close():p.keyboard.press('Escape')
    def reload():
        p.reload();wait("Wind.ready")
    p.add_init_script("""if(sessionStorage.mixFixture){
        const key='wind12.studio.v2',data=JSON.parse(localStorage[key]);
        data.prefs=JSON.parse(sessionStorage.mixFixture);
        localStorage[key]=JSON.stringify(data);delete sessionStorage.mixFixture;
    }""")
    def restore(prefs):
        js("v=>sessionStorage.mixFixture=JSON.stringify(v)",prefs)
        reload()
    restore({'lead':95,'backing':26,'volume':62})
    assert js('[Wind.app.prefs.lead,Wind.app.prefs.backing,Wind.app.prefs.volume]')==[88,55,62]
    restore({'lead':95,'backing':0,'volume':0})
    assert js('[Wind.app.prefs.lead,Wind.app.prefs.backing,Wind.app.prefs.volume]')==[95,0,0]
    click('#volume');click('[data-mix="light"]');close()
    assert js('[Wind.app.prefs.lead,Wind.app.prefs.backing,Wind.app.prefs.volume]')==[88,55,62]
    print('Old default upgraded; intentional muting preserved; recommended mix restores both voices.')
    for j,id in enumerate(['free','always','sky']):
        cached=OUT/('image%d.json'%j)
        if not cached.exists():continue
        data=json.loads(cached.read_text(encoding='utf8'))
        check=js("""([id,data])=>{
          const w=Wind,s=w.library.find(a=>a.id===id);
          const expected=w.parse(s.original||s.src,s.root,s.meter),root=60+data.key+data.base*12;
          const observed=w.parse(data.text,root,data.meter);
          const f=a=>w.arrange(a,0).map(n=>[n.m,n.f?.h,n.f?.d,n.f?.p,n.measure,n.len,n.tie]);
          return [root===s.root&&data.meter===s.meter,expected.length,observed.length,JSON.stringify(f(expected))===JSON.stringify(f(observed))];
        }""",[id,data])
        print('Archived read',id,check,flush=True)
        assert check[0] and check[1]==check[2] and check[3]
    # Check a pickup bar, a syncopation, triplets and two independent bad bar lengths.
    click('#add');click('[data-tab="text"]')
    src='6/ 7/ | 1/ 2/ 3:2 2 | 3 4/ 5/~ 5. 6 | 1:1/3 2:1/3 3:1/3 4 5 | 1:4'
    p.fill('#src',src)
    wait("!rhythmHelp.hidden&&rhythmHelp.querySelector('button')")
    assert '第 2 小节' in p.inner_text('#rhythmHelp') and '4.5 拍' in p.inner_text('#rhythmHelp')
    assert js('document.getElementById("src").value')==src
    click('#rhythmHelp button')
    assert '第 3 小节' in p.inner_text('#rhythmHelp')
    click('#undoText')
    assert p.input_value('#src')==src
    click('#rhythmHelp button');click('#rhythmHelp button')
    assert js('rhythmHelp.hidden') and '0 |' in p.input_value('#src')
    assert js("Wind.report(Wind.parse(src.value),'4/4').length===0")
    assert '保留弱起' in p.inner_text('#reviewInfo')
    click('#save')
    assert js("Wind.app.song.pickup&&Wind.app.player.plan.sequence.some(s=>s.continued)")
    assert js("Wind.app.player.plan.intro.beats===3")
    print('Correct one bar, undo, missing beats, ties and pickup OK',flush=True)
    click('#add');click('[data-tab="text"]')
    p.fill('#src','1 2 3 4 | 1// 2// 3// #4// 5// 6// 7// 6// 5:2 | 0:4 | 2 3 4 5')
    p.fill('#speed','164');p.fill('#name','速度与气息测试')
    click('#save');click('#tempo')
    assert '第 2 小节' in p.inner_text('#nextDense')
    click('#slowPractice')
    assert js("Wind.app.player.opts.bpm<125")
    click('#nextDense')
    assert js("Wind.app.notes[Wind.app.player.current].measure===2")
    click('#volume');click('#hearBreak')
    wait("cue.textContent==='间奏'")
    assert js("Wind.app.player.meters[1]()>0")
    click('#mixPlay');close()
    print('New song, tempo recommendation, dense passage and band in rest OK',flush=True)
    js("Wind.app.selectSong('sky')")
    wait("feel.textContent==='弱起'")
    js("""()=>{
      const instrument=Wind.instruments,old=instrument.reed;
      window.previewLog=[];
      instrument.reed=(...a)=>{previewLog.push([a[1],a[4],a[5].phrase?.role]);return old(...a)};
    }""")
    click('#score [data-i="2"]')
    assert js('previewLog.at(-1)[1]&&previewLog.at(-1)[2]')
    click('#currentNote')
    assert '强拍' in p.inner_text('.phrase-tip')
    click('#oneSound')
    assert js('previewLog[0].toString()===previewLog.at(-1).toString()')
    close();click('#volume');p.select_option('#expression','0');close()
    assert js('feel.hidden')
    click('#score [data-i="0"]')
    assert not js('previewLog.at(-1)[1]')
    click('#volume');click('[data-mix="light"]');close()
    for width in [320,375,381,390,414,540,700,910,981,1010,1100,1300,1440]:
        p.set_viewport_size({'width':width,'height':810})
        p.wait_for_timeout(130)
        issue=js("""()=>{
          const w=Wind,a=w.app.player;
          let bad=[];
          for(let i=0;i<a.plan.sequence.length;i++){
            const n=a.plan.sequence[i].n;
            if(!n.f?.p&&n.len<=1&&i>8)continue;
            a.seek(a.plan.sequence[i].beat,false);
            const holeBar=document.getElementById('holes'),current=document.getElementById('currentNote');
            if(document.body.scrollWidth>innerWidth+1||current.scrollWidth>current.offsetWidth+2||
              (holeBar.offsetWidth&&holeBar.getBoundingClientRect().left<current.getBoundingClientRect().right-1))
              bad.push(i);
          }
          return bad
        }""")
        assert not issue,(width,issue)
    print('Live hints, preview gestures, per-note lesson and layout on 13 viewport widths OK',flush=True)
