"""Real mouse drag and keyboard seeks in repeat, A–B and resume views."""
from browser_lab import lab, OUT

with lab(1200,760) as page:
    js=page.evaluate
    page.set_default_timeout(6000)
    js("""() => {
      Wind.app.commit({name:'定位练习',author:'测试',root:60,meter:'4/4',bpm:120,
        repeat:[2,5],src:'1 2 3 4 | '.repeat(40)});
      window.p=Wind.app.player;
      const seek=p.seek.bind(p);
      window.targets=[];
      p.seek=(t,...args)=>{targets.push(t);return seek(t,...args)};
      document.getElementById('toast').hidden=true;
    }""")
    page.wait_for_timeout(200)

    def drag(x, dest, cancel=False):
        r=page.locator('#seek').bounding_box()
        y=r['y']+r['height']/2
        page.mouse.move(r['x']+x*r['width'],y)
        before=js('targets.length')
        page.mouse.down()
        page.mouse.move(r['x']+dest*r['width'],y-55,steps=13)
        assert js('targets.length')==before
        assert js("!seekHint.hidden && seekHint.getBoundingClientRect().left>=0 && seekHint.getBoundingClientRect().right<=innerWidth")
        t=js('seekHint.textContent')
        if cancel:
            page.keyboard.press('Escape')
        page.mouse.up()
        assert js('seekHint.hidden') and js('targets.length')==before+int(not cancel)
        return t

    # Pass two skips the first ending (bar 5).
    assert js('p.plan.end')==172
    assert '第 2 小节' in drag(.1,21.4/172)
    assert js('!p.playing && p.current===5 && p.index===21')
    assert '第 40 小节' in drag(.4,.999,True)
    assert js('p.index')==21
    page.focus('#seek')
    page.keyboard.press('ArrowRight')
    assert abs(js('p.beat')-31.4)<.2
    page.keyboard.press('Space')
    assert '第 1 小节' in drag(.7,.002)
    assert js("p.playing && p.beat<2 && seek.getAttribute('aria-valuetext').includes('第 1 小节')")
    page.click('#play')
    drag(.01,.87)
    beat=js('p.beat')
    page.click('#guideTab')
    page.click('#practiceTab')
    def in_view():
        return js("""() => {
          const r=document.querySelector('.cell.selected').getBoundingClientRect();
          return r.bottom < player.getBoundingClientRect().top && r.top>40;
        }""")
    assert in_view()
    page.reload()
    page.wait_for_function("window.Wind?.ready")
    page.wait_for_timeout(220)
    assert abs(js('Wind.app.player.beat')-beat)<.01 and in_view()
    page.set_viewport_size({'width':320,'height':568})
    page.wait_for_timeout(220)
    assert in_view()
    js("""() => {
      Object.assign(Wind.app.session,{a:16,b:31});
      Wind.app.selectSong(Wind.app.song.id);
      window.p=Wind.app.player;
      window.targets=[];
      const fn=p.seek.bind(p);
      p.seek=(t,...args)=>{targets.push(t);return fn(t,...args)};
    }""")
    assert js("p.plan.end") == 16
    assert '第 7 小节' in drag(.01,.55)
    page.mouse.move(200,page.locator('#seek').bounding_box()['y']+9)
    page.mouse.down()
    page.screenshot(path=OUT/'scrub-phone.png')
    js("Wind.app.selectSong('breath')")
    page.mouse.up()
    assert js("seekHint.hidden && p.beat===0 && targets.length===1")
    print('PASS mouse, keyboard, repeat, A–B, restore, rotation and change during drag')
