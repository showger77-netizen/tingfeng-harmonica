"""Observe actual line transitions and interruptions with a short A–B exercise."""
from ag_center import lab, measure_center, system_note_indices

with lab(width=1280, height=800) as page:
    page.set_default_timeout(6000)
    js, wait, click = page.evaluate, page.wait_for_function, page.click
    js("""() => {
      Wind.app.commit({name:'换行练习',author:'基础练习',root:60,meter:'4/4',bpm:120,
        src:'1 2 3 4 | '.repeat(48)});
      window.p=Wind.app.player;
      document.getElementById('toast').hidden=true;
    }""")
    page.wait_for_timeout(220)
    starts = system_note_indices(page)
    boundary = starts[3]

    def centered():
        m = measure_center(page)
        assert m and m["diff"] <= 2, m
        assert js("document.querySelectorAll('#score .playing-row').length===1 && !!document.querySelector('#score .playing-row .selected')")

    # Observe two same-row notes, a line break and a loop back to the first note.
    js("""b => {
      Object.assign(Wind.app.session,{a:b-2,b:b+1});
      Wind.app.selectSong(Wind.app.song.id);
      p.play(false);
      window.samples=[];
      // The first RAF timestamp can precede audio initialization. Measure
      // elapsed wall time from the completed play call, not that stale frame.
      const start=performance.now();
      function record(){
        const elapsed=performance.now()-start;
        samples.push([p.current,scrollY,elapsed]);
        if (p.playing && elapsed<3000) requestAnimationFrame(record);
      }
      requestAnimationFrame(record);
    }""",boundary)
    wait("p.laps>=1")
    page.wait_for_timeout(330)
    centered()
    samples = js("samples")
    stable = [y for i,y,t in samples if 350<t<900]
    assert {i for i,y,t in samples if 350<t<900} == {boundary-2,boundary-1}
    assert stable and max(stable)-min(stable)<=1, stable
    ys = [y for i,y,t in samples if i==boundary]
    assert ys and ys[-1]-stable[0]>80 and all(a<=b for a,b in zip(ys,ys[1:])), ys
    assert len(set(ys))>=3, ys
    assert abs(js("scrollY")-stable[0])<=1

    # Take over during a glide and let playback wrap while reading another row.
    wait("y => scrollY>y+8",arg=stable[0])
    page.mouse.wheel(0,-270)
    wait("followScore.classList.contains('held')")
    page.wait_for_timeout(110)
    held = js("scrollY")
    wait("p.laps>=2")
    page.wait_for_timeout(340)
    assert abs(js("scrollY")-held)<=1
    click("#followScore")
    page.wait_for_timeout(320)
    centered()
    click("#followScore")
    y=js("scrollY")
    wait("p.laps>=3")
    assert js("scrollY")==y and not js("!!document.querySelector('.playing-row')")
    click("#play")
    click("#loop")

    # Realign after a height-only resize, switching modes and opening focus.
    page.emulate_media(reduced_motion="reduce")
    click("#followScore")
    js("i=>p.go(i,true)",starts[2])
    centered()
    page.set_viewport_size(dict(width=1280,height=1020))
    page.wait_for_timeout(220)
    centered()
    click("#focus")
    page.wait_for_timeout(270)
    js("p.go(0,true)")
    centered()
    for mode in ("number","tab","staff","all"):
        page.select_option("#mode",mode)
        page.wait_for_timeout(110)
        centered()
    click("#play")
    assert not js("!!document.querySelector('.playing-row')")
    page.emulate_media(media="print")
    assert js("getComputedStyle(score).paddingBlockStart==='0px' && getComputedStyle(score).paddingBlockEnd==='0px'")
    print("PASS smooth motion, steady row, A–B, interrupt, manual, resize, focus, reduced motion and print")
