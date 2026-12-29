"""Use an isolated exercise to check actual hole and slide-arrow coordinates."""
from browser_lab import lab, OUT
import json

def check(page):
    return page.evaluate("""() => {
      const $=s=>document.querySelector(s),r=e=>e.getBoundingClientRect();
      const hit=$('#score .cell.selected'),row=hit.ownerSVGElement;
      const pos=[...row.querySelectorAll('.cell')].indexOf(hit);
      const glyph=row.querySelectorAll('.notation')[pos];
      const top=Math.max(0,...['.tools','.browse-row'].map(s=>r($(s)).bottom));
      const foot=r($('#player')).top;
      const holes=['.hole','.ring','.press-path'].map(name=>r(glyph.querySelector(name)));
      const controls=['#currentNote','#play','#prev','#next','#metro','#volume','#tempo','#loop',
        ...(innerWidth<=900?['#openShelf','#mobileTime','#followMobile']:['#followScore','#query']),
        ...(innerWidth<=410?['#mobileBack']:['#back'])];
      const crop=controls.filter(s=>{
        const b=r($(s));return !b.width||!b.height||b.left<-.5||b.top<-.5||b.right>innerWidth+.5||b.bottom>innerHeight+.5;
      });
      const parts=['.live','.transport','.play-tools'].map(s=>r($(s)));
      const overflow=['body','#sheet','#player','.deck','.play-tools','.transport','.browse-row'].filter(s=>$(s).scrollWidth>$(s).clientWidth+2);
      return {w:innerWidth,h:innerHeight,zoom:Wind.app.prefs.zoom,mode:Wind.app.prefs.mode,
        crop,overflow,overlap:parts.some((b,i)=>i&&b.top<parts[i-1].bottom-1&&b.left<parts[i-1].right-1),
        clearance:Math.floor(Math.min(...holes.flatMap(b=>[b.top-top,foot-b.bottom]))),
        safeX:holes.every(b=>b.left>=0&&b.right<=innerWidth),scrollY};
    }""")

with lab() as page:
    page.evaluate("""() => {
      Wind.app.commit({name:'变拍与换气',author:'基础练习',root:60,meter:'4/4',bpm:113.25,
        src:'1:4 | 3:4~ | [2/4] 3 #4 | [4/4] 2 0 1:2 | '.repeat(15)});
      const a=Wind.app;
      a.prefs.backing=100;
      document.getElementById('toast').hidden=true;
    }""")
    rows=[]
    for w,h in [(390,844),(844,390),(740,360),(760,360),(667,375),(600,320),(568,320),
                (520,320),(480,320),(320,568),(355,600),(366,640),(932,430),(1280,720)]:
        page.set_viewport_size(dict(width=w,height=h))
        page.wait_for_timeout(205)
        for zoom,mode in [(100,'all'),(155,'all'),(155,'number'),(155,'tab'),(155,'staff')]:
            page.evaluate("""([zoom,mode])=>{
              const $=id=>document.getElementById(id),a=Wind.app;
              a.prefs.zoom=zoom;$('mode').value=mode;$('mode').dispatchEvent(new Event('change'));
              // The slider rounds to milliseconds. Aim inside the attack,
              // never half a millisecond before it.
              $('seek').value=a.player.plan.clock.at(a.notes[31].beat)+.005;
              $('seek').dispatchEvent(new Event('input'));
            }""",[zoom,mode])
            page.wait_for_timeout(36)
            row=check(page)
            rows.append(row)
            if mode=='all' and w in (320,520,568,667,760,844):
                page.screenshot(path=OUT/f'short-{w}-{zoom}.png')
    bad=[r for r in rows if r['crop'] or r['overlap'] or r['overflow'] or not r['safeX'] or r['clearance']<3]
    (OUT/'short-screen.json').write_text(json.dumps(rows,indent=2),'utf8')
    print(len(rows),'views,',len(bad),'problems',bad[:3])
    assert not bad
